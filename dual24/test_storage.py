#!/usr/bin/env python3
"""Exercise the production sheng parser and write windows on fake 4 KiB sectors."""
import argparse, ctypes as ct, hashlib, os, random, shlex, struct, subprocess, sys, tempfile, uuid, zlib
from pathlib import Path

B = 4096
ALT = 249357311
A = 3094592
F, L = 70203648, 249357055
S = 1 + 665 * (262144 + 8)
D = L + 1 - 262144 - S
LOG = L + 1 - (32 + 256) * 256
TYPE = uuid.UUID("0fc63daf-8483-4772-8e79-3d69d8477de4").bytes_le
bridge = r"""
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <stdio.h>
#ifdef _WIN32
#define API extern "C" __declspec(dllexport)
#define bzero(ptr,n) memset(ptr,0,n)
#else
#define API extern "C"
#include <strings.h>
#endif
static const unsigned kDataMax=131072, kIOReturnSuccess=0;
struct {const char *stage; uint64_t first,last; unsigned magic0,magic1,manifest,windows;} gRootDiagnostic;
typedef void (*Digest)(const void *, size_t, uint8_t *);
static Digest sha;
struct SHA256_CTX {const void *data; size_t bytes;};
static void SHA256_Init(SHA256_CTX *c) { c->data=nullptr; c->bytes=0; }
static void SHA256_Update(SHA256_CTX *c,const void *p,size_t n) {c->data=p; c->bytes=n;}
static void SHA256_Final(uint8_t *out,SHA256_CTX *c){sha(c->data,c->bytes,out);}
static const uint8_t *sectors;
static unsigned bad;
static unsigned hostRead4k(uint8_t lun,uint64_t lba,uint32_t n,void *out) {
 const uint64_t allow[]={1,2,249357311,249357307,70203648};
 if(lun==0 && n==1) for(unsigned i=0;i<5;++i) if(allow[i]==lba) {
  memcpy(out,sectors+i*4096,4096);return 0;
 }
 ++bad;
 return 1;
}
#include "RootLayout.h"
#include "write-excerpt.h"
API int parse(const uint8_t *s,Digest d) {
 sectors=s; sha=d; bad=0; RootLayout r{}; const char *why=nullptr;
 bool ok=findRootLayout(&r,&why);
 if(bad) return -1;
 if(!ok || r.manifestStatus!=0) return 0;
 return r.userdataFirst==ShengDual::first && r.userdataLast==ShengDual::last && r.windows==3 && r.objects==3 ? 1:-2;
}
API int window(unsigned op,uint64_t lba,uint64_t n){
 if (op==1) return hostStoreOpen(lba,n);
 if (op==2) return hostLogOpen(lba,n);
 return hostInWindow(lba,(uint32_t)n);
}
"""
def part(name, first, last, ident):
    return struct.pack('<16s16sQQQ72s',TYPE,uuid.UUID(int=ident).bytes_le,first,last,0,name.encode('utf-16-le'))

def disk(entries):
    table=b''.join(entries).ljust(B,b'\0')
    assert len(table)==B
    def h(a,b,t):
        p=bytearray(B)
        struct.pack_into('<8sIIIIQQQQ16sQIII',p,0,b'EFI PART',65536,92,0,0,a,b,6,ALT-5,bytes(range(16)),t,32,128,zlib.crc32(table))
        struct.pack_into('<I',p,16,zlib.crc32(p[:92]))
        return bytes(p)
    return h(1,ALT,2)+table+h(ALT,1,ALT-4)+table

def header(size=17603493888):
    m=bytearray(B)
    struct.pack_into('<8sIIQ',m,0,b'SHNGROOT',2,6,size)
    for j,name in enumerate(('OS','SystemOS','App','OS.vroot','SystemOS.vroot','App.vroot')):
        struct.pack_into('<32sQQII',m,24+128*j,name.encode(),(j+1)*1048576,B,512 if j<3 else B,1 if j<3 else 3)
    m[4064:]=hashlib.sha256(m[:4064]).digest()
    return bytes(m)

def run(src,temp,extra):
    code=(src/'RootCommands.h').read_text()
    excerpt=code[code.index('static bool gStoreOpen ='):code.index('// WRITE(10) of ')]
    (temp/'write-excerpt.h').write_text(excerpt)
    (temp/'host.cpp').write_text(bridge)
    shared=temp/('test.dll' if os.name=='nt' else 'test.dylib')
    args=shlex.split(os.environ.get('DUAL_CC','clang++'))
    subprocess.run(args+['-shared','-std=c++17','-O2','-Wall','-Werror','-fno-exceptions','-fno-rtti',
                         '-I',str(src),str(temp/'host.cpp'),'-o',str(shared)],check=True)
    lib=ct.CDLL(str(shared))
    cb=ct.CFUNCTYPE(None,ct.c_void_p,ct.c_size_t,ct.c_void_p)
    @cb
    def digest(p,n,to):
        ct.memmove(to,hashlib.sha256(ct.string_at(p,n)).digest(),32)
    lib.parse.argtypes=[ct.c_char_p,cb]
    lib.window.argtypes=[ct.c_uint,ct.c_uint64,ct.c_uint64]
    checks=0
    def test(blob,expect=0):
        nonlocal checks
        assert len(blob)==5*B
        assert lib.parse(blob,digest)==expect,('parser',checks,expect)
        checks+=1
    android=part('userdata',A,F-1,1)
    target=part('unixnu',F,L,2)
    h=header()
    g=disk([android,target])
    test(g+h,1)
    test(disk([target,android])+h,1)
    for table in ([android],[target],[part('userdata',A,ALT-5,3)],
                  [android,part('userdata',F,L,2)],[android,part('unixnu2',F,L,2)],
                  [android,part('linux',F,L,2)],[android,part('unixnu',F,L,1)],
                  [android,part('unixnu',F,L-1,2)],[android,part('unixnu',F+1,L,2)],
                  [android,part('unixnu',F-1,L,2)],[android,target,part('unixnu',1024,1100,3)],
                  [android,target,part('other',L-1,L+1,3)],[android,bytes([1])*16+target[16:]]):
        test(disk(table)+h)
    for off in [16,B+58,2*B+16,3*B+42,4*B,4*B+4064]:
        q=bytearray(g+h);q[off]^=1;test(bytes(q))
    test(g+header((D-F-1024)*B),1)
    test(g+header((D-F-1023)*B))
    test(g+bytes(B))
    if extra:
        record=extra.read_bytes()
        test(record[:5*B],1)
        if len(record)>5*B:test(record[5*B:])
    w=lib.window
    assert not w(0,D,1) and not w(0,LOG,1)
    for op,base,count in [(1,D,S),(2,LOG,L+1-LOG)]:
        for at,n in [(A,count),(F,count),(base-1,count),(base,count+1),(base,count-1),(base,0),(2**64-1,1)]:
            assert not w(op,at,n)
        assert w(op,base,count) and not w(op,base,count)
    rng=random.Random(240665)
    for i in range(12000):
        addr=rng.choice([A,F,D,D+S,LOG,L+1,rng.randrange(ALT)])+rng.randint(-24,24)
        n=rng.randrange(48)
        assert w(0,addr,n)==(n>0 and ((D<=addr and addr+n<=D+S) or (LOG<=addr and addr+n<=L+1)))
    assert not w(0,2**64-1,1)
    print('PASS:',checks,'GPT / SHNGROOT cases, 12000 write spans and explicit window checks')
    if os.name=='nt':
        import _ctypes
        _ctypes.FreeLibrary(lib._handle)

if __name__=='__main__':
    pa=argparse.ArgumentParser()
    pa.add_argument('driver',type=Path)
    pa.add_argument('--local-fixture',type=Path)
    cfg=pa.parse_args()
    with tempfile.TemporaryDirectory() as t:
        run(cfg.driver.resolve(),Path(t),cfg.local_fixture)
