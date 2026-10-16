import json, os, unittest
from pathlib import Path
from build_coldboot_resident import build

R = Path(__file__).resolve().parents[1]

class NormalGameplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = os.getenv('SFC_OWNER_SOURCE')
        cls.source = Path(path).read_bytes() if path else None
        if cls.source:
            read = lambda n: json.loads((R / 'source' / n).read_text())
            cls.rom, _ = build(cls.source, read('stage6-resident-sites.json'),
                               read('coldboot-expanded-sites.json'), read('coldboot-low-long-sites.json'))

    def require_source(self):
        if self.source is None:
            self.skipTest('Matching private source required')

    def admits(self, state, phase, substate, stage):
        code = self.rom[0x188800:0x188880]
        memory = {0x400032:state, 0x400034:phase, 0x400070:substate, 0x400086:stage}
        pc = 0; a = 0; z = False
        for _ in range(40):
            op = code[pc]; pc += 1
            if op in [0x08, 0x48, 0x68, 0x28]: continue
            if op in [0xc2, 0xe2]: pc += 1; continue
            if op == 0xaf:
                address = int.from_bytes(code[pc:pc+3], 'little'); pc += 3
                self.assertNotEqual(address, 0x400086, 'Normal play must not be stage-gated')
                a = memory[address]; continue
            if op == 0xc9:
                z = a == int.from_bytes(code[pc:pc+2], 'little'); pc += 2; continue
            if op in [0xf0, 0xd0]:
                delta = int.from_bytes(code[pc:pc+1], 'little', signed=True); pc += 1
                if (op == 0xf0) == z: pc += delta
                continue
            if op == 0xa9: return code[pc] == 1
            if op == 0x22: return False
            self.fail(f'Unexpected gate opcode {op:02x}')
        self.fail('Gate did not terminate')

    def test_delayed_start_menu_fields(self):
        self.require_source()
        for pc in [41304, 41328, 41345, 41353, 41358, 41361, 41369, 41426, 41440, 41443, 41446, 41462, 41465, 41473, 41476, 41479, 41490]:
            at=pc&0x7fff
            original=int.from_bytes(self.source[at+1:at+3],'little')
            self.assertIn(original,[0x1c00,0x1c02,0x1e02,0x1e04,0x1e06,0x1e08])
            for base in [0x100000,0x200000]:
                self.assertEqual(int.from_bytes(self.rom[base+at+1:base+at+3],'little'),original+0x6000)

    def test_normal_and_attract_all_stages(self):
        self.require_source()
        for stage in range(16):
            self.assertTrue(self.admits(4, 0, 6, stage))
            self.assertTrue(self.admits(2, 1, 6, stage))

    def test_loading_and_intro_stay_on_scpu(self):
        self.require_source()
        for sub in range(17):
            if sub != 6:
                self.assertFalse(self.admits(4, 0, sub, 2))
                self.assertFalse(self.admits(2, 1, sub, 2))
        for phase in [0, 2, 3, 4, 5]: self.assertFalse(self.admits(2, phase, 6, 2))
        for main in [0, 1, 3, 5]: self.assertFalse(self.admits(main, 1, 6, 2))

    def test_late_demo_indirect_scratch_relocated(self):
        self.require_source()
        address=0x028b49
        offset=lambda pc:(pc>>16)*0x8000+(pc&0x7fff)
        self.assertEqual(self.source[offset(address):offset(address)+3],bytes([0x6c,0,0]))
        for bank in [0x100000,0x200000]:
            at=bank+offset(address)
            self.assertEqual(self.rom[at:at+3],bytes([0x6c,0,0x60]))

    def test_ranking_scratch_descriptors_are_relocated(self):
        self.require_source()
        for pc in [0xd031,0xd048]:
            at=pc&0x7fff
            self.assertEqual(self.source[at:at+3],bytes([0xa2,0x10,0]))
            for base in [0x100000,0x200000]:
                self.assertEqual(self.rom[base+at:base+at+3],bytes([0xa2,0x10,0x60]))

    def test_demo_script_is_not_shortened(self):
        self.require_source()
        start=(0x0d*0x8000)+(0xe600&0x7fff)
        end=(0x0d*0x8000)+(0xe92a&0x7fff)
        for base in [0,0x100000,0x200000]:
            self.assertEqual(self.rom[base+start:base+end],self.source[start:end])

    def test_demo_freeze_typed_inventory(self):
        self.require_source()
        inventory=json.loads((R/'source/demo-freeze-reviewed-sites.json').read_text())
        for key in ['low_absolute','indirect_jump','long_control']:
            for pc in inventory[key]:
                at=(pc>>16)*0x8000+(pc&0x7fff)
                op=self.source[at]
                arg=int.from_bytes(self.source[at+1:at+3],'little')
                if key=='low_absolute':
                    self.assertIn(op,[0x0c,0x0d,0x0e,0x1c,0x2c,0x2d,0x2e,0x4d,0x4e,0x6d,0x6e,0x8c,0x8d,0x8e,0x9c,0xac,0xad,0xae,0xcc,0xcd,0xce,0xec,0xed,0xee,0x1d,0x1e,0x3c,0x3d,0x3e,0x5d,0x5e,0x7d,0x7e,0x9d,0x9e,0xbc,0xbd,0xde,0xfd,0xfe,0x19,0x39,0x59,0x79,0x99,0xb9,0xbe,0xd9,0xf9])
                    self.assertLess(arg,0x2000)
                elif key=='indirect_jump':
                    self.assertEqual(op,0x6c);self.assertLess(arg,0x2000)
                else:self.assertIn(op,[0x22,0x5c])

    def test_freeze_inventory_applied_to_rom_copies(self):
        self.require_source()
        inventory=json.loads((R/'source/demo-freeze-reviewed-sites.json').read_text())
        for kind in ['low_absolute','indirect_jump']:
            for pc in inventory[kind]:
                at=(pc>>16)*0x8000+(pc&0x7fff)
                old=int.from_bytes(self.source[at+1:at+3],'little')
                for base in [0x100000,0x200000]:
                    self.assertEqual(int.from_bytes(self.rom[base+at+1:base+at+3],'little'),old+0x6000,hex(pc))
        for pc in inventory['long_control']:
            at=(pc>>16)*0x8000+(pc&0x7fff)
            old=int.from_bytes(self.source[at+1:at+4],'little')
            self.assertEqual(int.from_bytes(self.rom[0x200000+at+1:0x200000+at+4],'little'),old+0x200000,hex(pc))

    def test_demo_rotation_typed_inventory(self):
        self.require_source()
        inventory=json.loads((R/'source/demo-rotation-reviewed-sites.json').read_text())
        for key in ['low_absolute','indirect_jump','long_control']:
            for pc in inventory[key]:
                at=(pc>>16)*0x8000+(pc&0x7fff)
                op=self.source[at]
                arg=int.from_bytes(self.source[at+1:at+3],'little')
                if key=='low_absolute':
                    self.assertIn(op,[0x0c,0x0d,0x0e,0x1c,0x2c,0x2d,0x2e,0x4d,0x4e,0x6d,0x6e,0x8c,0x8d,0x8e,0x9c,0xac,0xad,0xae,0xcc,0xcd,0xce,0xec,0xed,0xee,0x1d,0x1e,0x3c,0x3d,0x3e,0x5d,0x5e,0x7d,0x7e,0x9d,0x9e,0xbc,0xbd,0xde,0xfd,0xfe,0x19,0x39,0x59,0x79,0x99,0xb9,0xbe,0xd9,0xf9])
                    self.assertLess(arg,0x2000)
                elif key=='indirect_jump':
                    self.assertEqual(op,0x6c);self.assertLess(arg,0x2000)
                else:self.assertIn(op,[0x22,0x5c])

    def test_rotation_inventory_applied_to_rom_copies(self):
        self.require_source()
        inventory=json.loads((R/'source/demo-rotation-reviewed-sites.json').read_text())
        for kind in ['low_absolute','indirect_jump']:
            for pc in inventory[kind]:
                at=(pc>>16)*0x8000+(pc&0x7fff)
                old=int.from_bytes(self.source[at+1:at+3],'little')
                for base in [0x100000,0x200000]:
                    self.assertEqual(int.from_bytes(self.rom[base+at+1:base+at+3],'little'),old+0x6000,hex(pc))
        for pc in inventory['long_control']:
            at=(pc>>16)*0x8000+(pc&0x7fff)
            old=int.from_bytes(self.source[at+1:at+4],'little')
            self.assertEqual(int.from_bytes(self.rom[0x200000+at+1:0x200000+at+4],'little'),old+0x200000,hex(pc))

    def test_rotation_long_wram_operands(self):
        self.require_source()
        inventory=json.loads((R/'source/demo-rotation-reviewed-sites.json').read_text())
        for pc in inventory['long_wram']:
            at=(pc>>16)*0x8000+(pc&0x7fff)
            old=int.from_bytes(self.source[at+1:at+4],'little')
            if pc in [0x02f107,0x02f10f]:
                self.assertEqual(self.source[at],0xbf)
                self.assertEqual(old,{0x02f107:0x7dfffd,0x02f10f:0x7dfffb}[pc])
            else:
                self.assertIn(self.source[at],[0x9f,0x8f,0xbf])
                self.assertTrue(0x7e0000<=old<0x7f0000)
            for base in [0x100000,0x200000]:
                self.assertEqual(int.from_bytes(self.rom[base+at+1:base+at+4],'little'),old-0x3e0000)

    def test_type1d_block_move_destination(self):
        self.require_source()
        at=0x10000+(0x9222&0x7fff)
        self.assertEqual(self.source[at:at+5],bytes([0x8b,0x54,0x7e,1,0xab]))
        for base in [0x100000,0x200000]:
            self.assertEqual(self.rom[base+at:base+at+5],bytes([0x8b,0x54,0x40,1,0xab]))

    def test_rotation_bank_constructors(self):
        self.require_source()
        inventory=json.loads((R/'source/demo-rotation-reviewed-sites.json').read_text())
        for e in inventory['constructors']:
            at=(e['pc']>>16)*0x8000+(e['pc']&0x7fff);width=e['width']
            self.assertEqual(self.source[at],e['opcode'])
            self.assertEqual(int.from_bytes(self.source[at+1:at+1+width],'little'),e['old'])
            for base in [0x100000,0x200000]:
                self.assertEqual(int.from_bytes(self.rom[base+at+1:base+at+1+width],'little'),e['new'])
        for pc,code in [(0x02b6c2,bytes([0xe2,0x20])),(0x02b6c6,bytes([0x48,0xab])),(0x02b6c8,bytes([0xc2,0x20])),(0x02b6e4,bytes([0x99,8,0]))]:
            at=(pc>>16)*0x8000+(pc&0x7fff)
            self.assertEqual(self.source[at:at+len(code)],code)
        for pc in [0x02b6cd,0x02b6d3,0x02b6d9,0x02b6de,0x02b6e4,0x02b6ea]:
            at=(pc>>16)*0x8000+(pc&0x7fff)
            for base in [0x100000,0x200000]:self.assertEqual(self.rom[base+at:base+at+3],self.source[at:at+3])

    def test_all_unattended_scripts_preserved(self):
        self.require_source()
        layout=json.loads((R/'source/demo-rotation-layout.json').read_text())
        for e in layout['entries']:
            start=layout['script_bank']*0x8000+(e['start']&0x7fff)
            end=layout['script_bank']*0x8000+(e['terminator']&0x7fff)+2
            stream=self.source[start:end]
            self.assertEqual(stream[-2:],b'\0\0')
            self.assertEqual((len(stream)-2)//2,e['records'])
            self.assertEqual(sum(stream[0:-2:2]),e['duration_updates'])
            for base in [0,0x100000,0x200000]:
                self.assertEqual(self.rom[base+start:base+end],stream)

    def test_reviewed_source_bytes(self):
        self.require_source()
        inventory = json.loads((R / 'source/normal-static-reviewed-sites.json').read_text())
        low_ops = {0x0c,0x0d,0x0e,0x1c,0x2c,0x2d,0x2e,0x4d,0x4e,0x6d,0x6e,0x8c,0x8d,0x8e,0x9c,0xac,0xad,0xae,0xcc,0xcd,0xce,0xec,0xed,0xee}
        for key in ['low_absolute', 'indirect_jump', 'long_control', 'long_wram']:
            for pc in inventory[key]:
                offset = (pc >> 16) * 0x8000 + (pc & 0x7fff)
                op = self.source[offset]
                arg = int.from_bytes(self.source[offset+1:offset+3], 'little')
                if key == 'low_absolute':
                    self.assertIn(op, low_ops); self.assertLess(arg, 0x2000)
                if key == 'indirect_jump':
                    self.assertEqual(op, 0x6c); self.assertLess(arg, 0x2000)
                if key == 'long_control': self.assertIn(op, [0x22, 0x5c])
                if key == 'long_wram':
                    address = int.from_bytes(self.source[offset+1:offset+4], 'little')
                    self.assertTrue(0x7d0000 <= address < 0x800000)


if __name__ == '__main__': unittest.main()
