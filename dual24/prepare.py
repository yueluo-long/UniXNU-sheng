#!/usr/bin/env python3
"""Prepare the clean checkouts pinned by the sheng v1.0.1 device release."""
import hashlib, json, subprocess, sys, tomllib
from pathlib import Path

here = Path(__file__).resolve().parent
ws = here.parents[1]
profile = json.loads((here/'profile.json').read_bytes())
def git(p,*args):
    return subprocess.check_output(['git','-C',str(ws/p),*args], text=True).strip()

patches = {'UniXNU':'core','uefi-sheng':'uefi24','UniXNU/drivers/DarwinBoot':'loader24','device/drivers/ShengUfs':'storage'}
for name,pin in profile['commits'].items():
    if git(name,'rev-parse','HEAD') != pin:
        raise SystemExit(f'{name} does not match release pin {pin}')
for path,label in patches.items():
    patch = here/(label+'.patch')
    git(path,'apply','--check','--whitespace=error-all',str(patch))
    git(path,'apply','--whitespace=error-all',str(patch))
    print(label,hashlib.sha256(patch.read_bytes()).hexdigest())
board = tomllib.loads((here.parent/'board.toml').read_text())
assert all(board['userdata'][k] == profile[k] for k in ('first_lba','last_lba','lba_bytes'))
assert board['os_overrides'][profile['os_profile']]['payload']['runtime']['data_gib']==profile['data_gib']
assert 'SHENG_24GB_MEMORY_MAP' in (ws/'uefi-sheng/Platforms/Xiaomi/shengPkg/sheng.dsc').read_text()
subprocess.run([sys.executable,here/'test_storage.py',ws/'device/drivers/ShengUfs'],check=True)
