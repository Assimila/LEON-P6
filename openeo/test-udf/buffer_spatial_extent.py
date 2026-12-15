import unittest
from typing import TypeAlias

from pyproj import CRS, Transformer
from shapely.geometry import box, mapping
from shapely.geometry.base import BaseGeometry
from shapely.ops import transform, unary_union
from udf import buffer_spatial_extent
from udf.buffer_spatial_extent import BBox

from openeo.udf import StructuredData, UdfData, run_udf_code

West: TypeAlias = float
South: TypeAlias = float
East: TypeAlias = float
North: TypeAlias = float
Bounds: TypeAlias = tuple[West, South, East, North]

DISTANCE_M = 200.0

BBOX = {
    "west": 0,
    "south": 0,
    "east": 1,
    "north": 1,
}

BBOX_KEYS = ("west", "south", "east", "north")



def feature_collection(
    *polygons: BaseGeometry,
    properties: list | None = None,
) -> dict:
    """GeoJSON FeatureCollection. `properties` is one dict per polygon."""
    if properties is None:
        properties = [{} for _ in polygons]
    features = [
        {
            "type": "Feature",
            "properties": props,
            "geometry": mapping(polygon),
        }
        for polygon, props in zip(polygons, properties, strict=True)
    ]
    return {"type": "FeatureCollection", "features": features}


def utm_epsg(extent: BBox) -> int:
    """EPSG code of the UTM zone containing the bbox centre.

    Northern zones are 326xx, southern zones are 327xx.
    """
    longitude = (extent["west"] + extent["east"]) / 2
    latitude = (extent["south"] + extent["north"]) / 2
    zone = int((longitude + 180) // 6) + 1
    return (32600 if latitude >= 0 else 32700) + zone


def bounds_in_utm(extent: BBox, utm: CRS) -> Bounds:
    """Axis-aligned bounds (west, south, east, north) of `extent` in `utm`."""
    geometry = box(extent["west"], extent["south"], extent["east"], extent["north"])
    crs = CRS.from_user_input(extent.get("crs", "EPSG:4326"))
    crs_to_utm = Transformer.from_crs(crs, utm, always_xy=True)
    projected = transform(crs_to_utm.transform, geometry)
    return projected.bounds


def bbox_of(*geometries: BaseGeometry) -> BBox:
    west, south, east, north = unary_union(geometries).bounds
    return {
        "west": float(west),
        "south": float(south),
        "east": float(east),
        "north": float(north),
    }


class Test_buffer_spatial_extent(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        with open(buffer_spatial_extent.__file__) as source:
            cls.udf_code = source.read()

    def run_udf(
        self,
        extent: BBox | dict,
        distance_m: float = DISTANCE_M,
        context: dict | None = None,
    ) -> BBox:
        """Run the UDF and return the bounding box it writes back."""
        if context is None:
            context = {"distance_m": distance_m}
        udf_data = UdfData(
            structured_data_list=[
                StructuredData(description="Data list", data=[extent], type="list")
            ],
            user_context=context,
        )

        result = run_udf_code(code=self.udf_code, data=udf_data)

        # output
        structured_data_list = result.get_structured_data_list()
        assert len(structured_data_list) == 1
        structured_data = structured_data_list[0]
        return structured_data.data

    def assert_bboxes_close(self, actual: BBox, expected: BBox, places: int = 6) -> None:
        self.assertEqual(
            actual.get("crs", "EPSG:4326"),
            expected.get("crs", "EPSG:4326"),
        )
        for key in BBOX_KEYS:
            self.assertAlmostEqual(actual[key], expected[key], places=places)

    # TEST METHODS...

    def test_bbox_grows_by_distance_in_utm(self):
        result = self.run_udf(BBOX)
        utm = CRS.from_epsg(utm_epsg(BBOX))
        before_w, before_s, before_e, before_n = bounds_in_utm(BBOX, utm)
        after_w, after_s, after_e, after_n = bounds_in_utm(result, utm)

        # West and south move down; east and north move up. Reprojection is
        # not exact, so allow a couple of metres of slack.
        grown_m = {
            "west": before_w - after_w,
            "south": before_s - after_s,
            "east": after_e - before_e,
            "north": after_n - before_n,
        }
        for side, metres in grown_m.items():
            with self.subTest(side=side):
                self.assertAlmostEqual(metres, DISTANCE_M, delta=2.0)

    def test_feature_collection_is_buffered_as_its_bbox(self):
        left = box(0, 0, 1, 1)
        right = box(2, 0, 3, 1)
        polygons = feature_collection(
            left,
            right,
            properties=[{"name": "left"}, {"name": "right"}],
        )

        result = self.run_udf(polygons)
        self.assertEqual(result, self.run_udf(bbox_of(left, right)))

    def test_bbox_and_same_rectangle_feature_collection_match(self):
        polygon = box(BBOX["west"], BBOX["south"], BBOX["east"], BBOX["north"])
        from_bbox = self.run_udf(BBOX)
        from_polygon = self.run_udf(feature_collection(polygon))
        self.assert_bboxes_close(from_bbox, from_polygon)

    def test_multipolygon_feature(self):
        multipolygon = box(0, 0, 1, 1).union(box(2, 0, 3, 1))
        self.assertEqual(multipolygon.geom_type, "MultiPolygon")
        result = self.run_udf(feature_collection(multipolygon))
        self.assertEqual(result, self.run_udf(bbox_of(multipolygon)))

    def test_missing_distance_raises(self):
        with self.assertRaises(KeyError):
            self.run_udf(BBOX, context={})
