"""
This is an openEO UDF (User Defined Function).
https://open-eo.github.io/openeo-python-client/udf.html

It targets the "python" runtime, version 3.11.
https://openeofed.dataspace.copernicus.eu/?discover=0&udf-runtime=Python

Called with `run_udf` on a one-element list, so a bounding box is not parsed as GeoJSON.
Returns a bounding-box dict (structured data), not a feature collection: the driver
prefers a feature collection and would return a vector cube instead.
"""

import typing

import geopandas as gpd
import shapely
from pyproj import CRS, Transformer
from pyproj.aoi import AreaOfInterest
from pyproj.database import query_utm_crs_info

from openeo.udf import StructuredData, UdfData, inspect

LOG_CODE = "buffer_spatial_extent"

BBOX_KEYS = ("west", "south", "east", "north")


class BBox(typing.TypedDict):
    west: float
    south: float
    east: float
    north: float
    crs: typing.NotRequired[str]  # default: EPSG:4326


def is_bbox(extent: dict) -> bool:
    return (
        isinstance(extent, dict)
        and "type" not in extent
        and all(key in extent for key in BBOX_KEYS)
    )


def is_feature_collection(extent: dict) -> bool:
    return isinstance(extent, dict) and extent.get("type") == "FeatureCollection"


def apply_udf_data(data: UdfData) -> None:
    """
    Buffer a bounding box or a FeatureCollection.

    The result, returned by mutating `data`, has type = bounding box,
    in the same CRS as the input.

    Arguments (through `data`):
        structured data: a length-1 list. 
            The single element is either (1) an openEO bounding box or (2) a GeoJSON FeatureCollection.
        user context: a dict with key `distance_m`, the buffer distance in metres.
    """
    distance_m = data.user_context["distance_m"]

    data_arg = data.get_structured_data_list()[0].data
    if not isinstance(data_arg, list) or len(data_arg) != 1:
        raise ValueError("data expected to be a length-1 list")
    extent = data_arg[0]

    if is_bbox(extent):
        inspect(
            message="Input extent is a bounding box",
            code=LOG_CODE,
            level="info",
        )
        bbox = buffer_bbox(extent, distance_m)
    elif is_feature_collection(extent):
        inspect(
            message="Input extent is a FeatureCollection",
            code=LOG_CODE,
            level="info",
        )
        bbox = feature_collection_to_bbox(extent)
        bbox = buffer_bbox(bbox, distance_m)
    else:
        raise ValueError("Unrecognized extent")

    data.set_structured_data_list(
        [StructuredData(data=bbox, description="buffered bounding box", type="dict")]
    )


def buffer_bbox(extent: BBox, distance_m: float) -> BBox:
    """Buffer a bounding box in its local UTM zone and return the expanded bounds."""
    west, south, east, north = (extent[key] for key in BBOX_KEYS)
    if west >= east or south >= north:
        raise ValueError(f"bounding box is empty or inverted: {extent}")

    crs = CRS.from_user_input(extent.get("crs", "EPSG:4326"))
    box = shapely.geometry.box(west, south, east, north)

    # find the most appropriate UTM zone
    # reproject box to WGS 84 longitude/latitude
    crs_to_wgs84 = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
    box_wgs84 = shapely.ops.transform(crs_to_wgs84.transform, box)
    centre = box_wgs84.centroid
    utm_zones = query_utm_crs_info(
        datum_name="WGS 84",
        area_of_interest=AreaOfInterest(
            west_lon_degree=centre.x,
            south_lat_degree=centre.y,
            east_lon_degree=centre.x,
            north_lat_degree=centre.y,
        ),
    )
    if not utm_zones:
        raise ValueError("no UTM zone covers this extent")
    utm = CRS.from_epsg(utm_zones[0].code)

    # reproject box to the chosen UTM zone
    crs_to_utm = Transformer.from_crs(crs, utm, always_xy=True)
    box_utm = shapely.ops.transform(crs_to_utm.transform, box)

    # now we can apply buffer in meters
    box_utm_buffered = box_utm.buffer(distance_m)

    # reproject the buffered box back to the original CRS
    utm_to_crs = Transformer.from_crs(utm, crs, always_xy=True)
    box_out = shapely.ops.transform(utm_to_crs.transform, box_utm_buffered)
    west, south, east, north = box_out.bounds
    epsg = crs.to_epsg()
    return {
        "west": float(west),
        "south": float(south),
        "east": float(east),
        "north": float(north),
        "crs": f"EPSG:{epsg}" if epsg is not None else crs.to_string(),
    }


def feature_collection_to_bbox(extent: dict) -> BBox:
    """Axis-aligned bounds of a FeatureCollection, in EPSG:4326."""
    features = extent.get("features")
    if not features:
        raise ValueError("FeatureCollection has no features")
    geometries = gpd.GeoDataFrame.from_features(features, crs="EPSG:4326")
    if geometries.geometry.is_empty.any():
        raise ValueError("FeatureCollection contains an empty geometry")
    minx, miny, maxx, maxy = geometries.total_bounds
    return {
        "west": float(minx),
        "south": float(miny),
        "east": float(maxx),
        "north": float(maxy),
        "crs": "EPSG:4326",
    }
