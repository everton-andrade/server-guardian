"""Owned-lab acceptance of all five controls through each public campaign mode.

Fixtures deliberately disagree with desired values. All privileged requests,
receipts, persistence checks and recovery use the existing production engine.
"""
import json
import shlex
import shutil

from control_catalog import Catalog
from control_plans import connection, store, summary
from controls_cli import remote
from execution_campaign import Campaign
from operator_flow import Workflow, save
from orchestrator import validate_registry
from fresh_install_acceptance import command
from isolated_controls import assert_disk_baseline


class BatchWorkflow(Workflow):
    """Use existing recovery for a campaign batch without rewriting its plan file."""
    def __init__(self, directory, batch_id):
        super().__init__(directory)
        self.batch_id = batch_id

    def batch(self):
        db = store(self.journal)
        try:
            return summary(db, self.batch_id)
        finally:
            db.close()


class NativeModes:
    def __init__(self, context, restart, observe, api_check):
        self.c = context
        self.lab, self.vm = context['lab'], context['vm']
        self.restart, self.observe, self.api_check = restart, observe, api_check
        self.controls = Catalog().controls

    def values(self):
        return {c.parameter: int(command(self.lab, self.vm, 'sudo sysctl -n ' + c.parameter)) for c in self.controls}

    def fixture(self, control):
        return '/etc/sysctl.d/zzz-sg-lab-baseline-' + control.id + '.conf'

    def install_fixtures(self, original):
        for control in self.controls:
            baseline = original[control.parameter]
            if baseline == control.desired:
                baseline = 0 if control.desired else 1
            content = control.parameter + '=' + str(baseline) + '\n'
            code = 'import os; f=os.open(' + repr(self.fixture(control)) + ',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o644); os.write(f,' + repr(content.encode()) + '); os.fsync(f); os.close(f)'
            command(self.lab, self.vm, 'sudo python3 -c ' + shlex.quote(code))
            command(self.lab, self.vm, 'sudo sysctl -qw ' + control.parameter + '=' + str(baseline))

    def cleanup(self, original):
        for control in self.controls:
            command(self.lab, self.vm, 'sudo rm -- ' + shlex.quote(self.fixture(control)) + ' && sudo sysctl -qw ' + control.parameter + '=' + str(original[control.parameter]))
        self.restart(self.lab, self.vm)
        if self.values() != original:
            raise RuntimeError('Native values were not restored after fixture removal and reboot')
        assert_disk_baseline(self.lab, self.vm)

    def batch(self, campaign, batch_id):
        db = store(campaign.journal)
        try:
            return summary(db, batch_id)
        finally:
            db.close()

    def run(self, mode):
        private = self.c['private'] / 'mode-acceptance' / mode
        public = self.c['public'] / 'modes' / mode
        private.mkdir(mode=0o700, parents=True, exist_ok=True)
        public.mkdir(parents=True, exist_ok=True)
        statefile = private / 'scenario.json'
        campaign = Campaign(private / 'campaign')
        if statefile.exists():
            state = json.loads(statefile.read_text())
        else:
            assert_disk_baseline(self.lab, self.vm)
            state = dict(mode=mode, original=self.values(), records={}, apply_boots=[], stage='apply')
            save(statefile, state)
            self.observe(mode + '_native_baseline', public)
            self.install_fixtures(state['original'])
            config = json.loads((self.c['private'] / 'group.json').read_text())
            config['name'] = 'Debian Desktop ' + mode
            config['checks'].append(self.api_check)
            source = private / 'group.json'
            save(source, config)
            campaign.initialize(source, ['kernel-completo'], mode)
        if state['stage'] == 'apply':
            while True:
                data = campaign.read()
                if data['status'] == 'concluido':
                    break
                if data['status'] == 'a_preparar':
                    data = campaign.prepare()
                if data['status'] == 'aguardando_aprovacao':
                    try:
                        campaign.execute('incorrect-approval')
                    except ValueError:
                        pass
                    else:
                        raise RuntimeError('Incorrect approval accepted')
                    data = campaign.execute(data['active']['approval'])
                    if data['status'] != 'pendente_reboot':
                        raise RuntimeError('Native fixture did not produce an actual pending change: ' + data['status'])
                    config = json.loads(campaign.group.read_text())
                    targets = validate_registry(campaign.group.parent / config['registry'])
                    for entry in data['active']['plans']:
                        batch = self.batch(campaign, entry['id'])
                        if len(batch['steps']) != 1:
                            raise ValueError('This case requires exactly one native Desktop target')
                        control = Catalog().lookup(entry['control'])
                        target = targets[0]
                        pin, controller, operational = connection(config, campaign.group, target)
                        initial = batch['plan']['targets'][0]
                        applied = batch['steps'][0]['detail']['receipt']
                        if applied['result']['value_before'] == control.desired:
                            raise RuntimeError('Fixture did not prove an actual change')
                        repeated = remote(operational, controller, pin, control, initial['transaction_id'], 'apply', batch['plan']['plan_hash'], initial['initial']['result']['value_after'])
                        state['records'][control.id] = dict(machine=self.vm['name'], control=control.declaration,
                            native_before_fixture=state['original'][control.parameter], fixture=self.fixture(control),
                            before=initial['initial'], applied=applied, repeated=repeated, batch=entry['id'])
                    save(statefile, state)
                    self.observe(mode + '_unit' + str(data['index']) + '_applied', public)
                if data['status'] == 'pendente_reboot':
                    transition = self.restart(self.lab, self.vm)
                    state['apply_boots'].append(transition)
                    save(statefile, state)
                    data = campaign.verify()
                    if data['status'] not in {'concluido', 'a_preparar'}:
                        raise RuntimeError('Native persistence did not verify: ' + data['status'])
                    for cid, record in state['records'].items():
                        current = self.batch(campaign, record['batch'])
                        booted = current['steps'][0]['detail']['reconciliation']
                        if not booted['result']['persistence']['verified_after_reboot']:
                            raise RuntimeError('Persistent file did not survive a real boot')
                        record['booted'] = booted
                    save(statefile, state)
                    self.observe(mode + '_unit' + str(data['index']) + '_verified', public)
            expected = {'passo-a-passo': 5, 'blocos': 3, 'completo': 1}[mode]
            if len(state['records']) != 5 or len(state['apply_boots']) < expected:
                raise RuntimeError('Incomplete native mode coverage')
            shutil.copyfile(campaign.root / 'report.html', public / 'application-report.html')
            save(public / 'application-campaign.json', campaign.read())
            state['stage'] = 'recover'
            save(statefile, state)
        if state['stage'] == 'recover':
            for cid, record in state['records'].items():
                flow = BatchWorkflow(campaign.root / 'operation', record['batch'])
                recovery = flow.recover(True)
                receipts = json.loads((flow.root / 'recovery.json').read_text())
                record['rollback'] = receipts[0]['receipt']
                if recovery['steps'][0]['status'] != 'pending_recovery_reboot':
                    raise RuntimeError('Rollback must await its native boot proof')
                save(statefile, state)
            self.observe(mode + '_rollback_pending', public)
            state['recovery_boot'] = self.restart(self.lab, self.vm)
            for cid, record in state['records'].items():
                flow = BatchWorkflow(campaign.root / 'operation', record['batch'])
                result = flow.verify()
                record['restored'] = result['steps'][0]['detail']['reconciliation']
                if result['steps'][0]['status'] != 'restored' or not record['restored']['result']['persistence']['restoration_verified_after_reboot']:
                    raise RuntimeError('Native rollback not verified')
                tx = record['applied']['request']['execution_id']
                record['recovery'] = json.loads(command(self.lab, self.vm, 'sudo /opt/server-guardian-hardlinks/sg-controls recover ' + tx + ' --confirm'))
                save(statefile, state)
            self.observe(mode + '_rollback_verified', public)
            result = campaign.verify()
            if result['status'] != 'recuperado':
                raise RuntimeError('Campaign must stop showing completed application after verified rollback')
            save(public / 'recovered-campaign.json', result)
            shutil.copyfile(campaign.root / 'report.html', public / 'recovery-report.html')
            state['stage'] = 'cleanup'
            save(statefile, state)
        if state['stage'] == 'cleanup':
            self.cleanup(state['original'])
            self.observe(mode + '_native_restored', public)
            for record in state['records'].values():
                record['fixture_removed'] = True
            (public / 'persistence').mkdir(exist_ok=True)
            for cid, record in state['records'].items():
                save(public / 'persistence' / (cid + '.json'), record)
            state['stage'] = 'completed'
            save(statefile, state)
        result = dict(status='passed', mode=mode, controls=sorted(state['records']),
                      units={'passo-a-passo': 5, 'blocos': 3, 'completo': 1}[mode],
                      apply_reboots=state['apply_boots'], recovery_reboot=state['recovery_boot'],
                      native_before=state['original'], native_after=self.values(),
                      baseline='Same prepared GNOME VM, verified native values and no installed control policy before each mode; historical lab journals retained',
                      group_scope='One native Desktop target; not a multi-VM group qualification')
        save(public / 'result.json', result)
        return result
