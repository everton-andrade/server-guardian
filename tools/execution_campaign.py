"""Durable execution modes over the existing approved per-control engine."""
import argparse
import fcntl
import html
import json
import os
from pathlib import Path

from block_catalog import BlockCatalog
from control_catalog import digest
from control_plans import create_plan, run_plan, reconcile, store, summary, health, update_step
from orchestrator import validate_registry
from operator_flow import save
from p2_signed_policy import Denied

MODES = ('passo-a-passo', 'blocos', 'completo')
SUCCESS = {'verified', 'verified_after_reboot'}


def units(selection, mode):
    if mode not in MODES:
        raise ValueError('Unknown execution mode')
    if mode == 'completo':
        return [dict(name='completo', controls=[c.id for c in selection.controls])]
    if mode == 'passo-a-passo':
        return [dict(name=c.id, controls=[c.id]) for c in selection.controls]
    seen, result = set(), []
    for block in selection.blocks:
        ids = [c.id for c in selection.controls if block in selection.owners[c.id] and c.id not in seen]
        if ids:
            result.append(dict(name=block, controls=ids))
            seen.update(ids)
    return result


def outcome(batch):
    steps = batch.get('steps', [])
    states = {s['status'] for s in steps}
    if steps and states <= SUCCESS:
        return 'ja_configurado' if all(s.get('detail', {}).get('already_compliant') for s in steps) else 'verificado'
    if 'queued' in states and states <= SUCCESS | {'queued'} and states & SUCCESS:
        return 'pendente_grupo'
    if states & {'manual_intervention', 'applying', 'recovering', 'verifying', 'pending_reconciliation'}:
        return 'interrompido'
    if states & {'pending_reboot', 'pending_recovery_reboot'}:
        return 'pendente_reboot'
    # A rollback receipt alone is insufficient: application health must also pass.
    if steps and all(s['status'] in SUCCESS | {'restored', 'precheck_failed', 'queued'} for s in steps):
        for step in steps:
            if step['status'] == 'restored':
                health = step.get('detail', {}).get('restoration_health', step.get('detail', {}).get('after_rollback', []))
                if not health or not all(c.get('passed') is True for c in health):
                    return 'interrompido'
        return 'revertido' if 'restored' in states else 'ignorado'
    return 'interrompido'


class Campaign:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.file = self.root / 'campaign.json'

    def read(self):
        return json.loads(self.file.read_text())

    def write(self, data):
        save(self.file, data)
        self.report(data)
        return data

    def initialize(self, group, blocks, mode='blocos', avoid=()):
        selection = BlockCatalog().select(blocks, avoid)
        if selection.blocked or not selection.controls:
            raise ValueError('Experimental or empty selection is not executable')
        self.root.mkdir(mode=0o700, parents=True, exist_ok=False)
        from operator_flow import Workflow
        flow = Workflow(self.root / 'operation')
        flow.initialize(Path(group))
        return self.write(dict(schema_version=1, mode=mode, selection=selection.document(),
                               units=units(selection, mode), index=0, status='a_preparar', history=[], active=None))

    @property
    def group(self):
        return self.root / 'operation/group.json'

    @property
    def journal(self):
        return self.root / 'operation/journal.sqlite'

    def prepare(self):
        data = self.read()
        if data['active'] is not None or data['status'] == 'interrompido':
            raise ValueError('Reconcile existing work; do not overwrite its evidence')
        if data['index'] >= len(data['units']):
            return data
        unit = data['units'][data['index']]
        folder = self.root / ('unit-' + str(data['index']))
        folder.mkdir(mode=0o700, exist_ok=False)
        plans = []
        for cid in unit['controls']:
            path = folder / (cid + '.json')
            try:
                plan = create_plan(self.group, self.journal, cid, path)
                plans.append(dict(control=cid, path=str(path.relative_to(self.root)), id=plan['id'], hash=plan['plan_hash']))
            except Denied:
                # No mutation was attempted. Do not infer an unsupported OS from an authorization denial.
                plans.append(dict(control=cid, status='ignorado', reason='preflight_denied'))
        active = dict(unit=unit['name'], plans=plans, configuration_hash=digest(json.loads(self.group.read_text())))
        active['approval'] = digest(active)
        data.update(active=active, status='aguardando_aprovacao')
        return self.write(data)

    def validate(self, active, approval):
        body = {k: v for k, v in active.items() if k != 'approval'}
        if digest(body) != approval or active['approval'] != approval:
            raise ValueError('Approval must match the current unit')
        if digest(json.loads(self.group.read_text())) != active['configuration_hash']:
            raise ValueError('Group changed; preserve evidence and review the campaign')
        for entry in active['plans']:
            if 'path' in entry:
                path = (self.root / entry['path']).resolve()
                if not path.is_relative_to(self.root):
                    raise ValueError('Unsafe plan path')
                plan = json.loads(path.read_text())
                if plan['plan_hash'] != entry['hash'] or plan['id'] != entry['id']:
                    raise ValueError('Plan changed')

    def dependency_failed(self, data, control):
        failed = {p['control'] for h in data['history'] + [data['active']] for p in h['plans']
                  if p.get('status') in {'ignorado', 'revertido'}}
        catalog, blocked = BlockCatalog(), set()
        for name in catalog.order:
            spec = catalog.blocks[name]
            if failed.intersection(spec['controls']) or blocked.intersection(spec['requires']):
                blocked.add(name)
        owners = next((c['selected_by'] for c in data['selection'].get('controls', []) if c['id'] == control), [])
        return bool(owners) and all(blocked.intersection(catalog.blocks[o]['requires']) for o in owners)

    def execute(self, approval):
        data = self.read()
        if data['status'] != 'aguardando_aprovacao':
            raise ValueError('Prepare and review a unit before execution')
        self.validate(data['active'], approval)
        data['status'] = 'executando'
        self.write(data)  # Durable intent: a crash never silently retries an apply.
        for entry in data['active']['plans']:
            if 'path' not in entry or entry.get('status') in {'verificado', 'ja_configurado', 'ignorado', 'revertido'}:
                continue
            if self.dependency_failed(data, entry['control']):
                entry.update(status='ignorado', reason='dependency_not_verified')
                self.write(data)
                continue
            try:
                batch = run_plan(self.group, self.journal, self.root / entry['path'], True, 'campaign')
                entry['status'] = outcome(batch)
            except Exception as exc:
                entry.update(status='interrompido', reason=type(exc).__name__)
            self.write(data)
            if entry['status'] == 'interrompido':
                data['status'] = 'interrompido'
                return self.write(data)
        return self.finish(data)

    def check_entry(self, entry, refresh=False):
        if 'id' not in entry:
            return
        try:
            db = store(self.journal)
            try:
                batch = summary(db, entry['id'])
            finally:
                db.close()
            if refresh or outcome(batch) == 'pendente_reboot' or entry.get('status') == 'interrompido':
                batch = reconcile(self.group, self.journal, entry['id'])
            if any(step['status'] == 'restored' for step in batch['steps']):
                config = json.loads(self.group.read_text())
                targets = {t['name']: t for t in validate_registry(self.group.parent / config['registry'])}
                db = store(self.journal)
                try:
                    for step in batch['steps']:
                        if step['status'] == 'restored':
                            step['detail']['restoration_health'] = health(config, targets[step['target']])
                            update_step(db, batch['id'], step['target'], step['status'], step['detail'])
                finally:
                    db.close()
            entry['status'] = outcome(batch)
        except Exception as exc:
            entry.update(status='interrompido', reason=type(exc).__name__)

    def verify(self):
        data = self.read()
        if data['active'] is None:
            entries = [p for h in data['history'] for p in h['plans']]
            for entry in entries:
                self.check_entry(entry, refresh=True)
            states = {p.get('status', 'interrompido') for p in entries}
            if 'interrompido' in states:
                data['status'] = 'interrompido'
            elif 'pendente_reboot' in states:
                data['status'] = 'pendente_reboot'
            elif 'revertido' in states and states <= {'revertido', 'ja_configurado'}:
                data['status'] = 'recuperado'
            elif entries:
                partial = not states <= {'verificado', 'ja_configurado'} or any(h.get('status') == 'ignorado_dependencia' for h in data['history'])
                data['status'] = 'concluido_parcialmente' if partial else 'concluido'
            return self.write(data)
        for entry in data['active']['plans']:
            self.check_entry(entry)
        return self.finish(data)

    def finish(self, data):
        states = {p.get('status', 'interrompido') for p in data['active']['plans']}
        if 'interrompido' in states:
            data['status'] = 'interrompido'
        elif 'pendente_reboot' in states:
            data['status'] = 'pendente_reboot'
        elif 'pendente_grupo' in states:
            active = data['active']
            active['approval'] = digest({k: v for k, v in active.items() if k != 'approval'})
            data['status'] = 'aguardando_aprovacao'
        else:
            failed = {p['control'] for h in data['history'] + [data['active']] for p in h['plans']
                      if p.get('status') not in {'verificado', 'ja_configurado'}}
            data['history'].append(data['active'])
            data['active'] = None
            data['index'] += 1
            # Dependency blocks are skipped when any prerequisite control did not verify.
            blocked = set()
            catalog = BlockCatalog()
            for block in data['selection']['blocks']:
                spec = catalog.blocks[block]
                if failed.intersection(spec['controls']) or blocked.intersection(spec['requires']):
                    blocked.add(block)
            while data['index'] < len(data['units']) and data['units'][data['index']]['name'] in blocked:
                data['history'].append(dict(unit=data['units'][data['index']]['name'], status='ignorado_dependencia', plans=[]))
                data['index'] += 1
            partial = any(h.get('status') == 'ignorado_dependencia' or any(p.get('status') not in {'verificado', 'ja_configurado'} for p in h['plans']) for h in data['history'])
            data['status'] = ('concluido_parcialmente' if partial else 'concluido') if data['index'] == len(data['units']) else 'a_preparar'
        return self.write(data)

    def report(self, data):
        text = '<!doctype html><meta charset="utf-8"><title>Execução Guardian</title><h1>Execução do hardening</h1>'
        text += '<p>Modo: ' + html.escape(data['mode']) + ' · Estado: ' + html.escape(data['status']) + '</p><ul>'
        for unit in data['history'] + ([data['active']] if data['active'] else []):
            text += '<li>' + html.escape(unit['unit']) + '<ul>'
            for item in unit['plans']:
                text += '<li>' + html.escape(item['control'] + ': ' + item.get('status', 'a_executar')) + '</li>'
            text += '</ul></li>'
        (self.root / 'report.html').write_text(text + '</ul><p>Pendente de reboot não significa concluído. Consulte os planos e recibos preservados.</p>')


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state', type=Path, required=True)
    commands = parser.add_subparsers(dest='action', required=True)
    start = commands.add_parser('iniciar')
    start.add_argument('group', type=Path)
    start.add_argument('--bloco', action='append', required=True)
    start.add_argument('--modo', choices=MODES, default='blocos')
    start.add_argument('--evitar', action='append', default=[])
    commands.add_parser('preparar')
    run = commands.add_parser('executar')
    run.add_argument('--approve', required=True)
    commands.add_parser('verificar')
    commands.add_parser('relatorio')
    args = parser.parse_args()
    campaign = Campaign(args.state)
    if args.action == 'iniciar':
        result = campaign.initialize(args.group, args.bloco, args.modo, args.evitar)
    else:
        with (campaign.root / 'campaign.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if args.action == 'preparar':
                result = campaign.prepare()
            elif args.action == 'executar':
                result = campaign.execute(args.approve)
            elif args.action == 'verificar':
                result = campaign.verify()
            else:
                result = campaign.read()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result['status'] in {'concluido', 'recuperado', 'a_preparar', 'aguardando_aprovacao'} else 2
