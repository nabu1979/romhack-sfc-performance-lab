#!/usr/bin/env python3
"""Small source-backed logical-work fixtures; no games, downloads or speed changes.
SPDX-License-Identifier: GPL-3.0-only
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile


class Code:
    def __init__(self):
        self.data = bytearray()
        self.labels = {}
        self.fixups = []
    def label(self, name):
        self.labels[name] = len(self.data)
    def emit(self, *values):
        self.data.extend(values)
    def branch(self, opcode, label):
        self.emit(opcode, 0)
        self.fixups.append((len(self.data) - 1, label))
    def store(self, address, value):
        self.emit(0xA9, value, 0x8D, address & 255, address >> 8)
    def image(self):
        for at, label in self.fixups:
            displacement = self.labels[label] - (at + 1)
            assert -128 <= displacement < 128
            self.data[at] = displacement & 255
        rom = bytearray(0x8000)
        rom[:len(self.data)] = self.data
        rom[0x7FC0:0x7FD5] = b"LOGICAL WORK FIXTURE".ljust(21, b" ")
        rom[0x7FD5:0x7FDB] = bytes([0x20, 0, 5, 0, 0, 0])
        struct.pack_into("<HH", rom, 0x7FDC, 0x0F0F, 0xF0F0)
        struct.pack_into("<H", rom, 0x7FFC, 0x8000)
        return bytes(rom)
    def pc(self, name):
        return f"{0x8000 + self.labels[name]:06x}"


def cpu_job(iterations):
    c = Code()
    c.emit(0x18, 0xFB, 0xC2, 0x10)  # native mode, 16-bit X, 8-bit accumulator
    c.label("start")
    c.emit(0xA2, iterations & 255, iterations >> 8)
    c.label("loop")
    c.emit(0xE6, 0x00, 0xCA)  # INC $00; DEX
    c.branch(0xD0, "loop")
    c.label("end")
    c.emit(0xDB)
    return c, iterations & 255


def intentional_wait():
    c = Code(); c.label("start"); c.emit(0xEA)
    c.label("first"); c.emit(0xAD, 0x12, 0x42); c.branch(0x10, "first")
    c.label("drain"); c.emit(0xAD, 0x12, 0x42); c.branch(0x30, "drain")
    c.label("second"); c.emit(0xAD, 0x12, 0x42); c.branch(0x10, "second")
    c.store(0, 0xA5); c.label("end"); c.emit(0xDB)
    return c, 0xA5


def dma_job():
    c = Code()
    for address, value in [(0x4300, 0), (0x4301, 0x22), (0x4302, 0),
                           (0x4303, 0), (0x4304, 0x7E), (0x4305, 0), (0x4306, 0)]:
        c.store(address, value)
    c.label("start"); c.store(0x420B, 1)  # count=0 means 64 KiB
    c.store(0, 0x5A); c.label("end"); c.emit(0xDB)
    return c, 0x5A


def repeated_job():
    c = Code(); c.label("start"); c.emit(0xEA, 0xE6, 0)
    c.label("end"); c.emit(0xEA); c.branch(0x80, "start")
    return c, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("headless", type=Path)
    ap.add_argument("--output", type=Path)
    args = ap.parse_args()
    binary = args.headless.resolve()
    witnesses = []
    with tempfile.TemporaryDirectory(prefix="yamabuki-work-probes-") as temp:
        root = Path(temp)
        def run(name, code, value=None, changes=None, skip=0, expected_exit=0):
            rom = code.image(); image = root / f"{name}.sfc"; image.write_bytes(rom)
            recipe = {"schema_version": 1, "start_pc": code.pc("start"), "end_pc": code.pc("end"),
                      "result_wram_offset": "0000", "result_bytes": 1, "max_jobs": 8,
                      "loaded_rom_sha256": hashlib.sha256(rom).hexdigest()}
            if changes: recipe.update(changes)
            raw_recipe = json.dumps(recipe, sort_keys=True).encode()
            config = root / f"{name}.json"; config.write_bytes(raw_recipe)
            p = subprocess.run([str(binary), str(image), "--bottleneck-report", "--work-probe", str(config),
                                "--skip", str(skip), "--frames", "4"], text=True, capture_output=True, timeout=15)
            assert p.returncode == expected_exit, (name, p.returncode, p.stderr)
            if expected_exit:
                assert not p.stdout.strip(); return None
            report = json.loads(p.stdout)
            probe = report["work_probes"]
            assert probe["probe_semantics"] == "unvalidated"
            assert probe["configured_deadline_semantics"] == "unvalidated"
            assert probe["causal_bottleneck"] == probe["sa1_potential"] == "unknown"
            assert report["interpretation"]["sa1_potential"] == "unknown"
            assert probe["recipe_sha256"] == hashlib.sha256(raw_recipe).hexdigest()
            assert str(root) not in p.stdout
            if value is not None:
                job = probe["jobs"][0]
                assert job["result_sha256"] == hashlib.sha256(bytes([value])).hexdigest()
                assert job["measured_deltas"]["accounting_matches"]
                assert job["measured_deltas"]["accounting_residual_master_cycles"] == 0
            witnesses.append({"fixture": name, "rom_sha256": recipe["loaded_rom_sha256"],
                              "source_backed_expected_result_byte": value, "recipe": recipe,
                              "work_probes": probe, "capture": report["capture"]})
            return probe
        short_code, value = cpu_job(1000)
        short = run("cpu-short", short_code, value)
        assert short["failure"] is None
        assert short["jobs"][0]["completion_vs_configured_deadline"] == "completed_at_or_before_configured_deadline"
        long_code, value = cpu_job(8000)
        long = run("cpu-long", long_code, value)
        assert long["jobs"][0]["completion_vs_configured_deadline"] == "completed_after_configured_deadline"
        wait_code, value = intentional_wait()
        wait = run("intentional-two-vblank-wait", wait_code, value)
        assert wait["jobs"][0]["completion_vs_configured_deadline"] == "completed_after_configured_deadline"
        dma_code, value = dma_job()
        dma = run("dma-64k", dma_code, value)
        assert dma["jobs"][0]["measured_deltas"]["gdma_master_cycles"] == 524304
        assert dma["jobs"][0]["completion_vs_configured_deadline"] == "completed_after_configured_deadline"
        repeat, _ = repeated_job()
        capped = run("record-cap", repeat, changes={"max_jobs": 2})
        assert capped["failure"] == "record_limit" and capped["record_count"] == 2
        incomplete = run("unseen-completion", short_code, changes={"end_pc": "009000"})
        assert incomplete["jobs"][0]["end"] is None
        assert incomplete["jobs"][0]["completion_vs_configured_deadline"] == "incomplete_job"
        absent = run("unused-markers", short_code, changes={"start_pc": "009000", "end_pc": "009001"})
        assert absent["record_count"] == 0 and absent["evidence_status"] == "no_jobs_observed"
        warmup = run("boot-work-excluded", short_code, skip=1)
        assert warmup["record_count"] == 0 and warmup["evidence_status"] == "no_jobs_observed"
        run("wrong-rom", short_code, changes={"loaded_rom_sha256": "0" * 64}, expected_exit=1)
        run("bad-range", short_code, changes={"result_bytes": 257}, expected_exit=1)
        run("untrusted-validation-claim", short_code, changes={"semantics_validated": True}, expected_exit=1)
    output = {"scope": "source-backed generated fixtures only; no CPU timing intervention, game classification or SA-1 claim",
              "fixture_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "observations": witnesses}
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(output, indent=2) + "\n")
    print("PASS: 8 observed fixture cases and 3 recipe-rejection cases; logical deadline observations remain noncausal.")


if __name__ == "__main__":
    main()
