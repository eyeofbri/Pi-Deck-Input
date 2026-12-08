"""Fixed privileged actions; never execute commands provided by the GUI."""
import os, sys, tempfile, subprocess
from pathlib import Path
sys.path.insert(0, '/opt/pi-deck-input')
from gui.config_io import validate
from core import settings as s
from core.live import tuning, request_tune, TUNING_NAMES, MAPPING_NAMES, mappings, request_mappings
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
        new_values=validate(text, ROOT)
        old_values=s.load(ROOT)
        old=CFG.read_bytes()
        def replace(content):
            with tempfile.NamedTemporaryFile(dir=CFG.parent,delete=False) as f:
                name=f.name; f.write(content); os.fchmod(f.fileno(),0o644)
            os.replace(name,CFG)
        replace(text.encode())
        changed={key for key in new_values if new_values[key]!=old_values[key]}
        try:
            if changed <= (TUNING_NAMES | MAPPING_NAMES):
                try:
                    request_tune(tuning(new_values))
                    if changed & MAPPING_NAMES:
                        request_mappings(mappings(new_values))
                        print('live-mapping')
                    else:
                        print('live')
                    return
                except (OSError, ValueError):
                    # If the driver is stopped or a live command cannot be
                    # acknowledged, retain the original save/restart behavior.
                    pass
            subprocess.run(['/usr/bin/systemctl','restart','pi-deck-input'],check=True)
            print('restart')
        except Exception:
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
