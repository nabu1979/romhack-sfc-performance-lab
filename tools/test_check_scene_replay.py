"""Synthetic stdlib tests only: never start an emulator or read a ROM."""
import copy
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

import check_scene_replay as check


def recipe(**changes):
    obj = dict(schema_version=1, rom_sha256="a" * 64, accuracy="fast",
               region="ntsc", frames=2, inputs=[[0, 0], [128, 0]])
    obj.update(changes)
    return obj


def state():
    size = check.STATE_PAYLOAD_SIZE
    blob = bytearray(16 + size + 0x40000 + 4)
    struct.pack_into("<4sII", blob, 0, b"YMBK", 10, size)
    blob[13:16] = check.STATE_FINGERPRINT
    struct.pack_into("<QBI", blob, 16 + 0x20000, 1000, 1, 0)
    struct.pack_into("<Q", blob, 16 + size - 8, 2)
    struct.pack_into("<I", blob, len(blob) - 4, 123)
    return blob


def ppu():
    return ("bg_mode=0 force_blank=false brightness=0 main_screen(TM)=0x00 sub_screen(TS)=0x00\n" +
            "".join(f"bg{i}: on_main=false map_base=0x0000 map_size=0 char_base=0x0000 tile16=false hofs=0 vofs=0 tilemap_nonzero=0/1024\n" for i in range(1, 5)) +
            "hdmaen=0x00\n" +
            "cgwsel=0x00 cgadsub=0x00 fixed_color=0x0000 setini=0x00\n" +
            "vram_nonzero=0/32768\ncgram_full=" + "0" * 1024 + "\n" +
            "cgram_sum=00000000 bg1pal=0000,0000,0000,0000 bg2pal=0000,0000\n" +
            "mosaic=0x00 w12sel=0x00 w34sel=0x00 wobjsel=0x00 wh0=0 wh1=0 wh2=0 wh3=0 wbglog=0x00 tmw=0x00 tsw=0x00\n")


def outputs(directory, verified=False):
    pixel = b"\xff\xff"
    pcm = struct.pack("<hhhh", -32768, 32767, 0, 123)
    fh, ah = check.fnv(pixel), check.fnv(pcm)
    wav = (b"RIFF" + struct.pack("<I", 36 + len(pcm)) + b"WAVEfmt " +
           struct.pack("<IHHIIHH", 16, 1, 2, 32000, 128000, 4, 16) +
           b"data" + struct.pack("<I", len(pcm)) + pcm)
    files = {"endpoint.state": state(), "frames.u64le": struct.pack("<QQ", fh, fh),
             "frame.ppm": b"P6\n1 1\n255\n\xff\xff\xff", "audio.wav": wav,
             "ram.bin": bytes(check.RAM_SIZE), "vram_oam.bin": bytes(0x10220),
             "ppu.txt": ppu().encode()}
    marker = ("movie: sync verified — 2 frames replayed, end hashes match" if verified else
              "movie: 2 frames replayed (no end hashes recorded — sync unverified)")
    files["stdout.log"] = (f"{marker}\nprivate-rom.sfc: 2 frames, 1x1, hash={fh:016x}, audio={ah:016x} (peak 32768)\n").encode()
    for name, data in files.items():
        (directory / name).write_bytes(data)


class CheckerTests(unittest.TestCase):
    def parse(self, obj):
        return check.parse_recipe(json.dumps(obj).encode())

    def test_recipe_modes(self):
        self.assertEqual(self.parse(recipe())[1], [[0, 0], [128, 0]])
        obj = recipe(frames=3)
        del obj["inputs"]
        obj["holds"] = [dict(start=1, end=2, port0=65535, port1=1)]
        self.assertEqual(self.parse(obj)[1], [[0, 0], [65535, 1], [0, 0]])

    def test_invalid_recipes(self):
        bad = [recipe(frames=0), recipe(frames=121), recipe(frames=True),
               recipe(schema_version=True), recipe(frames=2.0), recipe(accuracy="accurate"),
               recipe(region="auto"), recipe(rom_sha256="A" * 64), recipe(unknown=1),
               recipe(inputs=[[0, 0]]), recipe(inputs=[[0, False], [0, 0]]),
               recipe(inputs=[[65536, 0], [0, 0]]), recipe(inputs=[[-1, 0], [0, 0]]),
               recipe(holds=[]), recipe(anchor_sha256=None)]
        for obj in bad:
            with self.subTest(obj=obj), self.assertRaises(check.CheckError):
                self.parse(obj)

    def test_duplicate_and_nonfinite_json(self):
        for data in (b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":Infinity}', b'{'):
            with self.subTest(data=data), self.assertRaises(check.CheckError):
                check.parse_recipe(data)

    def test_overlapping_or_unbounded_holds(self):
        for holds in ([dict(start=0, end=2, port0=0, port1=0), dict(start=1, end=2, port0=0, port1=0)],
                      [dict(start=1, end=1, port0=0, port1=0)],
                      [dict(start=0, end=3, port0=0, port1=0)]):
            obj = recipe()
            del obj["inputs"]
            obj["holds"] = holds
            with self.assertRaises(check.CheckError):
                self.parse(obj)

    def test_exact_ymv_headers_and_anchor_position(self):
        obj, masks = self.parse(recipe())
        v1 = check.encode_movie(obj, masks, 123)
        self.assertEqual(len(v1), 40)
        self.assertEqual(struct.unpack("<4sHBBIIQQ", v1[:32]), (b"YMV1", 1, 0, 0, 123, 2, 0, 0))
        v2 = check.encode_movie(obj, masks, 123, b"anchor", (5, 6))
        self.assertEqual(v2[4:6], b"\x02\x00")
        self.assertEqual(struct.unpack("<QQI", v2[16:36]), (5, 6, 6))
        self.assertEqual(v2[36:42], b"anchor")
        self.assertEqual(v2[42:], v1[32:])

    def test_state_validation(self):
        self.assertEqual(check.validate_state(state(), "ntsc", 123)["machine_frame"], 2)
        for offset, value in ((13, 0), (12, 1), (16 + 0x20000 + 8, 2),
                              (16 + 0x20000 + 9, 1),
                              (16 + check.STATE_PAYLOAD_SIZE - 21, 1),
                              (16 + check.STATE_PAYLOAD_SIZE - 20, 1)):
            blob = state()
            blob[offset] = value
            with self.subTest(offset=offset), self.assertRaises(check.CheckError):
                check.validate_state(blob, "ntsc", 123)
        for blob in (state()[:-1], state() + b"\x00"):
            with self.assertRaises(check.CheckError):
                check.validate_state(blob, "ntsc", 123)
        with self.assertRaises(check.CheckError):
            check.validate_state(state(), "ntsc", 124)

    def test_ppu_truncation_and_missing_hdma(self):
        check.validate_ppu(ppu())
        check.validate_ppu(ppu().replace("hdmaen=0x00\n", "hdmaen=0x01\n  hdma0: src=7e1234 bank=7e  <-- ABANDONED MEMORY\n    control=0x01 b_addr=0x02 indirect_bank=03 indirect_addr=1234 line_counter=1\n"))
        for value in (ppu()[:-1], ppu().replace("hdmaen=0x00", "hdmaen=0x01"),
                      ppu().replace("cgram_sum=00000000", "cgram_sum=0")):
            with self.assertRaises(check.CheckError):
                check.validate_ppu(value)

    def test_collect_and_bytewise_comparison(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            outputs(directory)
            first = check.collect(directory, recipe(), 123, False)
            outputs(directory, verified=True)
            second = check.collect(directory, recipe(), 123, True)
            check.compare_runs(first, second)
            changed = copy.deepcopy(second)
            changed[1]["ram.bin"] = b"x" + changed[1]["ram.bin"][1:]
            with self.assertRaisesRegex(check.CheckError, "bytes_differ"):
                check.compare_runs(first, changed)

    def test_truncated_or_missing_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            for name in check.ARTIFACTS:
                outputs(directory)
                (directory / name).write_bytes((directory / name).read_bytes()[:-1])
                with self.subTest(name=name), self.assertRaises(check.CheckError):
                    check.collect(directory, recipe(), 123, False)
            outputs(directory)
            (directory / "frames.u64le").unlink()
            with self.assertRaises(OSError):
                check.collect(directory, recipe(), 123, False)

    def test_missing_verification_or_wrong_audio(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            outputs(directory)
            with self.assertRaisesRegex(check.CheckError, "verification"):
                check.collect(directory, recipe(), 123, True)
            blob = bytearray((directory / "audio.wav").read_bytes())
            blob[-1] ^= 1
            (directory / "audio.wav").write_bytes(blob)
            with self.assertRaisesRegex(check.CheckError, "audio_hash"):
                check.collect(directory, recipe(), 123, False)

    def test_existing_output_is_never_reused(self):
        with tempfile.TemporaryDirectory() as tmp:
            sentinel = Path(tmp) / "result.json"
            sentinel.write_text("preserve")
            with patch.object(check, "execute", side_effect=AssertionError("must not run")), patch("builtins.print"):
                status = check.main(["--headless", "unused", "--rom", "unused", "--recipe", "unused", "--output-dir", tmp])
            self.assertEqual(status, 1)
            self.assertEqual(sentinel.read_text(), "preserve")

    def test_process_failure_and_timeout_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(check.subprocess, "Popen") as spawn, patch.object(check.os, "killpg") as kill:
            process = spawn.return_value
            process.pid = 12345
            process.wait.return_value = 2
            with self.assertRaisesRegex(check.CheckError, "nonzero_exit"):
                check.run_headless(Path("unused"), Path("unused"), Path("unused"), Path(tmp) / "one", recipe(), 0)
            process.wait.side_effect = [check.subprocess.TimeoutExpired("unused", 90), 0]
            with self.assertRaisesRegex(check.CheckError, "wall_timeout"):
                check.run_headless(Path("unused"), Path("unused"), Path("unused"), Path(tmp) / "two", recipe(), 0)
            kill.assert_called_once_with(12345, check.signal.SIGKILL)


if __name__ == "__main__":
    unittest.main()
