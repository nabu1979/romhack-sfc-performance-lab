#!/usr/bin/env python3
"""Bounded A1/B2/A1 timing-model controls built entirely from local source.

This is fixture-specific mechanism evidence, not a game classifier, hardware
overclock benchmark, or SA-1 proxy. Invoke under the same one-core, low-priority,
memory/time limits as the phase2A checks. Every emulator invocation is sequential.
SPDX-License-Identifier: GPL-3.0-only
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from check_work_probes import Code, cpu_job, intentional_wait, dma_job


SOURCE_BASE = "7e9f076e33510bf09a8358504f52fa2d23bc7e24"
REFERENCE_PHASE1_BASE = "e0ea80284cd8cfa971c0b00f7ef525d99fad69dc"
REFERENCE_COLLECTOR = "logical-work-probes-phase2a-experimental-uncommitted"
MODEL = "modeled S-CPU-owned instruction/internal+bus timing intervention"
HIT = "completed_at_or_before_configured_deadline"
MISS = "completed_after_configured_deadline"
FRAME_COUNT = 4
REFERENCE_KEYS = ("schema", "schema_version", "rom", "settings", "initial_state",
                  "capture", "movie", "frames", "summary", "work_probes",
                  "measurement_semantics")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def cpu_job_master_cycles(iterations):
    # For this source-generated native-mode, 8-bit-A/16-bit-X SlowROM loop:
    # INC dp = 38, DEX = 14, BNE taken = 22 master cycles per iteration.
    # The last BNE costs 6 fewer cycles; the initial LDX immediate costs 24.
    # Start/end markers exclude the mode setup and the final STP instruction.
    return 74 * iterations + 18


def hdma_cpu_job():
    """A one-line direct HDMA table, reinitialized each frame, plus CPU work.

    Compare full four-frame HDMA totals. The long CPU job can overlap a different
    number of HDMA events at 1x and 2x, so its job-local HDMA totals need not match.
    """
    c = Code()
    c.emit(0x18, 0xFB, 0xC2, 0x10)
    for address, value in [(0x4310, 0), (0x4311, 0), (0x4312, 0),
                           (0x4313, 0x81), (0x4314, 0), (0x420C, 2)]:
        c.store(address, value)
    c.label("start")
    c.emit(0xA2, 8000 & 255, 8000 >> 8)
    c.label("loop")
    c.emit(0xE6, 0, 0xCA)
    c.branch(0xD0, "loop")
    c.label("end")
    c.emit(0xDB)
    assert len(c.data) < 0x100
    c.data.extend(bytes(0x100 - len(c.data)))
    c.emit(0x81, 0x0F, 0)
    return c, 8000 & 255


def selected_reference(report):
    # Compare every value in these existing fields, without normalizing hashes,
    # clocks, reasons or observations. Only source/new experiment metadata and
    # the single-report interpretation prose are outside this selection.
    return {key: report[key] for key in REFERENCE_KEYS}


def accounting_valid(report):
    totals = report["summary"]["measured"]
    fields = ("cpu_master_cycles", "gdma_master_cycles", "hdma_master_cycles")
    for frame in report["frames"]:
        m = frame["measured"]
        if (not frame["accounting_matches"] or frame["accounting_errors"] != 0 or
                frame["accounting_residual_master_cycles"] != 0 or
                any(m[key] < 0 for key in fields) or
                sum(m[key] for key in fields) != m["elapsed_master_cycles"] or
                frame["interval_end_master_clock"] - frame["interval_start_master_clock"] != m["elapsed_master_cycles"] or
                not 0 <= m["stopped_master_cycles"] <= m["halted_master_cycles"] <= m["cpu_master_cycles"]):
            return False
    return (report["summary"]["accounting_matches_observed_clock"] and
            report["summary"]["accounting_errors"] == 0 and
            report["summary"]["accounting_mismatched_intervals"] == 0 and
            all(sum(f["measured"][key] for f in report["frames"]) == value
                for key, value in totals.items()))


def observer_valid(report):
    p = report["work_probes"]
    if not (p["failure"] is None and p["epoch_enabled"] and
            p["active_record_index"] is None and p["record_count"] == 1 and
            p["completed_jobs"] == 1 and p["incomplete_jobs"] == 0 and
            p["jobs_without_observed_deadline"] == 0 and
            p["complete_job_and_deadline_observations"] == 1 and
            p["evidence_status"] == "complete_observations_semantics_unvalidated" and
            len(p["jobs"]) == 1):
        return False
    job = p["jobs"][0]
    start, end = job["start"], job["end"]
    delta = job["measured_deltas"]
    deadline = job["configured_next_vblank_deadline"]
    if end is None or delta is None or deadline is None:
        return False
    parts = ("cpu_master_cycles", "gdma_master_cycles", "hdma_master_cycles")
    elapsed = end["master_clock"] - start["master_clock"]
    return (job["index"] == 0 and elapsed >= 0 and delta["accounting_matches"] and
            delta["accounting_residual_master_cycles"] == 0 and
            delta["elapsed_master_cycles"] == elapsed and
            all(delta[key] == end[key] - start[key] >= 0 for key in parts) and
            sum(delta[key] for key in parts) == elapsed and
            deadline["observed_master_clock"] >= deadline["scheduled_master_clock"] and
            job["configured_deadline_margin_master_cycles"] == deadline["scheduled_master_clock"] - end["master_clock"] and
            job["completion_vs_configured_deadline"] ==
            (HIT if end["master_clock"] <= deadline["scheduled_master_clock"] else MISS))


def evaluate_pair(spec, reports, reference=None):
    """Pure fail-closed predicate over reports and a source-generated spec."""
    conditions = {}
    details = {}
    try:
        a, b, again = reports
        jobs = [r["work_probes"]["jobs"] for r in reports]
        conditions["baseline_repeatable"] = a == again
        conditions["observers_complete_exactly_one_job"] = all(observer_valid(r) for r in reports)
        conditions["exclusive_cycle_accounting_valid"] = all(accounting_valid(r) for r in reports)
        conditions["exact_source_expected_result_sequence"] = all(
            [job["result_sha256"] for job in run] == [spec["expected_result_sha256"]]
            for run in jobs)
        conditions["same_source_rom_and_recipe"] = all(
            r["rom"]["sha256"] == spec["rom_sha256"] and r["rom"]["chip"] == "none" and
            r["work_probes"]["recipe_sha256"] == spec["recipe_sha256"] and
            r["work_probes"]["effective_config"] == a["work_probes"]["effective_config"] and
            r["work_probes"]["effective_config"]["loaded_rom_sha256"] == spec["rom_sha256"] and
            r["work_probes"]["rom_identity_matches"] for r in reports)
        conditions["single_reports_remain_noncausal_unvalidated"] = all(
            r["interpretation"]["causal_bottleneck"] == r["interpretation"]["sa1_potential"] ==
            r["work_probes"]["causal_bottleneck"] == r["work_probes"]["sa1_potential"] == "unknown" and
            r["work_probes"]["probe_semantics"] == r["work_probes"]["configured_deadline_semantics"] == "unvalidated"
            for r in reports)
        normalized_settings = [{k: v for k, v in r["settings"].items()
                                if k != "cpu_overclock_divisor"} for r in reports]
        conditions["only_cpu_divisor_setting_differs"] = (
            normalized_settings[0] == normalized_settings[1] == normalized_settings[2] and
            [r["settings"]["cpu_overclock_divisor"] for r in reports] == [1, 2, 1] and
            a["settings"]["core"] == "fast" and a["settings"]["region"] == "ntsc" and
            a["settings"]["master_clock_hz"] == 21477272 and
            a["settings"]["nominal_full_frame_master_cycles"] == 262 * 1364 and
            a["settings"]["rendering"] == "enabled" and
            not any(a["settings"][key] for key in ("patch_requested", "auto_patch_requested",
                                                  "auto_fastrom_requested", "auto_fastrom_enabled")))
        conditions["source_backed_cpu_only_model_declared"] = all(
            r["source"]["phase2a_base_sha"] == SOURCE_BASE and
            r["source"]["collector_revision"] == "cpu-only-counterfactual-phase2b-experimental-uncommitted" and
            r["cpu_timing_experiment"]["source_base_sha"] == SOURCE_BASE and
            r["cpu_timing_experiment"]["requested"] and
            r["cpu_timing_experiment"]["model"] == MODEL and
            r["cpu_timing_experiment"]["speed_multiplier"] == speed and
            r["cpu_timing_experiment"]["initial_divisor_remainder"] == 0 and
            r["cpu_timing_experiment"]["cpu_memory_access_waits_scaled"] == (speed == 2) and
            not any(r["cpu_timing_experiment"][key] for key in (
                "gdma_hdma_bus_access_timing_scaled", "gdma_hdma_fixed_costs_scaled",
                "nominal_ppu_apu_scheduler_timing_scaled", "cartridge_chip_timing_scaled"))
            for r, speed in zip(reports, [1, 2, 1]))
        conditions["same_bounded_power_on_no_input_capture"] = all(
            r["movie"] is None and r["initial_state"]["source"] == "power_on" and
            not r["initial_state"]["explicit_state_requested"] and
            not r["initial_state"]["explicit_srm_requested"] and
            all(r["initial_state"][key] == 0 for key in ("emulated_frame_index", "scanline")) and
            r["initial_state"]["master_clock"] == 16 and
            r["capture"]["skip_frames_requested"] == 0 and
            r["capture"]["sample_frame_cap"] == r["capture"]["sampled_intervals"] ==
            r["capture"]["run_frames_completed"] == len(r["frames"]) == FRAME_COUNT and
            r["capture"]["frame_cap_explicit"] and r["capture"]["sample_frame_cap_reached"] and
            [frame["emulated_frame_index"] for frame in r["frames"]] == list(range(FRAME_COUNT)) and
            r["capture"]["sample_first_emulated_frame"] == 0 and
            r["capture"]["sample_last_emulated_frame"] == FRAME_COUNT - 1 and
            r["capture"]["stop_reason"] == "requested_frame_cap" and
            r["summary"]["input_poll_proxy"]["input_poll_reads"] == 0 for r in reports)
        conditions["nominal_ppu_job_deadline_unchanged"] = all(
            len(run) == 1 and run[0]["configured_next_vblank_deadline"]["scheduled_master_clock"] == 225 * 1364 + 16 and
            run[0]["configured_next_vblank_deadline"]["frame"] == 0 for run in jobs)
        conditions["fixed_full_capture_gdma_unchanged"] = all(
            r["summary"]["measured"]["gdma_master_cycles"] == spec["expected_gdma_master_cycles"]
            for r in reports)
        hdma_totals = [r["summary"]["measured"]["hdma_master_cycles"] for r in reports]
        conditions["fixed_full_capture_hdma_unchanged"] = (
            hdma_totals[0] == hdma_totals[1] == hdma_totals[2] and
            (hdma_totals[0] > 0 if spec["hdma_control"] else hdma_totals[0] == 0))
        expected_cpu = spec["expected_cpu_job_master_cycles_1x"]
        conditions["source_expected_cpu_instruction_timing"] = expected_cpu is None or all(
            len(run) == 1 and run[0]["measured_deltas"]["cpu_master_cycles"] == expected_cpu // speed and
            run[0]["measured_deltas"]["gdma_master_cycles"] == run[0]["measured_deltas"]["hdma_master_cycles"] == 0
            for run, speed in zip(jobs, [1, 2, 1]))
        # The reference is an optional separate regression, not a substitute
        # for A/B/A. When supplied, any difference makes the response unknown.
        conditions["reference_source_is_phase2a_if_requested"] = (
            reference is None or
            (reference["source"]["collector_revision"] == REFERENCE_COLLECTOR and
             reference["source"]["phase1_base_sha"] == REFERENCE_PHASE1_BASE))
        conditions["unmodified_phase2a_reference_matches_if_requested"] = (
            reference is None or selected_reference(a) == selected_reference(reference))
        conditions["report_shape_valid"] = True
        if not all(conditions.values()):
            response = "unknown"
            reasons = [key for key, passed in conditions.items() if not passed]
        else:
            aj, bj = jobs[0][0], jobs[1][0]
            budget = aj["configured_next_vblank_deadline"]["scheduled_master_clock"] - aj["start"]["master_clock"]
            maximum_budget = aj["configured_next_vblank_deadline"]["scheduled_master_clock"] - a["initial_state"]["master_clock"]
            details = {
                "baseline_configured_job_budget_master_cycles": budget,
                "baseline_missed_configured_deadline": aj["completion_vs_configured_deadline"] == MISS,
                "modified_met_configured_deadline": bj["completion_vs_configured_deadline"] == HIT,
                "fixed_gdma_alone_exceeds_baseline_budget": aj["measured_deltas"]["gdma_master_cycles"] > budget,
                "maximum_budget_from_power_on_master_cycles": maximum_budget,
                "fixed_gdma_alone_exceeds_maximum_budget": aj["measured_deltas"]["gdma_master_cycles"] > maximum_budget,
                "job_elapsed_master_cycles_A_B_A": [run[0]["measured_deltas"]["elapsed_master_cycles"] for run in jobs],
                "full_capture_hdma_master_cycles_A_B_A": hdma_totals,
            }
            if (spec["mechanism"] == "cpu_long" and details["baseline_missed_configured_deadline"] and
                    details["modified_met_configured_deadline"] and
                    bj["measured_deltas"]["cpu_master_cycles"] < aj["measured_deltas"]["cpu_master_cycles"]):
                response = "high"
                reasons = ["Source-generated 8000-iteration CPU work missed the configured nominal deadline at 1x and met it at 2x with the exact same expected result and completed-job sequence."]
            elif (spec["mechanism"] == "fixed_gdma" and details["baseline_missed_configured_deadline"] and
                    bj["completion_vs_configured_deadline"] == MISS and
                    details["fixed_gdma_alone_exceeds_baseline_budget"] and
                    details["fixed_gdma_alone_exceeds_maximum_budget"] and
                    aj["measured_deltas"]["gdma_master_cycles"] == bj["measured_deltas"]["gdma_master_cycles"] == spec["expected_gdma_master_cycles"]):
                response = "low"
                reasons = ["The unchanged fixed GDMA transfer alone exceeds the configured job budget; reducing CPU-owned timing cannot remove this fixture's deadline miss."]
            else:
                response = "unknown"
                reasons = ["No qualifying source-backed miss-to-hit CPU result or fixed-GDMA lower bound. An unchanged intentional wait is not evidence of low CPU causality."]
    except (KeyError, TypeError, ValueError, IndexError, AttributeError):
        conditions["report_shape_valid"] = False
        response = "unknown"
        reasons = ["Missing, malformed or incomplete observations cannot support a response classification."]
    return {"mechanism_limited_cpu_timing_response": response,
            "sa1_potential": "unknown", "conditions": conditions,
            "reasons": reasons, "observations": details,
            "scope": "Fixture-specific evidence under the declared timing model; not arbitrary-game semantics, hardware behavior, a confidence estimate, or an SA-1 claim."}


def negative_predicate_tests(spec, reports, reference):
    """No subprocesses: mutate copies of a known-good CPU-long witness."""
    assert evaluate_pair(spec, reports, reference)["mechanism_limited_cpu_timing_response"] == "high"
    cases = {}
    def check(name, mutate):
        altered = copy.deepcopy(reports)
        mutate(altered[1])
        result = evaluate_pair(spec, altered, reference)
        assert result["mechanism_limited_cpu_timing_response"] == "unknown", name
        assert result["sa1_potential"] == "unknown"
        cases[name] = result
    check("changed_result", lambda r: r["work_probes"]["jobs"][0].update(result_sha256="0" * 64))
    check("missing_jobs", lambda r: r["work_probes"].update(jobs=[], record_count=0, completed_jobs=0))
    check("incomplete_observer", lambda r: r["work_probes"].update(failure="record_limit"))
    check("incomplete_job", lambda r: r["work_probes"]["jobs"][0].update(end=None, measured_deltas=None))
    check("changed_gdma", lambda r: r["summary"]["measured"].update(gdma_master_cycles=8))
    check("changed_hdma", lambda r: r["summary"]["measured"].update(hdma_master_cycles=8))
    check("changed_nominal_ppu_timing", lambda r: r["settings"].update(nominal_full_frame_master_cycles=1))
    check("changed_rom", lambda r: r["rom"].update(sha256="0" * 64))
    check("model_not_cpu_only", lambda r: r["cpu_timing_experiment"].update(gdma_hdma_bus_access_timing_scaled=True))
    check("wrong_cpu_scale", lambda r: r["work_probes"]["jobs"][0]["measured_deltas"].update(cpu_master_cycles=1))
    check("malformed_settings", lambda r: r.update(settings=[]))
    check("missing_probe_object", lambda r: r.update(work_probes=None))
    altered = copy.deepcopy(reports)
    altered[2]["work_probes"]["jobs"][0]["result_sha256"] = "0" * 64
    result = evaluate_pair(spec, altered, reference)
    assert result["mechanism_limited_cpu_timing_response"] == "unknown"
    cases["nonrepeatable_baseline"] = result
    wrong_reference = copy.deepcopy(reference if reference is not None else reports[0])
    wrong_reference["source"]["collector_revision"] = "not-the-prior-phase2a-collector"
    result = evaluate_pair(spec, reports, wrong_reference)
    assert result["mechanism_limited_cpu_timing_response"] == "unknown"
    assert not result["conditions"]["reference_source_is_phase2a_if_requested"]
    cases["wrong_reference_source_label"] = result
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("headless", type=Path)
    parser.add_argument("--reference-headless", type=Path,
                        help="Prior unmodified phase2A binary for exact 1x observation regression")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    binary = args.headless.resolve()
    reference_binary = args.reference_headless.resolve() if args.reference_headless else None
    witnesses, negative_tests, cli_cases = [], {}, []
    source_root = Path(__file__).resolve().parents[1]
    sources = ("tools/check_cpu_counterfactual.py", "tools/check_work_probes.py",
               "src/frontends/headless/cli/args.zig", "src/frontends/headless/cli/report.zig",
               "src/frontends/headless/main.zig", "src/core/memory/bus.zig",
               "src/core/memory/dma.zig", "src/core/console.zig", "src/core/work_probe.zig")
    source_hashes = {name: sha256((source_root / name).read_bytes()) for name in sources}
    with tempfile.TemporaryDirectory(prefix="yamabuki-cpu-controls-") as temp:
        root = Path(temp)
        def invoke(executable, image, flags, expected_exit=0, diagnostic=None):
            p = subprocess.run([str(executable), str(image), *flags], capture_output=True,
                               text=True, timeout=20)
            assert p.returncode == expected_exit, (p.returncode, p.stderr)
            if expected_exit:
                assert not p.stdout.strip(), "Failed capture emitted evidence"
                if diagnostic:
                    assert diagnostic in p.stderr, (diagnostic, p.stderr)
                return None
            report = json.loads(p.stdout)
            assert str(root) not in p.stdout and str(binary) not in p.stdout, "Local paths leaked"
            return report

        fixtures = [("cpu-short", "cpu_short", cpu_job(1000), 0, False, "unknown"),
                    ("cpu-long", "cpu_long", cpu_job(8000), 0, False, "high"),
                    ("intentional-two-vblank-wait", "intentional_wait", intentional_wait(), 0, False, "unknown"),
                    ("dma-64k", "fixed_gdma", dma_job(), 524304, False, "low"),
                    ("hdma-plus-cpu", "hdma_control", hdma_cpu_job(), 0, True, "unknown")]
        for name, mechanism, (code, value), gdma, hdma, expected in fixtures:
            rom = code.image()
            image = root / f"{name}.sfc"
            image.write_bytes(rom)
            recipe = {"schema_version": 1, "start_pc": code.pc("start"), "end_pc": code.pc("end"),
                      "result_wram_offset": "0000", "result_bytes": 1, "max_jobs": 8,
                      "loaded_rom_sha256": sha256(rom)}
            recipe_bytes = json.dumps(recipe, sort_keys=True).encode()
            config = root / f"{name}.json"
            config.write_bytes(recipe_bytes)
            spec = {"fixture": name, "mechanism": mechanism, "rom_sha256": sha256(rom),
                    "recipe": recipe, "recipe_sha256": sha256(recipe_bytes),
                    "source_backed_expected_result_bytes_hex": bytes([value]).hex(),
                    "expected_result_sha256": sha256(bytes([value])), "expected_completed_jobs": 1,
                    "expected_cpu_job_master_cycles_1x": cpu_job_master_cycles(1000) if mechanism == "cpu_short" else cpu_job_master_cycles(8000) if mechanism == "cpu_long" else None,
                    "expected_gdma_master_cycles": gdma, "hdma_control": hdma}
            flags = ["--bottleneck-report", "--work-probe", str(config),
                     "--skip", "0", "--frames", str(FRAME_COUNT)]
            reports = [invoke(binary, image, flags + ["--experimental-cpu-speed", str(speed)])
                       for speed in (1, 2, 1)]
            reference = invoke(reference_binary, image, flags) if reference_binary else None
            result = evaluate_pair(spec, reports, reference)
            assert all(result["conditions"].values()), (name, result)
            assert result["mechanism_limited_cpu_timing_response"] == expected, (name, result)
            witnesses.append({**spec, "run_order": ["A1", "B2", "A1-repeat"],
                              "raw_reports": reports, "reference_phase2a_report": reference,
                              "comparison": result})
            if mechanism == "cpu_long":
                negative_tests = negative_predicate_tests(spec, reports, reference)

        # Invalid options use a nonexistent ROM and recipe: usage rejection must
        # happen before those files are read, even with the mode flag at the end.
        missing = root / "must-not-be-read.sfc"
        base = ["--bottleneck-report", "--work-probe", str(root / "must-not-be-read.json"),
                "--skip", "0", "--frames", "4"]
        cases = [
            ("missing_report", ["--work-probe", "missing", "--skip", "0", "--frames", "4", "--experimental-cpu-speed", "2"], "requires --bottleneck-report"),
            ("missing_probe", ["--bottleneck-report", "--skip", "0", "--frames", "4", "--experimental-cpu-speed", "2"], "requires --bottleneck-report"),
            ("missing_frames", base[:-2] + ["--experimental-cpu-speed", "2"], "explicit --frames"),
            ("implicit_skip", base[:3] + ["--frames", "4", "--experimental-cpu-speed", "2"], "explicit --frames"),
            ("nonzero_skip", base + ["--skip", "1", "--experimental-cpu-speed", "2"], "explicit --frames"),
        ]
        for value in ("0", "3", "01", "256"):
            cases.append((f"invalid_speed_{value}", base + ["--experimental-cpu-speed", value], "exactly 1 or 2"))
        cases.append(("duplicate_speed", base + ["--experimental-cpu-speed", "1", "--experimental-cpu-speed", "2"], "once"))
        for value in ("0", "121"):
            cases.append((f"frames_{value}", base[:-1] + [value, "--experimental-cpu-speed", "2"], "explicit --frames"))
        for flag, values in [("--movie", ["missing"]), ("--state", ["missing"]),
                             ("--srm", ["missing"]), ("--patch", ["missing"]),
                             ("--auto-patch", []), ("--auto-fastrom", []),
                             ("--accurate", []), ("--region", ["pal"]),
                             ("--region", ["ntsc"]),
                             ("--ref-overclock", ["2"]), ("--conv-overclock", ["2"]),
                             ("--usage-map", ["missing"]), ("--hdma-disable", ["1"]),
                             ("--code-map", ["missing"]), ("--wg-split-shared", ["missing"]),
                             ("--unknown-knob", [])]:
            cases.append((flag[2:], [flag, *values, *base, "--experimental-cpu-speed", "2"], "unsupported"))
        for name, flags, diagnostic in cases:
            invoke(binary, missing, flags, expected_exit=2, diagnostic=diagnostic)
            cli_cases.append({"case": name, "usage_rejected_before_input_read": True})
        chip_rom = bytearray(cpu_job(1000)[0].image())
        chip_rom[0x7FD6] = 0x35
        chip_image = root / "enhancement-chip.sfc"
        chip_image.write_bytes(chip_rom)
        invoke(binary, chip_image, base + ["--experimental-cpu-speed", "2"],
               expected_exit=2, diagnostic="plain cartridges only")
        cli_cases.append({"case": "enhancement_chip", "rejected_before_recipe_read": True})

        apu_code = Code()
        for address, value in [(0x4300, 0), (0x4301, 0x40), (0x4302, 0),
                               (0x4303, 0), (0x4304, 0x7E), (0x4305, 1), (0x4306, 0)]:
            apu_code.store(address, value)
        apu_code.label("start")
        apu_code.store(0x420B, 1)
        apu_code.label("end")
        apu_code.emit(0xDB)
        apu_rom = apu_code.image()
        apu_image = root / "unsupported-apu-dma.sfc"
        apu_image.write_bytes(apu_rom)
        apu_recipe = {"schema_version": 1, "start_pc": apu_code.pc("start"), "end_pc": apu_code.pc("end"),
                      "result_wram_offset": "0000", "result_bytes": 1, "max_jobs": 8,
                      "loaded_rom_sha256": sha256(apu_rom)}
        apu_config = root / "unsupported-apu-dma.json"
        apu_config.write_text(json.dumps(apu_recipe, sort_keys=True))
        for speed in (1, 2):
            invoke(binary, apu_image, ["--bottleneck-report", "--work-probe", str(apu_config),
                                      "--skip", "0", "--frames", "4", "--experimental-cpu-speed", str(speed)],
                   expected_exit=2, diagnostic="unsupported APU-port DMA/HDMA")
            cli_cases.append({"case": f"unsupported_apu_dma_{speed}x", "rejected_without_evidence_json": True,
                              "rom_sha256": sha256(apu_rom), "recipe": apu_recipe})

    output = {"schema": "yamabuki.cpu-timing-counterfactual-fixtures", "schema_version": 1,
              "source_base_sha": SOURCE_BASE, "source_sha256": source_hashes,
              "headless_binary_sha256": sha256(binary.read_bytes()),
              "reference_headless_binary_sha256": sha256(reference_binary.read_bytes()) if reference_binary else None,
              "reference_regression": "verified" if reference_binary else "not_requested",
              "reference_compared_fields": list(REFERENCE_KEYS),
              "reference_required_source": {"collector_revision": REFERENCE_COLLECTOR,
                                             "phase1_base_sha": REFERENCE_PHASE1_BASE},
              "model": MODEL, "sa1_potential": "unknown",
              "scope": "Source-generated fixtures only, no commercial inputs; CPU memory-access waits are scaled. Fixed DMA costs, DMA-owned intermediate bus/MMIO access timing and nominal scheduler timing are not scaled.",
              "limitations": ["Configured PCs, result ranges and deadlines remain unvalidated for arbitrary games.",
                              "Equal sampled results and job counts do not prove full behavioral equivalence.",
                              "Scheduled PPU deadlines are compared; instruction/DMA overshoot may change observed dispatch clocks.",
                              "HDMA is compared over the fixed full capture, not across different-length job windows.",
                              "DMA/HDMA to APU ports is rejected because inherited APU clock-rewind behavior is not validated by this intervention.",
                              "Bus/DMA unit tests separately establish intermediate DMA/MMIO timing ownership; these end-to-end reports alone cannot see every access."],
              "fixtures": witnesses, "negative_predicate_tests": negative_tests,
              "cli_rejections": cli_cases}
    rendered = json.dumps(output, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered)
        print(f"PASS: {len(witnesses)} source-backed A/B/A fixtures, {len(negative_tests)} pure negative predicates, {len(cli_cases)} CLI rejections; SA-1 remains unknown.")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
