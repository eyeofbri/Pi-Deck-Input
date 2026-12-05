"""Official GitHub runtime updates. No downloaded installer is executed."""
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile
import time
import urllib.request
import zipfile

REPO = 'https://api.github.com/repos/eyeofbri/Pi-Deck-Input'
ROOT = Path('/opt/pi-deck-input')
BACKUP = Path('/opt/.pi-deck-input-rollback')
MAX = 8 * 1024 * 1024
# Schema 1 deliberately excludes system integration, privileged helpers and assets.
# Changes to those require the normal manual installer.
FILES = frozenset(('main.py', 'config.toml', *('core/'+x+'.py' for x in
    ('__init__','actions','buttons','chord','input_devices','live','pointer','profiles','settings')),
    *('drivers/'+x+'.py' for x in ('__init__','joystick2','pbhub','scroll')),
    *('gui/'+x+'.py' for x in ('__init__','admin','app','config_io','profile_badge','updater'))))

def version(tag):
    m = re.fullmatch(r'v(\d{1,4})\.(\d{1,4})\.(\d{1,4})', tag)
    if not m: raise ValueError('Invalid release version')
    return tuple(map(int,m.groups()))

def installed(root=ROOT):
    m = re.search(r"^VERSION\s*=\s*['\"](\d+\.\d+\.\d+)['\"]", (root/'main.py').read_text(), re.M)
    if not m: raise ValueError('Cannot determine installed version')
    return 'v'+m[1]

def fetch(url, limit=MAX):
    req=urllib.request.Request(url,headers={'User-Agent':'Pi-Deck-Input-Updater','Accept':'application/vnd.github+json'})
    with urllib.request.urlopen(req,timeout=20) as r:
        if not r.geturl().startswith('https://'): raise ValueError('Insecure download redirect')
        data=r.read(limit+1)
    if len(data)>limit: raise ValueError('Download exceeds limit')
    return data

def release(tag):
    version(tag)
    obj=json.loads(fetch(REPO+'/releases/tags/'+tag, 1024*1024))
    if obj.get('draft') or obj.get('tag_name')!=tag: raise ValueError('Release unavailable')
    return obj

def asset(obj):
    tag=obj['tag_name']; version(tag)
    name='Pi-Deck-Input-'+tag+'-runtime.zip'
    matches=[a for a in obj.get('assets',[]) if a.get('name')==name]
    if len(matches)!=1: raise ValueError('No compatible runtime package; use manual installation')
    a=matches[0]; digest=a.get('digest') or ''
    if not re.fullmatch('sha256:[0-9a-f]{64}',digest): raise ValueError('GitHub SHA-256 digest unavailable; use manual installation')
    url='https://github.com/eyeofbri/Pi-Deck-Input/releases/download/'+tag+'/'+name
    if a.get('browser_download_url')!=url: raise ValueError('Unexpected asset URL')
    return url,digest

def unpack(data,digest,tag):
    if len(data)>MAX or 'sha256:'+hashlib.sha256(data).hexdigest()!=digest: raise ValueError('Package digest mismatch')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        entries=z.infolist(); names=[i.filename for i in entries]
        if len(names)!=len(set(names)) or set(names)!=FILES|{'update.json'}: raise ValueError('Unexpected package contents')
        if sum(i.file_size for i in entries)>MAX: raise ValueError('Expanded package too large')
        for i in entries:
            if stat.S_IFMT(i.external_attr>>16) not in (0,stat.S_IFREG): raise ValueError('Non-regular ZIP entry')
        if json.loads(z.read('update.json'))!={'schema':1,'version':tag}: raise ValueError('Incompatible update manifest')
        files={n:z.read(n) for n in FILES}
        for n,b in files.items():
            if n.endswith('.py'): compile(b,n,'exec')
        import tomllib
        tomllib.loads(files['config.toml'].decode())
        if not re.search(rb"^VERSION\s*=\s*['\"]"+re.escape(tag[1:].encode())+rb"['\"]",files['main.py'],re.M): raise ValueError('Version mismatch')
        return files

def ctl(*args):
    subprocess.run(['/usr/bin/systemctl',*args,'pi-deck-input'],check=True,timeout=30)

def health():
    from core.live import request
    for _ in range(10):
        try:
            ctl('is-active','--quiet'); request('status'); return
        except (OSError,ValueError,subprocess.SubprocessError): time.sleep(1)
    raise RuntimeError('Updated driver did not become ready')

def swap(stage, root=ROOT, backup=BACKUP):
    # Both directories live on /opt, so renames stay on one filesystem.
    # Preserve the previous snapshot until the new driver is verified.
    old=root.parent/('.'+root.name+'-recovery')
    if old.exists(): raise RuntimeError('Recovery snapshot exists; resolve it manually before updating')
    ctl('stop')
    moved=False
    try:
        root.rename(old); moved=True
        stage.rename(root)
        ctl('start'); health()
    except BaseException:
        if moved:
            ctl('stop')
            if root.exists(): shutil.rmtree(root)
            old.rename(root)
        ctl('start'); health()
        raise
    if backup.exists(): shutil.rmtree(backup)
    old.rename(backup)

def install(tag):
    if version(tag)<=version(installed()): raise ValueError('Only newer releases can be installed')
    url,digest=asset(release(tag)); files=unpack(fetch(url),digest,tag)
    with tempfile.TemporaryDirectory(prefix='.pi-deck-update-',dir=ROOT.parent) as tmp:
        stage=Path(tmp)/'app'; shutil.copytree(ROOT,stage,symlinks=True)
        for name,data in files.items():
            path=stage/name
            if path.is_symlink(): raise ValueError('Unexpected installed symlink')
            path.write_bytes(data); path.chmod(0o644)
        swap(stage)

def rollback():
    if not BACKUP.is_dir(): raise ValueError('No previous runtime snapshot available')
    with tempfile.TemporaryDirectory(prefix='.pi-deck-rollback-',dir=ROOT.parent) as tmp:
        stage=Path(tmp)/'app'; shutil.copytree(BACKUP,stage,symlinks=True); swap(stage)
