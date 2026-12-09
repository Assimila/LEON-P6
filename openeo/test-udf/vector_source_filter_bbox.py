import json
import os
import tempfile
import unittest

import geopandas as gpd
from openeo.udf import StructuredData, UdfData, run_udf_code
from shapely.geometry import box
from udf import vector_source_filter_bbox

BBOX_4326 = {
    "west": 8.0,
    "south": 50.0,
    "east": 8.15,
    "north": 50.15,
}


class Test_clip_to_bbox(unittest.TestCase):
    def test_clips_partial_drops_outside_keeps_inside(self):
        outside = box(9.0, 51.0, 9.1, 51.1)
        inside = box(8.02, 50.02, 8.08, 50.08)
        partial = box(8.1, 50.1, 8.2, 50.2)

        geometries = gpd.GeoDataFrame(
            {"shapeName": ["outside", "inside", "partial"]},
            geometry=[outside, inside, partial],
            crs="EPSG:4326",
            index=[1316, 1319, 1400],
        )

        out = vector_source_filter_bbox.clip_to_bbox(geometries, BBOX_4326)

        self.assertEqual(list(out["shapeName"]), ["inside", "partial"])
        self.assertEqual(list(out.index), [0, 1])
        self.assertTrue(out.geometry.iloc[0].equals(inside))
        self.assertTrue(out.geometry.iloc[1].equals(box(8.1, 50.1, 8.15, 50.15)))

    def test_units_larger_than_bbox_cover_bbox(self):
        # administrative units larger than the extent: none is fully within,
        # but the clipped union must equal the extent
        left = box(7.9, 49.9, 8.1, 50.2)
        right = box(8.1, 49.9, 8.3, 50.2)
        geometries = gpd.GeoDataFrame(geometry=[left, right], crs="EPSG:4326")

        out = vector_source_filter_bbox.clip_to_bbox(geometries, BBOX_4326)

        self.assertEqual(len(out), 2)
        self.assertTrue(out.union_all().equals(box(8.0, 50.0, 8.15, 50.15)))

    def test_drops_geometry_only_touching_bbox_edge(self):
        touching = box(8.15, 50.0, 8.3, 50.15)
        geometries = gpd.GeoDataFrame(geometry=[touching], crs="EPSG:4326")

        out = vector_source_filter_bbox.clip_to_bbox(geometries, BBOX_4326)

        self.assertEqual(len(out), 0)

    def test_reprojects_bbox_to_geometries_crs(self):
        inside = box(8.02, 50.02, 8.08, 50.08)
        outside = box(9.0, 51.0, 9.1, 51.1)
        geometries = gpd.GeoDataFrame(
            {"shapeName": ["outside", "inside"]},
            geometry=[outside, inside],
            crs="EPSG:4326",
        ).to_crs("EPSG:32632")

        out = vector_source_filter_bbox.clip_to_bbox(geometries, BBOX_4326)

        self.assertEqual(list(out["shapeName"]), ["inside"])
        self.assertEqual(out.crs, geometries.crs)
        self.assertAlmostEqual(out.geometry.iloc[0].area, geometries.geometry.iloc[1].area, delta=1.0)

    def test_geometries_crs_none_defaults_4326(self):
        partial = box(8.1, 50.1, 8.2, 50.2)
        geometries = gpd.GeoDataFrame(geometry=[partial], crs=None)

        out = vector_source_filter_bbox.clip_to_bbox(geometries, BBOX_4326)

        self.assertTrue(out.geometry.iloc[0].equals(box(8.1, 50.1, 8.15, 50.15)))


class Test_filter_geometries(unittest.TestCase):
    def _run(self, geometries: gpd.GeoDataFrame, spatial_extent: dict) -> UdfData:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "geometries.geojson")
            with open(path, "w") as f:
                json.dump(json.loads(geometries.to_json()), f)

            udf_data = UdfData(
                structured_data_list=[StructuredData(description="Data list", data=[path], type="list")],
                user_context={"spatial_extent": spatial_extent},
            )
            with open(vector_source_filter_bbox.__file__) as f:
                code = f.read()
            # run through the openEO UDF runner, as the backend does
            return run_udf_code(code=code, data=udf_data)

    def test_returns_clipped_feature_collection(self):
        geometries = gpd.GeoDataFrame(
            {"shapeName": ["outside", "partial"]},
            geometry=[box(9.0, 51.0, 9.1, 51.1), box(8.1, 50.1, 8.2, 50.2)],
            crs="EPSG:4326",
        )

        result = self._run(geometries, BBOX_4326)

        self.assertEqual(result.get_structured_data_list(), [])
        (collection,) = result.get_feature_collection_list()
        out = collection.data
        self.assertEqual(list(out["shapeName"]), ["partial"])
        self.assertTrue(out.geometry.iloc[0].equals(box(8.1, 50.1, 8.15, 50.15)))

    def test_no_geometries_in_bbox(self):
        geometries = gpd.GeoDataFrame(geometry=[box(9.0, 51.0, 9.1, 51.1)], crs="EPSG:4326")

        result = self._run(geometries, BBOX_4326)

        (collection,) = result.get_feature_collection_list()
        self.assertEqual(len(collection.data), 0)
