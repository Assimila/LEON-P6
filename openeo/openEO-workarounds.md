# openEO workarounds

Here we document workarounds that we had to implement to circumvent bugs or deficiencies in openEO / the CDSE openEO backend.

Each item is a TODO: delete the workaround from our code once the backend supports the native process.

## UDP parameters ignored in band math

Native comparisons (`>`, `>=`, `<=`) and arithmetic do not apply UDP
`Parameter` values in band math (`reduce_dimension` over dimension `bands`).
The backend silently fails!

- https://forum.dataspace.copernicus.eu/t/udp-parameter-not-applied/5282

### Workaround

Use `.apply()` which is [patched](https://github.com/Open-EO/openeo-python-driver/pull/532).

## Nodata tiling artifacts

When loading data the backend can drop tiles which are entirely nodata.
Unfortunately this optimisation can create tiling artifacts, due to inconsistent handling of pixels.

https://forum.dataspace.copernicus.eu/t/nodata-tiling-artifacts/5732

### Workaround

Apply a feature flag to the load-data node, to prevent the backend from dropping nodata tiles.

```python
cube.result_node().update_arguments(featureflags={"retain_nodata_tiles": True})
```

## `not` / invert after `merge_cubes`

`not` is applied as bitwise complement when the cube dtype is not a real
boolean (common after `merge_cubes`). There is no client-side way to
inspect the backend cell type.

- https://forum.dataspace.copernicus.eu/t/invert-not-of-a-pixel-mask/5323

### Workaround

`utils.logical_not()` is `(cube == 0)`.
This seems to work most of the time, but intermediate results must be checked manually.

## Vector cube `filter_bbox` not supported

> OpenEoApiError: [400] ProcessParameterInvalid: The value passed for parameter 'data' in process 'filter_bbox' is invalid: Expected raster cube but got vector cube.

### Workaround

Custom UDF instead of native `filter_bbox` predefined process.
`udf/vector_source_filter_bbox.py` (run with `run_udf` on a plain list) is used in the KPIs UDP,
see [Clipping vector geometries in-graph fails](#clipping-vector-geometries-in-graph-fails).
`udf/vectorcube_filter_bbox.py` works on a vector cube (`apply_dimension`), but is not applied in the backend dry run.

## Almost no vector-cube processing

After `aggregate_spatial`, it is not possible to do much with the resulting vector cube, such as merging, renaming dimension labels, or running UDFs.

- https://forum.dataspace.copernicus.eu/t/merge-vector-cubes/5425

### Workarounds

Carefully prepare a raster datacube, with band labels set in advance.
After `aggregate_spatial` no further processing is possible.

## Vector outputs do not support `filename_prefix`

Vector outputs will overwrite each other.
Only one output per type is returned from `MultiResult`.

- https://forum.dataspace.copernicus.eu/t/multiresult-with-geojson/5416

### Workaround

None.

## CSV is indexed by feature_index only

Cannot access geometry properties (GeoJSON feature properties).

- https://forum.dataspace.copernicus.eu/t/access-to-geojson-properties/5418

### Workaround

Use Parquet instead.

## Band math across different cubes

`cube_a.band(...) & cube_b.band(...)` raises

> BandMathException: 'Band math' between bands of different data cubes is not supported yet.

### Workaround

First, `merge_cubes` into a single datacube, then band-math on the stacked cube. 

## Clipping vector geometries in-graph fails

Clipping the admin boundaries to the requested extent inside the process graph
fails on the backend, because the vector cube is not accepted as a raster cube input.

> ProcessParameterInvalid: Expected raster cube but got vector cube.

Without the clip, the admin vector cube's extent widens the Sentinel-1 load to about the whole administrative boundary area.

Related: see [Vector cube `filter_bbox` not supported](#vector-cube-filter_bbox-not-supported), and
- https://github.com/Open-EO/openeo-python-driver/issues/219 (Support filter_bbox on vector cubes)
- https://github.com/Open-EO/openeo-python-driver/issues/220 (Support filter_vector)

### Workaround

`udf/vector_source_filter_bbox.py` is run with `run_udf` directly on a plain list
(`[ADM4_BOUNDARIES_URL]`), with the UDP `spatial_extent` parameter as UDF context.
It reads the ADM-4 GeoJSON, clips the geometries to the extent, and returns them as a vector cube
that is passed to `aggregate_spatial`.
This follows the pattern of a UDF working on a parameter, as in
[sentinel1_changedetection](https://github.com/ESA-APEx/apex_algorithms/blob/main/algorithm_catalog/gisat/sentinel1_changedetection/openeo_udp/sentinel1_changedetection.json).
Unlike a UDF on a vector cube (`udf/vectorcube_filter_bbox.py` with `load_url` + `apply_dimension`),
the backend dry run evaluates `run_udf` on non-cube data, so `load_collection` only sees the clipped geometries.
Verified on CDSE: `load_collection: SENTINEL1_GRD ... Area: 123 km²` for the 0.1 degree test extent,
versus about 241,500 km² (all ADM-4 polygons) with the vector-cube UDF.

Clipping, rather than keeping only geometries completely within the extent, is required:
ADM-4 units are often larger than the extent (for the 0.1 degree test extent, none is fully within it).

Trade-offs:
- KPIs are computed for the part of each administrative unit inside the extent.
- The UDF must be able to download the GeoJSON from the UDF runtime.

TODO: remove once the backend supports native vector clipping.

# Fixed 🎉

## Chaining UDPs with intermediate results fails

https://forum.dataspace.copernicus.eu/t/error-chaining-upds/5528

## `load_stac` / job results STAC nodata

It is currently not possible to express to the backend "there is no nodata encoding".

- https://forum.dataspace.copernicus.eu/t/load-stac-configure-nodata/5267

Job results STAC does not encode `dtype` and `nodata`,
so the next `load_stac_from_job` imposes a default nodata value of 0.

- https://forum.dataspace.copernicus.eu/t/round-trip-nodata/5512

Valid zeros become NaN, and "empty" tiles are then optimised away by the backend.
This creates strange "missing tile" artifacts.

- https://forum.dataspace.copernicus.eu/t/apply-neighborhood-skips-tiles/5277
