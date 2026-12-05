"""Fixed privileged actions; never execute commands provided by the GUI."""
import os, sys, tempfile, subprocess
from pathlib import Path
sys.path.insert(0, '/opt/pi-deck-input')
from gui.config_io import validate
ROOT=Path('/opt/pi-deck-input')
CFG=Path('/etc/pi-deck-input/config.local.toml')
def main():
    import fcntl
    with open("/run/lock/pi-deck-input-admin.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        run()

def run():
    if os.geteuid()!=0 or len(sys.argv)!=2: raise SystemExit('Invalid invocation')
    action=sys.argv[1]
    if action=='save':
        text=sys.stdin.read(65537)
        if len(text)>65536: raise ValueError('Configuration too large')
        validate(text, ROOT)
        old=CFG.read_bytes()
        def replace(content):
            with tempfile.NamedTemporaryFile(dir=CFG.parent,delete=False) as f:
                name=f.name; f.write(content); os.fchmod(f.fileno(),0o644)
            os.replace(name,CFG)
        replace(text.encode())
        try: subprocess.run(['/usr/bin/systemctl','restart','pi-deck-input'],check=True)
        except subprocess.CalledProcessError:
            replace(old); subprocess.run(['/usr/bin/systemctl','restart','pi-deck-input']); raise
    elif action in ('start','stop','restart'):
        subprocess.run(['/usr/bin/systemctl',action,'pi-deck-input'],check=True)
    elif action in ('update','rollback'):
        from gui import updater
        if action=='update': updater.install(sys.stdin.read(64).strip())
        else: updater.rollback()
    elif action=='uninstall':
        subprocess.run(['/usr/bin/bash',str(ROOT/'uninstall.sh')],check=True)
    else: raise ValueError('Unknown operation')
if __name__=='__main__': main()
