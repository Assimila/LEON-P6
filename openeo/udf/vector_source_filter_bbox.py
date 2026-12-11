"""
This is an openEO UDF (User Defined Function).
https://open-eo.github.io/openeo-python-client/udf.html

It targets the "python" runtime, version 3.11.
https://openeofed.dataspace.copernicus.eu/?discover=0&udf-runtime=Python

Unlike vectorcube_filter_bbox.py, this UDF does not work on a vector cube.
It is called with `run_udf` directly on a plain list and returns a vector cube,
so the backend dry run (which evaluates `run_udf` on non-cube data) sees the already filtered geometries.
"""

import geopandas as gpd
import shapely
from pyproj import CRS, Transformer
from shapely.ops import transform

from openeo.udf import FeatureCollection, UdfData, inspect

LOG_CODE = "vector_source_filter_bbox"


def clip_to_bbox(geometries: gpd.GeoDataFrame, spatial_extent: dict) -> gpd.GeoDataFrame:
    """
    Keep geometries within the spatial extent.

    Arguments:
        geometries: input geometries; a missing CRS is interpreted as EPSG:4326.
        spatial_extent: openEO bbox (west, south, east, north and optionally crs, default EPSG:4326).

    Returns:
        geometries within the extent in the CRS of `geometries`, with a positional index.
    """
    bbox = shapely.geometry.box(
        minx=spatial_extent["west"],
        miny=spatial_extent["south"],
        maxx=spatial_extent["east"],
        maxy=spatial_extent["north"],
    )
    source_crs = CRS.from_user_input(spatial_extent.get("crs", "EPSG:4326"))
    target_crs = geometries.crs or CRS.from_epsg(4326)
    if not source_crs.equals(target_crs):
        transformer = Transformer.from_crs(source_crs, target_crs, always_xy=True)
        bbox = transform(transformer.transform, bbox)

    geometries = geometries[geometries.geometry.within(bbox)]

    # openEO assumes the table index is exactly positional
    return geometries.reset_index(drop=True)


def filter_geometries(udf_data: UdfData) -> UdfData:
    """
    Load geometries from a URL and keep those within the spatial extent.

    Arguments (through `udf_data`):
        structured data: a list with the URL of a vector file (e.g. GeoJSON) as first element.
        user context: a dict with key `spatial_extent`, an openEO bbox
            (west, south, east, north and optionally crs, default EPSG:4326).

    Returns:
        `udf_data` with a single feature collection.
    """
    url = udf_data.get_structured_data_list()[0].data[0]
    spatial_extent = udf_data.user_context["spatial_extent"]

    geometries = gpd.read_file(url)
    n_geoms = len(geometries)

    geometries = clip_to_bbox(geometries, spatial_extent)

    inspect(
        message=f"Keeping {len(geometries)} of {n_geoms} geometries within bbox",
        code=LOG_CODE,
        level="info",
    )
    if len(geometries) == 0:
        inspect(message="No geometries found within bbox", code=LOG_CODE, level="error")

    udf_data.set_structured_data_list([])
    udf_data.set_feature_collection_list([FeatureCollection(id="geometries", data=geometries)])
    return udf_data
