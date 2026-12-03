"""Exercise the service's graceful-stop path without Raspberry Pi hardware."""
import importlib
import sys
import unittest
from threading import Event
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from core.actions import KEYS


class ServiceTests(unittest.TestCase):
    def test_stop_closes_controller_and_devices(self):
        names = list(dict.fromkeys('EV_REL EV_KEY REL_X REL_Y REL_WHEEL BTN_LEFT BTN_RIGHT BTN_MIDDLE'.split() + list(KEYS.values())))
        codes = SimpleNamespace(**{name: i for i, name in enumerate(names)})
        saved = {name: sys.modules.pop(name, None) for name in ('main', 'core.input_devices')}
        try:
            with patch.dict(sys.modules, {'evdev': SimpleNamespace(ecodes=codes, UInput=MagicMock()),
                                          'smbus2': SimpleNamespace(SMBus=MagicMock())}):
                module = importlib.import_module('main')
            stop = Event()
            with patch.object(module.s, 'apply'), patch.object(module, 'Controller') as factory:
                controller = factory.return_value
                controller.tick.side_effect = lambda *args: stop.set()
                module.main(stop)
                controller.start.assert_called_once()
                controller.tick.assert_called_once()
                controller.output.close.assert_called_once()
                module.SMBus.return_value.__exit__.assert_called_once()
                self.assertEqual(module.UInput.return_value.__exit__.call_count, 2)
        finally:
            for name, old in saved.items():
                sys.modules.pop(name, None)
                if old is not None:
                    sys.modules[name] = old


if __name__ == '__main__':
    unittest.main()
