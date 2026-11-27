"""Schritt 1: Krustenstücke (1°-Gitter) und Grundlagenraster (0,25°).

Für jede 1°-Zelle der heutigen Erdoberfläche bestimmen wir
  * die tektonische Platte (Merdith et al. 2021, statische Polygone)
  * ob sie ozeanische Kruste ist und wie alt diese ist (Cao et al. 2024 Altersraster)
  * Land-, Eis- und Schelfanteil heute (Natural Earth)
  * eine Weltregion und einen Produktivitäts-Proxy (Grünheit im NASA Blue Marble)
  * ob sie zu einem archaischen Kraton gehört (Polygon-Alter im Plattenmodell ≥ 2,5 Mrd. Jahre)
Zusätzlich werden dieselben Grundlagen als 0,25°-Raster für das Menschen-Modell gespeichert.
"""
import numpy as np
import netCDF4 as nc
import pygplates
from PIL import Image
from scipy import ndimage

from geo import RAW, BUILD, grid, cell_area_km2, load_geojson, rasterize, block_mean

FINE = 0.05  # Rastergröße für Masken, danach gemittelt

# ---------------------------------------------------------------- Regionen
REGIONS = [
    "Ozean", "Afrika", "Vorderasien", "Zentralasien", "Südasien", "Ostasien",
    "Südostasien", "Nordasien", "Europa", "Nordamerika", "Mittelamerika & Karibik",
    "Südamerika", "Ozeanien", "Antarktis",
]
SUB2REG = {
    "Eastern Africa": 1, "Middle Africa": 1, "Northern Africa": 1, "Southern Africa": 1, "Western Africa": 1,
    "Western Asia": 2, "Central Asia": 3, "Southern Asia": 4, "Eastern Asia": 5, "South-Eastern Asia": 6,
    "Eastern Europe": 8, "Northern Europe": 8, "Southern Europe": 8, "Western Europe": 8,
    "Northern America": 9, "Central America": 10, "Caribbean": 10, "South America": 11,
    "Australia and New Zealand": 12, "Melanesia": 12, "Micronesia": 12, "Polynesia": 12,
    "Antarctica": 13,
}


def region_of(feat):
    p = feat["properties"]
    sub = p.get("SUBREGION")
    if p.get("ADM0_A3") == "RUS":
        return 8  # wird unten östlich von 60°E zu Nordasien
    if sub in SUB2REG:
        return SUB2REG[sub]
    cont = p.get("CONTINENT")
    return {"Africa": 1, "Asia": 4, "Europe": 8, "North America": 9, "South America": 11,
            "Oceania": 12, "Antarctica": 13}.get(cont, 0)


# Grobe Ausdehnung der Eisschilde im letzten glazialen Maximum (LGM, ~21 000 Jahre),
# vereinfacht nach gängigen Rekonstruktionen (Laurentide/Kordilleren, Fennoskandien/
# Britische Inseln/Barents-Kara, Patagonien, Alpen, Island).
LGM_ICE = [
    [(-140, 60), (-128, 50), (-123, 47.5), (-112, 48.5), (-100, 47.5), (-96, 43), (-89, 38.5),
     (-84, 39.2), (-80, 41), (-74, 40.6), (-70, 41.3), (-65, 43.5), (-53, 46.5), (-57, 55),
     (-62, 62), (-75, 72), (-95, 79), (-120, 79), (-139, 70), (-141, 66)],
    [(-11, 51.8), (-5, 51.3), (0, 52.5), (8, 53.2), (14, 52.6), (24, 53.3), (31, 55),
     (38, 59), (48, 63), (58, 66.5), (68, 69.5), (82, 73), (100, 78), (60, 82), (20, 81.5),
     (-5, 72), (-14, 64), (-12, 56)],
    [(-76, -56), (-76.5, -38), (-71, -38), (-70.5, -45), (-68.5, -56)],
    [(5.5, 44.5), (16.5, 46), (16, 48), (6, 47.8)],
    [(-25, 63), (-12, 63), (-12, 67), (-25, 67)],
]


def poly_features(polys):
    return [{"geometry": {"type": "Polygon", "coordinates": [list(p) + [p[0]]]}} for p in polys]


def main():
    # --------------------------------------------- Feine Masken (0,05°)
    ne = f"{RAW}/ne"
    land_f = rasterize(load_geojson(f"{ne}/ne_50m_land.geojson")["features"], FINE).astype(np.float32)
    lakes = rasterize(load_geojson(f"{ne}/ne_50m_lakes.geojson")["features"], FINE).astype(np.float32)
    land_f = np.clip(land_f - lakes, 0, 1)
    ice_f = rasterize(load_geojson(f"{ne}/ne_10m_glaciated_areas.geojson")["features"], FINE).astype(np.float32)
    ice_f = np.maximum(ice_f, rasterize(load_geojson(f"{ne}/ne_10m_antarctic_ice_shelves_polys.geojson")["features"], FINE))
    deep200 = rasterize(load_geojson(f"{ne}/ne_10m_bathymetry_K_200.geojson")["features"], FINE).astype(np.float32)
    shelf_f = np.clip(1 - land_f - deep200, 0, 1)
    # Antarktis-Inland ist in NE "glaciated" nicht vollständig enthalten -> Land südlich 60°S = Eis
    lons_f, lats_f = grid(FINE)
    ice_f[lats_f < -60, :] = np.maximum(ice_f[lats_f < -60, :], land_f[lats_f < -60, :])
    lgm_f = rasterize(poly_features(LGM_ICE), FINE).astype(np.float32)

    countries = load_geojson(f"{ne}/ne_50m_admin_0_countries.geojson")["features"]
    reg_f = rasterize(countries, FINE, value_fn=region_of)
    # Russland östlich 60°E -> Nordasien
    LONF = np.broadcast_to(lons_f[None, :], reg_f.shape)
    rus = rasterize([f for f in countries if f["properties"]["ADM0_A3"] == "RUS"], FINE)
    reg_f[(rus > 0) & (LONF > 60)] = 7

    # --------------------------------------------- 0,25°-Raster
    q = 5  # 0.05 -> 0.25
    land_q = block_mean(land_f, q)
    ice_q = block_mean(ice_f, q)
    shelf_q = block_mean(shelf_f, q)
    lgm_q = block_mean(lgm_f, q)
    # Region: Mehrheitsregion je Zelle, Ozean-Zellen bekommen die nächste Landregion
    reg_q = reg_f[q // 2::q, q // 2::q].copy()
    has = reg_q > 0
    _, (iy, ix) = ndimage.distance_transform_edt(~has, return_indices=True)
    reg_near_q = reg_q[iy, ix]

    # Produktivitäts-Proxy aus Blue Marble (VARI) und grober Temperaturgrenze
    bm = np.asarray(Image.open(f"{RAW}/img/earth-blue-marble.jpg").convert("RGB")).astype(np.float32) / 255
    R, G, B = bm[..., 0], bm[..., 1], bm[..., 2]
    vari = (G - R) / (G + R - B + 1e-3)
    vimg = Image.fromarray(np.clip((vari + 0.3) / 0.9, 0, 1).astype(np.float32), mode="F")
    vari_q = np.asarray(vimg.resize((1440, 720), Image.BOX)) * 0.9 - 0.3
    topo = np.asarray(Image.open(f"{RAW}/img/earth-topology.png").convert("L"), dtype=np.float32)
    elev_q = np.asarray(Image.fromarray(topo, mode="F").resize((1440, 720), Image.BOX)) / 255.0 * 6.4  # km (grob)
    _, lats_q = grid(0.25)
    LATQ = np.broadcast_to(lats_q[:, None], (720, 1440))
    temp = 27 - 40 * np.sin(np.radians(LATQ)) ** 2 - 6.5 * elev_q
    fT = np.clip((temp + 10) / 30, 0, 1) ** 0.7
    green = np.clip((vari_q + 0.06) / 0.36, 0, 1)
    npp_q = (0.08 + 0.92 * green) * fT * (1 - ice_q)
    npp_q = np.where(land_q > 0.01, npp_q, 0).astype(np.float32)

    np.savez_compressed(f"{BUILD}/base_q.npz", land=land_q.astype(np.float32), ice=ice_q.astype(np.float32),
                        shelf=shelf_q.astype(np.float32), lgm=lgm_q.astype(np.float32), region=reg_q,
                        region_near=reg_near_q, npp=npp_q, elev=elev_q.astype(np.float32))

    # --------------------------------------------- 1°-Krustenstücke
    lons, lats = grid(1.0)
    LON, LAT = np.meshgrid(lons, lats)
    n = LON.size
    f1 = 20
    land1 = block_mean(land_f, f1).ravel()
    ice1 = block_mean(ice_f, f1).ravel()
    shelf1 = block_mean(shelf_f, f1).ravel()
    lgm1 = block_mean(lgm_f, f1).ravel()
    npp1 = (block_mean(npp_q * land_q, 4) / np.maximum(block_mean(land_q, 4), 1e-6)).ravel()
    reg1 = reg_near_q[2::4, 2::4].ravel()

    # Meeresbodenalter: Anteil ozeanischer Kruste und Median-Alter je Zelle
    a = nc.Dataset(f"{RAW}/Cao2024_SEAFLOOR_AGE_grid_0.00Ma.nc")
    alat, alon = np.array(a["lat"][:]), np.array(a["lon"][:])
    az = np.array(a["z"][:], dtype=np.float64)
    ALON, ALAT = np.meshgrid(alon, alat)
    ci = np.clip(np.floor(90 - ALAT), 0, 179).astype(int) * 360 + np.clip(np.floor(ALON + 180), 0, 359).astype(int)
    fin = np.isfinite(az)
    tot = np.bincount(ci.ravel(), minlength=n)
    ocn = np.bincount(ci.ravel(), weights=fin.ravel(), minlength=n)
    ocean_frac = ocn / np.maximum(tot, 1)
    age_med = np.full(n, np.nan)
    order = np.argsort(ci.ravel()[fin.ravel()], kind="stable")
    cells = ci.ravel()[fin.ravel()][order]
    vals = az.ravel()[fin.ravel()][order]
    starts = np.searchsorted(cells, np.arange(n))
    ends = np.searchsorted(cells, np.arange(n), side="right")
    for i in range(n):
        if ends[i] > starts[i]:
            age_med[i] = np.median(vals[starts[i]:ends[i]])

    # Plattenzuordnung
    rot = pygplates.RotationModel(f"{RAW}/merdith_1000_0_rotfile_Merdith_et_al.rot")
    sp = pygplates.FeatureCollection(f"{RAW}/merdith_shapes_static_polygons_Merdith_et_al.gpmlz")
    part = pygplates.PlatePartitioner(sp, rot, 0.0)
    pid = np.zeros(n, np.int32)
    ptype = np.empty(n, dtype=object)
    pbegin = np.zeros(n)
    for i in range(n):
        r = part.partition_point(pygplates.PointOnSphere(float(LAT.flat[i]), float(LON.flat[i])))
        f = r.get_feature()
        pid[i] = f.get_reconstruction_plate_id()
        ptype[i] = str(f.get_feature_type()).split(":")[-1]
        b = f.get_valid_time()[0]
        pbegin[i] = b if np.isfinite(b) else 4000.0

    # Älteste gültige Rotation je Platte
    oldest = {}
    for p in np.unique(pid):
        o = 0.0
        for t in range(0, 1001, 5):
            if rot.get_rotation(float(t), int(p), use_identity_for_missing_plate_ids=False) is not None:
                o = float(t)
            else:
                break
        oldest[int(p)] = o
    rot_valid = np.array([oldest[int(p)] for p in pid])

    # Alte Kratone: Kontinentalpolygone des Plattenmodells mit Beginn vor ≥ 2,5 Mrd. Jahren
    craton1 = (pbegin >= 2500).astype(np.float32)

    oceanic = (ocean_frac >= 0.5) & (land1 < 0.5)
    age = np.where(oceanic, np.nan_to_num(age_med, nan=0.0), 0.0)
    # Kontinentale Kruste: existiert, solange ihre Platte im Modell Rotationen hat;
    # vor 1 Mrd. Jahren: archaische Kratone ~3,5 Mrd., übrige Kontinentalkruste ~2,0 Mrd. Jahre (vereinfachend)
    cont_age = np.where(rot_valid >= 1000, np.where(craton1 > 0.3, 3500.0, 2000.0), rot_valid)
    island_arc = ptype == "IslandArc"
    cont_age = np.where(island_arc, np.minimum(pbegin, cont_age), cont_age)
    age = np.where(oceanic, np.minimum(age, np.where(rot_valid > 0, rot_valid, age)), cont_age)
    age = np.maximum(age, 0.02)  # jüngste Kruste: ~20 000 Jahre

    # Antarktis/Grönland-Inlandeis: Beginn der Vereisung (Mio. Jahre)
    ice_start = np.zeros(n)
    ice_start[(ice1 > 0.5) & (LAT.ravel() < -60)] = 34.0
    ice_start[(ice1 > 0.5) & (LAT.ravel() > 59) & (LON.ravel() > -75) & (LON.ravel() < -10)] = 2.7

    area = np.repeat(cell_area_km2(1.0), 360)
    np.savez_compressed(f"{BUILD}/tracers.npz", lon=LON.ravel(), lat=LAT.ravel(), pid=pid,
                        ptype=ptype.astype(str), oceanic=oceanic, age=age, land=land1, ice=ice1,
                        shelf=shelf1, lgm=lgm1, npp=npp1, region=reg1, craton=craton1, area=area,
                        ice_start=ice_start, ocean_frac=ocean_frac)
    print("Krustenstücke:", n, "ozeanisch:", oceanic.mean().round(3), "Platten:", len(np.unique(pid)))
    print("Alter ozeanisch (Median):", np.median(age[oceanic]).round(1), "max:", age[oceanic].max())
    print("Kontinental-Alter Verteilung:", np.percentile(age[~oceanic], [5, 25, 50, 75, 95]).round(0))
    print("Landanteil global:", (land1 * area).sum() / area.sum())


if __name__ == "__main__":
    main()
