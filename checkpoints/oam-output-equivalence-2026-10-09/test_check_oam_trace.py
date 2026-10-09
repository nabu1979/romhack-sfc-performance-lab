import unittest
from check_oam_trace import parse_trace, qualify_job, compare_outputs


def line(address, value=0, clock=10):
    return f'[ww] pc=00:8000 {address:06x} <= {value:02x} clk={clock}\n'


def job():
    return {'index': 0, 'start': {'master_clock': 10}, 'end': {'master_clock': 20}, 'sequence_at_start': 1, 'sequence_at_end': 2, 'result_sha256': '0'*64, 'measured_deltas': {'accounting_matches': True, 'accounting_residual_master_cycles': 0, 'elapsed_master_cycles': 10, 'cpu_master_cycles': 10, 'gdma_master_cycles': 0, 'hdma_master_cycles': 0}}


class Tests(unittest.TestCase):
    def test_cap_and_truncation_fail_closed(self):
        for text in [line(0x7E3C00)*4096, line(0x7E3C00).rstrip(), 'garbage\n']:
            with self.assertRaises(ValueError):
                parse_trace(text)

    def test_clock_and_range_fail_closed(self):
        for text in [line(0x7E3C00,clock=20)+line(0x7E3C00,clock=19), line(0x7E3E20)]:
            with self.assertRaises(ValueError):
                parse_trace(text)

    def test_bank40_cannot_supply_wram_coverage(self):
        records = parse_trace(''.join(line(0x403C00+i) for i in range(544)))
        row, output = qualify_job(job(), records)
        self.assertFalse(row['qualified']); self.assertEqual(len(row['missing_addresses']), 544); self.assertIsNone(output)

    def test_complete_overwrite_is_last_write_and_boundary_exact(self):
        records = parse_trace(''.join(line(0x7E3C00+i) for i in range(544))+line(0x7E3C00,7,11)+line(0x7E3C00,8,20))
        row, output = qualify_job(job(), records)
        self.assertTrue(row['qualified']); self.assertEqual(output, bytes([7])+bytes(543))

    def test_missing_port_and_dma_are_not_guessed(self):
        records = [(0x7E3C00+i,0,10) for i in range(544)]
        for bad in [records[:-1], records+[(0x802180,1,11)]]:
            row, output = qualify_job(job(), bad)
            self.assertFalse(row['qualified']); self.assertIsNone(output)
        changed = job();changed['measured_deltas']['gdma_master_cycles']=1;changed['measured_deltas']['cpu_master_cycles']=9
        self.assertIsNone(qualify_job(changed,records)[1])

    def test_comparison_reports_actual_mismatch_addresses(self):
        a=bytes(544);b=bytearray(a);b[7]=1;b[543]=2
        self.assertEqual(compare_outputs(a,b), ['7e3c07','7e3e1f'])
        self.assertEqual(compare_outputs(a,a), [])
        with self.assertRaises(ValueError): compare_outputs(a, None)

    def test_conservation_and_sequence_are_checked(self):
        changed=job();changed['measured_deltas']['cpu_master_cycles']=9
        with self.assertRaises(ValueError): qualify_job(changed, [])
        changed=job();changed['sequence_at_end']=3
        with self.assertRaises(ValueError): qualify_job(changed, [])

if __name__ == '__main__': unittest.main()
