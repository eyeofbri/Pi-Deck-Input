"""Per-desktop-user badge preferences and testable timeout state."""
import json
import os
import tempfile
from pathlib import Path
from core.settings import PROFILE_NAMES

DEFAULT = {'enabled': True, 'duration': 3.5}

def label(name):
    return f'{PROFILE_NAMES.index(name)+1}: {name.title()}'

def preferences_path():
    return Path(os.environ.get('XDG_CONFIG_HOME', str(Path.home()/'.config')))/'pi-deck-input/tray.json'

def load(path=None):
    try:
        data=json.loads((path or preferences_path()).read_text())
        enabled=data['enabled']; duration=data['duration']
        if type(enabled) is bool and type(duration) in (int,float) and 1 <= duration <= 10:
            return {'enabled':enabled,'duration':float(duration)}
    except (OSError, ValueError, KeyError, TypeError): pass
    return DEFAULT.copy()

def save(enabled,duration,path=None):
    if type(enabled) is not bool or type(duration) not in (int,float) or not 1 <= duration <= 10:
        raise ValueError('Badge duration must be 1–10 seconds')
    path=path or preferences_path(); path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w',dir=path.parent,delete=False) as f:
        name=f.name
        try: json.dump({'enabled':enabled,'duration':duration},f)
        except BaseException: os.unlink(name); raise
    try: os.replace(name,path)
    finally: Path(name).unlink(missing_ok=True)

class Badge:
    def __init__(self):
        self.active=None; self.changed=None
    def update(self, active, now, prefs):
        if active not in PROFILE_NAMES:
            self.active=None; self.changed=None
        elif active != self.active:
            self.changed=now if self.active is not None and prefs['enabled'] else None
            self.active=active
        if not prefs['enabled'] or (self.changed is not None and now-self.changed >= prefs['duration']):
            self.changed=None
        return 'pi-deck-input'+(f'-{PROFILE_NAMES.index(self.active)+1}' if self.changed is not None else '')
