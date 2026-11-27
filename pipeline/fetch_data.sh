#!/usr/bin/env bash
# Lädt alle Rohdaten für die Pipeline nach pipeline/raw (nur GitHub, PyPI und npm nötig).
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p raw/ne raw/owid raw/img
R=https://raw.githubusercontent.com

# Plattenmodell Merdith et al. (2021), über das GPlates-Web-Service-Repository
M=$R/GPlates/gplates-web-service/master/django/GWS/data/deprecated/MODELS/MERDITH2021
for f in 1000_0_rotfile_Merdith_et_al.rot shapes_static_polygons_Merdith_et_al.gpmlz README.txt; do
  curl -sSfL -o "raw/merdith_$f" "$M/$f"
done

# Meeresboden-Alter (Cao et al. 2024) und Kontinentalkruste, aus GPlately
G=$R/GPlates/gplately/master/Notebooks/NotebookFiles
curl -sSfL -o raw/Cao2024_SEAFLOOR_AGE_grid_0.00Ma.nc "$G/Cao2024_SEAFLOOR_AGE_grid_0.00Ma.nc"
curl -sSfL -o raw/continental_grid_0.nc "$G/continental_grid_0.nc"

# Natural Earth (gemeinfrei)
N=$R/nvkelso/natural-earth-vector/master/geojson
for f in ne_50m_land ne_50m_lakes ne_10m_glaciated_areas ne_10m_antarctic_ice_shelves_polys \
         ne_10m_bathymetry_K_200 ne_50m_admin_0_countries ne_10m_geography_marine_polys; do
  curl -sSfL -o "raw/ne/$f.geojson" "$N/$f.geojson"
done

# Bevölkerungs- und Viehgeschichte (HYDE 3.2 über Our World in Data, CC BY 4.0)
O=$R/owid/owid-datasets/master/datasets
for d in "Global Population by Region with projections - HYDE (2016) & UN (2017)" "Livestock counts - HYDE & FAO (2017)"; do
  e=$(python3 -c "import urllib.parse,sys;print(urllib.parse.quote(sys.argv[1]))" "$d")
  curl -sSfL -o "raw/owid/$d.csv" "$O/$e/$e.csv"
done

# NASA-Blue-Marble und Relief (aus dem npm-Paket three-globe, MIT)
tmp=$(mktemp -d)
(cd "$tmp" && npm pack three-globe --silent >/dev/null && tar xzf three-globe-*.tgz package/example/img)
cp "$tmp"/package/example/img/earth-blue-marble.jpg "$tmp"/package/example/img/earth-topology.png raw/img/
rm -rf "$tmp"
echo "Rohdaten liegen in pipeline/raw"
