"""Fixed read-only queries with an aggregate deadline and bounded retained output."""
import subprocess
import tempfile
import time

COMMANDS={
    'apt_config':('/usr/bin/apt-config','dump'),
    'unattended_package':('/usr/bin/dpkg-query','-W','-f=${db:Status-Abbrev}','unattended-upgrades'),
    'upgrade_timer':('/usr/bin/systemctl','show','apt-daily-upgrade.timer','--no-pager','--property=LoadState,ActiveState,UnitFileState,LastTriggerUSec,NextElapseUSecRealtime'),
    'upgrade_service':('/usr/bin/systemctl','show','apt-daily-upgrade.service','--no-pager','--property=LoadState,ActiveState,Result,ExecMainStatus,ExecMainStartTimestamp,ExecMainExitTimestamp'),
    'listeners':('/usr/bin/ss','-H','-lntup'),
    'sshd_config':('/usr/sbin/sshd','-T'),
    'sshd_syntax':('/usr/sbin/sshd','-t'),
    'sudo_syntax':('/usr/sbin/visudo','-c'),
    'journal_boots':('/usr/bin/journalctl','--list-boots','--no-pager'),
    'journal_config':('/usr/bin/systemd-analyze','cat-config','systemd/journald.conf'),
    'interfaces':('/usr/sbin/ip','-j','address','show'),
}


class Queries:
    def __init__(self,seconds=4):self.deadline=time.monotonic()+seconds

    def deadline_expired(self):return time.monotonic()>=self.deadline

    def __call__(self,name):
        if name not in COMMANDS:raise ValueError('Query not allowlisted')
        return self._run(COMMANDS[name])

    def ssh_context(self,context):
        from .access_diagnostics import validate_context
        context=validate_context(context)
        spec=','.join(key+'='+str(context[key]) for key in ('user','host','addr','laddr','lport'))
        return self._run(('/usr/sbin/sshd','-T','-C',spec))

    def sudo_user(self,name):
        import re
        if not isinstance(name,str) or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_.-]{0,63}[$]?',name):raise ValueError('Invalid account name')
        return self._run(('/usr/bin/sudo','-n','-l','-U',name))

    def _run(self,command):
        if command not in COMMANDS.values() and command[:3] not in (('/usr/sbin/sshd','-T','-C'),('/usr/bin/sudo','-n','-l')):raise ValueError('Query not allowed')
        remaining=self.deadline-time.monotonic()
        if remaining<=0:return dict(status='unavailable',reason='deadline')
        try:
            with tempfile.TemporaryFile() as output:
                p=subprocess.run(command,stdout=output,stderr=subprocess.DEVNULL,check=False,
                                 timeout=min(1.25,remaining),env={'PATH':'/usr/sbin:/usr/bin:/sbin:/bin','LC_ALL':'C','HOME':'/nonexistent'})
                output.seek(0);body=output.read(65537)
            if len(body)>65536:return dict(status='unavailable',reason='output_limit')
            return dict(status='available',exit_code=p.returncode,text=body.decode('utf-8'))
        except (OSError,subprocess.SubprocessError,UnicodeError):return dict(status='unavailable',reason='query_failed')
