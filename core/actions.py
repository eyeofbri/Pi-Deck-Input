"""Supported action names, independent of Linux device access."""
MOUSE = dict(left_click='BTN_LEFT', right_click='BTN_RIGHT', middle_click='BTN_MIDDLE')
MODIFIERS = dict(ctrl='KEY_LEFTCTRL', alt='KEY_LEFTALT', shift='KEY_LEFTSHIFT', super='KEY_LEFTMETA')
KEYS = dict(escape='KEY_ESC', enter='KEY_ENTER', space='KEY_SPACE', tab='KEY_TAB',
            backspace='KEY_BACKSPACE', delete='KEY_DELETE', page_up='KEY_PAGEUP',
            page_down='KEY_PAGEDOWN', home='KEY_HOME', end='KEY_END',
            up='KEY_UP', down='KEY_DOWN', left='KEY_LEFT', right='KEY_RIGHT',
            volume_up='KEY_VOLUMEUP', volume_down='KEY_VOLUMEDOWN', mute='KEY_MUTE')
KEYS.update({c: 'KEY_'+c.upper() for c in 'abcdefghijklmnopqrstuvwxyz0123456789'})
KEYS.update({f'f{i}': f'KEY_F{i}' for i in range(1,13)})
KEYS.update(MODIFIERS)
NAMES = ('joystick','scroll','dual_l_red','dual_l_blue','dual_r_red','dual_r_blue')
DEFAULT_MAPPING = dict(zip(NAMES, ('middle_click','left_click','left_click','right_click','escape','alt+tab')))


def parse(action):
    """Return (kind, tuple of symbolic Linux codes)."""
    if not isinstance(action, str):
        raise ValueError('expected an action string')
    if action == 'none':
        return 'none', ()
    if action in MOUSE:
        return 'mouse', (MOUSE[action],)
    if action in KEYS:
        return 'key', (KEYS[action],)
    parts = action.split('+')
    if (len(parts) >= 2 and all(p in MODIFIERS for p in parts[:-1])
            and len(set(parts[:-1])) == len(parts)-1
            and parts[-1] in KEYS and parts[-1] not in MODIFIERS):
        return 'shortcut', tuple(KEYS[p] for p in parts)
    raise ValueError(f'unsupported action {action!r}; see docs/configuration.md')
