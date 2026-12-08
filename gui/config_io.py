"""Shared configuration serialization and validation; no GUI dependency."""
import json
import tempfile
from pathlib import Path
from core import settings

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
