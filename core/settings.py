"""Validated TOML settings, loaded once before starting hardware."""
from pathlib import Path
import tomllib
from core.actions import DEFAULT_MAPPING, NAMES, parse

ROOT = Path(__file__).resolve().parents[1]
# Each entry: runtime name, default, minimum, maximum.
SCHEMA = {
    'general': {
        'i2c_bus': ('BUS', 1, 0, 255),
        'poll_rate': ('POLL_RATE', 100, 1, 200),
        'debug': ('DEBUG', False, None, None),
    },
    'joystick': {
        'enabled': ('JOY_ENABLED', True, None, None),
        'address': ('JOY_ADDRESS', 0x63, 8, 119),
        'center_x': ('CENTER_X', 118, 1, 254),
        'center_y': ('CENTER_Y', 128, 1, 254),
        'min_value': ('MIN_VALUE', 0, 0, 254),
        'max_value': ('MAX_VALUE', 254, 1, 255),
        'invert_x': ('INVERT_X', True, None, None),
        'invert_y': ('INVERT_Y', True, None, None),
        'dead_zone': ('DEAD_ZONE', 12, 0, 100),
        'max_speed': ('MAX_SPEED', 1000, 1, 5000),
        'response_curve': ('RESPONSE_CURVE', 2.0, .1, 5),
    },
    'scroll': {
        'enabled': ('SCROLL_ENABLED', True, None, None),
        'address': ('SCROLL_ADDRESS', 0x40, 8, 119),
        'invert': ('SCROLL_INVERT', True, None, None),
        'sensitivity': ('SCROLL_SENSITIVITY', 1.0, .01, 10),
    },
    'pbhub': {
        'enabled': ('HUB_ENABLED', True, None, None),
        'address': ('HUB_ADDRESS', 0x61, 8, 119),
        'dual_l_enabled': ('DUAL_L_ENABLED', True, None, None),
        'dual_r_enabled': ('DUAL_R_ENABLED', True, None, None),
        'dual_l_channel': ('DUAL_L_CHANNEL', 0, 0, 5),
        'dual_r_channel': ('DUAL_R_CHANNEL', 1, 0, 5),
    },
    'buttons': {'debounce': ('BUTTON_DEBOUNCE', .03, 0, 1)},
    'mapping': {name: ('MAP_'+name.upper(), action, None, None)
                for name, action in DEFAULT_MAPPING.items()},
}
# Profiles only change button actions. Hardware/calibration stay global.
PROFILE_NAMES = ('desktop', 'creative', 'media', 'custom')
SCHEMA['profiles'] = {
    'active': ('ACTIVE_PROFILE', 'desktop', None, None),
    'switch_button': ('PROFILE_SWITCH', 'none', None, None),
    'chord': ('PROFILE_CHORD', 'none', None, None),
    'chord_window_ms': ('PROFILE_CHORD_WINDOW', 600, 100, 1500),
    'rgb_enabled': ('PROFILE_RGB', False, None, None),
}
for profile, actions in {
    'custom': tuple(DEFAULT_MAPPING.values()),
    'creative': ('middle_click', 'left_click', 'left_click', 'right_click', 'ctrl+z', 'ctrl+s'),
    'media': ('middle_click', 'space', 'left_click', 'right_click', 'volume_down', 'volume_up'),
}.items():
    SCHEMA['profile_' + profile] = {
        name: (profile.upper() + '_' + name.upper(), action, None, None)
        for name, action in zip(NAMES, actions)
    }
DEFAULTS = {name: default for section in SCHEMA.values()
            for name, default, low, high in section.values()}
globals().update(DEFAULTS)


class ConfigError(ValueError):
    pass


def load(root=ROOT):
    """Merge defaults, tracked config, then local overrides; validate before use."""
    values = DEFAULTS.copy()
    for filename in ('config.toml', 'config.local.toml'):
        path = Path(root) / filename
        try:
            with path.open('rb') as f:
                data = tomllib.load(f)
        except FileNotFoundError:
            continue
        except (OSError, ValueError) as exc:
            raise ConfigError(f'{filename}: {exc}') from exc
        for section, entries in data.items():
            if section not in SCHEMA or not isinstance(entries, dict):
                raise ConfigError(f'{filename}: unknown or invalid section {section}')
            for key, value in entries.items():
                label = f'{filename}: {section}.{key}'
                if key not in SCHEMA[section]:
                    raise ConfigError(f'{label}: unknown setting')
                name, default, low, high = SCHEMA[section][key]
                if type(default) is str:
                    try:
                        if name == 'ACTIVE_PROFILE':
                            if value not in PROFILE_NAMES:
                                raise ValueError('expected desktop, creative, media or custom')
                        elif name == 'PROFILE_CHORD':
                            if value not in ('none','joystick_l','joystick_r','scroll_l','scroll_r'):
                                raise ValueError('invalid profile chord')
                        elif name == 'PROFILE_SWITCH':
                            if value not in ('none', *NAMES):
                                raise ValueError('expected none or a physical button name')
                        else:
                            parse(value)
                    except ValueError as exc:
                        raise ConfigError(f'{label}: {exc}') from exc
                    valid = True
                elif type(default) is bool:
                    valid = type(value) is bool
                elif type(default) is int:
                    valid = type(value) is int and low <= value <= high
                else:
                    valid = type(value) in (int, float) and low <= value <= high
                if not valid:
                    expected = 'true or false' if low is None else f'{type(default).__name__} between {low} and {high}'
                    raise ConfigError(f'{label}: expected {expected}')
                values[name] = value
    for axis in ('CENTER_X', 'CENTER_Y'):
        center = values[axis]
        if min(center - values['MIN_VALUE'], values['MAX_VALUE'] - center) <= values['DEAD_ZONE']:
            raise ConfigError(f'joystick: {axis.lower()} must be inside the range with room beyond the dead zone')
    if values['HUB_ENABLED'] and values['DUAL_L_ENABLED'] and values['DUAL_R_ENABLED'] and values['DUAL_L_CHANNEL'] == values['DUAL_R_CHANNEL']:
        raise ConfigError('pbhub: Dual L and Dual R must use different channels')
    addresses = [values[address] for enabled, address in (
        ('JOY_ENABLED','JOY_ADDRESS'), ('SCROLL_ENABLED','SCROLL_ADDRESS'),
        ('HUB_ENABLED','HUB_ADDRESS')) if values[enabled]]
    if len(addresses) != len(set(addresses)):
        raise ConfigError('Enabled devices must have different I2C addresses')
    switch = values['PROFILE_SWITCH']
    enabled = {'joystick': values['JOY_ENABLED'], 'scroll': values['SCROLL_ENABLED'],
               'dual_l_red': values['HUB_ENABLED'] and values['DUAL_L_ENABLED'],
               'dual_l_blue': values['HUB_ENABLED'] and values['DUAL_L_ENABLED'],
               'dual_r_red': values['HUB_ENABLED'] and values['DUAL_R_ENABLED'],
               'dual_r_blue': values['HUB_ENABLED'] and values['DUAL_R_ENABLED']}
    if switch != 'none' and not enabled[switch]:
        raise ConfigError('profiles.switch_button: selected button is disabled')
    chord = values["PROFILE_CHORD"]
    if chord != "none":
        first, side = chord.split("_")
        members = (first, "dual_"+side+"_red", "dual_"+side+"_blue")
        if not all(enabled[n] for n in members) or switch != "none":
            raise ConfigError("profiles.chord requires enabled buttons and switch_button = none")
    return values


def apply(root=ROOT):
    globals().update(load(root))
