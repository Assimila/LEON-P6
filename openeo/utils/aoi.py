"""
AOI boundaries for ADM-4 regions in Uganda.

https://github.com/wmgeolab/geoBoundaries/raw/9469f09/releaseData/gbHumanitarian/UGA/ADM4/geoBoundaries-UGA-ADM4.geojson
"""
from __future__ import annotations

import json
from importlib.resources import files

RESOURCE_DIR = files("utils").joinpath("aoi_static")


def load_aoi(name: str) -> dict:
    """Load a single-feature FeatureCollection for the named sub-county."""
    path = RESOURCE_DIR.joinpath(f"{name}.geojson")
    return json.loads(path.read_text())


def kabwoya() -> dict:
    return load_aoi("kabwoya")


def kyangwali() -> dict:
    return load_aoi("kyangwali")
