"""Private human/machine reports; never labels observations as certification."""
import html
import json
import os
from pathlib import Path

ROOT=Path(__file__).resolve().parents[4]
LABELS={'ok_observed':'Observado dentro do critério','attention':'Requer atenção','unknown':'Não verificado','manual_required':'Exige evidência humana','unsupported':'Fora do SO previsto'}


def export(document,directory):
    directory=Path(directory).absolute()
    if directory.is_symlink() or directory.resolve().is_relative_to(ROOT):raise ValueError('Guarde o relatório fora do código/Git')
    directory.mkdir(parents=True,mode=0o700,exist_ok=False)
    def write(name,text):
        fd=os.open(directory/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'w') as stream:stream.write(text)
    write('resultado.json',json.dumps(document,ensure_ascii=False,indent=2)+'\n')
    sections=[];md=['# Roteiro de segurança Debian 13','',
      'Referência temática: CompTIA SecurityX CAS-005. Não é norma Debian, certificação ou cobertura integral do exame.',
      'Diagnóstico somente leitura. Desconhecido não significa seguro. Observação não comprova persistência, reboot ou recuperação.','']
    escape=lambda value:html.escape(str(value))
    for domain,label in document['domains'].items():
        rows=[];md+=['## '+label,'']
        for finding in [f for f in document['findings'] if f['domain']==domain]:
            status=LABELS[finding['status']];evidence=json.dumps(finding['evidence'],ensure_ascii=False)
            rows.append('<tr><td>'+escape(finding['id'])+'<br>'+escape(finding['title'])+'</td><td>'+escape(status)+'</td><td>'+escape(evidence)+'</td><td>'+escape(finding['guidance'])+'</td></tr>')
            md+=['- **'+finding['id']+' — '+finding['title']+'**: '+status+'. '+finding['guidance'],'  Evidência: '+evidence]
        sections.append('<h2>'+escape(label)+'</h2><table><tr><th>Item</th><th>Estado</th><th>Observação/evidência necessária</th><th>Próximo passo</th></tr>'+''.join(rows)+'</table>')
    write('ROTEIRO.md','\n'.join(md)+'\n')
    write('relatorio.html','<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Segurança Debian — roteiro local</title><style>body{font:16px/1.6 system-ui;max-width:1200px;margin:2rem auto;padding:1rem}table{border-collapse:collapse;width:100%}td,th{border:1px solid #bbb;padding:.5rem;text-align:left;overflow-wrap:anywhere}td{vertical-align:top}</style><h1>Roteiro de segurança Debian 13</h1><p>Referência temática SecurityX CAS-005. <strong>Não é certificação, norma de hardening ou declaração de conformidade total.</strong></p><p>Somente leitura. Nenhuma atualização, alteração de acesso, firewall, DNSSEC, disco ou reboot foi executada.</p><p>'+escape(document['summary'])+'</p>'+''.join(sections)+'</html>')
    write('LEIA-ME.txt','Abra relatorio.html. Resultado para máquinas: resultado.json. Roteiro humano: ROTEIRO.md.\nNão confundir observação com homologação. Priorize acesso alternativo, backup/restauração real, janela e testes de aplicação antes de alterar o sistema. Não enviar relatórios privados automaticamente.\n')
    return dict(status='report_created',directory=str(directory),html=str(directory/'relatorio.html'),certified=False)
