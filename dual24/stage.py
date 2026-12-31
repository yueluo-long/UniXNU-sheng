#!/usr/bin/env python3
"""Validate and stage a single dedicated build for encrypted delivery."""
from pathlib import Path
import hashlib, json, os, shutil, struct, subprocess, sys, tomllib

here=Path(__file__).resolve().parent
root=here.parents[1]
p=json.loads((here/'profile.json').read_bytes())
out=root/'UniXNU/out/sheng'/p['os_profile']/'sheng_macos'
dest=root/'sealed-input'
dest.mkdir(mode=0o700)
def sha(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def git(folder):
    return subprocess.check_output(['git','-C',root/folder,'rev-parse','HEAD'],text=True).strip()
def copy(f,name):
    assert f.stat().st_size>0, name
    shutil.copyfile(f,dest/name)
assert all(git(k)==v for k,v in p['commits'].items())
p['source_commit']=git('device')
p['patches']={f.name:sha(f) for f in sorted(here.glob('*.patch'))}
p['hardware_tested']=False
p['run_id']=os.environ['GITHUB_RUN_ID']
m=json.loads((out/'package.manifest.json').read_bytes())
assert m['device']=='sheng' and m['os_profile']==p['os_profile'] and m['configuration']=='sheng_macos_defconfig'
for opt in ['native-ufs-root=1','native-source-storage=1','data-persist=2','log=1']:
    assert opt in m['kernel_command_line'].split(),opt
for item,f in [('boot.img','boot/boot-24gb.img'),('payload.img','payload/payload.img'),('kernel.macho','kernel/kernel.macho')]:
    src=out/f
    assert src.stat().st_size==m['outputs'][item]['bytes'] and sha(src)==m['outputs'][item]['sha256'],item
    copy(src,src.name)
with (dest/'kernel.macho').open('rb') as f:
    magic, cpu, sub, kind = struct.unpack('<4I',f.read(16))
assert magic==0xfeedfacf and cpu==0x100000c and sub & 0xffffff == 2 and kind==12, 'expected ARM64e kernel collection'
payload_info=json.loads((out/'payload/payload.json').read_bytes())
assert payload_info['kernel_sha256']==m['outputs']['kernel.macho']['sha256']
assert payload_info['payload_sha256']==m['outputs']['payload.img']['sha256']
assert payload_info['kernel_args']==m['kernel_command_line']
assert payload_info['gpu_addon_sha256']
def payload_file(name):
    return subprocess.check_output(['mcopy','-i',str(dest/'payload.img'),'::/EFI/UniXNU/'+name,'-'],
                                  env=dict(os.environ,MTOOLS_SKIP_CHECK='1'))
menu=tomllib.loads(payload_file('unixnu.toml').decode('utf8'))
assert menu['boot']==dict(default='xnu',timeout=-1)
assert [v['id'] for v in menu['entry']]==['xnu','safe16','reset','shutdown']
main,fallback=menu['entry'][:2]
assert main['args']==m['kernel_command_line']
assert 'vm_compression_limit=131072' in main['args'].split() and 'vm_max_num_swap_files=2' in main['args'].split()
assert 'window-auto=0' in fallback['args'].split() and 'vm_compression_limit=163840' in fallback['args'].split()
for v in [main,fallback]:
    assert v['type']=='xnu' and len(v['args'])<=1000 and 'confirm' not in v
    assert 'data-persist=2' in v['args'].split() and 'aks-data-identity=1' in v['args'].split()
    assert 'data-reset' not in v['args'] and 'aks-data-identity=2' not in v['args']
adt=payload_file('Payloads/kernel.macho.adt')
assert hashlib.sha256(adt).hexdigest()==payload_info['adt_sha256']
from check_profile import verify_platform
verify_platform(adt, os.environ.get('UNIXNU_UNIQUE_CHIP_ID'), (main, fallback))
print('Verified platform seed delivery and persistent account settings.')
for name,value in [(b'darwinboot-memory-floor',0x8c0000000),(b'darwinboot-memory-size',0x400000000)]:
    assert adt.count(struct.pack('<32sIQ',name,8,value))==1
assert hashlib.sha256(payload_file('Payloads/kernel.macho.gpuaddon')).hexdigest()==payload_info['gpu_addon_sha256']
print('Verified both Data-preserving entries, memory floor, fallback and embedded GPU addon.')
copy(out/'payload/payload.json','payload.json')
boot=dest/'boot-24gb.img'
with boot.open('rb') as f: header=f.read(4096)
assert header[:8]==b'ANDROID!' and struct.unpack_from('<I',header,40)[0]==4 and boot.stat().st_size<=192*1024**2
assert b'unixnu backup GPT mismatch' in (dest/'kernel.macho').read_bytes(), 'missing dual UFS guard'
copy(out/'runtime/data.dbr','data.dbr')
assert payload_info['data_ramdisk_sha256']==sha(dest/'data.dbr')
with (dest/'data.dbr').open('rb') as f: seed=f.read(32)
assert struct.unpack_from('<8sIIQ',seed)==(b'DBRDISK1',1,4096,p['data_gib']<<30), 'wrong seed geometry'
copy(out/'package.manifest.json','package.manifest.json')
copy(out/'boot/boot.json','boot.json')
meta=json.loads((out/'userdata/userdata-root.json').read_bytes())
raw=out/'userdata/userdata-root.img'
assert meta['partition']=='unixnu' and 'flash_command' not in meta
assert meta['image_bytes']==raw.stat().st_size and meta['image_sha256']==sha(raw)
assert meta['userdata_bytes']==(p['last_lba']-p['first_lba']+1)*p['lba_bytes']
p['root_bytes']=raw.stat().st_size
p['root_sha256']=meta['image_sha256']
pages=p['data_gib']<<18
p['store_blocks']=pages+(pages+32767)//32768+1
p['store_first']=p['last_lba']+1-(1<<18)-p['store_blocks']
p['margin_bytes']=(p['store_first']-p['first_lba']-1024)*4096-p['root_bytes']
assert p['margin_bytes']>=0
names=['OS','SystemOS','App']
assert [a['name'] for a in meta['windows']]==names
assert [a['name'] for a in meta['objects']]==[n+'.vroot' for n in names]
with raw.open('rb') as f:
    block=f.read(4096)
    assert struct.unpack_from('<8sIIQ',block)==(b'SHNGROOT',2,6,p['root_bytes'])
    assert hashlib.sha256(block).hexdigest()==meta['manifest_sha256']
    (dest/'root-header.bin').write_bytes(block)
    for entry in meta['objects']:
        f.seek(entry['offset'])
        data=f.read(entry['size'])
        assert hashlib.sha256(data).hexdigest()==entry['sha256']
        (dest/entry['name']).write_bytes(data)
for name in names:
    folder=out/'policies'/name
    for leaf in ['manifest.header.bin','trusted-key.bin','verification.json']:
        copy(folder/leaf,name+'-'+leaf)
    policy=json.loads((folder/'verification.json').read_bytes())
    assert policy['image_sha256']==next(w for w in meta['windows'] if w['name']==name)['sha256']
meta['partition_bytes']=meta.pop('userdata_bytes')
(dest/'unixnu-root.json').write_text(json.dumps(meta,indent=2)+'\n')
(dest/'build.json').write_text(json.dumps(p,indent=2)+'\n')
copy(Path(os.environ['RUNNER_TEMP'])/'local-login.txt','local-login.txt')
(dest/'SHA256SUMS').write_text(''.join(f'{sha(f)}  {f.name}\n' for f in sorted(dest.iterdir()) if f.is_file()))
print('Verified image hashes, root windows, Data seed, partition and boot format.')
for key in ['root_bytes','root_sha256','margin_bytes']:
    print(key,p[key])
print('NativeMetal',git('NativeMetal'),'GPU addon SHA256',payload_info['gpu_addon_sha256'])
