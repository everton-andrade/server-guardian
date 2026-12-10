"""Accessible server-rendered local UI; all tenant text is escaped."""
from html import escape as e
import hashlib
from .reports import LABELS

CSS='''body{font:18px/1.55 system-ui;background:#f3f8f7;color:#173d37;max-width:1050px;margin:auto;padding:20px}article,form.panel{background:white;border:1px solid #bfd4cf;border-radius:12px;padding:20px;margin:16px 0}a{color:#075e52}label{display:block;margin:12px 0}input,select,button{font:inherit;box-sizing:border-box;padding:10px;max-width:100%}input:not([type=checkbox]){display:block;width:100%}button{background:#145f51;color:white;border:0;border-radius:6px;cursor:pointer;margin:8px 8px 8px 0}table{width:100%;border-collapse:collapse}th,td{padding:10px;text-align:left;border-bottom:1px solid #ddd;overflow-wrap:anywhere}.scroll{overflow:auto}.notice{background:#fff3cf;padding:12px;border-radius:8px}code{overflow-wrap:anywhere}small{color:#49615b}nav{display:flex;gap:18px;align-items:center;flex-wrap:wrap}h1{line-height:1.2}'''
STATES=dict(draft='Rascunho',approved='Aprovada',paused='Pausada',cancelled='Cancelada')


def page(title,body):
    return '<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+e(title)+' — Server Guardian</title><style>'+CSS+'</style><main><h1>'+e(title)+'</h1>'+body+'</main></html>'


def hidden(name,value):return '<input type="hidden" name="'+e(name,quote=True)+'" value="'+e(value,quote=True)+'">'


def field(name,label,kind='text',value='',extra=''):
    identifier=name+'-'+hashlib.sha256(label.encode()).hexdigest()[:8]
    return '<label for="'+e(identifier)+'">'+e(label)+'</label><input id="'+e(identifier)+'" name="'+e(name)+'" type="'+kind+'" value="'+e(str(value),quote=True)+'" '+extra+' required>'


def form(action,csrf,body,label):
    return '<form class="panel" method="post" action="'+e(action)+'">'+hidden('csrf',csrf)+body+'<button type="submit">'+e(label)+'</button></form>'


def login(csrf):
    return page('Entrar no treinamento','<p>Use a conta da sua organização. Este portal não aplica hardening nem pede acesso root.</p>'+form('/login',csrf,field('name','Usuário',extra='autocomplete="username" maxlength="64"')+field('password','Senha','password',extra='autocomplete="current-password" maxlength="1024"'),'Entrar'))


def navigation(csrf,admin=False):return '<nav><a href="/">Campanhas</a>'+('<a href="/mailbox">Caixas de teste</a>' if admin else '')+form('/logout',csrf,'','Sair')+'</nav>'


def dashboard(campaigns,csrf,admin):
    rows=''.join('<tr><td><a href="/campaign?id='+e(c['id'])+'">'+e(c['name'])+'</a></td><td>'+e(STATES[c['status']])+'</td><td>'+str(c['runs'])+'</td></tr>' for c in campaigns)
    body=navigation(csrf,admin)+'<p class="notice">Ambiente local de treinamento. O botão de entrega grava mensagens privadas de laboratório; não envia para funcionários reais.</p><section><h2>Suas campanhas</h2><div class="scroll"><table><tr><th>Campanha</th><th>Situação</th><th>Rodadas</th></tr>'+rows+'</table></div></section>'
    if not campaigns:body+='<p>Nenhuma campanha. Primeiro cadastre um participante e depois crie o exercício para o grupo.</p>'
    if admin:
        person=field('name','Nome do participante',extra='maxlength="120"')+field('email','E-mail de laboratório','email',extra='placeholder="pessoa@empresa.test" maxlength="254"')+field('group','Grupo',value='piloto',extra='maxlength="64"')+'<label><input type="checkbox" name="authorized" value="yes" required> Tenho autorização para cadastrar esta pessoa no programa.</label>'
        body+='<h2>1. Cadastrar participante</h2>'+form('/participant',csrf,person,'Cadastrar participante')
        campaign=field('name','Nome da campanha',value='Exercício mensal',extra='maxlength="120"')+field('group','Grupo selecionado',value='piloto',extra='maxlength="64"')+'<label for="kind">Tipo</label><select id="kind" name="kind"><option value="document">Mensagem educativa</option><option value="response">Exercício de resposta a alerta</option></select>'+field('runs','Quantidade de rodadas','number',1,'min="1" max="12"')+field('interval','Intervalo em dias','number',30,'min="7" max="365"')+field('window','Janela de cada rodada em dias','number',2,'min="1" max="7"')
        body+='<h2>2. Preparar campanha</h2>'+form('/campaign',csrf,campaign,'Criar rascunho')
        body+='<h2>3. Entregar mensagens aprovadas</h2><p>Use somente endereços terminados em .test ou .invalid neste laboratório. Prévia e aprovação são feitas na página da campanha.</p>'+form('/deliver',csrf,'','Entregar nas caixas de teste')
    return page('Treinamento de segurança',body)


def campaign(document,plan,csrf,admin,pending=()):
    rows=''.join('<tr><th>'+e(LABELS.get(k,k))+'</th><td>'+str(v)+'</td></tr>' for k,v in {**document['counts'],**document['events']}.items())
    body=navigation(csrf,admin)+'<article><h2>'+e(document['name'])+'</h2><p>Exercício · '+e(STATES[document['status']])+'</p><table>'+rows+'</table><p>'+e(document['scope'])+'</p><a href="/report.json?id='+e(document['campaign_id'])+'">Baixar resultado JSON</a></article>'
    rate='Sem denominador confirmado' if document['report_rate'] is None else str(round(document['report_rate']*100,1))+'% dos envios aceitos'
    timing='Nenhum relato medido' if document['mean_report_seconds'] is None else str(document['mean_report_seconds'])+' segundos'
    body+='<article><h2>Resultados do exercício</h2><p>Relatos: '+e(rate)+'</p><p>Tempo médio até relatar: '+e(timing)+'</p><p>Sem classificação automática de culpa ou nota individual.</p></article>'
    response='Ainda não medido' if document['mean_response_seconds'] is None else str(document['mean_response_seconds'])+' segundos'
    body+='<p>Tempo médio até atendimento: '+e(response)+'</p>'
    if pending:
        body+='<h2>Relatos aguardando atendimento</h2>'
        for item in pending:body+=form('/acknowledge',csrf,hidden('job',item['id'])+'<p>Relato do exercício: '+e(item['id'])+'</p>','Registrar atendimento')
    if admin and plan:
        heading='Revise antes de aprovar' if document['status']=='draft' else 'Público aprovado'
        kind={'response':'Resposta a alertas','document':'Mensagem educativa'}[plan['campaign']['kind']]
        delivery={'local':'Caixas de teste locais','smtp':'Servidor de e-mail autorizado'}[plan['campaign']['delivery_mode']]
        body+='<article><h2>'+heading+'</h2><p>'+str(len(plan['audience']))+' participante(s) selecionado(s). Tipo: '+e(kind)+'. Rodadas: '+str(plan['campaign']['runs'])+'.</p><ul>'+''.join('<li>'+e(p['name'])+' · '+e(p['email'])+'</li>' for p in plan['audience'])+'</ul><p>Não há coleta de senhas, anexos executáveis ou alterações no sistema.</p></article>'
        body+='<article><h2>Mensagem deste plano</h2><p>Entrega: '+e(delivery)+'</p><h3>'+e(plan['message']['subject'])+'</h3><p>'+e(plan['message']['body'])+'</p><p>'+e(plan['message']['footer'])+'</p><p>O link individual expira no encerramento da janela. O modelo fica congelado para esta campanha.</p></article>'
        if document['status']=='draft':body+=form('/approve',csrf,hidden('campaign',document['campaign_id'])+hidden('approval',plan['approval']),'Aprovar este público e agendamento')
    if admin:
        for state,label in [('paused','Pausar campanha'),('approved','Retomar campanha'),('cancelled','Cancelar campanha')]:
            allowed={'approved':('paused','cancelled'),'paused':('approved','cancelled')}
            if state in allowed.get(document['status'],()):body+=form('/state',csrf,hidden('campaign',document['campaign_id'])+hidden('state',state),label)
    return page('Acompanhar campanha',body)


def exercise(capability,nonce,lesson=None,feedback=None):
    action='/exercise/'+capability
    if lesson is None:
        body='<p>Há uma orientação para conferir. Não informe senhas, códigos ou dados financeiros.</p>'
        body+=form(action,nonce,hidden('action','interact'),'Abrir orientação')+form(action,nonce,hidden('action','report'),'Relatar suspeita')
        return page('Portal de orientações',body)
    body='<article><h2>Este é um exercício de treinamento</h2><p>'+e(lesson)+'</p><p>'+e(feedback or '')+'</p><p>O objetivo é aprender. Ações associadas a este link não comprovam a identidade de quem o abriu.</p></article>'
    quiz=hidden('action','learn')+'<label for="answer">Como confirmar um pedido sensível?</label><select name="answer" id="answer"><option value="">Escolha uma resposta</option><option value="canal_conhecido">Usar um canal de contato já conhecido</option><option value="reply_only">Confiar somente na própria mensagem</option></select>'
    body+=form(action,nonce,quiz,'Concluir reforço')+form(action,nonce,hidden('action','report'),'Relatar suspeita')
    return page('Aprender com o exercício',body)


def mailbox(items,csrf):
    import json
    body=navigation(csrf,True)+'<p class="notice">Somente capturas locais de laboratório. Abrir e responder ao exercício gera dados da demonstração, sem autenticar a identidade de um funcionário.</p>'
    for item in items:
        template=json.loads(item['template'])
        body+='<article><h2>'+e(template['subject'])+'</h2><p>Para: '+e(item['name'])+' · '+e(item['email'])+'</p><p>'+e(template['body'])+'</p><a target="_blank" rel="noopener noreferrer" href="/exercise/'+e(item['token_secret'],quote=True)+'">Abrir exercício</a></article>'
    if not items:body+='<p>Nenhuma mensagem local aceita. Revise e aprove uma campanha e use Entregar nas caixas de teste.</p>'
    return page('Caixas de teste locais',body)
