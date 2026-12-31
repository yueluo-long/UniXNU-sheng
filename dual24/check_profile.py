"""Check the seed and boot policy on the generated dual24 payload without logging values."""
import re
import struct


def verify_platform(adt, seed, entries):
    if not seed or not re.fullmatch(r'[a-fA-F0-9]{8}', seed) or int(seed, 16) <= 1:
        raise ValueError('CI platform seed is missing, malformed or reserved')
    tag = struct.pack('<32sI', b'unique-chip-id', 8)
    expected = tag + struct.pack('<Q', int(seed, 16))
    if adt.count(tag) != 1 or adt.count(expected) != 1:
        raise ValueError('Device tree platform property mismatch')
    if [v['id'] for v in entries] != ['xnu', 'safe16']:
        raise ValueError('Unexpected boot entry selection')
    required = {'data-persist': '2', 'aks': '1', 'aks-data-identity': '1', 'aks-keybag': '1'}
    for entry in entries:
        args = [arg.partition('=') for arg in entry['args'].split()]
        if any(name in ('data-reset', 'passcode-reset') for name, _, _ in args):
            raise ValueError('Reset request present in boot arguments')
        for name, value in required.items():
            if [v for k, _, v in args if k == name] != [value]:
                raise ValueError('Missing, duplicated or unexpected persistent settings')
