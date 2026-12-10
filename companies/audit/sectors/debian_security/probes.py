"""Additional fixed, read-only local probes; no networking, sudo or installation."""
import os
from pathlib import Path
import subprocess
import tempfile
import time

COMMANDS={
 'firewall':('/usr/sbin/nft','-j','list','ruleset'),
 'apparmor':('/usr/sbin/aa-status','--json'),
 'disks':('/usr/bin/lsblk','--json','--output','TYPE,MOUNTPOINTS'),
 'container':('/usr/bin/systemd-detect-virt','--container'),
 'time':('/usr/bin/timedatectl','show','--property=NTPSynchronized'),
}


class Probes:
    def __init__(self,seconds=8):self.deadline=time.monotonic()+seconds

    def __call__(self,name):
        if name not in COMMANDS:raise ValueError('Probe not allowlisted')
        remaining=self.deadline-time.monotonic()
        if remaining<=0:return dict(status='unknown',reason='deadline')
        try:
            with tempfile.TemporaryFile() as output:
                result=subprocess.run(COMMANDS[name],stdout=output,stderr=subprocess.DEVNULL,timeout=min(2,remaining),check=False,env={'PATH':'/usr/sbin:/usr/bin:/sbin:/bin','LC_ALL':'C','HOME':'/nonexistent'})
                output.seek(0);raw=output.read(65537)
            if len(raw)>65536:return dict(status='unknown',reason='output_limit')
            return dict(status='observed',exit_code=result.returncode,text=raw.decode('utf-8'))
        except (OSError,subprocess.SubprocessError,UnicodeError):return dict(status='unknown',reason='not_available_or_not_permitted')


def read_sysctl(parameter):
    # Parameters come only from the existing validated catalog, never a shell.
    if not parameter or any(not part.replace('_','').isalnum() for part in parameter.split('.')):raise ValueError('Invalid catalog parameter')
    try:
        with (Path('/proc/sys')/parameter.replace('.','/')).open('rb') as stream:raw=stream.read(33)
        if len(raw)>32:return None
        return int(raw.strip())
    except (OSError,ValueError):return None
