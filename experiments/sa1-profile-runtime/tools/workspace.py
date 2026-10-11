# SPDX-License-Identifier: GPL-3.0-only
"""Explicit private workspace inputs; never download a ROM or save file."""
import os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
WORK=Path(os.environ.get('SFC_DYNAMIC_WORK',ROOT)).resolve()
ROM_DIR=Path(os.environ.get('SFC_ROM_DIR',ROOT.parent/'sfc-generalization-20261011/private/roms')).resolve()
IPL=Path(os.environ.get('SFC_IPL',ROOT.parent/'sfc-sa1-rom-20261011/private/ipl.rom')).resolve()
PROBE=Path(os.environ.get('SFC_PROBE',WORK/'private/bus-probe')).resolve()
