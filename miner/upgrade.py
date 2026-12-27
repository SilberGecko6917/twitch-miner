# -*- coding: utf-8 -*-
"""Renames files of older versions. Has to be imported before the extensions read them."""
from pathlib import Path

import miner_config as mc

mc.upgrade_layout(Path(__file__).resolve().parent / "config")
