"""Create the LEON Pilot 6 STAC catalogue for ESA's Project Results Repository."""

import datetime
import os
import shutil
from dataclasses import dataclass
from functools import singledispatch
from pathlib import Path
from typing import TypeAlias

import geopandas as gpd
import pystac
import rasterio as rio
import utils
from pystac.layout import CustomLayoutStrategy
from rio_cogeo.cogeo import cog_validate
from rio_stac.stac import create_stac_item
from shapely.geometry import mapping

SCRIPT_DIR = Path(__file__).resolve().parent
DATA_DIR = SCRIPT_DIR / "data"
STAC_DIR = SCRIPT_DIR / "STAC"
DESCRIPTIONS_DIR = SCRIPT_DIR / "descriptions"
THUMBNAILS_DIR = SCRIPT_DIR / "thumbnails"
THUMBNAIL_NAME = "thumbnail.png"

CATALOG_ID = "leon-p6"
CATALOG_TITLE = "LEON Pilot 6 - Debt Swaps and Sustainability-Linked Finance"
CATALOG_DESCRIPTION = (
    "Output experimental dataset of LEON Pilot 6 for the Bugoma study area in "
    "Uganda. The products describe forest extent, forest loss, cropland "
    "probability, annual forest indicators, and canopy height from 2019 to 2025."
)

KEYWORDS = [
    "forest",
    "deforestation",
    "forest conversion",
    "forest baseline",
    "canopy height",
    "cropland",
    "uganda",
    "bugoma",
    "earth observation",
]

LICENSE = "CC-BY-NC-4.0"

OSC_PROJECT = "LEON"
OSC_PROJECT_DESCRIPTION = (DESCRIPTIONS_DIR / "LEON.md").read_text()
OSC_PROJECT_WEBSITE = "https://www.leon-naturefinance.org/"
OSC_INITIATIVE = "apex"
OSC_CONTRACT_NUMBER = "4000146275/24/I-NS"
OSC_MISSIONS = ["sentinel-1", "sentinel-2", "GEDI"] 

PROCESSING_DATETIME = datetime.datetime(
    2026, 4, 16, tzinfo=datetime.timezone.utc
) 

SCIENTIFIC_PUBLICATIONS: list[utils.scientific_ext.Publication] = [] 


# Allowed themes in the PRR are
# `athmosphere`,`cryosphere`,`land`,`magntosphere-ionosphere`,`oceans`,`solid-earth`
THEMES: list[utils.themes_ext.ThemeObject] = [
    utils.themes_ext.ThemeObject(
        # scheme as instructed by https://github.com/stac-extensions/osc/tree/v1.0.0#themes
        scheme="https://github.com/stac-extensions/osc#theme",
        concepts=[
            utils.themes_ext.ThemeConcept(
                id="land",
            )
        ],
    )
]



PROVIDERS: list[pystac.Provider] = [
    pystac.Provider(
        name="Assimila",
        roles=[pystac.ProviderRole.PROCESSOR],
        url="https://www.assimila.earth/",
    ),
    pystac.Provider(
        name="London School of Economics and Political Science",
        roles=[pystac.ProviderRole.PRODUCER],
        url="https://www.lse.ac.uk/",
    ),
]


@dataclass(frozen=True)
class TemporalRange:
    start: datetime.datetime
    end: datetime.datetime


@dataclass(frozen=True)
class RasterItemSpec:
    path: str
    temporal: TemporalRange
    band_name: str
    band_description: str
    spatial_resolution: float | None
    unit: str | None = None

    @property
    def item_id(self) -> str:
        return Path(self.path).stem


@dataclass(frozen=True)
class GeoJsonItemSpec:
    path: str
    temporal: TemporalRange

    @property
    def item_id(self) -> str:
        return Path(self.path).stem


ItemSpec: TypeAlias = RasterItemSpec | GeoJsonItemSpec


@dataclass(frozen=True)
class CollectionSpec:
    id: str
    title: str
    osc_variables: tuple[str, ...]
    cf_parameters: tuple[utils.cf_ext.CFObject, ...]
    items: tuple[ItemSpec, ...]


def year_range(year: int) -> TemporalRange:
    return TemporalRange(
        start=datetime.datetime(year, 1, 1, tzinfo=datetime.timezone.utc),
        end=datetime.datetime(
            year, 12, 31, 23, 59, 59, tzinfo=datetime.timezone.utc
        ),
    )


def years_range(start_year: int, end_year: int) -> TemporalRange:
    return TemporalRange(start=year_range(start_year).start, end=year_range(end_year).end)


TREE_HEIGHT_ITEMS = tuple(
    RasterItemSpec(
        path=f"cogs/bugoma_treeheight_{year}_v10_cog.tif",
        temporal=year_range(year),
        band_name="canopy_height",
        band_description="Predicted canopy-top height.",
        spatial_resolution=50,
        unit="m",
    )
    for year in range(2019, 2025)
)


COLLECTION_SPECS: tuple[CollectionSpec, ...] = (
    CollectionSpec(
        id="forest-baseline-2020",
        title="Forest Baseline 2020",
        osc_variables=("Forest extent",),
        cf_parameters=(utils.cf_ext.CFObject(name="area_type"),),
        items=(
            RasterItemSpec(
                path="cogs/forest_baseline_bugoma_2020_cog.tif",
                temporal=year_range(2020),
                band_name="forest_extent",
                band_description="Binary forest extent: 0 = non-forest; 1 = forest.",
                spatial_resolution=10,
            ),
        ),
    ),
    CollectionSpec(
        id="forest-extent-2024",
        title="Forest Extent 2024",
        osc_variables=("Forest extent",),
        cf_parameters=(utils.cf_ext.CFObject(name="area_type"),),
        items=(
            RasterItemSpec(
                path="cogs/forest_extent_2024_cog.tif",
                temporal=year_range(2024),
                band_name="forest_extent",
                band_description="Binary forest extent: 0 = non-forest; 1 = forest.",
                spatial_resolution=30,
            ),
        ),
    ),
    CollectionSpec(
        id="s1-deforestation-mask",
        title="Sentinel-1 Deforestation Mask 2020-2024",
        osc_variables=("Deforestation",),
        cf_parameters=(utils.cf_ext.CFObject(name="area_type"),),
        items=(
            RasterItemSpec(
                path="cogs/s1_deforestation_mask_20-24_cog.tif",
                temporal=years_range(2020, 2024),
                band_name="deforestation",
                band_description=(
                    "Binary forest-loss mask: 0 = not deforested; 1 = deforested."
                ),
                spatial_resolution=30,
            ),
        ),
    ),
    CollectionSpec(
        id="s1-deforestation-year",
        title="Sentinel-1 Deforestation Year 2020-2024",
        osc_variables=("Deforestation year",),
        cf_parameters=(utils.cf_ext.CFObject(name="time", unit="year"),),
        items=(
            RasterItemSpec(
                path="cogs/s1_deforestation_year_20-24_cog.tif",
                temporal=years_range(2020, 2024),
                band_name="deforestation_year",
                band_description=(
                    "Calendar year of detected forest loss; NaN = no detection."
                ),
                spatial_resolution=30,
                unit="year",
            ),
        ),
    ),
    CollectionSpec(
        id="cropland-probability-2024-2025",
        title="Cropland Probability 2024-2025",
        osc_variables=("Cropland probability",),
        cf_parameters=(utils.cf_ext.CFObject(name="area_fraction", unit="1"),),
        items=(
            RasterItemSpec(
                path="cogs/meancrops_24-25_cog.tif",
                temporal=years_range(2024, 2025),
                band_name="cropland_probability",
                band_description=(
                    "Mean cropland probability: 0-1"
                ),
                spatial_resolution=30,
                unit="1",
            ),
        ),
    ),
    CollectionSpec(
        id="annual-kpis",
        title="Annual Forest Key Performance Indicators 2020-2024",
        osc_variables=(
            "Forest baseline",
            "Deforestation rate",
            "Forest-to-cropland conversion",
        ),
        cf_parameters=(utils.cf_ext.CFObject(name="area_type"),),
        items=(
            GeoJsonItemSpec(
                path="kpis_annual_20-24.geojson",
                temporal=years_range(2020, 2024),
            ),
        ),
    ),
    CollectionSpec(
        id="tree-height",
        title="Annual Canopy Height 2019-2024",
        osc_variables=("Canopy height",),
        cf_parameters=(utils.cf_ext.CFObject(name="height", unit="m"),),
        items=TREE_HEIGHT_ITEMS,
    ),
    CollectionSpec(
        id="tree-height-deforestation",
        title="Tree-Height Deforestation Year 2020-2024",
        osc_variables=("Deforestation year",),
        cf_parameters=(utils.cf_ext.CFObject(name="time", unit="year"),),
        items=(
            RasterItemSpec(
                path="cogs/deforestation_map_tess_2020_2024_6m_cog.tif",
                temporal=years_range(2020, 2024),
                band_name="deforestation_year",
                band_description=(
                    "0 = non-forest; 1 = stable forest; 21-24 = forest-loss "
                    "year 2021-2024."
                ),
                spatial_resolution=50,
                unit="year",
            ),
        ),
    ),
)


def check_cog(path: Path, verbose: bool = True) -> bool:
    """Return True if the file is a valid COG."""
    is_valid, errors, warnings = cog_validate(path, quiet=True)
    if verbose:
        if not is_valid:
            print(f"NOT A VALID COG: {path}")
        for error in errors:
            print(f"> ERROR: {error}")
        for warning in warnings:
            print(f"> WARNING: {warning}")
    return is_valid


def spatial_resolution_meters(
    dataset: rio.DatasetReader,
) -> float:
    """Get the spatial resolution in meters from a rasterio dataset."""
    crs = dataset.crs
    if crs is None or not crs.is_projected:
        raise ValueError("expected a projected CRS with metre-like spacing")
    a, b, _, d, e, _ = dataset.transform[:6]  # noqa: RUF059
    if b != 0 or d != 0:
        raise ValueError("grid is rotated or sheared")
    x_res, y_res = dataset.res
    unit, metres_per_unit = crs.linear_units_factor  # noqa: RUF059
    return ((x_res + y_res) / 2) * metres_per_unit


def data_asset_href(path: Path) -> str:
    """Return an Item-relative href for a file beneath DATA_DIR."""
    return f"../../../data/{path.relative_to(DATA_DIR).as_posix()}"


def add_file_extension(asset: pystac.Asset, path: Path) -> None:
    """Add required file:size and optional file:checksum fields to an asset."""
    asset.ext.add("file")
    asset.ext.file.size = path.stat().st_size
    asset.ext.file.checksum = utils.checksum.sha256_multihash(path)


def set_temporal_range(item: pystac.Item, temporal: TemporalRange) -> None:
    item.datetime = None
    item.common_metadata.start_datetime = temporal.start
    item.common_metadata.end_datetime = temporal.end


def build_raster_item(spec: RasterItemSpec) -> pystac.Item:
    tif_path = DATA_DIR / spec.path
    print(f"processing {tif_path}")
    is_cog = check_cog(tif_path)

    with rio.open(tif_path) as dataset:
        # we use rio-stac to scaffold a STAC Item
        # but rio-stac is hard-coded to older STAC extensions
        item = create_stac_item(
            source=dataset,
            id=spec.item_id,
            input_datetime=spec.temporal.start,
            asset_roles=["data"],
            asset_href=data_asset_href(tif_path),
            with_proj=True,
            with_raster=True,
            with_eo=False,
        )
        spatial_resolution = (
            spec.spatial_resolution
            if spec.spatial_resolution is not None
            else spatial_resolution_meters(dataset)
        )

    item = utils.migrate_stac_item.migrate_stac_item(item)

    # set temporal information to a time range
    set_temporal_range(item, spec.temporal)

    (asset,) = item.assets.values()
    if is_cog and asset.media_type == pystac.MediaType.GEOTIFF:
        asset.media_type = pystac.MediaType.COG

    # STAC-REC-05 - asset title, file:size, and file:checksum
    asset.title = tif_path.stem
    add_file_extension(asset, tif_path)

    bands = asset.extra_fields.setdefault("bands", [{}])
    if len(bands) != 1:
        raise ValueError(f"Expected one band in {tif_path}, found {len(bands)}")
    band = bands[0]

    # STAC-REC-08 - band name
    band["name"] = spec.band_name
    band["description"] = spec.band_description

    # STAC-REC-10 - raster:spatial_resolution
    band["raster:spatial_resolution"] = spatial_resolution
    if spec.unit is not None:
        band["unit"] = spec.unit

    return item


def geojson_geometry(path: Path) -> tuple[dict, list[float]]:
    """Return a geometry and bbox spanning all non-null GeoJSON geometries.

    Returns:
        A tuple containing (1) the combined geometry in EPSG:4326 
        and (2) its `[west, south, east, north]` bounding box.

    Raises:
        ValueError: If the file has no CRS or no geometry.
    """
    frame = gpd.read_file(path)
    if frame.crs is None:
        raise ValueError(f"Missing CRS: {path}")

    geometry = frame.to_crs("EPSG:4326").geometry.union_all()
    if geometry.is_empty:
        raise ValueError(f"No geometry in {path}")

    return mapping(geometry), list(geometry.bounds)


def build_geojson_item(spec: GeoJsonItemSpec) -> pystac.Item:
    json_path = DATA_DIR / spec.path
    print(f"processing {json_path}")
    geometry, bbox = geojson_geometry(json_path)

    item = pystac.Item(
        id=spec.item_id,
        geometry=geometry,
        bbox=bbox,
        datetime=spec.temporal.start,
        properties={},
    )
    set_temporal_range(item, spec.temporal)

    asset = pystac.Asset(
        href=data_asset_href(json_path),
        media_type=pystac.MediaType.GEOJSON,
        title=json_path.stem,
        roles=["data"],
    )
    item.add_asset("data", asset)
    add_file_extension(asset, json_path)
    return item


@singledispatch
def build_item(spec: object) -> pystac.Item:
    raise TypeError(f"Unsupported Item specification: {type(spec).__name__}")


@build_item.register
def _(spec: RasterItemSpec) -> pystac.Item:
    return build_raster_item(spec)


@build_item.register
def _(spec: GeoJsonItemSpec) -> pystac.Item:
    return build_geojson_item(spec)


def copy_collection_thumbnail(collection_id: str) -> None:
    """Copy a collection thumbnail into its generated STAC directory."""
    src = THUMBNAILS_DIR / f"{collection_id}.png"
    out_path = STAC_DIR / collection_id / THUMBNAIL_NAME
    out_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, out_path)


def build_collection(spec: CollectionSpec) -> pystac.Collection:
    temporal_start = min(item.temporal.start for item in spec.items)
    temporal_end = max(item.temporal.end for item in spec.items)
    collection = pystac.Collection(
        id=spec.id,
        title=spec.title,
        description=(DESCRIPTIONS_DIR / f"{spec.id}.md").read_text(),
        # spatial extent will be updated from the Items later
        extent=pystac.Extent(
            spatial=pystac.SpatialExtent([[-180.0, -90.0, 180.0, 90.0]]),
            temporal=pystac.TemporalExtent([[temporal_start, temporal_end]]),
        ),
        license=LICENSE,
        keywords=KEYWORDS,
        providers=PROVIDERS,
    )

    # MUST contain at least one asset named `thumbnail` with `thumbnail` role
    copy_collection_thumbnail(spec.id)
    collection.add_asset(
        "thumbnail",
        pystac.Asset(
            href=f"./{THUMBNAIL_NAME}",
            media_type=pystac.MediaType.PNG,
            roles=["thumbnail"],
        ),
    )

    # REQUIRED A list of extension identifiers the Collection implements.
    # Must contain the following extensions: OSC, Scientific, Processing, Themes, CF
    collection.stac_extensions.append(utils.osc_ext.SCHEMA_URI_V1_0_1)
    collection.stac_extensions.append(utils.scientific_ext.SCHEMA_URI)
    collection.stac_extensions.append(utils.processing_ext.SCHEMA_URI)
    collection.stac_extensions.append(utils.themes_ext.SCHEMA_URI)
    collection.stac_extensions.append(utils.cf_ext.SCHEMA_URI)

    # OSC extension
    collection.extra_fields["osc:type"] = "product"  # I guess "product", not "project"
    collection.extra_fields["osc:status"] = "completed"
    collection.extra_fields["osc:project"] = OSC_PROJECT
    collection.extra_fields["osc:project_description"] = OSC_PROJECT_DESCRIPTION
    collection.extra_fields["osc:project_website"] = OSC_PROJECT_WEBSITE
    collection.extra_fields["osc:initiative"] = OSC_INITIATIVE
    collection.extra_fields["osc:contract-number"] = OSC_CONTRACT_NUMBER
    collection.extra_fields["osc:variables"] = list(spec.osc_variables)
    collection.extra_fields["osc:missions"] = OSC_MISSIONS

    # Scientific extension
    collection.extra_fields["sci:publications"] = SCIENTIFIC_PUBLICATIONS

    # Processing extension
    # "processing:" fields are not recognised on a Collection
    # so put in Collection summaries as well.
    collection.extra_fields["processing:datetime"] = PROCESSING_DATETIME.isoformat()
    collection.summaries.add("processing:datetime", [PROCESSING_DATETIME.isoformat()])
    # processing:version is optional

    # Themes extension
    collection.extra_fields["themes"] = THEMES

    # CF extension
    cf_parameters = list(spec.cf_parameters)
    collection.extra_fields["cf:parameter"] = cf_parameters

    # 🐛 cf extension v0.2.0 bug 🐛
    # json schema for collection summaries uses `oneOf`, not `anyOf`.
    # If it matches 2+ conditions it fails!
    # The workaround is to set "cf:parameter" on collection summaries as well.
    collection.summaries.add("cf:parameter", cf_parameters)

    # Items
    items = [build_item(item_spec) for item_spec in spec.items]
    for item in items:
        collection.add_item(item)

    collection.update_extent_from_items()
    return collection


def stac_item_href(item: pystac.Item, parent_dir: str) -> str:
    """Path for each Item JSON when normalizing the STAC tree.

    Puts every item under an `items/` subfolder next
    to `collection.json`, named `{item.id}.json`.

    Args:
        item: The STAC Item
        parent_dir: Absolute directory of the parent Collection on disk

    Returns:
        Absolute path to `items/<item.id>.json` under `parent_dir`.
    """
    return os.path.join(parent_dir, "items", f"{item.id}.json")


def write_prr_collection(collection: pystac.Collection) -> None:
    """Downgrade the OSC extension from v1.0.1 to v1.0.0.

    Then write `collection.PRR.json` alongside `collection.json`.
    Does not mutate the collection passed in.
    """
    self_href = collection.get_self_href()
    if self_href is None:
        raise ValueError(f"{collection.id} has no self href")
    prr = collection.clone()
    utils.osc_ext.downgrade_osc_schema(prr)

    # The PRR does not preserve STAC hierarchy.
    # Ensure that we have project attribution in the keywords.
    if "LEON Pilot 6" not in prr.keywords:
        prr.keywords.append("LEON Pilot 6")

    prr.save_object(
        include_self_link=False,
        dest_href=str(Path(self_href).with_name("collection.PRR.json")),
    )


def main() -> None:
    # clean up everything in STAC_DIR
    for path in STAC_DIR.glob("*"):
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()

    STAC_DIR.mkdir(parents=True, exist_ok=True)

    # root catalogue
    root = pystac.Catalog(
        id=CATALOG_ID,
        title=CATALOG_TITLE,
        description=CATALOG_DESCRIPTION,
        catalog_type=pystac.CatalogType.SELF_CONTAINED,
    )

    for spec in COLLECTION_SPECS:
        collection = build_collection(spec)
        root.add_child(collection)

    root.normalize_hrefs(
        str(STAC_DIR), strategy=CustomLayoutStrategy(item_func=stac_item_href)
    )
    root.validate_all()
    root.save()

    # Write a copy of each Collection that cites the OSC v1.0.0 schema.
    # That copy fails its own schema, which is what the PRR specification requires.
    for child in root.get_children():
        if isinstance(child, pystac.Collection):
            write_prr_collection(child)


if __name__ == "__main__":
    main()
