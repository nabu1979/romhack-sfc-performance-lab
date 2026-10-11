#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Compatibility entry point; see README for the current passive-source setup."""
import runpy
from pathlib import Path
runpy.run_path(str(Path(__file__).with_name("build_observer.py")),run_name="__main__")
