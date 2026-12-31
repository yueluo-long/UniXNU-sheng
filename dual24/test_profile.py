"""Run without any private account or tablet data."""
from pathlib import Path
import struct
import tomllib
import unittest

from check_profile import verify_platform


class ProfileTests(unittest.TestCase):
    def setUp(self):
        board = tomllib.loads((Path(__file__).resolve().parents[1] / 'board.toml').read_text(encoding='utf8'))
        arguments = board['os_overrides']['macos-27.3-26C5035r']['payload']['kernel_args']
        self.boot = [{'id': key, 'args': ' '.join(arguments)} for key in ('xnu', 'safe16')]
        self.test_seed = 'aabbccdd'
        self.adt = struct.pack('<32sIQ', b'unique-chip-id', 8, int(self.test_seed, 16))

    def test_matching_seed(self):
        verify_platform(self.adt, self.test_seed, self.boot)

    def test_invalid_seed(self):
        for seed in (None, '', 'xyz', '00000000', '00000001', '11223344'):
            with self.subTest(seed=seed), self.assertRaises(ValueError):
                verify_platform(self.adt, seed, self.boot)

    def test_invalid_property(self):
        for data in (b'', self.adt[:-1], self.adt * 2):
            with self.assertRaises(ValueError):
                verify_platform(data, self.test_seed, self.boot)

    def test_reject_reset_and_conflicts_in_both_entries(self):
        for entry in self.boot:
            args = entry['args']
            for extra in ('data-reset=1', 'passcode-reset=1', 'aks-data-identity=2',
                          'data-persist=0', 'aks=0', 'aks-keybag=0'):
                entry['args'] = args + ' ' + extra
                with self.assertRaises(ValueError):
                    verify_platform(self.adt, self.test_seed, self.boot)
            entry['args'] = args


if __name__ == '__main__':
    unittest.main()
