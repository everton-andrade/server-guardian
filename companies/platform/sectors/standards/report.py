"""Human preview of choices, unmet areas and customer impact."""
import html
import json

IMPACT_LABELS=dict(kernel_diagnostics='Restringe detalhes de diagnóstico do kernel e dumps; pode afetar depuração',file_workflows='Restringe criação de links de arquivos; pode afetar fluxos de aplicações',shared_ipc='Restringe uso de FIFOs compartilhados; pode afetar integração entre processos',authentication='Afeta login e senhas',network_access='Afeta acesso de rede',restart_services='Interrompe serviços durante reinício',reboot='Exige reinicialização da máquina')
STATES=dict(ready='Pronto para planejar',decision_required='Escolha explícita necessária',mandatory_conflict='Obrigações em conflito: bloqueado',impact_consent_required='Falta aceitar o impacto')
BLOCKERS=dict(primary_reference_unverified='Referência principal sem mapeamento validado para este SO',mandatory_scope_unreviewed='Obrigações legais/contratuais precisam de análise',maintenance_window_required='Defina uma janela de manutenção')


def render(result):
    def esc(value):return html.escape(str(value))
    def details(value):return '<pre>'+esc(json.dumps(value,ensure_ascii=False,indent=2))+'</pre>'
    rows=''
    for item in result['items']:
        origins=', '.join(r['source']+': '+r['id'] for r in item['origins'])
        impacts={i for r in item['origins'] for i in r['impacts']}
        rows+='<tr>'+''.join('<td>'+esc(v)+'</td>' for v in (item['resource'],item['value'],STATES[item['status']],origins,'; '.join(IMPACT_LABELS[i] for i in sorted(impacts))))+'</tr>'
    blocked=''.join('<li>'+esc(BLOCKERS[b])+'</li>' for b in result['blockers'])
    return '''<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Guardian — prévia de segurança</title><style>body{font:16px system-ui;max-width:1100px;margin:auto;padding:24px}table{border-collapse:collapse;width:100%}td,th{border:1px solid #aaa;padding:10px;text-align:left}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style><h1>Prévia de segurança</h1><p>Esta escolha não executa alterações. Conformidade e certificação não são afirmadas. Nenhum envio externo.</p>'''+ '<h2>Bloqueios gerais</h2><ul>'+blocked+'</ul><h2>Alterações e impacto no uso</h2><table><tr><th>Configuração</th><th>Valor escolhido</th><th>Situação</th><th>Origens</th><th>Impacto</th></tr>'+rows+'</table><h2>Blocos sem implementação mapeada</h2>'+details(result['pending_blocks'])+'<h2>Referências e limitações</h2>'+details(result['references'])+'<h2>Exceções: requisitos dispensados, sem conformidade</h2>'+details(result['exceptions'])+'<h2>Decisões, papel e janela escolhidos</h2>'+details(result['policy'])+'<p>Revisão: '+esc(result['review_hash'])+'</p><p>Aplicação exige plano próprio, aceite e janela válida. Auditoria, verificação e recuperação permanecem no fluxo existente.</p></html>'
