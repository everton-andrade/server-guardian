"""Conservative access/integrity assessment; no authorization to change SSH."""


def mapping(value):return value if isinstance(value,dict) else {}


def assess_access(value):
    value=mapping(value);ssh=dict(mapping(value.get('ssh')));raw=mapping(ssh.get('values'));issues=[]
    fields={k:v for k,v in raw.items() if isinstance(k,str) and isinstance(v,str) and len(v)<=512}
    if fields!=raw:ssh['status']='partial'
    ssh['values']=fields
    if ssh.get('status')!='available':issues.append('ssh_configuration_unknown')
    if not ssh.get('match_context_verified'):issues.append('ssh_match_context_unknown')
    if ssh.get('syntax_valid') is not True:issues.append('ssh_syntax_unknown')
    if fields.get('permitrootlogin') not in (None,'no'):issues.append('ssh_direct_root_permitted')
    if fields.get('passwordauthentication')=='yes':issues.append('ssh_password_enabled')
    if fields.get('kbdinteractiveauthentication')=='yes':issues.append('ssh_keyboard_interactive_enabled')
    if value.get('status')!='available':issues.append('privilege_inventory_partial')
    accounts=value.get('accounts',[])
    if not isinstance(accounts,list):accounts=[]
    if any(isinstance(u,dict) and u.get('uid')==0 and u.get('name')!='root' for u in accounts):issues.append('additional_uid_zero')
    sudo=value.get('sudo',[])
    if not isinstance(sudo,list):sudo=[]
    if any(isinstance(r,dict) and r.get('nopasswd_tag_observed') for r in sudo):issues.append('sudo_nopasswd_observed')
    return dict(status='attention' if issues else 'observed',issues=issues,ssh=ssh,accounts=accounts,sudo=sudo,
                access_change_ready=False,requirements=['Confira console ou acesso alternativo antes de mudar SSH.',
                'Teste uma segunda sessão administrativa antes e depois da alteração; consulta do Agent não prova sudo/console.',
                'Aplique apenas por um controle específico com backup/recuperação e validação de sshd -t. Este bloco não implementa aplicação SSH.'])


def assess_integrity(value):
    value=mapping(value);issues=[]
    if value.get('status')!='observed' or value.get('truncated'):issues.append('integrity_coverage_partial')
    if value.get('attention_count',0):issues.append('critical_file_metadata_outside_baseline')
    journal=mapping(value.get('journal'))
    if journal.get('previous_boot_visible') is not True:issues.append('journal_previous_boot_unconfirmed')
    if journal.get('configured_storage') in ('volatile','none'):issues.append('journal_persistence_disabled')
    files=value.get('files',[])
    if not isinstance(files,list):files=[];issues.append('integrity_coverage_partial')
    files=[f for f in files[:34] if isinstance(f,dict)]
    return dict(status='attention' if issues else 'observed',issues=issues,files=files,journal=journal,
                restore_test='not_performed',guidance='Permissões e histórico não comprovam recuperação. Use o teste isolado do estado do Controller; valide aplicações/Agents separadamente.')
