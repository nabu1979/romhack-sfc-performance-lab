#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Create owner-only playable and patch-only archives, verifying the IPS roundtrip."""
import argparse, hashlib, json, zipfile
from pathlib import Path
from build_patch import build

def make_ips(source, target):
    out = bytearray(b'PATCH')
    i = 0
    while i < len(source):
        if source[i] == target[i]:
            i += 1
            continue
        start = i
        while i < len(source) and source[i] != target[i] and i - start < 65535:
            i += 1
        out += start.to_bytes(3, 'big') + (i-start).to_bytes(2, 'big') + target[start:i]
    return bytes(out + b'EOF')

def apply_ips(source, patch):
    if patch[:5] != b'PATCH':
        raise ValueError('Invalid IPS header')
    out = bytearray(source)
    pos = 5
    while patch[pos:pos+3] != b'EOF':
        offset = int.from_bytes(patch[pos:pos+3], 'big')
        size = int.from_bytes(patch[pos+3:pos+5], 'big')
        pos += 5
        if size == 0 or offset + size > len(out) or pos + size > len(patch):
            raise ValueError('Unexpected IPS record')
        out[offset:offset+size] = patch[pos:pos+size]
        pos += size
    if pos + 3 != len(patch):
        raise ValueError('Unexpected trailing IPS data')
    return bytes(out)

def main():
    p = argparse.ArgumentParser()
    p.add_argument('source', type=Path)
    p.add_argument('output_directory', type=Path)
    a = p.parse_args()
    a.output_directory.mkdir(parents=True, exist_ok=False)
    root = Path(__file__).resolve().parents[1]
    original = a.source.read_bytes()
    candidate = build(original)
    ips = make_ips(original, candidate)
    assert apply_ips(original, ips) == candidate
    files = {
        'Contra Spirits (Japan) - FastROM v0.1.ips': ips,
        'README-ja.txt': (root/'README-ja.txt').read_bytes(),
        'TECHNICAL.md': (root/'TECHNICAL.md').read_bytes(),
        'build_patch.py': (root/'tools/build_patch.py').read_bytes(),
        'validation-summary.json': (root/'results/validation-summary.json').read_bytes(),
    }
    sha = lambda b: hashlib.sha256(b).hexdigest()
    result = {'source_sha256': sha(original), 'candidate_sha256': sha(candidate),
              'ips_roundtrip_exact': True, 'changed_byte_count': sum(x != y for x, y in zip(original, candidate)),
              'artifacts': []}
    for kind in ['patch-only', 'private-playable']:
        content = dict(files)
        if kind == 'private-playable':
            content['Contra Spirits (Japan) - FastROM v0.1.sfc'] = candidate
        path = a.output_directory/f'Contra-Spirits-JP-FastROM-v0.1-{kind}.zip'
        with zipfile.ZipFile(path, 'x', compression=zipfile.ZIP_DEFLATED) as z:
            for name, data in sorted(content.items()):
                info = zipfile.ZipInfo(name, date_time=(2026, 10, 17, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o600 << 16
                z.writestr(info, data)
        with zipfile.ZipFile(path) as z:
            assert z.testzip() is None
            assert set(z.namelist()) == set(content)
            assert all(z.read(name) == data for name, data in content.items())
        raw = path.read_bytes()
        result['artifacts'].append({'filename': path.name, 'size': len(raw), 'sha256': sha(raw),
                                   'md5': hashlib.md5(raw).hexdigest(), 'rom_included': kind == 'private-playable',
                                   'members': {name: {'size': len(data), 'sha256': sha(data)} for name, data in content.items()}})
    (a.output_directory/'delivery-manifest.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))

if __name__ == '__main__':
    main()
