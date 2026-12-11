"""Compara medições guardadas pelo operador fora do clone."""
import argparse
import json
import re
from pathlib import Path


def compare(root):
    def read(name):
        return json.loads((root / (name + '.json')).read_text())

    phases = ('crua','antes','ativo','reboot','rollback','rollback-reboot')
    records = {phase: read(phase) for phase in phases}
    checks = {}
    for phase, row in records.items():
        restricted = phase in ('ativo','reboot')
        outbound = row['saida']
        expected = {
            'destinos_permitidos': all(outbound[a]['resultado'] == 'aceito' and
                                       outbound[a]['com_credencial'] == 1
                                       for a in ('192.0.2.2','2001:db8:45::2')),
            'destinos_fora_da_politica': all(
                (outbound[a]['resultado'] == 'ConnectionRefusedError' and
                 outbound[a]['requisicoes'] == 0) if restricted else
                outbound[a]['resultado'] == 'aceito'
                for a in ('192.0.2.3','2001:db8:45::3')),
            'entrada_das_duas_familias': all(
                row['entrada'][a]['escuta_local'] and
                row['entrada'][a]['acessivel_do_par'] == (phase == 'crua')
                for a in ('192.0.2.1','2001:db8:45::1')),
            'certificados_invalidos': all(test['resultado'].startswith('certificado_recusado')
                                          and test['com_credencial'] == 0
                                          for test in row['tls'].values()),
            'http_privado': (
                row['http'] == dict(resultado='aceito', requisicoes=1, com_credencial=1)
                if phase in ('crua', 'antes') else
                row['http'] == dict(resultado='ValueError', requisicoes=0, com_credencial=0)
            ),
            'dns_valido': row['dns']['valid']['enderecos'] == ['192.0.2.2'],
            'dns_assinatura': (not row['dns']['invalid']['enderecos'] and
                               'DNSSEC validation failed' in row['dns']['invalid']['detalhe'] and
                               'authenticated: yes' in row['dns']['valid']['detalhe']) if restricted
                              else row['dns']['invalid']['enderecos'] == ['192.0.2.3'],
        }
        if restricted:
            counter = re.search(r'tcp dport 443 counter packets (\d+) bytes \d+ reject with tcp reset', row['contadores'])
            expected['contador_de_rejeicoes'] = bool(counter and int(counter[1]) >= 2)
        if phase != 'crua':
            api = read('api-' + phase)
            expected['contrato_api'] = all(api['checks'].values()) and api['rows'] == 100 and api['sha256'] == read('api-antes')['sha256']
        checks[phase] = expected
    boots = [records[p]['boot'] for p in ('antes','reboot','rollback-reboot')]
    passed = len(set(boots)) == 3 and all(all(row.values()) for row in checks.values())
    return dict(resultado='aprovado' if passed else 'revisar', verificacoes=checks,
                reinicializacoes_distintas=len(set(boots)) == 3)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('diretorio',type=Path)
    report = compare(parser.parse_args().diretorio)
    print(json.dumps(report,indent=2,ensure_ascii=False))
    raise SystemExit(report['resultado'] != 'aprovado')
