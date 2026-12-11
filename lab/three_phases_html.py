"""Standalone Portuguese report for a customer reading the three-phase results."""
from html import escape
import json
from pathlib import Path
import sys
from three_phases_report import ROLES


def report(out):
    doc=json.loads((out/'resumo.json').read_text())
    sections=[]
    for key,name in ROLES.items():
        phases=doc['ambientes'][key]
        native=doc['evidencias_adicionais'][key]['native']
        table=[]
        for phase,label in [('antes','Antes'),('ativo','Ativo inicial'),('ativo-refinado','Ativo refinado'),('restaurado','Após rollback')]:
            data=phases[phase];score=data.get('index')
            if score is None:
                table.append(f'<tr><th>{label}</th><td colspan="4">Aguardando evidência</td></tr>');continue
            ssh=data.get('ssh',{});api=data.get('api-final',{})
            table.append(f'<tr><th>{label}</th><td><b>{score}</b>/100</td><td>{data["warnings"]}</td><td>'+
                         (f'Recusada em {ssh["elapsed_s"]:.2f} s' if ssh.get('untrusted_key_denied') else 'Sem comprovação')+
                         '</td><td>'+('100 íntegros' if api.get('rows')==100 and all(api['checks'].values()) else 'Sem comprovação')+'</td></tr>')
        recovery=phases['ativo-refinado'].get('recovery',[])
        detail=''.join(f'<li>{escape(x["cenario"])} — {escape(str(x["decisao"]))} · {x["ms_ate_conferencia"]} ms</li>' for x in recovery)
        audit=native.get('kernel_audit',{});aide=native.get('aide',{})
        message=(f'Registro do kernel localizado em {audit.get("ms")} ms.' if audit.get('recorded') else 'Registro do kernel sem comprovação.')
        if aide.get('detected'):message+=f' O AIDE detectou a alteração no arquivo de teste em {aide["ms_on_demand"]} ms durante a conferência sob demanda.'
        checks=[]
        for phase, result in doc.get('validacao_funcional',{}).get(key,{}).items():
            failed=[k for k,v in result.get('verificacoes',{}).items() if not v]
            if failed:checks.append(escape(phase)+' — revisar '+escape(', '.join(failed)))
        if checks:message+=' '+'. '.join(checks)+'. Consulte as evidências suplementares no relatório técnico.'
        sections.append(f'<section><h2>{escape(name)}</h2><div class="scroll"><table><thead><tr><th>Fase</th><th>Lynis</th><th>Avisos</th><th>Chave SSH desconhecida</th><th>Pedidos da API</th></tr></thead><tbody>{"".join(table)}</tbody></table></div><p>{message}</p><details><summary>Exercícios de recuperação com arquivos fictícios</summary><ul>{detail}</ul></details></section>')
    output='''<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Guardian Três Fases</title><style>
body{font:16px/1.55 system-ui,sans-serif;margin:0;background:#f6f7fa;color:#162337}main{max-width:62rem;margin:auto;padding:2rem 1rem}h1{font-size:2.3rem;margin-bottom:.25rem}section{background:white;margin:1.4rem 0;padding:1.4rem;border:1px solid #ced7dd;border-radius:.6rem}h2{margin:0 0 .75rem}.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;text-align:left}th,td{padding:.45rem .65rem;border-bottom:1px solid #dce2e9}thead{background:#eef2f6}summary{cursor:pointer;color:#035b6d}@media print{body{background:white}section{break-inside:avoid}} </style><main><h1>Guardian Três Fases</h1><p>Resultados por sistema antes do hardening, com o perfil ativo e após a reversão. A meta de comparação é 86/100 no Lynis.</p>'''+''.join(sections)+'''<h2>Como interpretar</h2><p>O SSH foi testado pela rede, com uma chave desconhecida e outra autorizada. A API usa 100 pedidos fictícios. O exercício de integridade compara os arquivos com uma referência. Os eventos de rajada SSH são reproduzidos no sensor com dados sintéticos. Detecção, bloqueio e restauração têm evidências distintas.</p><p><a href="RELATORIO.md">Relatório técnico e avisos</a> · <a href="resumo.json">Resultados em JSON</a></p></main></html>'''
    (out/'relatorio.html').write_text(output)


if __name__=='__main__':
    report(Path(sys.argv[1]))
