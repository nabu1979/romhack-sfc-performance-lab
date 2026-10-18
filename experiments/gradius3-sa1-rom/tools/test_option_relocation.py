#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Independent bounded static tests for fixed-option parent lookup relocation.

This does not run a game emulator or write ROMs. The proposed two-site inventory
is merged in memory so the review can be tested before integration. Set
SFC_REQUIRE_OPTION_INTEGRATED=1 to require the real inventory to contain it.
"""
import copy
import hashlib
import json
import os
from pathlib import Path
import unittest

from build_coldboot_resident import build

ROOT = Path(__file__).resolve().parents[1]
KINDS = ('low_absolute', 'long_wram', 'indirect_jump', 'long_control')


def load(name):
    return json.loads((ROOT / 'source' / name).read_text())


def off(pc):
    return (pc >> 16) * 0x8000 + (pc & 0x7fff)


REVIEW = load('option-reviewed-sites.json')
# Native M16/X16 instruction lengths. Used only to check these four verified
# straight code spans, not to execute instructions or infer an arbitrary graph.
NATIVE_LENGTHS = ''.join((
    '2222222213113334', '2222222213113334',
    '3242222213113334', '2222222213113334',
    '1222322213113334', '2222322213114334',
    '1232222213113334', '2222222213113334',
    '2232222213113334', '2222222213113334',
    '3232222213113334', '2222222213113334',
    '3222222213113334', '2222222213113334',
    '3222222213113334', '2222322213113334',
))
ABS_DATA_OPS = {
    0x0c, 0x0d, 0x0e, 0x19, 0x1c, 0x1d, 0x1e, 0x2c, 0x2d, 0x2e,
    0x39, 0x3c, 0x3d, 0x3e, 0x4d, 0x4e, 0x59, 0x5d, 0x5e,
    0x6d, 0x6e, 0x79, 0x7d, 0x7e, 0x8c, 0x8d, 0x8e, 0x99, 0x9c,
    0x9d, 0x9e, 0xac, 0xad, 0xae, 0xb9, 0xbc, 0xbd, 0xbe, 0xcc, 0xcd,
    0xce, 0xd9, 0xdd, 0xde, 0xec, 0xed, 0xee, 0xf9, 0xfd, 0xfe,
}


def fixed_parent_model(ordinal, read_word, operand_bias):
    """Small source-derived specification of DC8C..DCB8, not a CPU emulator.

    Exact instruction/branch bytes are checked separately. The specification
    tests selection invariants and wrong-window failure without a game run.
    """
    if ordinal < 2:
        return 0x200
    for logical_y in range(0x240, 0x340, 0x40):
        if read_word(operand_bias + logical_y + 0x10):
            if read_word(operand_bias + logical_y + 0x36) == ordinal - 2:
                return logical_y
    return 0x340


def four_option_records(bias):
    data = {}
    for ordinal, slot in enumerate((0x240, 0x280, 0x2c0, 0x300)):
        data[bias + slot + 0x10] = 4
        data[bias + slot + 0x36] = ordinal
    return data


def verify(rom):
    for site in REVIEW['review']['expected_sites']:
        expected = bytes.fromhex(site['replacement_hex'])
        for base in (0x100000, 0x200000):
            at = base + off(site['pc'])
            if rom[at:at + len(expected)] != expected:
                raise AssertionError(f"Fixed option {site['pc']:06X} base {base:06X}")


class OptionRelocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = os.getenv('SFC_OWNER_SOURCE')
        cls.source = Path(path).read_bytes() if path else None
        cls.inv = load('stage6-resident-sites.json')
        cls.exp = load('coldboot-expanded-sites.json')
        cls.low = load('coldboot-low-long-sites.json')
        cls.proposed = copy.deepcopy(cls.exp)
        for kind in KINDS:
            cls.proposed[kind] = sorted(set(cls.proposed.get(kind, [])) | set(REVIEW[kind]))
        if cls.source is not None:
            cls.rom, _ = build(cls.source, cls.inv, cls.proposed, cls.low)

    def require_source(self):
        if self.source is None:
            self.skipTest('Set SFC_OWNER_SOURCE to matching private source')

    def test_review_contains_exactly_two_typed_ram_reads(self):
        self.assertEqual(REVIEW['low_absolute'], [0xdca1, 0xdca6])
        for kind in KINDS[1:]:
            self.assertEqual(REVIEW[kind], [])
        for site, operand in zip(REVIEW['review']['expected_sites'], (0x10, 0x36)):
            self.assertEqual(site['kind'], 'low_absolute')
            self.assertEqual(site['opcode'], 0xb9)
            self.assertEqual(site['operand'], operand)
            self.assertEqual(bytes.fromhex(site['expected_hex']), bytes([0xb9, operand, 0]))
            self.assertEqual(bytes.fromhex(site['replacement_hex']), bytes([0xb9, operand, 0x60]))

    def test_all_four_handler_typed_sites_covered_by_proposed_inventory(self):
        handlers = REVIEW['review']['all_option_handler_typed_coverage']
        self.assertEqual([h['type'] for h in handlers], [1, 2, 3, 4])
        counts = [sum(len(h[k]) for k in KINDS) for h in handlers]
        self.assertEqual(counts, [8, 8, 4, 13])
        for handler in handlers:
            self.assertEqual(handler['ram_bank_or_pointer_constructors'], [])
            for kind in KINDS:
                covered = set(self.inv[kind]) | set(self.proposed[kind])
                self.assertTrue(set(handler[kind]) <= covered, (handler['type'], kind))

    def test_integrated_inventory_when_requested(self):
        if os.getenv('SFC_REQUIRE_OPTION_INTEGRATED') != '1':
            self.skipTest('Integration gate is opt-in until the parent merges the review')
        self.assertTrue(set(REVIEW['low_absolute']) <=
                        set(self.inv['low_absolute']) | set(self.exp['low_absolute']))

    def test_source_decodes_to_the_reviewed_typed_handler_sites(self):
        self.require_source()
        self.assertEqual(len(NATIVE_LENGTHS), 256)
        for handler in REVIEW['review']['all_option_handler_typed_coverage']:
            actual = {kind: [] for kind in KINDS}
            pc = handler['start_pc']
            while pc < handler['end_exclusive']:
                at = off(pc)
                op = self.source[at]
                # No width, DP, DBR, emulation-mode or block-move mutations in
                # these bounded spans; logical index constants remain logical.
                self.assertNotIn(op, (0xc2, 0xe2, 0xab, 0x2b, 0x5b, 0xfb, 0x44, 0x54))
                size = int(NATIVE_LENGTHS[op])
                arg = int.from_bytes(self.source[at + 1:at + size], 'little')
                if op in ABS_DATA_OPS and arg < 0x2000:
                    actual['low_absolute'].append(pc)
                if op in (0x22, 0x5c):
                    actual['long_control'].append(pc)
                if op == 0x6c and arg < 0x2000:
                    actual['indirect_jump'].append(pc)
                if op & 0x0f == 0x0f and 0x7d0000 <= arg < 0x800000:
                    actual['long_wram'].append(pc)
                pc += size
            self.assertEqual(pc, handler['end_exclusive'])
            for kind in KINDS:
                self.assertEqual(actual[kind], handler[kind], (handler['type'], kind))

    def test_source_digest_and_exact_instruction_bytes(self):
        self.require_source()
        self.assertEqual(hashlib.sha256(self.source).hexdigest(), REVIEW['review']['source_sha256'])
        for site in REVIEW['review']['expected_sites']:
            at = off(site['pc'])
            self.assertEqual(self.source[at:at + 3], bytes.fromhex(site['expected_hex']))
        # Verified branch/data boundaries around the bounded linked-parent search.
        expected = {
            0xdc8c: 'a0 00 02 38 b5 36 e9 02 00 30 21',
            0xdc97: '85 18 a9 f8 ff 95 28 a0 40 02',
            0xdca1: 'b9 10 00 f0 07 b9 36 00 c5 18 f0 0b',
            0xdcad: '18 98 69 40 00 a8 c0 40 03 90 e9',
            0xdcb8: '94 26 b9 0a 00 95 0a b9 0e 00 95 0e',
        }
        for pc, data in expected.items():
            data = bytes.fromhex(data)
            self.assertEqual(self.source[off(pc):off(pc) + len(data)], data, f'{pc:06X}')

    def test_both_resident_copies_relocated(self):
        self.require_source()
        verify(self.rom)

    def test_removing_each_lookup_relocation_is_detected(self):
        self.require_source()
        for removed in REVIEW['low_absolute']:
            inv, exp = copy.deepcopy(self.inv), copy.deepcopy(self.proposed)
            inv['low_absolute'] = [p for p in inv['low_absolute'] if p != removed]
            exp['low_absolute'] = [p for p in exp['low_absolute'] if p != removed]
            broken, _ = build(self.source, inv, exp, self.low)
            with self.assertRaisesRegex(AssertionError, f'{removed:06X}'):
                verify(broken)

    def test_narrow_change_is_only_four_operand_bytes_and_checksum(self):
        self.require_source()
        inv, exp = copy.deepcopy(self.inv), copy.deepcopy(self.proposed)
        for table in (inv, exp):
            table['low_absolute'] = [p for p in table['low_absolute'] if p not in REVIEW['low_absolute']]
        baseline, _ = build(self.source, inv, exp, self.low)
        changed = {i for i, (a, b) in enumerate(zip(baseline, self.rom)) if a != b}
        operands = {base + off(pc) + 2 for base in (0x100000, 0x200000)
                    for pc in REVIEW['low_absolute']}
        self.assertTrue(operands <= changed)
        checksums = {base + pc for base in (0, 0x100000) for pc in range(0x7fdc, 0x7fe0)}
        self.assertTrue(changed <= operands | checksums, changed - operands)
        for i in operands:
            self.assertEqual((baseline[i], self.rom[i]), (0, 0x60))

    def test_handler_dispatch_and_menu_mapping(self):
        self.require_source()
        table = self.source[off(0xdba0):off(0xdba8)]
        self.assertEqual([int.from_bytes(table[i:i + 2], 'little') for i in range(0, 8, 2)],
                         [0xdba8, 0xdc04, 0xdd2d, 0xdc81])
        categories = REVIEW['review']['menu_categories']
        self.assertEqual([c['values'] for c in categories],
                         [[11, 17, 16, 15], [5, 2, 3, 4], [8, 6, 9, 10],
                          [1, 2, 4, 3], [1, 2, 3, 4], [3, 1, 2, 0]])
        for category in categories:
            pc = category['table_pc']
            data = self.source[off(pc):off(pc) + 8]
            self.assertEqual([int.from_bytes(data[i:i + 2], 'little') for i in range(0, 8, 2)],
                             category['values'])
        fixed = REVIEW['review']['fixed_option_selection']
        self.assertEqual((fixed['category'], fixed['choice_address'], fixed['choice'],
                          fixed['committed_address'], fixed['type']), (3, 0x1510, 2, 0xc0, 4))

    def test_normal_and_cheat_share_allocator(self):
        self.require_source()
        for pc in (0xd984, 0xc161, 0xc165, 0xc169, 0xc16d):
            self.assertEqual(self.source[off(pc):off(pc) + 4], bytes.fromhex('22 8f d9 00'))
        self.assertEqual(self.source[off(0xd9af):off(0xd9b7)], bytes.fromhex('a5 c0 95 10 22 c5 e5 00'))
        self.assertEqual(self.source[off(0xd936):off(0xd938)], bytes.fromhex('84 d9'))

    def test_canonical_cheat_source_table(self):
        self.require_source()
        paths = REVIEW['review']['normal_and_cheat_paths']
        at = off(paths['canonical_table_pc'])
        table = self.source[at:at + 22]
        self.assertEqual([int.from_bytes(table[i:i + 2], 'little') for i in range(0, 22, 2)],
                         paths['canonical_masks'])
        self.assertEqual(paths['canonical_sequence'], ['Up', 'Up', 'Down', 'Down', 'L', 'R', 'L', 'R', 'B', 'A'])

    def test_logical_indices_and_rom_tables_remain_unshifted(self):
        self.require_source()
        # Logical slots feed DP-indexed accesses and must not be relocated as pointers.
        for base in (0x100000, 0x200000):
            for pc, length in ((0xdc8c, 3), (0xdc9e, 3), (0xdcaf, 3), (0xdcb3, 3),
                               (0xdba0, 8), (0x01a38d, 48), (0x01aa22, 8)):
                self.assertEqual(self.rom[base + off(pc):base + off(pc) + length],
                                 self.source[off(pc):off(pc) + length], f'{pc:06X}')

    def test_model_inner_pair_never_reads_parent_search_memory(self):
        def no_read(address):
            self.fail(f'Inner pair unexpectedly looked up {address:04X}')
        for ordinal in (0, 1):
            for bias in (0, 0x6000):
                self.assertEqual(fixed_parent_model(ordinal, no_read, bias), 0x200)

    def test_model_outer_pair_and_source_migration_equivalence(self):
        original, migrated = four_option_records(0), four_option_records(0x6000)
        expected = [0x200, 0x200, 0x240, 0x280]
        self.assertEqual([fixed_parent_model(n, lambda a: original.get(a, 0), 0)
                          for n in range(4)], expected)
        self.assertEqual([fixed_parent_model(n, lambda a: migrated.get(a, 0), 0x6000)
                          for n in range(4)], expected)
        # Representative stale/empty low window reproduces the confirmed
        # pre-repair failure while leaving the first two options unaffected.
        self.assertEqual([fixed_parent_model(n, lambda a: migrated.get(a, 0), 0)
                          for n in range(4)], [0x200, 0x200, 0x340, 0x340])

    def test_model_every_shield_selection_preserves_correct_parent(self):
        for shield_type in (1, 2, 3, 4):
            for shield_x, shield_y in ((0, 0), (0xffff, 0xffff), (0x7fff, 0x8000), (128, 112)):
                data = four_option_records(0x6000)
                for slot in (0x340, 0x380):
                    data[0x6000 + slot + 0x10] = shield_type
                    data[0x6000 + slot + 0x0a] = shield_x
                    data[0x6000 + slot + 0x0e] = shield_y
                    data[0x6000 + slot + 0x36] = 0
                reads = []
                def read(address):
                    reads.append(address)
                    return data.get(address, 0)
                self.assertEqual([fixed_parent_model(n, read, 0x6000) for n in range(4)],
                                 [0x200, 0x200, 0x240, 0x280])
                self.assertTrue(all(0x6240 <= address < 0x6340 for address in reads))

    def test_model_parent_selected_by_ordinal_after_slot_reuse(self):
        # A lost/reused slot can put an acquisition ordinal at another physical
        # slot. The source intentionally searches ordinal rather than hardcoding
        # slot 0240/0280; the repair must preserve that behavior.
        data = {}
        for slot, ordinal in ((0x240, 3), (0x280, 2), (0x2c0, 1), (0x300, 0)):
            data[0x6000 + slot + 0x10] = 4
            data[0x6000 + slot + 0x36] = ordinal
        self.assertEqual(fixed_parent_model(2, lambda a: data.get(a, 0), 0x6000), 0x300)
        self.assertEqual(fixed_parent_model(3, lambda a: data.get(a, 0), 0x6000), 0x2c0)


if __name__ == '__main__':
    unittest.main()
