"""Shared configuration serialization and validation; no GUI dependency."""
import json
import tempfile
from pathlib import Path
from core import settings as s
settings = s

def encode(data):
    return '\n'.join('['+section+']\n'+'\n'.join(key+' = '+json.dumps(value, allow_nan=False) for key,value in entries.items())+'\n' for section,entries in data.items())

def validate(text, root):
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        (p/'config.toml').write_bytes((Path(root)/'config.toml').read_bytes())
        (p/'config.local.toml').write_text(text)
        return settings.load(p)


def restore_tuning_fields(fields, setters, saved):
    """Reset only the live tuning controls and their saved-value baselines.

    The caller suppresses preview callbacks while setters run. Other edits
    (button mappings, calibration, profiles, etc.) stay intact.
    """
    for key, value in saved.items():
        setters[key](value)
    return [(section, key, getter,
             saved[key] if section in ('joystick', 'scroll') and key in saved else original)
            for section, key, getter, original in fields]

# Presentation helpers are kept in this existing schema-1 runtime module.
COMMON_ACTIONS = (
    ('Mouse', (('Left click','left_click'), ('Right click','right_click'), ('Middle click','middle_click'))),
    ('Keyboard', tuple((k.replace('_',' ').title(), k) for k in ('escape','enter','space','tab','backspace','delete','home','end','page_up','page_down','up','down','left','right'))),
    ('Shortcuts', (('Copy','ctrl+c'), ('Paste','ctrl+v'), ('Cut','ctrl+x'), ('Undo','ctrl+z'), ('Redo','ctrl+y'), ('Save','ctrl+s'), ('Select all','ctrl+a'), ('Switch window','alt+tab'), ('Close window','alt+f4'))),
    ('Media', (('Volume up','volume_up'), ('Volume down','volume_down'), ('Mute','mute'))),
    ('Other', (('Disabled','none'),)),
)
PROFILE_COLORS = dict(zip(s.PROFILE_NAMES, ('#75dfa0','#bb81db','#57a6e7','#eac34d')))


def factory_mapping(section, key, root):
    """Read shipped defaults, never the user's local overrides."""
    if section not in ('mapping','profile_creative','profile_media','profile_custom'):
        raise ValueError('Not a mapping section')
    runtime, default, _, _ = s.SCHEMA[section][key]
    import tomllib
    with (Path(root)/'config.toml').open('rb') as f:
        action = tomllib.load(f).get(section, {}).get(key, default)
    from core.actions import parse
    parse(action)
    return action


def dirty_fields(fields):
    """Invalid/unfinished edits remain dirty so Apply can explain the error."""
    for _, _, getter, original in fields:
        try:
            if getter() != original: return True
        except (ValueError, TypeError):
            return True
    return False


def diagnostic_summary(version, values, status, live, system, include_system=True, include_hardware=True):
    """Allowlisted report: no environment dumps, raw config, or arbitrary logs."""
    lines = ['## Environment', '- Pi-Deck-Input: '+version]
    if include_system:
        lines.extend('- '+key+': '+str(system.get(key, 'Unavailable')) for key in
                     ('OS','Architecture','Python','GTK','Desktop','Session','Hardware','Display'))
    if include_hardware:
        lines.append('\n## Driver and hardware configuration')
        lines.append('- Driver: '+(status if status in ('active','inactive','failed','activating','deactivating','reloading') else 'Unavailable'))
        active = live.get('active') if isinstance(live, dict) else None
        lines.append('- Active profile: '+(active if active in s.PROFILE_NAMES else 'Unavailable'))
        lines.append('- Live control: '+('Responding' if active in s.PROFILE_NAMES else 'Unavailable'))
        for label, prefix in (('Joystick','JOY'),('Scroll','SCROLL'),('PbHub','HUB')):
            enabled=values.get(prefix+'_ENABLED'); address=values.get(prefix+'_ADDRESS')
            lines.append(f'- {label}: '+('Enabled' if enabled is True else 'Disabled' if enabled is False else 'Unavailable')+(f' (configured address 0x{address:02x})' if type(address) is int and 8<=address<=119 else ''))
        snap=live.get('diagnostics',{}) if isinstance(live,dict) else {}
        devices=snap.get('devices',{})
        if devices:
            parts=[]
            for name in ('Joystick','Scroll','PbHub'):
                device=devices.get(name,{})
                state=device.get('state'); errors=device.get('errors')
                if state in ('connected','unavailable','disabled') and type(errors) is int and errors>=0:
                    parts.append(f'{name}: {state} ({errors} failed polls)')
            if parts: lines.append('- Live: '+ '; '.join(parts))
            raw=snap.get('xy'); center=snap.get('center'); dead=snap.get('dead_zone')
            if isinstance(raw,list) and len(raw)==2 and all(type(v) is int and 0<=v<=255 for v in raw): lines.append(f'- Raw joystick: {raw[0]}/{raw[1]}')
            if isinstance(center,list) and len(center)==2 and all(type(v) is int and 0<=v<=255 for v in center) and type(dead) is int and 0<=dead<=100: lines.append(f'- Calibration: {center[0]}/{center[1]}, dead zone {dead}')
            activity=snap.get('scroll_activity')
            if type(activity) is int and activity>=0: lines.append(f'- Scroll activity: {activity}')
            buttons=snap.get('buttons')
            if isinstance(buttons,list) and len(buttons)==6 and all(v is None or type(v) is bool for v in buttons): lines.append('- Buttons (J,S,LR,LB,RR,RB): '+''.join('?' if v is None else '1' if v else '0' for v in buttons))
        else: lines.append('- Physical detection: not checked (no independent I2C probing).')
    return '\n'.join(lines)


def safe_log_events(raw):
    """Only known connection events; never copy arbitrary journal messages."""
    allowed={name+suffix for name in ('Joystick','Scroll','PbHub') for suffix in (': connected',': I2C error',': waiting for connection')}
    allowed.add('Pi-Deck-Input stopped.')
    return '\n'.join(line for line in raw.splitlines()[-100:] if line in allowed)


def issue_url(summary):
    from urllib.parse import urlencode
    body='## Describe the issue\n\n## Steps to reproduce\n1. \n2. \n\n## Expected behavior\n\n'+summary
    base='https://github.com/eyeofbri/Pi-Deck-Input/issues/new'
    url=base+'?'+urlencode({'template':'bug_report.md','body':body})
    if len(url)<=1800: return url
    # Keep the environment and reproduction template even when live detail is long.
    if '\n' in summary:
        return issue_url(summary.rsplit('\n',1)[0])
    return base


def save_report(path, text):
    """Atomic owner-only file, including when replacing an existing file."""
    import os
    path=Path(path)
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,delete=False) as f:
        name=f.name
        try: f.write(text)
        except BaseException: os.unlink(name); raise
    try: os.replace(name,path)
    finally: Path(name).unlink(missing_ok=True)

# Portable backups contain only the validated driver schema (not desktop prefs).
MAX_CONFIG_BYTES = 65536
RESET_GROUPS = {
    'Pointer & scroll tuning': (('joystick', ('max_speed','dead_zone','response_curve','center_x','center_y','invert_x','invert_y','min_value','max_value')), ('scroll', ('sensitivity','invert'))),
    'Button mappings (all profiles)': tuple((section, tuple(s.SCHEMA[section])) for section in ('mapping','profile_creative','profile_media','profile_custom')),
    'Profile selection & switching': (('profiles', tuple(s.SCHEMA['profiles'])),),
    'Hardware & driver settings': (('general', tuple(s.SCHEMA['general'])), ('joystick', ('enabled','address')), ('scroll', ('enabled','address')), ('pbhub', tuple(s.SCHEMA['pbhub'])), ('buttons', tuple(s.SCHEMA['buttons']))),
}


def portable_config(values):
    return {section: {key: values[spec[0]] for key,spec in entries.items()}
            for section,entries in s.SCHEMA.items()}


def factory_values(root):
    # Do not follow the installed config.local.toml symlink into personal settings.
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        (p/'config.toml').write_bytes((Path(root)/'config.toml').read_bytes())
        return s.load(p)


def import_config(path, root):
    # Bounded read; accept ordinary TOML overrides as well as complete exports.
    with Path(path).open('rb') as f:
        raw=f.read(MAX_CONFIG_BYTES+1)
    if len(raw)>MAX_CONFIG_BYTES: raise ValueError('Configuration exceeds 64 KiB')
    text=raw.decode('utf-8')
    import tomllib
    if not tomllib.loads(text): raise ValueError('Configuration is empty; use Factory reset instead')
    return validate(text,root)


def reset_values(current, root, groups):
    defaults=factory_values(root)
    result=current.copy()
    for group in groups:
        for section,keys in RESET_GROUPS[group]:
            for key in keys:
                runtime=s.SCHEMA[section][key][0]; result[runtime]=defaults[runtime]
    return validate(encode(portable_config(result)),root)


def config_diff(old, new):
    return '\n'.join(f'{section}.{key}: {old[spec[0]]!s} → {new[spec[0]]!s}'
                     for section,entries in s.SCHEMA.items() for key,spec in entries.items()
                     if old[spec[0]] != new[spec[0]])


def backup_config(values, directory):
    import datetime, uuid
    directory=Path(directory); directory.mkdir(mode=0o700,parents=True,exist_ok=True)
    path=directory/('pi-deck-input-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:12]+'.toml')
    save_report(path,encode(portable_config(values)))
    return path


def calibration_projection(value, center, bounds, inverted=False):
    """Signed effective displacement, scaled separately on each raw axis side."""
    delta=value-center
    span=bounds[1]-center if delta>=0 else center-bounds[0]
    position=max(-1.,min(1.,delta/max(1,span)))
    return -position if inverted else position


def calibration_ring_radius(center, dead, bounds):
    """Conservative circular guide inside all four projected per-axis limits."""
    return min(abs(calibration_projection(c+sign*dead,c,bounds))
               for c in center for sign in (-1,1))
