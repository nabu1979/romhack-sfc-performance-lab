#!/usr/bin/env python3
"""Exhaustive numeric contract only; no hardware, emulator, ROM or timing.

Zero-extend unsigned bytes into signed 16-bit SA-1 operand registers,
multiply as signed integers, then compare the little-endian low 16 bits
with the S-CPU unsigned 8x8 product. Register timing/mode/lifetime and
actual game operand pairing are outside this check.
SPDX-License-Identifier: GPL-3.0-only
"""
import hashlib
import json


def low_product_via_signed_words(a_low, a_high, b_low, b_high):
    a_word = int.from_bytes(bytes((a_low, a_high)), "little", signed=True)
    b_word = int.from_bytes(bytes((b_low, b_high)), "little", signed=True)
    result_registers = (a_word * b_word).to_bytes(4, "little", signed=True)
    return int.from_bytes(result_registers[:2], "little")


def verify():
    products = hashlib.sha256()
    cases = 0
    wrong_sign_extension_cases = 0
    for a in range(256):
        for b in range(256):
            expected = a * b
            actual = low_product_via_signed_words(a, 0, b, 0)
            if actual != expected:
                raise RuntimeError("zero-extension numeric contract failed")
            products.update(actual.to_bytes(2, "little"))
            cases += 1
            wrong = low_product_via_signed_words(
                a, 255 if a >= 128 else 0, b, 255 if b >= 128 else 0)
            wrong_sign_extension_cases += wrong != expected
    negatives = []
    for label, operands in (
        ("sign_extension_80_times_01", (128, 255, 1, 0)),
        ("sign_extension_ff_times_ff", (255, 255, 255, 255)),
        ("stale_nonzero_high_byte", (255, 1, 1, 0)),
    ):
        actual = low_product_via_signed_words(*operands)
        expected = operands[0] * operands[2]
        if actual == expected:
            raise RuntimeError("negative control did not distinguish bad operands")
        negatives.append({"name": label, "operand_bytes": list(operands),
                          "scpu_unsigned_result": expected,
                          "incorrect_low16_result": actual})
    return {
        "schema": "sfc-performance-lab.unsigned-multiply-contract",
        "schema_version": 1, "status": "passed",
        "operand_pairs_checked": cases,
        "numeric_mismatches_with_both_high_bytes_zero": 0,
        "largest_product": 255 * 255,
        "all_products_little_endian_sha256": products.hexdigest(),
        "mismatches_if_sign_extended_from_8_bits": wrong_sign_extension_cases,
        "negative_controls": negatives,
        "scope": "documented mathematical value/byte-order contract only",
        "latency_validated": False, "hardware_or_emulator_executed": False,
        "actual_game_operand_pairing_validated": False,
        "sa1_speedup_inferred": False,
    }


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
