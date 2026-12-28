#!/usr/bin/env python3
"""Prepare the clean checkouts pinned by the dual24 A740 profile."""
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
dsc=(ws/'uefi-sheng/Platforms/Xiaomi/shengPkg/sheng.dsc').read_text()
assert 'SHENG_24GB_MEMORY_MAP' in dsc and '-DDARWIN_DYNAMIC_WINDOW_MAX=0x53e000000ULL' in dsc
payload=board['os_overrides'][profile['os_profile']]['payload']
assert payload['adt']['owned_memory_floor']=='0x8c0000000' and payload['adt']['owned_memory_size']=='0x400000000'
assert payload['timeout']==-1 and payload['runtime']['gpu_backend']=='native'
assert len(' '.join(payload['kernel_args']))<=1000
assert tomllib.loads((here.parent/'feeds.toml').read_text())['source'][0]['commit']==profile['sm8550']
assert tomllib.loads((here.parent/'unixnu.lock').read_text())['source']['sm8550']['commit']==profile['sm8550']
assert profile['commits']['NativeMetal']==profile['commits']['UniXNU/drivers/NativeMetal']
subprocess.run([sys.executable,here/'test_storage.py',ws/'device/drivers/ShengUfs'],check=True)
