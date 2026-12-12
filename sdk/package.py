"""Build a fresh D2-only runtime from a pinned, user-supplied OpenNI SDK."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct

SHA256={
 'libOpenNI2.so':'e5cc7f0246a8251ac887ac56e667301210388b1fcd038d99fae22738dabb58b7',
 'OpenNI.ini':'3896e8f831c6a56576e9e93a2e5b3e1d3fa72041e7d01e1d7f23b7cd907e7eff',
 'OpenNI2/Drivers/libOniFile.so':'847beadad9fc2e3ab4dab81b18a7cfdfc420d83091fa5ce07be2e349bdf33334',
 'OpenNI2/Drivers/liborbbec.so':'24e43298e83d74bb3ce8dcf3ca28979e6334603f9d0534542aa5891cc6764e4b',
 'OpenNI2/Drivers/OniFile.ini':'f50a20ca76350f8e5e81b50477714f9a1b1db9b49047f5089b90644526ba9505',
 'OpenNI2/Drivers/orbbec.ini':'b6a1cc4ed8ee62c7c4b2596e43727362ee489bd1733f59633794b005224d1e9b',
}
X64_SHA256={
 **SHA256,
 'libOpenNI2.so':'b807fd0b3ec32cdb7928ee3b654f259e491406eb6c6848aeb21250e481013d40',
 'OpenNI2/Drivers/libOniFile.so':'f3ae75b04745bea74b05cfc9ca975cb1f145d420e84068bcbe8da36eef096c6b',
 'OpenNI2/Drivers/liborbbec.so':'2ea323068c05d71466e84f4155d0d37b273549f916c0480c8fe2b98ddc45ebde',
}
# File offset of XnDeviceEnumeration::ms_supportedProducts, entries, ELF e_machine.
ARM64=(0xf9dc0,45,183)
ASTRA_X64=(0x102e40,44,62)


def patch_driver(data, *, astra_x64=False):
    digests=X64_SHA256 if astra_x64 else SHA256
    table,count,machine=ASTRA_X64 if astra_x64 else ARM64
    if hashlib.sha256(data).hexdigest()!=digests['OpenNI2/Drivers/liborbbec.so']:
        raise ValueError('unrecognized original driver; no patch applied')
    if data[:6]!=b'\x7fELF\x02\x01' or struct.unpack_from('<H',data,18)[0]!=machine:
        raise ValueError('unexpected ELF architecture')
    pairs=[struct.unpack_from('<HH',data,table+4*i) for i in range(count)]
    if pairs[0]!=(0x2bc5,0x0300) or any(v!=0x2bc5 for v,p in pairs) or (0x2bc5,0x060d) in pairs:
        raise ValueError('unexpected original enumeration table')
    result=bytearray(data)
    struct.pack_into('<H',result,table+2,0x060d)
    assert [i for i,(a,b) in enumerate(zip(data,result)) if a!=b]==[table+2,table+3]
    return bytes(result)


def create(upstream,output,platform_headers=None, *, astra_x64=False):
    upstream=upstream.resolve(strict=True)
    source=Path(__file__).resolve().parent
    if astra_x64:
        if platform_headers is not None:
            raise ValueError('astra_camera already includes its matching platform headers')
        libs=upstream/'openni2_redist/x64'
        headers=upstream/'include/openni2'
        digests,platform,table=X64_SHA256,'linux-x86_64',ASTRA_X64[0]
    else:
        libs=upstream/'libs'
        headers=upstream/'Include'
        digests,platform,table=SHA256,'linux-aarch64',ARM64[0]
    originals={}
    for name,digest in digests.items():
        path=libs/name
        if path.is_symlink():
            raise ValueError('upstream file mismatch: '+name)
        originals[name]=path.read_bytes()
        if hashlib.sha256(originals[name]).hexdigest()!=digest:
            raise ValueError('upstream file mismatch: '+name)
    if (libs/'OpenNI2/Drivers').is_symlink():
        raise ValueError('unexpected symlinked driver directory')
    patched=patch_driver(originals['OpenNI2/Drivers/liborbbec.so'],astra_x64=astra_x64)
    # New destination only: never patch or overwrite an installed runtime.
    output.mkdir(parents=True,exist_ok=False)
    for name,data in originals.items():
        path=output/'lib'/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(patched if name.endswith('liborbbec.so') else data)
    # The ROS source also bundles unrelated binaries beneath its header tree.
    shutil.copytree(headers,output/'include/openni',ignore=shutil.ignore_patterns('openni2_redist'))
    if platform_headers is not None:
        for name in ('OniPlatform.h','OniVersion.h'):
            target=output/'include/openni'/name
            if not target.exists():
                shutil.copy(platform_headers/name,target)
        for name in ('Linux-Arm','Linux-x86'):
            shutil.copytree(platform_headers/name,output/'include/openni'/name)
    shutil.copy(source/'include/d2sdk.h',output/'include/d2sdk.h')
    shutil.copy(source/'README.md',output/'README.md')
    shutil.copytree(source/'examples',output/'examples',ignore=shutil.ignore_patterns('__pycache__'))
    manifest={'schema':'d2-sdk-package/1','version':'0.2.0','platform':platform,'upstream_sha256':digests,
        'driver_patch':{'file':'lib/OpenNI2/Drivers/liborbbec.so','offset':table+2,
            'before_hex':'0003','after_hex':'0d06','replaces_pid':'0300','supports_pid':'060d',
            'scope':'Dedicated D2 build; legacy PID 0300 support is intentionally replaced.'},
        'performance':'No frame-rate or firmware patch; measured rates remain separate.',
        'files':{str(p.relative_to(output)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest()
            for p in output.rglob('*') if p.is_file()}}
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
    return manifest


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    inputs=parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument('--upstream',type=Path,help='ARM64 SDK directory containing Include/ and libs/')
    inputs.add_argument('--astra-x64',type=Path,help='astra_camera source with OpenNI 2.3.0.85 x64 and include/openni2')
    parser.add_argument('--output',type=Path,required=True,help='New output directory; must not already exist')
    parser.add_argument('--platform-headers',type=Path,help='Common platform headers from matching official OpenNI SDK')
    args=parser.parse_args()
    print(json.dumps(create(args.astra_x64 or args.upstream,args.output,args.platform_headers,
                            astra_x64=args.astra_x64 is not None),indent=2))
