"""Readable diagnostics for the existing private HTML and terminal reports."""
from html import escape
from .diagnostic_policy import ROLES

LABELS={
    'ssh_configuration_unknown':'Configuração efetiva SSH não confirmada',
    'ssh_match_context_unknown':'Regras SSH Match não verificadas para um contexto específico',
    'ssh_syntax_unknown':'Validação de sintaxe SSH não confirmada',
    'ssh_direct_root_permitted':'Configuração observada permite alguma forma de login direto de root',
    'ssh_password_enabled':'Autenticação SSH por senha habilitada na configuração observada',
    'ssh_keyboard_interactive_enabled':'SSH keyboard-interactive habilitado; pode ser necessário para MFA',
    'privilege_inventory_partial':'Inventário de privilégios efetivos parcial',
    'additional_uid_zero':'Conta adicional com UID zero observada',
    'sudo_nopasswd_observed':'Tag NOPASSWD observada em listagem sudo; revise a necessidade',
    'integrity_coverage_partial':'Cobertura de arquivos críticos parcial',
    'critical_file_metadata_outside_baseline':'Dono ou permissões de arquivo crítico fora da referência Debian',
    'journal_previous_boot_unconfirmed':'Logs de boot anterior não confirmados para esta conta',
    'journal_persistence_disabled':'journald configurado como volátil ou sem armazenamento',
    'automatic_updates_partial':'Cobertura de atualizações automáticas incompleta',
    'automatic_updates_not_configured':'Atualizações automáticas não configuradas; confirme a estratégia de manutenção',
    'automatic_updates_configuration_unknown':'Configuração de atualizações automáticas desconhecida',
    'automatic_updates_timer_boot_unknown':'Ativação persistente do timer após reboot não confirmada',
    'automatic_updates_timer_not_confirmed':'Timer de atualização ativo não confirmado',
    'automatic_updates_attempt_failed':'Última tentativa observada pelo systemd falhou',
    'automatic_updates_last_attempt_unknown':'Última tentativa de atualização não confirmada',
    'automatic_reboot_enabled':'Reinício automático habilitado na configuração APT; revise o impacto',
    'maintenance_window_missing':'Janela de manutenção ainda não declarada',
    'unattended_package_missing':'Pacote unattended-upgrades não instalado',
    'listener_policy_required':'Defina papel e portas esperadas para avaliar listeners',
    'listener_unknown':'Avaliação de portas inconclusiva; confira a cobertura',
    'listener_attention':'Porta, endereço ou serviço fora da política aprovada',
}


def describe(machine):
    diagnostics=machine.get('diagnostics')
    if not diagnostics:return ['Diagnóstico ampliado ainda indisponível.']
    def mapping(value):return value if isinstance(value,dict) else {}
    automatic=mapping(mapping(machine.get('maintenance')).get('automatic_updates'))
    config=mapping(automatic.get('configuration'))
    timer=mapping(mapping(automatic.get('timer')).get('values'))
    attempt=mapping(mapping(automatic.get('last_attempt')).get('values'))
    boolean=lambda v:'Sim' if v is True else 'Não' if v is False else 'Desconhecido'
    window=diagnostics['updates']['approved_window']
    origins=config.get('allowed_origins',[]);patterns=config.get('origins_patterns',[])
    if not isinstance(origins,list):origins=[]
    if not isinstance(patterns,list):patterns=[]
    lines=['Papel declarado: '+ROLES.get(diagnostics['role'],'Não definido'),
           'unattended-upgrades instalado: '+boolean(automatic.get('package_installed')),
           'Atualização automática configurada: '+boolean(config.get('configured')),
           'Timer do sistema: '+timer.get('ActiveState','Desconhecido'),
           'Ativação do timer após boot: '+timer.get('UnitFileState','Desconhecida'),
           'Origens APT declaradas: '+str(origins+patterns),
           'Próxima execução informada pelo timer: '+(timer.get('NextElapseUSecRealtime') or 'Desconhecida'),
           'Última tentativa do serviço APT: '+(attempt.get('ExecMainStartTimestamp') or 'Desconhecida'),
           'Resultado do serviço APT: '+(attempt.get('Result') or 'Desconhecido'),
           'Janela declarada: '+(str(window['days'])+' '+window['start']+'–'+window['end']+' '+window['timezone'] if window else 'Não definida'),
           'A aplicação da janela ao timer não foi verificada. O diagnóstico não altera o agendamento.']
    access=diagnostics.get('access',{});integrity=diagnostics.get('integrity',{})
    ssh=access.get('ssh',{});settings=ssh.get('values',{})
    lines+=['SSH root: '+settings.get('permitrootlogin','Desconhecido'),
            'SSH senha: '+settings.get('passwordauthentication','Desconhecido'),
            'SSH keyboard-interactive: '+settings.get('kbdinteractiveauthentication','Desconhecido'),
            'Contexto Match verificado: '+boolean(ssh.get('match_context_verified')),
            'Logs de boot anterior visíveis: '+boolean(integrity.get('journal',{}).get('previous_boot_visible')),
            'Consultas de acesso não autorizam alterações SSH. Console e segunda sessão administrativa precisam de conferência própria.']
    return lines


def render(machine):
    from tools.fleet_report import table
    lines=describe(machine)
    assessment=machine.get('diagnostics',{}).get('listeners',{})
    rows=[]
    for item in assessment.get('items',[]):
        rows.append((item['protocol']+'/'+str(item['port']),item['address'],item.get('interface') or 'Não confirmada',
                     ', '.join(item.get('units',[])) or 'Não confirmado',
                     {'expected':'Esperado','unexpected':'Fora da política','unknown':'Inconclusivo'}.get(item['verdict'],item['verdict']),item['reason']))
    access=machine.get('diagnostics',{}).get('access',{});integrity=machine.get('diagnostics',{}).get('integrity',{})
    users=[(u.get('name'),u.get('uid'),', '.join(u.get('groups',[]))) for u in access.get('accounts',[]) if isinstance(u,dict)]
    privileges=[(u.get('user'),str(u.get('allowed')),str(u.get('nopasswd_tag_observed')),u.get('status')) for u in access.get('sudo',[]) if isinstance(u,dict)]
    files=[(f.get('path'),f.get('uid'),f.get('gid'),f.get('mode'),f.get('status'),f.get('reason')) for f in integrity.get('files',[]) if isinstance(f,dict)]
    extra='<h3>Contas observadas</h3>'+table(['Conta','UID','Grupos'],users,'Inventário de contas indisponível.')
    extra+='<h3>Listagens sudo observadas</h3>'+table(['Conta','Algum acesso listado','Tag NOPASSWD','Cobertura'],privileges,'Privilégios efetivos não confirmados.')
    extra+='<h3>Arquivos críticos</h3>'+table(['Arquivo','UID','GID','Modo','Situação','Motivo'],files,'Arquivos ainda não verificados.')
    extra+='<p>Configuração persistente de journald não comprova reboot. O teste isolado do Controller não comprova recuperação de aplicações externas.</p>'
    return '<details><summary>Atualizações, portas, SSH e integridade</summary>'+''.join('<p>'+escape(line)+'</p>' for line in lines)+table(['Porta','Endereço local','Interface','Serviço observado','Avaliação','Explicação'],rows,'Nenhum listener apresentado; confira se a cobertura e a política estão disponíveis.')+extra+'<p>Uma porta em escuta não comprova exposição pela Internet. Dados ausentes não comprovam conformidade.</p></details>'
