#!/usr/bin/env python3
"""Build the explicit schema-1 release asset; run from a reviewed checkout."""
import sys, json, zipfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from gui.updater import FILES, installed, unpack
import hashlib
version=installed(root)
output=Path(sys.argv[1]) if len(sys.argv)>1 else root.parent/('Pi-Deck-Input-'+version+'-runtime.zip')
with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as z:
    for name in sorted(FILES): z.writestr(name,(root/name).read_bytes())
    z.writestr('update.json',json.dumps({'schema':1,'version':version}))
data=output.read_bytes(); digest='sha256:'+hashlib.sha256(data).hexdigest(); unpack(data,digest,version)
print(output, digest)
