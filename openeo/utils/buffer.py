from __future__ import annotations

import typing
from pathlib import Path
from typing import NotRequired, TypedDict

from openeo.api.process import Parameter
from openeo.internal.graph_building import PGNode

import openeo


class BBox(TypedDict):
    west: float
    south: float
    east: float
    north: float
    crs: NotRequired[str]  # default: EPSG:4326


FeatureCollection: typing.TypeAlias = dict

SpatialExtent: typing.TypeAlias = BBox | FeatureCollection | Parameter

BufferDistance: typing.TypeAlias = float | Parameter

BUFFER_UDF_PATH = (
    # ../udf/buffer_spatial_extent.py
    Path(__file__).resolve().parent.parent / "udf" / "buffer_spatial_extent.py"
)


def buffer_spatial_extent(
    connection: openeo.Connection,
    extent: SpatialExtent,
    distance_m: BufferDistance,
) -> PGNode:
    """
    Buffer `extent` by `distance_m` metres, in an openEO process graph.

    The returned `PGNode` can be passed as `spatial_extent` to
    `openeo.Connection.load_collection`.

    This is known to cause a log message:
    WARNING:openeo.rest.connection:Preflight process graph validation raised: [FeatureUnsupported] run_udf is not supported in validation mode.

    Arguments:
        connection: Active openEO connection
        extent: An openEO bounding box, or a GeoJSON feature collection.
        distance_m: Buffer distance in metres (applied in a local UTM CRS)

    Returns:
        An openEO process graph node whose structured output is the buffered bounding box.
    """
    if not isinstance(distance_m, Parameter) and distance_m < 0:
        raise ValueError(f"distance_m must be non-negative, got {distance_m}")

    udf = openeo.UDF.from_file(
        BUFFER_UDF_PATH,
        runtime="Python",
        version="3.11",
        context={"distance_m": distance_m},
    )

    return PGNode(
        "run_udf",
        arguments={
            "data": [extent],
            "udf": udf.code,
            "runtime": udf.get_runtime(connection=connection),
            "version": udf.version,
            "context": udf.context,
        },
    )
