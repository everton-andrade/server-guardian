"""Private, server-rendered Response dashboard on the Controller."""
import argparse
from datetime import datetime, timezone
from html import escape
from http.cookies import SimpleCookie, CookieError
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
from urllib.parse import parse_qs, urlsplit
from uuid import UUID

from ...api import incidents

STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f4f7f6;color:#162e32;font:16px/1.55 system-ui,sans-serif}
header{background:#16383b;color:white;padding:16px max(5vw,24px);display:flex;justify-content:space-between;align-items:center}
header strong{letter-spacing:.03em}main{max-width:1100px;margin:48px auto;padding:0 24px}
h1{font-size:clamp(28px,4vw,42px);line-height:1.15;margin:12px 0}h2{font-size:21px}p,small{color:#435e62}
article,details,.login{background:white;border:1px solid #cddbd9;border-radius:10px;padding:20px;margin:12px 0}
article{display:flex;justify-content:space-between;gap:20px;align-items:center}a{color:#00665f;font-weight:650}
label{display:block;margin:14px 0}input{display:block;width:100%;padding:10px;border:1px solid #92aaa6;border-radius:5px;font:inherit}
button{background:#00685f;border:0;border-radius:5px;color:white;padding:9px 18px;font:inherit;cursor:pointer}
.login{max-width:460px}.alert{color:#904716}pre{white-space:pre-wrap;overflow-wrap:anywhere}summary{cursor:pointer;font-weight:650}
@media(max-width:560px){article{display:block}main{margin-top:26px}}
"""
HEALTH = {'verified': 'Observação verificada', 'stale': 'Coleta atrasada', 'unavailable': 'Coleta indisponível'}
SECTIONS = {'access':'Acesso e privilégios','integrity':'Integridade','updates':'Atualizações','listeners':'Portas em escuta'}


def stamp(value):
    return datetime.fromtimestamp(value, timezone.utc).strftime('%d/%m/%Y %H:%M:%S UTC') if value else 'Sem coleta'


def page(title, content, authenticated=False, refresh=False):
    logout = '<form method="post" action="/logout"><button>Sair</button></form>' if authenticated else ''
    timer = '<meta http-equiv="refresh" content="5">' if refresh else ''
    return (f'<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width,initial-scale=1">{timer}<title>{escape(title)} · Guardian Response</title>'
            f'<style>{STYLE}</style></head><body><header><strong>Guardian Response</strong>{logout}</header>'
            f'<main><h1>{escape(title)}</h1>{content}</main></body></html>')


def login_page(message=''):
    return page('Acesso da equipe', f'<p>{escape(message)}</p><form class="login" method="post" action="/login">'
                '<label>Usuário<input name="name" required autocomplete="username"></label>'
                '<label>Senha<input name="password" type="password" required autocomplete="current-password"></label>'
                '<label>ID da organização (para contas de cliente)<input name="organization"></label>'
                '<button>Entrar</button></form>')


def home(rows):
    items = []
    for row in sorted(rows, key=lambda r: (r["health"] == "verified", not r["active"], r["machine_name"])):
        link = '/machines/' + str(UUID(row['case_id']))
        if row["health"] != "verified":
            action = "Restabeleça a coleta antes de avaliar a máquina."
        elif row["active"]:
            action = "Revise os alertas e confira o impacto na aplicação."
        else:
            action = "Continue acompanhando as próximas coletas."
        alert_count = len(row['active'])
        alert_summary = '1 alerta ativo' if alert_count == 1 else f'{alert_count} alertas ativos'
        issues = ', '.join(escape(item) for item in row['active'])
        items.append(f'<article><div><small>{escape(row["organization_name"])}</small>'
                     f'<h2>{escape(row["machine_name"])}</h2>{HEALTH[row["health"]]} · {stamp(row["last_verified"])}'
                     f'<p>{action}</p><details><summary>{alert_summary}</summary>'
                     f'<p class="alert">{issues or "Sem alertas ativos"}</p></details></div>'
                     f'<a href="{link}">Abrir diagnóstico</a></article>')
    return page('Monitoramento de clientes', '<a href="/directory">Máquinas cadastradas e abertura de casos</a>'
                f'<p>{len(rows)} casos autorizados · {sum(bool(r["active"]) or r["health"] != "verified" for r in rows)} para revisar</p>'
                '<p>Disponibilidade das aplicações ainda sem verificação neste painel.</p>' +
                (''.join(items) or '<article>Nenhum caso ativo autorizado para esta conta.</article>'), True, True)


def directory(machines):
    items = []
    for machine in machines:
        items.append(f'<details><summary>{escape(machine["client"])} · {escape(machine["name"])} — abrir caso</summary>'
                     '<form method="post" action="/cases">'
                     f'<input type="hidden" name="organization" value="{escape(machine["organization_id"])}">'
                     f'<input type="hidden" name="machine" value="{escape(machine["id"])}">'
                     '<label>Referência da autorização do cliente<input required name="ticket" maxlength="200"></label>'
                     '<label>Resumo do caso<input required name="summary" maxlength="500"></label>'
                     '<label>Autorização válida até (UTC)<input required type="datetime-local" name="expires"></label>'
                     '<button>Abrir caso</button></form></details>')
    return page('Máquinas cadastradas', '<a href="/">Voltar ao monitoramento</a>' +
                (''.join(items) or '<p>Nenhuma máquina cadastrada neste escopo.</p>'), True)


def detail(data, url, case):
    sections = []
    for key, title in SECTIONS.items():
        value = data['diagnostics'].get(key)
        if value is not None:
            sections.append(f'<details><summary>{title}</summary><pre>{escape(json.dumps(value, ensure_ascii=False, indent=2))}</pre></details>')
    notes = [e for e in case['events'] if e['action'] == 'recovery']
    recovery = ('Equipe registrou uma recuperação. Falta confirmar o resultado na aplicação.'
                if notes else 'Recuperação da aplicação ainda sem evidência.')
    return page(data['name'], '<a href="/">Voltar ao monitoramento</a>'
                f'<p>Última observação verificada · {stamp(data["last_verified"])}</p>'
                f'<p>{recovery}</p><form method="post" action="{url}/collect"><button>Solicitar nova coleta</button></form>'
                + ''.join(sections), True)


def handler(service, origin):
    address = urlsplit(origin)
    secure = '; Secure' if address.scheme == 'https' else ''

    class Dashboard(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, status, html='', **headers):
            body = html.encode()
            self.send_response(status)
            for key, value in headers.items():
                self.send_header(key, value)
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Security-Policy', "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
            self.send_header('Referrer-Policy', 'no-referrer')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def cookie(self, value, clear=False):
            return f'guardian_response={value}; Path=/; HttpOnly; SameSite=Strict{secure}' + ('; Max-Age=0' if clear else '')

        def dispatch(self, post):
            if self.headers.get('Host') != address.netloc or (post and self.headers.get('Origin') != origin):
                return self.reply(403)
            cookies = SimpleCookie(self.headers.get('Cookie', ''))
            token = cookies['guardian_response'].value if 'guardian_response' in cookies else ''
            path = self.path
            if post and path == '/login':
                size = int(self.headers.get('Content-Length', 0))
                if not 0 < size <= 8192 or self.headers.get_content_type() != 'application/x-www-form-urlencoded':
                    return self.reply(400)
                fields = parse_qs(self.rfile.read(size).decode(), max_num_fields=3)
                token = service.fleet.login(fields['name'][0], fields['password'][0], fields.get('organization', [None])[0])
                try:
                    service.dashboard_user(token)
                except (PermissionError, OSError, ValueError):
                    service.fleet.logout(token)
                    raise
                return self.reply(303, Location='/', **{'Set-Cookie': self.cookie(token)})
            if post and path == '/logout':
                service.fleet.logout(token)
                return self.reply(303, Location='/', **{'Set-Cookie': self.cookie('', True)})
            if not token:
                return self.reply(401, login_page())
            if not post and path == '/':
                return self.reply(200, home(service.dashboard(token)))
            if not post and path == '/directory':
                service.dashboard_user(token)
                return self.reply(200, directory(service.fleet.enrolled(token)))
            if post and path == '/cases':
                size = int(self.headers.get('Content-Length', 0))
                if not 0 < size <= 8192 or self.headers.get_content_type() != 'application/x-www-form-urlencoded':
                    return self.reply(400)
                form = parse_qs(self.rfile.read(size).decode(), max_num_fields=5)
                case = service.open(token, form['organization'][0], form['machine'][0],
                                    form['ticket'][0], form['summary'][0], form['expires'][0] + '+00:00')
                return self.reply(303, Location='/machines/' + case['id'])
            parts = path.strip('/').split('/')
            if len(parts) in (2, 3) and parts[0] == 'machines':
                case = str(UUID(parts[1]))
                url = '/machines/' + case
                if not post and path == url:
                    return self.reply(200, detail(service.diagnosis(token, case), url, service.show(token, case)))
                if post and path == url + '/collect':
                    result = service.collect(token, case)
                    if result['status'] == 'unavailable':
                        return self.reply(503, page('Coleta indisponível', f'<a href="{url}">Ver última observação</a>', True))
                    return self.reply(303, Location=url)
            self.reply(404)

        def route(self, post):
            try:
                self.dispatch(post)
            except PermissionError:
                self.reply(403, login_page('Sessão ou recurso sem autorização.'))
            except (CookieError, ValueError, KeyError):
                self.reply(400)
            except (OSError, sqlite3.Error):
                self.reply(503, page('Serviço indisponível', '<a href="/">Tentar novamente</a>'))

        def do_GET(self):
            self.route(False)

        def do_POST(self):
            self.route(True)

    return Dashboard


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state', type=Path, required=True)
    parser.add_argument('--platform-state', type=Path, required=True)
    parser.add_argument('--port', type=int, default=8764)
    parser.add_argument('--origin', help='Origem HTTPS do proxy privado que preserva o Host.')
    args = parser.parse_args()
    origin = args.origin or f'http://127.0.0.1:{args.port}'
    if args.origin and (urlsplit(origin).scheme != 'https' or not urlsplit(origin).hostname or
                        origin != 'https://' + urlsplit(origin).netloc or urlsplit(origin).username):
        parser.error('Informe a origem HTTPS sem caminho nem credenciais.')
    service = incidents(args.state, args.platform_state)
    with ThreadingHTTPServer(('127.0.0.1', args.port), handler(service, origin)) as server:
        server.serve_forever()


if __name__ == '__main__':
    main()
