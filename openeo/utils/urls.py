from urllib.parse import urljoin

NATURAL_FOREST_STAC = "https://s3.waw3-2.cloudferro.com/swift/v1/LEON-P6-aux-data/natural-forests-2020/STAC/collection.json"

MEAN_CROPS_STAC = "https://s3.waw3-2.cloudferro.com/swift/v1/LEON-P6-aux-data/mean-crops-24-25/STAC/collection.json"

ADM4_BOUNDARIES_URL = "https://github.com/wmgeolab/geoBoundaries/raw/9469f09/releaseData/gbHumanitarian/UGA/ADM4/geoBoundaries-UGA-ADM4.geojson"

# TODO: point to branch: main
GIT_REPO = "JeroenWannijn/LEON-P6"
GIT_BRANCH = "test/vector-udf"

GIT_BASE = urljoin(
    "https://raw.githubusercontent.com/",
    f"{GIT_REPO}/refs/heads/{GIT_BRANCH}/",
)

FOREST_BASELINE_UDP = urljoin(GIT_BASE, "openeo/forest-baseline/udp.json")
S1_PROCESSING_UDP = urljoin(GIT_BASE, "openeo/s1-processing/udp.json")
DEFORESTATION_UDP = urljoin(GIT_BASE, "openeo/deforestation/udp.json")
KPIS_UDP = urljoin(GIT_BASE, "openeo/kpis/udp.json")
END_TO_END_UDP = urljoin(GIT_BASE, "openeo/end-to-end/udp.json")
