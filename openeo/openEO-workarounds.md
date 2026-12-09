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

Custom UDF `udf/vectorcube_filter_bbox.py` instead of native `filter_bbox` predefined process.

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

The ADM-4 boundaries are loaded in-graph with `load_url` and filtered with the
`udf/vectorcube_filter_bbox.py` UDF, using the UDP `spatial_extent` parameter as UDF context.

Trade-offs:
- Only geometries completely within the extent are kept (no clipping),
  so the union of the geometries can be up to about 0.05 degrees smaller than `spatial_extent` on each side.

Known problem: on CDSE the Sentinel-1 load may still cover all ADM-4 polygons,
because the dry run may not apply the in-graph vector UDF. Check the job log for
`vectorcube_filter_bbox` lines and the `load_collection: SENTINEL1_GRD ... Area:` value.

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
