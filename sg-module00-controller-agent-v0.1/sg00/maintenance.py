"""Bounded Debian/Ubuntu maintenance observations. Never refresh APT or install."""
from pathlib import Path
import platform
import subprocess
import time


def observe(now=None,lists=Path('/var/lib/apt/lists'),reboot=Path('/var/run/reboot-required'),run=subprocess.run):
    now=time.time() if now is None else now
    result=dict(status='unavailable',catalog_status='unknown',updates=None,security_updates=None,
                reboot_required=True if reboot.is_file() else None,
                reboot_note='Flag ausente não comprova que o Debian dispense reinício.',source='local_apt_cache')
    try:
        release=platform.freedesktop_os_release()
        if release.get('ID') not in ('debian','ubuntu'):return result
        files=[p.stat().st_mtime for p in lists.glob('*Packages*') if p.is_file()]
        if files:
            age=max(0,now-min(files));result.update(catalog_age_seconds=round(age),catalog_status='current' if age<=86400 else 'stale')
        p=run(['/usr/bin/apt','list','--upgradable'],capture_output=True,text=True,timeout=5,check=True,
              env={'PATH':'/usr/bin:/bin','LC_ALL':'C','HOME':'/nonexistent'})
        if len(p.stdout)>1_000_000:return result
        lines=[s for s in p.stdout.splitlines() if '/' in s and 'upgradable from:' in s]
        result.update(status='available',updates=len(lines),security_updates=sum('security' in s.split()[0] for s in lines),
                      security_note='Contagem por origem security no catálogo APT local; não é auditoria CVE completa.')
    except (OSError,subprocess.SubprocessError,UnicodeError):pass
    from .update_diagnostics import observe as auto_updates
    result['automatic_updates']=auto_updates(now=now)
    return result


def security_configuration():
    # Observation only: the broker remains the authority for privileged verification.
    result={}
    for name,path in {'fs.protected_hardlinks':'fs/protected_hardlinks','fs.protected_symlinks':'fs/protected_symlinks','kernel.kptr_restrict':'kernel/kptr_restrict'}.items():
        try:
            with (Path('/proc/sys')/path).open('rb') as f:raw=f.read(17)
            result[name]=int(raw) if len(raw)<=16 and raw.strip() in (b'0',b'1',b'2') else None
        except (OSError,ValueError):result[name]=None
    return dict(source='unprivileged_procfs_observation',values=result)
