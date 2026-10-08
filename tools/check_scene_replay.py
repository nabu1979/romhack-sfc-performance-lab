#!/usr/bin/env python3
"""Bounded, private, same-build normal-timing scene replay (Linux, stdlib only).

Recipe (unknown/duplicate keys and booleans-as-integers are rejected):
  {"schema_version":1,"rom_sha256":"<SHA256 OF EXACT FILE>",
   "accuracy":"fast","region":"ntsc","frames":2,"inputs":[[0,0],[0,0]]}
Instead of inputs, use holds=[{"start":0,"end":2,"port0":128,"port1":0}].
Holds are sorted, disjoint, zero-based half-open intervals; gaps are neutral.
An anchor requires anchor_sha256 and --anchor. Versions 9/10 are supported.
No battery-save sidecar, extra emulator flags, patch, poke, or speed override.

Example: python3 check_scene_replay.py --headless BUILD/yamabuki-headless
  --rom PRIVATE/game.sfc --recipe recipe.json --output-dir PRIVATE/fresh-run
--source-root defaults to the nearest binary ancestor containing src/.

The output directory MUST NOT EXIST. Everything in it is private except the
path-free result.json, which contains only identities/configuration/results.
Nothing is uploaded. Two processes run sequentially, each pinned to one CPU,
nice +10, 90-second wall/CPU ceiling, 2 GiB address-space ceiling. Successful
replay means reproducibility of this configured scene only; semantics and
CPU/SA-1 causation remain unknown. Headless is not wall-clock paced: 'normal'
means unmodified emulated CPU timing, not host execution speed.
"""

import argparse
import binascii
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import stat
import struct
import subprocess
import sys
import time
import uuid


LIMITS = {"wall_seconds_per_run": 90, "cpu_seconds_per_run": 90,
          "address_space_bytes_per_run": 2 * 1024**3, "cpu_count": 1,
          "nice_increment": 10, "file_size_bytes_per_run": 64 * 1024**2,
          "runs": 2, "parallel_runs": 1}
MAX_ANCHOR = 8 * 1024**2
RAM_SIZE = 0x60C20
STATE_PAYLOAD_SIZE = 406776
STATE_FINGERPRINT = bytes.fromhex("d8a423")
ARTIFACTS = ("endpoint.state", "frames.u64le", "frame.ppm", "audio.wav",
             "ram.bin", "vram_oam.bin", "ppu.txt")
# These hashes bind the parser, format boundaries and state offsets below to
# the inspected implementation. Updating them requires a new source audit.
CONTRACT = {
    'src/core/state.zig': 'cebc08cd86f0607af99d5072347c87d26503d7ebe4bce6eabbd62a3a23e33d85',
    'src/core/serialize.zig': '39474f673dfe6fc6e3292ff0dbd8f0d87019836141eff2257f34e0b029047be6',
    'src/core/console.zig': '530f5308df8d3719a473d82a96cb2919fe0bb3a2ca186dd6f79e1edebcdb763f',
    'src/core/memory/bus.zig': 'f75286403ae3cef029661da90d9f8423871ee4802abf0a21fe684ef45290f4c7',
    'src/core/cart/cartridge.zig': '2559c25feaa59aab503a7f5cd4f08c919821a7d65a45cb458369702dbfbfa17a',
    'src/core/timing.zig': '18b2505b72b0b91556da134dfd5893387eee171a2dc3231e18f712b7edf9fb5a',
    'src/frontends/movie.zig': '59fed13726b7bf8daf53b6eaaecce2acb5170e38d9038b634bd6f7926e2899f1',
    'src/frontends/util.zig': '34b6c7b5459861c4b5f697c9556284411aa2a0628f4231339e9b680cd9cf317c',
    'src/frontends/headless/main.zig': '83c2559aad5a48124b0e7a07b8676025b779eba4aea6b12fbf7a1a1e44b54471',
    'src/frontends/headless/cli/replay.zig': 'c3de43de217901177215b113861cdded766fb44958c1424216a5ce8403ed04d1',
    'src/frontends/headless/cli/dump.zig': '0807d0bc8e8ddee1cc87a21dc085e370f726251bda9ca47784e7f9be0ec0f674',
    'src/frontends/headless/cli/args.zig': 'a8c8b2fdfaaefffd9e76081ad7c8353cfc63984d4eac38b14eb795d89965e796',
}


class CheckError(Exception):
    """Messages contain fixed labels, never caller input or private paths."""


def require(ok, label):
    if not ok:
        raise CheckError(label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def strict_keys(obj, required, optional=()):
    require(type(obj) is dict, "expected_object")
    require(set(required) <= obj.keys() <= set(required) | set(optional), "invalid_keys")


def integer(value, lo, hi):
    require(type(value) is int and lo <= value <= hi, "invalid_integer")
    return value


def digest(value):
    require(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value), "invalid_sha256")
    return value


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate_json_key")
        result[key] = value
    return result


def parse_recipe(data):
    require(len(data) <= 65536, "recipe_too_large")
    try:
        obj = json.loads(data, object_pairs_hook=unique_object,
                         parse_constant=lambda _: (_ for _ in ()).throw(CheckError("nonfinite_json")))
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise CheckError("invalid_recipe_json") from exc
    strict_keys(obj, ("schema_version", "rom_sha256", "accuracy", "region", "frames"),
                ("anchor_sha256", "inputs", "holds"))
    integer(obj["schema_version"], 1, 1)
    digest(obj["rom_sha256"])
    require(obj["accuracy"] == "fast", "fast_core_required_for_raw_dumps")
    require(obj["region"] in ("ntsc", "pal"), "invalid_region")
    frames = integer(obj["frames"], 1, 120)
    if "anchor_sha256" in obj:
        digest(obj["anchor_sha256"])
    require(("inputs" in obj) != ("holds" in obj), "choose_inputs_or_holds")
    masks = [[0, 0] for _ in range(frames)]
    if "inputs" in obj:
        require(type(obj["inputs"]) is list and len(obj["inputs"]) == frames, "input_count_mismatch")
        for i, pair in enumerate(obj["inputs"]):
            require(type(pair) is list and len(pair) == 2, "invalid_input_pair")
            masks[i] = [integer(n, 0, 65535) for n in pair]
    else:
        require(type(obj["holds"]) is list and len(obj["holds"]) <= frames, "invalid_holds")
        prior_end = 0
        for hold in obj["holds"]:
            strict_keys(hold, ("start", "end", "port0", "port1"))
            start = integer(hold["start"], 0, frames - 1)
            end = integer(hold["end"], start + 1, frames)
            require(start >= prior_end, "overlapping_or_unsorted_holds")
            pair = [integer(hold[k], 0, 65535) for k in ("port0", "port1")]
            masks[start:end] = [pair[:] for _ in range(end - start)]
            prior_end = end
    return obj, masks


def read_regular(path, ceiling, expected=None):
    # Bounded read followed by fstat avoids trusting filenames/claimed lengths.
    with open(path, "rb") as handle:
        info = os.fstat(handle.fileno())
        require(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= ceiling, "invalid_file_size_or_type")
        data = handle.read(ceiling + 1)
        require(len(data) == info.st_size, "file_changed_or_truncated")
    if expected is not None:
        require(sha(data) == expected, "input_identity_mismatch")
    return data


def source_manifest(root):
    paths = sorted(set(root.joinpath("src").rglob("*.zig")) |
                   {root / "build.zig", root / "build.zig.zon"})
    require(paths and (root / "src").is_dir(), "source_root_missing")
    manifest = {}
    for path in paths:
        require(not path.is_symlink(), "source_symlink_refused")
        manifest[path.relative_to(root).as_posix()] = sha(read_regular(path, 16 * 1024**2))
    require(all(manifest.get(key) == value for key, value in CONTRACT.items()), "source_contract_mismatch")
    return manifest


def validate_state(blob, region, crc):
    require(len(blob) >= 16 and blob[:4] == b"YMBK", "bad_state_header")
    version, payload_size = struct.unpack_from("<II", blob, 4)
    require(version in (9, 10), "state_requires_rom_crc_version_9_or_10")
    cart_size = 0x20000 if version == 9 else 0x40000
    require(len(blob) == 16 + payload_size + cart_size + 4, "state_length_mismatch")
    require(payload_size == STATE_PAYLOAD_SIZE and blob[13:16] == STATE_FINGERPRINT, "unknown_state_layout")
    require(blob[12] == 0, "state_requires_fast_core")
    require(struct.unpack_from("<I", blob, len(blob) - 4)[0] == crc, "state_rom_crc_mismatch")
    # Source-pinned serialization offsets; no writes or game-address guesses.
    require(blob[16 + 0x20000 + 8] == 1, "anchor_or_endpoint_has_cpu_overclock")
    require(struct.unpack_from("<I", blob, 16 + 0x20000 + 9)[0] == 0, "state_has_overclock_remainder")
    require(blob[16 + payload_size - 21] == (region == "pal"), "state_region_mismatch")
    require(struct.unpack_from("<I", blob, 16 + payload_size - 20)[0] == 0, "state_not_at_frame_boundary")
    return {"version": version, "payload_bytes": payload_size,
            "layout_fingerprint_hex_le": blob[13:16].hex(), "scanline": 0,
            "machine_frame": struct.unpack_from("<Q", blob, 16 + payload_size - 8)[0],
            "master_clock": struct.unpack_from("<Q", blob, 16 + 0x20000)[0]}


def encode_movie(recipe, masks, crc, anchor=b"", end=(0, 0)):
    header = struct.pack("<4sHBBIIQQ", b"YMV1", 2 if anchor else 1, 0,
                         recipe["region"] == "pal", crc, len(masks), *end)
    if anchor:
        header += struct.pack("<I", len(anchor)) + anchor
    return header + b"".join(struct.pack("<HH", *pair) for pair in masks)


def fnv(data):
    value = 0xcbf29ce484222325
    for byte in data:
        value = ((value ^ byte) * 0x100000001b3) & 0xffffffffffffffff
    return value


def validate_ppu(text):
    # The text dump has a variable number of HDMA rows, so a byte-length
    # check alone cannot distinguish a valid dump from a short write.
    hx = r"[0-9a-f]"
    flag = r"(?:true|false)"
    pattern = (rf"bg_mode=\d+ force_blank={flag} brightness=\d+ main_screen\(TM\)=0x{hx}{{2}} sub_screen\(TS\)=0x{hx}{{2}}\n" +
               "".join(rf"bg{i}: on_main={flag} map_base=0x{hx}{{4}} map_size=[0-3] char_base=0x{hx}{{4}} tile16={flag} hofs=\d+ vofs=\d+ tilemap_nonzero=\d+/\d+\n" for i in range(1, 5)) +
               rf"hdmaen=0x({hx}{{2}})\n" +
               rf"(?:  hdma[0-7]: src={hx}{{6}} bank={hx}{{2}}(?:  <-- ABANDONED MEMORY)?\n    control=0x{hx}{{2}} b_addr=0x{hx}{{2}} indirect_bank={hx}{{2}} indirect_addr={hx}{{4}} line_counter=\d+\n)*" +
               rf"cgwsel=0x{hx}{{2}} cgadsub=0x{hx}{{2}} fixed_color=0x{hx}{{4}} setini=0x{hx}{{2}}\n" +
               r"vram_nonzero=\d+/32768\n" +
               rf"cgram_full={hx}{{1024}}\n" +
               rf"cgram_sum={hx}{{8}} bg1pal={hx}{{4}},{hx}{{4}},{hx}{{4}},{hx}{{4}} bg2pal={hx}{{4}},{hx}{{4}}\n" +
               rf"mosaic=0x{hx}{{2}} w12sel=0x{hx}{{2}} w34sel=0x{hx}{{2}} wobjsel=0x{hx}{{2}} wh0=\d+ wh1=\d+ wh2=\d+ wh3=\d+ wbglog=0x{hx}{{2}} tmw=0x{hx}{{2}} tsw=0x{hx}{{2}}\n")
    match = re.fullmatch(pattern, text)
    require(match is not None, "invalid_or_truncated_ppu_dump")
    channels = [int(n) for n in re.findall(r"^  hdma([0-7]):", text, re.M)]
    require(channels == [n for n in range(8) if int(match[1], 16) & (1 << n)], "ppu_hdma_rows_incomplete")


def collect(run_dir, recipe, crc, verified):
    blobs = {name: read_regular(run_dir / name, MAX_ANCHOR) for name in ARTIFACTS}
    log = read_regular(run_dir / "stdout.log", 1024**2).decode("utf-8", errors="strict")
    require("DESYNC" not in log and "error:" not in log, "headless_reported_error")
    matches = re.findall(r"^.*: ([0-9]+) frames, ([0-9]+)x([0-9]+), hash=([0-9a-f]{16}), audio=([0-9a-f]{16}) \(peak ([0-9]+)\)$", log, re.M)
    require(len(matches) == 1, "missing_or_ambiguous_summary")
    n, width, height, framebuffer, audio, peak = matches[0]
    n, width, height, peak = map(int, (n, width, height, peak))
    require(n == recipe["frames"], "executed_frame_count_mismatch")
    require(1 <= width <= 1024 and 1 <= height <= 1024, "invalid_frame_dimensions")
    marker = (f"movie: sync verified — {n} frames replayed, end hashes match" if verified else
              f"movie: {n} frames replayed (no end hashes recorded — sync unverified)")
    require(log.splitlines().count(marker) == 1, "missing_movie_verification")
    state_info = validate_state(blobs["endpoint.state"], recipe["region"], crc)
    require(len(blobs["frames.u64le"]) == n * 8, "frame_hash_stream_length_mismatch")
    stream = struct.unpack("<" + "Q" * n, blobs["frames.u64le"])
    require(stream[-1] == int(framebuffer, 16), "last_frame_hash_mismatch")
    prefix = f"P6\n{width} {height}\n255\n".encode()
    ppm = blobs["frame.ppm"]
    require(ppm.startswith(prefix) and len(ppm) == len(prefix) + width * height * 3, "invalid_or_truncated_ppm")
    rgb = ppm[len(prefix):]
    raw565 = bytearray()
    for i in range(0, len(rgb), 3):
        r, g, b = rgb[i:i + 3]
        r5, g6, b5 = r >> 3, g >> 2, b >> 3
        require((r, g, b) == ((r5 << 3) | (r5 >> 2), (g6 << 2) | (g6 >> 4), (b5 << 3) | (b5 >> 2)), "ppm_not_rgb565_expansion")
        raw565 += struct.pack("<H", (r5 << 11) | (g6 << 5) | b5)
    require(fnv(raw565) == int(framebuffer, 16), "framebuffer_hash_mismatch")
    wav = blobs["audio.wav"]
    require(len(wav) >= 44, "truncated_wav")
    require(wav[:4] == b"RIFF" and wav[8:16] == b"WAVEfmt " and wav[36:40] == b"data", "invalid_wav_header")
    riff_size, fmt_size, fmt, channels, rate, byte_rate, align, bits = struct.unpack_from("<I4x4xIHHIIHH", wav, 4)
    data_size = struct.unpack_from("<I", wav, 40)[0]
    require((riff_size, fmt_size, fmt, channels, rate, byte_rate, align, bits) ==
            (len(wav) - 8, 16, 1, 2, 32000, 128000, 4, 16), "invalid_wav_format")
    require(data_size == len(wav) - 44 and data_size % 4 == 0, "truncated_wav_data")
    require(fnv(wav[44:]) == int(audio, 16), "audio_hash_mismatch")
    samples = struct.unpack("<" + "h" * (data_size // 2), wav[44:])
    require(max((abs(value) for value in samples), default=0) == peak, "audio_peak_mismatch")
    require(len(blobs["ram.bin"]) == RAM_SIZE, "ram_dump_length_mismatch")
    require(len(blobs["vram_oam.bin"]) == 0x10220, "vram_dump_length_mismatch")
    ram = blobs["ram.bin"]
    require(blobs["vram_oam.bin"] == ram[0x40000:0x50000] + ram[0x60A00:0x60C20], "ram_vram_dump_disagree")
    ppu = blobs["ppu.txt"].decode("ascii", errors="strict")
    validate_ppu(ppu)
    cgram = re.findall(r"^cgram_full=([0-9a-f]{1024})$", ppu, re.M)
    require(len(cgram) == 1 and bytes.fromhex(cgram[0]) ==
            b"".join(ram[i:i + 2][::-1] for i in range(0x60800, 0x60A00, 2)), "ppu_cgram_dump_disagree")
    return {"frames": n, "width": width, "height": height, "framebuffer_fnv1a64": framebuffer,
            "audio_fnv1a64": audio, "audio_stereo_frames": data_size // 4, "audio_peak": peak,
            "frame_hashes_fnv1a64": [f"{h:016x}" for h in stream], "state": state_info,
            "artifacts": {key: {"bytes": len(value), "sha256": sha(value)} for key, value in blobs.items()}}, blobs


def compare_runs(first, second):
    require(first[0] == second[0], "run_metadata_or_hashes_differ")
    require(first[1].keys() == second[1].keys() and
            all(first[1][key] == second[1][key] for key in first[1]), "run_artifact_bytes_differ")


def run_headless(binary, rom, movie, run_dir, recipe, cpu):
    run_dir.mkdir(mode=0o700)
    command = [str(binary), str(rom), "--movie", str(movie), "--frames", str(recipe["frames"]),
               "--region", recipe["region"], "--save-state-at", f"{recipe['frames']}=endpoint.state",
               "--hash-stream", "frames.u64le", "--ppm", "frame.ppm", "--wav", "audio.wav",
               "--dump-ram", "ram.bin", "--dump-vram", "vram_oam.bin", "--dump-ppu", "ppu.txt"]

    def controls():
        os.sched_setaffinity(0, {cpu})
        require(os.sched_getaffinity(0) == {cpu}, "affinity_not_applied")
        require(os.nice(10) >= 10, "nice_not_applied")
        for key, bound in ((resource.RLIMIT_AS, LIMITS["address_space_bytes_per_run"]),
                           (resource.RLIMIT_CPU, 90), (resource.RLIMIT_FSIZE, 64 * 1024**2),
                           (resource.RLIMIT_CORE, 0)):
            resource.setrlimit(key, (bound, bound))
            require(resource.getrlimit(key) == (bound, bound), "resource_limit_not_applied")

    start = time.monotonic()
    with (run_dir / "stdout.log").open("xb") as out, (run_dir / "stderr.log").open("xb") as err:
        process = subprocess.Popen(command, cwd=run_dir, stdin=subprocess.DEVNULL,
                                   stdout=out, stderr=err, close_fds=True,
                                   start_new_session=True, preexec_fn=controls,
                                   env={"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C",
                                        "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"})
        try:
            status = process.wait(timeout=90)
        except BaseException as exc:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
            if isinstance(exc, subprocess.TimeoutExpired):
                raise CheckError("headless_wall_timeout") from exc
            raise
    require(status == 0, "headless_nonzero_exit")
    return {"returncode": status, "wall_milliseconds": round((time.monotonic() - start) * 1000)}


def execute(args, report):
    require(sys.platform.startswith("linux") and sys.byteorder == "little", "linux_little_endian_required")
    binary_path = args.headless.resolve(strict=True)
    source_root = args.source_root
    if source_root is None:
        source_root = next((p for p in binary_path.parents if (p / "src/frontends/movie.zig").is_file()), None)
    require(source_root is not None, "source_root_required")
    manifest = source_manifest(source_root.resolve(strict=True))
    recipe_bytes = read_regular(args.recipe, 65536)
    recipe, masks = parse_recipe(recipe_bytes)
    rom = read_regular(args.rom, 16 * 1024**2 + 512, recipe["rom_sha256"])
    stripped = rom[512:] if len(rom) % 1024 == 512 else rom
    require(len(stripped) > 0, "empty_rom_image")
    crc = binascii.crc32(stripped)
    require((args.anchor is not None) == ("anchor_sha256" in recipe), "anchor_argument_recipe_mismatch")
    anchor = b""
    start_state = {"machine_frame": 0, "master_clock": 0}
    if args.anchor is not None:
        anchor = read_regular(args.anchor, MAX_ANCHOR, recipe["anchor_sha256"])
        start_state = validate_state(anchor, recipe["region"], crc)
    binary = read_regular(binary_path, 512 * 1024**2)
    require(binary[:6] == b"\x7fELF\x02\x01" and os.access(binary_path, os.X_OK), "expected_executable_64bit_little_endian_elf")
    output = args.output_dir.resolve()
    inputs = output / "private-inputs"
    inputs.mkdir(mode=0o700)
    (inputs / "headless").write_bytes(binary)
    (inputs / "headless").chmod(0o500)
    (inputs / "rom.sfc").write_bytes(rom)
    (inputs / "recipe.json").write_bytes(recipe_bytes)
    (inputs / "source-manifest.json").write_bytes(canonical(manifest))
    (inputs / "checker.py").write_bytes(Path(__file__).read_bytes())
    if anchor:
        (inputs / "anchor.state").write_bytes(anchor)
    movie1 = encode_movie(recipe, masks, crc, anchor)
    (inputs / "seed.ymv").write_bytes(movie1)
    cpu = min(os.sched_getaffinity(0))
    report.update({"recipe_sha256": sha(recipe_bytes), "normalized_recipe_sha256": sha(canonical(recipe)),
                   "input_masks_sha256": sha(b"".join(struct.pack("<HH", *p) for p in masks)),
                   "rom_file_sha256": sha(rom), "rom_stripped_sha256": sha(stripped), "rom_crc32": f"{crc:08x}",
                   "rom_file_bytes": len(rom), "anchor_sha256": sha(anchor) if anchor else None,
                   "anchor_bytes": len(anchor), "binary_sha256": sha(binary),
                   "checker_sha256": sha(Path(__file__).read_bytes()),
                   "source_manifest_sha256": sha(canonical(manifest)), "source_file_count": len(manifest),
                   "source_manifest_scope": "build.zig, build.zig.zon, src/**/*.zig",
                   "source_binary_build_link_independently_verified": False,
                   "configuration": {"frames": recipe["frames"], "accuracy": "fast", "region": recipe["region"],
                                     "movie_version": 2 if anchor else 1, "emulated_cpu_speed": 1,
                                     "patches": 0, "pokes": 0, "auto_fastrom": False, "srm_sidecars": 0,
                                     "pinned_cpu": cpu, "parent_nice": os.getpriority(os.PRIO_PROCESS, 0)},
                   "boundaries": {"state": "after final runFrame, before final drainAudio",
                                  "framebuffer": "after final runFrame", "audio": "fresh stream accumulator, drained after every frame",
                                  "raw_dumps": "after final audio drain at plain-headless function exit"},
                   "ppu_dump_format": "text registers and CGRAM hex; raw CGRAM/OAM also in ram.bin",
                   "raw_memory_dump_format": "WRAM, BW-RAM, VRAM, I-RAM, ARAM, CGRAM, OAM",
                   "runtime": {"kernel": os.uname().release, "machine": os.uname().machine,
                               "python": sys.version.split()[0]},
                   "seed_movie_sha256": sha(movie1), "processes": []})
    for path in inputs.iterdir():
        if path.name != "headless":
            path.chmod(0o400)
    report["processes"].append(run_headless(inputs / "headless", inputs / "rom.sfc", inputs / "seed.ymv", output / "run1", recipe, cpu))
    first = collect(output / "run1", recipe, crc, False)
    require(first[0]["state"]["machine_frame"] == start_state["machine_frame"] + recipe["frames"], "endpoint_machine_frame_mismatch")
    require(first[0]["state"]["master_clock"] > start_state["master_clock"], "endpoint_clock_did_not_advance")
    end = tuple(int(first[0][key], 16) for key in ("framebuffer_fnv1a64", "audio_fnv1a64"))
    require(all(end), "zero_end_hash_cannot_enable_strict_movie_verification")
    movie2 = encode_movie(recipe, masks, crc, anchor, end)
    (inputs / "verify.ymv").write_bytes(movie2)
    (inputs / "verify.ymv").chmod(0o400)
    report["verify_movie_sha256"] = sha(movie2)
    report["processes"].append(run_headless(inputs / "headless", inputs / "rom.sfc", inputs / "verify.ymv", output / "run2", recipe, cpu))
    second = collect(output / "run2", recipe, crc, True)
    compare_runs(first, second)
    # Repeat hashes of staged inputs: a successful report never labels mutated
    # files with the identities observed before the two subprocesses.
    for name, expected in (("headless", sha(binary)), ("rom.sfc", sha(rom)),
                           ("seed.ymv", sha(movie1)), ("verify.ymv", sha(movie2))):
        read_regular(inputs / name, 512 * 1024**2, expected)
    require(not list(inputs.glob("*.srm")), "unexpected_battery_save_sidecar")
    report.update({"status": "pass", "comparison": first[0], "bytewise_equal": list(ARTIFACTS),
                   "movie_end_hashes_verified_by_second_process": True,
                   "conclusion": "Only same-build reproducibility for the configured scene.",
                   "scene_semantics": "unknown", "cpu_or_sa1_cause": "unknown"})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for key in ("headless", "rom", "recipe", "output-dir"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--anchor", type=Path)
    parser.add_argument("--source-root", type=Path)
    args = parser.parse_args(argv)
    os.umask(0o077)
    report = {"schema_version": 1, "invocation_id": uuid.uuid4().hex, "status": "fail", "limits": LIMITS}
    created = False
    lock = None
    def interrupted(_signum, _frame):
        raise CheckError("checker_interrupted")

    prior_signals = {sig: signal.signal(sig, interrupted) for sig in (signal.SIGINT, signal.SIGTERM)}
    try:
        # Across checker invocations too: never start a second checker replay
        # while one owned by this UID is active. An existing lock is not stale
        # evidence; flock's kernel ownership disappears when a process exits.
        lock_path = f"/tmp/yamabuki-scene-replay-{os.getuid()}.lock"
        lock = os.open(lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        args.output_dir.mkdir(mode=0o700, parents=False, exist_ok=False)
        created = True
        execute(args, report)
    except (CheckError, OSError, ValueError, UnicodeError, subprocess.SubprocessError) as exc:
        report["error"] = str(exc) if isinstance(exc, CheckError) else type(exc).__name__
    finally:
        if created:
            (args.output_dir / "result.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        if lock is not None:
            os.close(lock)
        for sig, prior in prior_signals.items():
            signal.signal(sig, prior)
    print(json.dumps(report, sort_keys=True))
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
