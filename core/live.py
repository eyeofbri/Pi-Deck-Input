"""Local, bounded profile commands. Filesystem permissions restrict clients."""
import os
import socket
import json
import time
import secrets
from pathlib import Path
from core import settings as s
from core.actions import NAMES, parse
PATH = '/run/pi-deck-input/control.sock'
# Only these numeric settings may be changed in a running driver.
TUNING = {key: s.SCHEMA[section][key] for section, key in (
    ('joystick', 'max_speed'), ('joystick', 'response_curve'),
    ('joystick', 'dead_zone'), ('scroll', 'sensitivity'))}
TUNING_NAMES = {spec[0] for spec in TUNING.values()}

def tuning(values=None):
    return {key: getattr(s, spec[0]) if values is None else values[spec[0]]
            for key, spec in TUNING.items()}

def tune(values):
    if not isinstance(values, dict) or set(values) != set(TUNING):
        raise ValueError('Expected all four tuning values')
    changes = {}
    for key, (name, default, lo, hi) in TUNING.items():
        value = values[key]
        if (type(value) is not int if type(default) is int else type(value) not in (int, float)) or not lo <= value <= hi:
            raise ValueError('Invalid tuning value: ' + key)
        changes[name] = value
    for center in (s.CENTER_X, s.CENTER_Y):
        if min(center-s.MIN_VALUE, s.MAX_VALUE-center) <= changes['DEAD_ZONE']:
            raise ValueError('Dead zone exceeds running calibration range')
    # All validation precedes mutation; this runs on the input polling thread.
    for name, value in changes.items():
        setattr(s, name, value)

def tune_command(values):
    return 'tune:' + json.dumps(values, separators=(',', ':'), allow_nan=False)

def request_tune(values, path=PATH):
    result = request(tune_command(values), path)
    if result.get('error') or result.get('tuning') != values:
        raise ValueError(result.get('error') or 'Driver did not acknowledge tuning')
    return result


MAPPING_NAMES = {spec[0] for section in ('mapping','profile_creative','profile_media','profile_custom')
                 for spec in s.SCHEMA[section].values()}
MAX_MESSAGE = 2048

def mappings(values):
    return {name: values[name] for name in sorted(MAPPING_NAMES)}

def validate_mappings(values):
    if not isinstance(values, dict) or set(values) != MAPPING_NAMES:
        raise ValueError('Expected all four profile mappings')
    for action in values.values():
        parse(action)
    return dict(values)

def request_mappings(values, path=PATH):
    values = validate_mappings(values)
    result = request('mapping:' + json.dumps(values, separators=(',', ':')), path)
    if result.get('error') or result.get('mapping_queued') is not True:
        raise ValueError(result.get('error') or 'Driver did not acknowledge mappings')
    return result

class CalibrationLease:
    """Short driver-owned lease: no persistent suppression on GUI failure."""
    def __init__(self):
        self.token = None
        self.until = 0

    def cancel(self):
        self.token = None
        self.until = 0

    def active(self, now):
        if now >= self.until: self.cancel()
        return self.token is not None

    def start(self, now):
        if self.active(now): raise ValueError('Calibration already active')
        self.token = secrets.token_hex(16)
        self.until = now + 2
        return self.token

    def renew(self, token, now):
        if not self.active(now) or token != self.token:
            raise ValueError('Calibration session expired')
        self.until = now + 2

    def end(self, token):
        if token == self.token: self.cancel()


def calibration_result(samples, limits):
    """Estimate rest center from distinct observations; reject unstable samples.

    Pointer dead zone is per axis, not radial. Add three raw units of margin.
    """
    if len(samples) < 15 or any(len(xy)!=2 or any(type(v) is not int or not 0<=v<=255 for v in xy) for xy in samples):
        raise ValueError('Not enough valid joystick samples')
    axes = list(zip(*samples))
    if any(max(axis)-min(axis)>8 for axis in axes):
        raise ValueError('Joystick moved during capture; release it and try again')
    center = [round(sum(axis)/len(axis)) for axis in axes]
    dead = max(4, max(abs(v-c) for axis,c in zip(axes,center) for v in axis)+3)
    if any(not 1<=c<=254 or min(c-limits[0],limits[1]-c)<=dead or min(c-limits[0],limits[1]-c)<(limits[1]-limits[0])*.20 for c in center):
        raise ValueError('Rest position is too close to an axis limit')
    return center, dead


class Live:
    def __init__(self, path=PATH):
        self.path = path
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        try:
            self.sock.bind(path)
            os.chmod(path, 0o660)
            self.sock.setblocking(False)
        except BaseException:
            self.sock.close()
            raise
    def poll(self, profiles, on_tune=None, controller=None, now=None):
        now = time.monotonic() if now is None else now
        for _ in range(8):
            try: data, sender = self.sock.recvfrom(MAX_MESSAGE+1)
            except BlockingIOError: break
            command = data.decode('ascii', errors='replace')
            error = None
            if len(data) > MAX_MESSAGE: continue
            queued = False
            extra = {}
            if command.startswith('tune:'):
                try:
                    tune(json.loads(command[5:]))
                    if on_tune: on_tune()
                except (ValueError, TypeError) as exc: error = str(exc)
            elif command.startswith('mapping:'):
                try:
                    profiles.pending_mapping = validate_mappings(json.loads(command[8:]))
                    queued = True
                except (ValueError, TypeError) as exc: error = str(exc)
            elif command == 'next': profiles.request_next()
            elif command.startswith('select:') and command[7:] in ('desktop','creative','media','custom'): profiles.pending = command[7:]
            elif command == 'diagnostics' or command.startswith('calibrate:'):
                try:
                    if controller is None: raise ValueError('Diagnostics unavailable')
                    if command == 'calibrate:start':
                        if not s.JOY_ENABLED or not controller.online['Joystick']:
                            raise ValueError('Joystick unavailable')
                        extra['lease'] = controller.calibration.start(now)
                        controller.pointer.reset()
                    elif command.startswith('calibrate:renew:'):
                        controller.calibration.renew(command.split(':',2)[2],now)
                    elif command.startswith('calibrate:end:'):
                        controller.calibration.end(command.split(':',2)[2])
                    elif command != 'diagnostics': raise ValueError('Unknown calibration command')
                    extra['diagnostics'] = controller.diagnostics(now)
                except ValueError as exc: error = str(exc)
            elif command != 'status': continue
            if sender:
                try: self.sock.sendto(json.dumps({'active':profiles.active,'pending':profiles.pending,'tuning':tuning(),'error':error,'mapping_queued':queued,'mapping_pending':getattr(profiles,'pending_mapping',None) is not None, **extra}).encode(), sender)
                except OSError: pass
    def close(self):
        self.sock.close()
        Path(self.path).unlink(missing_ok=True)

def request(command, path=PATH):
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock:
        sock.bind('')  # Linux autobind: private, ephemeral reply address.
        sock.settimeout(.5)
        sock.connect(path)
        sock.send(command.encode('ascii'))
        return json.loads(sock.recv(8192))
