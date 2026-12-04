"""Local, bounded profile commands. Filesystem permissions restrict clients."""
import os
import socket
import json
from pathlib import Path
PATH = '/run/pi-deck-input/control.sock'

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
    def poll(self, profiles):
        for _ in range(8):
            try: data, sender = self.sock.recvfrom(128)
            except BlockingIOError: break
            command = data.decode('ascii', errors='replace')
            if command == 'next': profiles.request_next()
            elif command.startswith('select:') and command[7:] in ('desktop','creative','media','custom'): profiles.pending = command[7:]
            elif command != 'status': continue
            if sender:
                try: self.sock.sendto(json.dumps({'active':profiles.active,'pending':profiles.pending}).encode(), sender)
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
        return json.loads(sock.recv(512))
