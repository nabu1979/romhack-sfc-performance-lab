#!/usr/bin/env python3
"""Bounded synthetic checks for --bottleneck-report; no downloads or game ROMs.

Run the supplied headless binary. For resource limits, invoke this script under
one-CPU affinity, a low scheduling priority, and an outer timeout/memory limit.
SPDX-License-Identifier: GPL-3.0-only
"""
import argparse
import binascii
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile


def synthetic_rom(polling=False):
    rom = bytearray(0x8000)
    if polling:
        code = bytes([0xAD, 0x18, 0x42, 0x80, 0xFB])  # LDA $4218 / BRA back
    else:
        code = bytearray()
        def store(addr, value):
            code.extend([0xA9, value, 0x8D, addr & 255, addr >> 8])
        for addr, value in [(0x2121, 0), (0x4300, 0), (0x4301, 0x22),
                            (0x4302, 0), (0x4303, 0x81), (0x4304, 0),
                            (0x4305, 4), (0x4306, 0), (0x420B, 1),
                            (0x4310, 0), (0x4311, 0), (0x4312, 0x10),
                            (0x4313, 0x81), (0x4314, 0), (0x420C, 2)]:
            store(addr, value)
        code.append(0xDB)  # STP: explicitly not spare headroom
        rom[0x100:0x104] = bytes([0, 0x7C, 0xE0, 3])
        rom[0x110:0x113] = bytes([0x81, 0x0F, 0])
    rom[:len(code)] = code
    rom[0x7FC0:0x7FD5] = b"EVIDENCE FIXTURE".ljust(21, b" ")
    rom[0x7FD5:0x7FDB] = bytes([0x20, 0, 5, 0, 0, 0])
    struct.pack_into("<HH", rom, 0x7FDC, 0x0F0F, 0xF0F0)
    struct.pack_into("<H", rom, 0x7FFC, 0x8000)
    return bytes(rom)


def movie(rom, entries=2, per_poll=False, tail=0, per_lap=False):
    version = 4 if per_lap else 3 if per_poll else 1
    header = struct.pack("<4sHBBIIQQ", b"YMV1", version, 0, 0,
                         binascii.crc32(rom), entries, 0, 0)
    if per_poll or per_lap:
        header += struct.pack("<II", 0, tail)
    if per_lap:
        header += struct.pack("<H", 0x80)
    return header + bytes(entries * 4)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("headless", type=Path)
    ap.add_argument("--example", type=Path)
    args = ap.parse_args()
    binary = args.headless.resolve()
    checks = 0
    with tempfile.TemporaryDirectory(prefix="yamabuki-evidence-") as tmp:
        root = Path(tmp)
        rom = synthetic_rom()
        path = root / "dma-stopped.sfc"
        path.write_bytes(rom)
        def run(image, *flags, expected=0):
            result = subprocess.run([str(binary), str(image), "--bottleneck-report", *flags],
                                    capture_output=True, text=True, timeout=15)
            assert result.returncode == expected, (flags, result.returncode, result.stderr)
            if expected:
                assert not result.stdout.strip(), result.stdout
                return result.stderr
            report = json.loads(result.stdout)  # stdout must contain exactly one JSON document
            assert report["interpretation"]["sa1_potential"] == "unknown"
            assert report["interpretation"]["causal_bottleneck"] == "unknown"
            for sample in report["frames"]:
                m = sample["measured"]
                assert m["cpu_master_cycles"] + m["gdma_master_cycles"] + m["hdma_master_cycles"] == m["elapsed_master_cycles"]
                assert 0 <= m["stopped_master_cycles"] <= m["halted_master_cycles"] <= m["cpu_master_cycles"]
                assert sample["interval_end_master_clock"] - sample["interval_start_master_clock"] == m["elapsed_master_cycles"]
                assert sample["accounting_matches"] and sample["accounting_errors"] == 0
                assert sample["accounting_residual_master_cycles"] == 0
            assert str(root) not in json.dumps(report), "Local input paths leaked into shared evidence"
            return report
        first = run(path, "--skip", "0", "--frames", "3")
        assert len(first["frames"]) == 3
        assert first["frames"][0]["initial_partial"]
        assert all(not f["initial_partial"] for f in first["frames"][1:])
        assert first["summary"]["measured"]["gdma_master_cycles"] == 48
        assert first["summary"]["measured"]["hdma_master_cycles"] > 0
        assert first["summary"]["measured"]["stopped_master_cycles"] > 0
        assert first["rom"]["sha256"] == hashlib.sha256(rom).hexdigest()
        again = run(path, "--skip", "0", "--frames", "3")
        assert first["frames"] == again["frames"]
        assert first["initial_state"] == again["initial_state"]
        checks += 1
        skipped = run(path, "--skip", "1", "--frames", "3")
        assert len(skipped["frames"]) == 3
        assert skipped["summary"]["measured"]["gdma_master_cycles"] == 0
        assert not any(f["initial_partial"] for f in skipped["frames"])
        checks += 1
        empty = run(path, "--frames", "0")
        assert empty["capture"]["run_frames_completed"] == 0 and not empty["frames"]
        assert not empty["summary"]["accounting_matches_observed_clock"]
        checks += 1
        take = root / "two.ymv"
        take.write_bytes(movie(rom))
        played = run(path, "--skip", "0", "--frames", "9", "--movie", str(take))
        assert len(played["frames"]) == 2
        assert played["movie"]["input_complete"] and played["movie"]["tail_complete"]
        assert played["movie"]["synchronization"] == "sync_unverified"
        before_skip = run(path, "--skip", "300", "--frames", "9", "--movie", str(take))
        assert before_skip["capture"]["run_frames_completed"] == 2 and not before_skip["frames"]
        checks += 1
        poll_rom = synthetic_rom(polling=True)
        poll_path = root / "poll.sfc"
        poll_path.write_bytes(poll_rom)
        poll_take = root / "polls.ymv"
        poll_take.write_bytes(movie(poll_rom, per_poll=True, tail=1))
        poll_play = run(poll_path, "--skip", "0", "--frames", "9", "--movie", str(poll_take))
        assert len(poll_play["frames"]) == 3 and poll_play["movie"]["tail_complete"]
        capped = run(poll_path, "--skip", "0", "--frames", "1", "--movie", str(poll_take))
        assert len(capped["frames"]) == 1 and not capped["movie"]["input_complete"]
        checks += 1
        stall_take = root / "stalled-polls.ymv"
        stall_take.write_bytes(movie(rom, per_poll=True))
        stalled = run(path, "--skip", "0", "--frames", "4", "--movie", str(stall_take))
        assert len(stalled["frames"]) == 4 and not stalled["movie"]["input_complete"]
        assert stalled["capture"]["stop_reason"] == "requested_frame_cap"
        checks += 1
        lap_take = root / "laps.ymv"
        lap_take.write_bytes(movie(poll_rom, per_lap=True))
        assert "per-lap" in run(poll_path, "--movie", str(lap_take), expected=2)
        assert "unsupported" in run(path, "--accurate", expected=2)
        assert "unsupported" in run(path, "--region", "pal", expected=2)
        assert "capture settings" in run(path, "--ref-overclock", "2", expected=2)
        checks += 1
        overscan_rom = bytearray(rom)
        overscan_rom[:7] = bytes([0xA9, 0x80, 0x8D, 0x00, 0x42, 0x80, 0xFE])
        overscan_rom[0x10:0x16] = bytes([0xA9, 0x04, 0x8D, 0x33, 0x21, 0x40])
        struct.pack_into("<H", overscan_rom, 0x7FFA, 0x8010)
        overscan_path = root / "overscan-switch.sfc"
        overscan_path.write_bytes(overscan_rom)
        assert "VBlank" in run(overscan_path, "--skip", "0", "--frames", "2", expected=2)
        checks += 1
        if args.example:
            args.example.parent.mkdir(parents=True, exist_ok=True)
            args.example.write_text(json.dumps(first, indent=2) + "\n")
    print(f"PASS: {checks} bounded synthetic evidence scenarios; no commercial ROMs or downloads.")


if __name__ == "__main__":
    main()
