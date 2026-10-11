#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Pure offset-identity proof. No ROM, emulator, repository imports, or image output."""
import json

M = 0x100000
PAGES = (4, 5, 6, 6)


def mirror(address, size):
    """Integer address-line mirroring, following the cited pinned Bus contract."""
    base, bit = 0, 1 << 23
    while address >= size:
        while not address & bit:
            bit >>= 1
        address -= bit
        if size > bit:
            size -= bit
            base += bit
        bit >>= 1
    return base + address


def original_label(address):
    # Only called for original ROM apertures; label is unique source byte offset.
    return mirror(address, 3 * M)


def reduced_low(address):
    # Deleting original A15 and A22 gives the pinned 0x408000 reduction.
    return ((address & 0x800000) >> 2
            | (address & 0x3f0000) >> 1 | address & 0x7fff)


def physical(address, pages=PAGES, bmode=False):
    bank, word = address >> 16, address & 0xffff
    low = (bank & 0x7f) < 0x40 and word >= 0x8000
    assert low or bank >= 0xc0, 'not an SA-1 ROM aperture'
    offset = reduced_low(address) if low else address & 0x3fffff
    return offset if low and not bmode else (pages[offset >> 20] << 20 | offset & (M - 1))


def layout_label(offset):
    # Declarative content labels, never data from a game and never an image.
    if offset < 4 * M:
        source = ((offset >> 15) & 0x3f) << 16 | 0x8000 | offset & 0x7fff
        return source if source < 3 * M else source - M
    if offset < 7 * M:
        return offset - 4 * M
    return None  # The final physical MiB is outside this identity layout.


def scpu_aperture(address):
    bank, word = address >> 16, address & 0xffff
    if (bank & 0x7f) < 0x40 and word >= 0x8000 or bank >= 0xc0:
        return 'rom'
    if 0x40 <= bank <= 0x4f:
        return 'bwram'
    if 0x50 <= bank <= 0x7d:
        return 'no_sa1_cartridge_mapping'
    return 'other'


def main():
    counts = {'low_rom_addresses': 0, 'high_rom_addresses': 0}
    for bank in list(range(0x40)) + list(range(0x80, 0xc0)):
        for word in range(0x8000, 0x10000):
            address = bank << 16 | word
            assert layout_label(physical(address)) == original_label(address)
            counts['low_rom_addresses'] += 1
    for address in range(0xc00000, 0x1000000):
        assert layout_label(physical(address)) == original_label(address)
        counts['high_rom_addresses'] += 1
    blocked = {'bwram': 0, 'no_sa1_cartridge_mapping': 0}
    for bank in range(0x40, 0x7e):
        # The board aperture is constant over the entire 64 KiB bank.
        kind = scpu_aperture(bank << 16)
        assert kind in blocked and scpu_aperture(bank << 16 | 0xffff) == kind
        blocked[kind] += 0x10000
    assert physical(0xa08000) == 3 * M  # A literal 3 MiB packed area is too small.
    assert layout_label(physical(0xc00000, (0, 1, 2, 3))) != original_label(0xc00000)
    assert layout_label(physical(0x008000, bmode=True)) != original_label(0x008000)
    assert layout_label(physical(0xf00000, (4, 5, 6, 7))) is None
    assert physical(0x00fffc) == 0x7ffc and layout_label(0x7ffc) == 0xfffc
    assert physical(0xff_ffff) == 0x6fffff and layout_label(0x6fffff) == 0x2fffff
    # Every logical 8 KiB BW-RAM page aliases the same 8 KiB physical save.
    for page in range(32):
        for byte in range(8192):
            assert mirror(page * 8192 + byte, 8192) == byte
    print(json.dumps({
        'result': 'PASS: specified post-MMC ROM content-layout identity only',
        **counts, 'incompatible_original_rom_addresses': blocked,
        'packed_physical_bytes': 4 * M, 'linear_source_copy_bytes': 3 * M,
        'declared_program_allocation_bytes': 8 * M,
        'bwram_page_alias_comparisons': 32 * 8192,
        'negative_cases': ['literal_3MiB_packed_extent', 'power_on_high_pages',
                           'bmode_enabled', 'fb_page_7_instead_of_6'],
        'rom_input_read': False, 'rom_image_created': False,
        'emulator_run': False, 'boot_or_hardware_compatibility_proven': False
    }, indent=2))


if __name__ == '__main__':
    main()
