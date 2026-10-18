# SPDX-License-Identifier: GPL-3.0-only
"""Bounded typed DMA-bank reader used by the normal-order production builder."""
from build_rom import Code
SITE = 0x009fcb
HELPER = 0x119400
EXPECTED = bytes.fromhex('b9 08 00 9f 08 00 7e')
def helper_bytes():
    # M16/X16/DBR01. Capture status AFTER LDA so its N/Z are preserved.
    # PHA/PLA preserve the full bank+length-low word. AND/CMP classify only
    # low7E/7F. EOR003E affects only their bank byte, never the length byte.
    h = Code().addr(0xb9, 8).emit(0x08, 0x48).imm(0x29, 0x00fe, 2).imm(0xc9, 0x007e, 2)
    h.branch(0xd0, 'unchanged').emit(0x68).imm(0x49, 0x003e, 2).branch(0x80, 'store')
    h.label('unchanged').emit(0x68).label('store').emit(0x28).addr(0x9f, 0x400008, 3).emit(0x6b)
    result = h.finish()
    assert len(result) == 26
    return result

def install(source, rom, put, off):
    """Install both exact copies after validating the source and free helper slots."""
    assert source[off(SITE):off(SITE)+7] == EXPECTED
    body = helper_bytes()
    copies = [(0x100000, 0x11), (0x200000, 0x31)]
    for base, _ in copies:
        position = base + off(HELPER)
        assert rom[position:position+len(body)] == bytes([255])*len(body), 'Helper slot occupied'
    for base, codebank in copies:
        put(HELPER, body, base)
        put(SITE, bytes([0x22, 0x00, 0x94, codebank, 0xea, 0xea, 0xea]), base)
