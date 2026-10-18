#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Exact emitted helper instruction tests; not a SNES runtime validation."""
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch
from animation_bank_adapter import EXPECTED, HELPER, SITE, helper_bytes, install
from build_coldboot_resident import build
ROOT = Path(__file__).resolve().parents[1]
def off(pc):
    return (pc >> 16) * 0x8000 + (pc & 0x7fff)
def nz(p, a):
    return (p & ~0x82) | (0x80 if a & 0x8000 else 0) | (2 if a == 0 else 0)
def execute(word, status, x=0x2800, y=0x9017, d=0x6000, dbr=1):
    """Tiny independent interpreter for these exact emitted opcodes, M/X16."""
    assert status & 0x30 == 0
    code = helper_bytes(); pc = 0; a = 0; p = status
    stack = []; depth = 0; peak = 0; reads = []; writes = []
    for _ in range(20):
        op = code[pc]; pc += 1
        if op == 0xb9:
            arg = int.from_bytes(code[pc:pc+2], 'little'); pc += 2
            reads.append((dbr << 16) + y + arg)
            a = word; p = nz(p, a)
        elif op == 0x08:
            stack.append(('p', p)); depth += 1
        elif op == 0x48:
            stack.append(('a', a)); depth += 2
        elif op == 0x68:
            kind, a = stack.pop(); assert kind == 'a'; depth -= 2; p = nz(p, a)
        elif op == 0x28:
            kind, p = stack.pop(); assert kind == 'p'; depth -= 1
        elif op in (0x29, 0xc9, 0x49):
            arg = int.from_bytes(code[pc:pc+2], 'little'); pc += 2
            if op == 0x29: a &= arg; p = nz(p, a)
            elif op == 0x49: a ^= arg; p = nz(p, a)
            else: p = nz((p & ~1) | int(a >= arg), (a - arg) & 0xffff)
        elif op in (0xd0, 0x80):
            delta = int.from_bytes(code[pc:pc+1], 'little', signed=True); pc += 1
            if op == 0x80 or not p & 2: pc += delta
        elif op == 0x9f:
            arg = int.from_bytes(code[pc:pc+3], 'little'); pc += 3
            writes.append((arg + x, a))
        elif op == 0x6b:
            assert not stack and depth == 0
            return {'a':a, 'p':p, 'x':x, 'y':y, 'd':d, 'dbr':dbr, 'reads':reads, 'writes':writes, 'max_local_stack_bytes':peak}
        else: raise AssertionError(f'Unsupported emitted opcode {op:02x}')
        peak = max(peak, depth)
    raise AssertionError('Helper did not return')
class AnimationBankAdapterTests(unittest.TestCase):
    def test_all_words_only_translate_typed_low_banks(self):
        for word in range(0x10000):
            result = execute(word, 0x49)
            expected = (word ^ 0x3e) if word & 0xff in (0x7e, 0x7f) else word
            self.assertEqual(result['a'], expected)
            self.assertEqual(result['p'], nz(0x49, word))
            self.assertEqual(result['writes'], [(0x402808, expected)])
            self.assertEqual(result['reads'], [0x01901f])
            self.assertEqual(result['max_local_stack_bytes'], 3)
    def test_all_legal_status_bits_preserved_with_lda_nz(self):
        for p in range(256):
            if p & 0x30: continue
            for word in (0, 1, 0x7d, 0x7e, 0x7f, 0x80, 0x100, 0x207e, 0x207f, 0x807e, 0x807f, 0xffff):
                r = execute(word, p, x=0x2c00, y=0x90f0)
                self.assertEqual(r['p'], nz(p, word))
                self.assertEqual((r['x'],r['y'],r['d'],r['dbr']), (0x2c00,0x90f0,0x6000,1))
    def test_review_matches_exact_body_and_reserved_spans(self):
        j = json.loads((ROOT/'source/animation-bank-read-review.json').read_text())
        self.assertEqual(helper_bytes(), bytes.fromhex(j['helper_hex']))
        self.assertEqual(len(helper_bytes()), 26)
        self.assertEqual((off(HELPER)+0x100000,off(HELPER)+0x200000), (0x189400,0x289400))
        self.assertEqual(j['helper_pc_sa1']+j['helper_length'], 0x31941a)
    def test_production_builder_installs_both_exact_helpers(self):
        path = os.getenv('SFC_OWNER_SOURCE') or os.getenv('SFC_SOURCE_ROM')
        if not path: self.skipTest('Set SFC_OWNER_SOURCE to private source ROM')
        source = Path(path).read_bytes()
        load = lambda f: json.loads((ROOT/'source'/f).read_text())
        rom,_ = build(source,load('stage6-resident-sites.json'),load('coldboot-expanded-sites.json'),load('coldboot-low-long-sites.json'))
        for base,bank in ((0x100000,0x11),(0x200000,0x31)):
            self.assertEqual(rom[base+off(SITE):base+off(SITE)+7], bytes([0x22,0,0x94,bank,0xea,0xea,0xea]))
            self.assertEqual(rom[base+off(HELPER):base+off(HELPER)+26], helper_bytes())
    def test_exact_installer_and_negative_guards(self):
        path = os.getenv('SFC_OWNER_SOURCE') or os.getenv('SFC_SOURCE_ROM')
        if not path: self.skipTest('Set SFC_OWNER_SOURCE to private source ROM')
        source = Path(path).read_bytes()
        load = lambda f: json.loads((ROOT/'source'/f).read_text())
        # Suppress only this installer to exercise its fail-closed checks against
        # a fresh candidate with all other production transformations intact.
        with patch('animation_bank_adapter.install', return_value=None):
            data,_ = build(source,load('stage6-resident-sites.json'),load('coldboot-expanded-sites.json'),load('coldboot-low-long-sites.json'))
        rom = bytearray(data)
        def put(pc,b,base=0): rom[base+off(pc):base+off(pc)+len(b)] = b
        install(source,rom,put,off)
        allowed = set()
        for base,bank in ((0x100000,0x11),(0x200000,0x31)):
            self.assertEqual(rom[base+off(SITE):base+off(SITE)+7],bytes([0x22,0,0x94,bank,0xea,0xea,0xea]))
            self.assertEqual(rom[base+off(HELPER):base+off(HELPER)+26],helper_bytes())
            allowed.update(range(base+off(SITE),base+off(SITE)+7))
            allowed.update(range(base+off(HELPER),base+off(HELPER)+26))
        self.assertTrue({i for i,(a,b) in enumerate(zip(data,rom)) if a != b} <= allowed)
        with self.assertRaisesRegex(AssertionError,'Helper slot occupied'):
            install(source,rom,put,off)
        bad=bytearray(source);bad[off(SITE)]^=1
        with self.assertRaises(AssertionError):install(bad,rom,put,off)
if __name__ == '__main__': unittest.main()
