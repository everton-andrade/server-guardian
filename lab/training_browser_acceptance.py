"""Headless UI cycle on synthetic loopback data; optional Playwright test dependency."""
from email.parser import BytesParser
from email.policy import default
from pathlib import Path
import argparse,json,os,re,sys,tempfile
from threading import Thread
from urllib.parse import urlsplit,parse_qs
from urllib.request import urlopen
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.saas import SaaS
from tools.saas.training import Training
from tools.saas.training.web import create_server
from tools.saas.training.reports import report,export
from tools.release_identity import identity


def acceptance(output,browser_path,sandbox):
    from playwright.sync_api import sync_playwright
    output.mkdir(mode=0o700,parents=True,exist_ok=False);checks=[]
    with tempfile.TemporaryDirectory(prefix='guardian-training-browser-') as temporary:
        directory=Path(temporary);service=SaaS(directory/'state');password='synthetic-browser-password-only'
        service.bootstrap('owner',password);owner=service.auth.login('owner',password)
        org=service.create_organization(owner,'Cliente de laboratório')['id'];service.create_user(owner,org,'admin','admin',password)
        training=Training(service);server=create_server(training,org,0);base='http://127.0.0.1:'+str(server.server_port)
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(executable_path=browser_path,headless=True,chromium_sandbox=sandbox,args=['--disable-dev-shm-usage'],env={**os.environ,'XDG_CONFIG_HOME':str(directory/'browser-config')})
                try:
                    admin=browser.new_context(viewport={'width':1280,'height':900});page=admin.new_page();page.set_default_timeout(10000);page.goto(base+'/login')
                    traffic=[]
                    page.on('request',lambda request:traffic.append(dict(method=request.method,path=urlsplit(request.url).path if '/exercise/' not in request.url else '/exercise/REDACTED',origin=request.headers.get('origin'))))
                    page.get_by_label('Usuário',exact=True).fill('admin');page.get_by_label('Senha',exact=True).fill(password);page.get_by_role('button',name='Entrar',exact=True).click()
                    page.get_by_role('link',name='Abrir campanhas').click()
                    page.get_by_label('Nome do participante',exact=True).fill('Pessoa Piloto');page.get_by_label('E-mail de laboratório',exact=True).fill('piloto@cliente.test');page.get_by_label('Grupo',exact=True).fill('piloto')
                    page.get_by_role('checkbox').check();page.get_by_role('button',name='Cadastrar participante',exact=True).click();page.get_by_role('link',name='Voltar às campanhas').click()
                    page.get_by_label('Nome da campanha',exact=True).fill('Simulação guiada');page.get_by_label('Grupo selecionado',exact=True).fill('piloto');page.get_by_label('Tipo',exact=True).select_option('response')
                    page.get_by_role('button',name='Criar rascunho',exact=True).click();page.get_by_role('link',name='Revisar público e aprovar').click()
                    campaign=parse_qs(urlsplit(page.url).query)['id'][0]
                    assert page.get_by_text('piloto@cliente.test',exact=False).is_visible()
                    page.screenshot(path=str(output/'01-revisao.png'),full_page=True)
                    page.get_by_role('button',name='Aprovar este público e agendamento').click();page.get_by_role('link',name='Voltar às campanhas').click()
                    page.get_by_role('button',name='Entregar nas caixas de teste').click()
                    assert '1 mensagens processadas' in page.locator('main').inner_text()
                    checks.extend(['admin_login_real_forms','participant_and_campaign_created_in_ui','audience_template_review_and_approval','local_delivery_triggered_in_ui'])
                    message=next((service.store.directory/'training-mail').glob('*.eml'))
                    body=BytesParser(policy=default).parsebytes(message.read_bytes()).get_content();cap=re.search(r'/exercise/([A-Za-z0-9_-]{43})',body).group(1)
                    page.get_by_role('link',name='Voltar às campanhas').click();page.get_by_role('link',name='Caixas de teste',exact=True).click()
                    href=page.get_by_role('link',name='Abrir exercício',exact=True).get_attribute('href');assert href=='/exercise/'+cap
                    checks.append('local_mailbox_link_matches_delivered_message')
                    exercise=base+'/exercise/'+cap
                    for _ in range(3):
                        with urlopen(exercise,timeout=5) as response:assert response.status==200
                    assert report(training,owner,org,campaign)['events']=={'visit_unclassified':1}
                    participant=browser.new_context(viewport={'width':1280,'height':900});learner=participant.new_page();learner.goto(exercise)
                    learner.get_by_role('button',name='Abrir orientação',exact=True).click();assert learner.get_by_role('heading',name='Este é um exercício de treinamento').is_visible()
                    learner.get_by_label('Como confirmar um pedido sensível?',exact=True).select_option('canal_conhecido');learner.get_by_role('button',name='Concluir reforço').click()
                    assert learner.get_by_text('Resposta correta.',exact=True).is_visible()
                    learner.get_by_role('button',name='Relatar suspeita',exact=True).click();learner.screenshot(path=str(output/'02-reforco.png'),full_page=True)
                    checks.extend(['prefetch_not_classified_as_click','separate_participant_browser_context','explicit_action_debrief_quiz_and_report'])
                    page.goto(base+'/campaign?id='+campaign);assert page.get_by_role('heading',name='Resultados do exercício').is_visible()
                    page.get_by_role('button',name='Registrar atendimento').click();page.get_by_role('link',name='Voltar às campanhas').click();page.get_by_role('link',name='Simulação guiada',exact=True).click()
                    page.screenshot(path=str(output/'03-resultados.png'),full_page=True)
                    document=report(training,owner,org,campaign)
                    assert document['events']['interaction']==1 and document['events']['reported']==1 and document['events']['learned']==1
                    export(document,output/'report')
                    page.get_by_role('button',name='Pausar campanha').click();learner.goto(exercise)
                    assert learner.get_by_role('heading',name='Acesso indisponível').is_visible()
                    checks.extend(['aggregate_results_and_private_export','operator_acknowledgement_measured','pause_revokes_link_in_browser'])
                except BaseException:
                    page.screenshot(path=str(output/'failed-stage.png'),full_page=True)
                    (output/'failed-stage.html').write_text(page.content())
                    (output/'failed-traffic.json').write_text(json.dumps(traffic,indent=2))
                    raise
                finally:browser.close()
        finally:server.shutdown();server.server_close();thread.join(timeout=5)
    result=dict(schema='sg.training.browser.acceptance.v1',status='passed',product=identity(ROOT),browser_executable=browser_path,browser_sandbox=sandbox,checks=[dict(name=name,status='passed') for name in checks],scope='Headless browser in isolated container, owned loopback app and synthetic data. No external mail, public deployment or native Debian GNOME/hardware acceptance. Sandbox flag records the test browser configuration; product and host hardening were not changed.')
    (output/'resultado.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(dict(status='passed',checks=len(checks),browser_sandbox=sandbox)))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--browser',default='/usr/bin/chromium');parser.add_argument('--container-browser-without-sandbox',action='store_true',help='Only for isolated local synthetic test containers; explicitly records this limitation.')
    args=parser.parse_args();acceptance(args.output,args.browser,not args.container_browser_without_sandbox)
