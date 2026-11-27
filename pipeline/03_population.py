"""Schritt 3: Bevölkerungs- und Lebensraum-Muster (0,25°) für Menschen, Nutztiere und Hühner.

Heutige Bevölkerung (dasymetrisch): Länder-Einwohnerzahlen (Natural Earth) werden auf
Städte (GeoNames, >15 000 Einw.) und – für den Rest – auf das Land nach Produktivität
verteilt. Daraus abgeleitet:
  HABIT     Lebensraum für Jäger und Sammler (Produktivität, Eiszeit-Eis, freiliegende Schelfe)
  RURAL     geglättetes, „bäuerliches“ Muster (für die Zeit vor der Industrialisierung)
  MODERN    heutige Bevölkerungsdichte
  PASTORAL  breiteres Weideland-Muster (für Nutztiere)
"""
import geonamescache
import numpy as np
from scipy import ndimage

from geo import RAW, BUILD, PUBLIC, grid, cell_area_km2, load_geojson, rasterize, save_png_u8, save_json

RES = 0.25
NX, NY = 1440, 720
WORLD_POP_2026 = 8.27e9
LOG_LO, LOG_HI = -4.0, 5.0  # Kodierung der Muster als 8-Bit-Logarithmus


def encode(a):
    a = np.asarray(a, dtype=np.float64)
    out = np.zeros(a.shape, np.uint8)
    pos = a > 10 ** LOG_LO
    v = (np.log10(np.clip(a[pos], 10 ** LOG_LO, 10 ** LOG_HI)) - LOG_LO) / (LOG_HI - LOG_LO)
    out[pos] = np.clip(np.round(v * 254) + 1, 1, 255).astype(np.uint8)
    return out


def decode(b):
    b = np.asarray(b, dtype=np.float64)
    return np.where(b > 0, 10 ** (LOG_LO + (b - 1) / 254 * (LOG_HI - LOG_LO)), 0.0)


def main():
    base = np.load(f"{BUILD}/base_q.npz")
    land, ice, shelf, lgm, npp, elev = (base[k] for k in ["land", "ice", "shelf", "lgm", "npp", "elev"])
    region = base["region_near"]
    area = np.repeat(cell_area_km2(RES)[:, None], NX, axis=1)
    lons, lats = grid(RES)

    # ---------------- Länder rastern (Index+1), 0,05° -> Mittelpunkt-Abtastung
    feats = load_geojson(f"{RAW}/ne/ne_50m_admin_0_countries.geojson")["features"]
    feats = [f for f in feats if f["properties"]["POP_EST"] and f["properties"]["POP_EST"] > 0]
    fine = rasterize(feats, 0.05, value_fn=lambda f: feats.index(f) + 1, dtype=np.uint16) if len(feats) < 255 else None
    cidx = fine[2::5, 2::5].astype(np.int32) - 1  # -1 = kein Land
    iso = []
    for f in feats:
        p = f["properties"]
        a2 = p.get("ISO_A2_EH") if p.get("ISO_A2_EH") not in (None, "-99") else p.get("ISO_A2")
        iso.append(a2)
    pop = np.array([f["properties"]["POP_EST"] for f in feats], dtype=float)
    pop *= WORLD_POP_2026 / pop.sum()

    # Kleine Länder ohne Rasterzelle: Label-Punkt setzen
    present = np.zeros(len(feats), bool)
    present[np.unique(cidx[cidx >= 0])] = True
    for i, f in enumerate(feats):
        if not present[i]:
            p = f["properties"]
            x, y = p.get("LABEL_X"), p.get("LABEL_Y")
            if x is None:
                continue
            r, c = int((90 - y) / RES), int((x + 180) / RES)
            cidx[min(r, NY - 1), min(c, NX - 1)] = i

    # ---------------- Städte
    gc = geonamescache.GeonamesCache()
    cities = list(gc.get_cities().values())
    urban = np.zeros((NY, NX))
    iso_to_idx = {a: i for i, a in enumerate(iso)}
    city_country = np.zeros(len(feats))
    for c in cities:
        r = int(np.clip((90 - c["latitude"]) / RES, 0, NY - 1))
        cc = int(np.clip((c["longitude"] + 180) / RES, 0, NX - 1))
        urban[r, cc] += c["population"]
        i = iso_to_idx.get(c["countrycode"])
        if i is not None:
            city_country[i] += c["population"]

    # Ländersumme der Stadtbevölkerung (räumlich zugeordnet)
    valid = cidx >= 0
    u_by_c = np.bincount(cidx[valid], weights=urban[valid], minlength=len(feats))
    # Stadtbevölkerung höchstens 85 % der Landesbevölkerung
    u_scale = np.where(u_by_c > 0.85 * pop, 0.85 * pop / np.maximum(u_by_c, 1), 1.0)
    urban_s = np.where(valid, urban * u_scale[np.maximum(cidx, 0)], 0.0)
    urban_s = ndimage.gaussian_filter(urban_s, 0.6)  # Ballungsräume etwas verbreitern
    u_by_c2 = np.bincount(cidx[valid], weights=urban_s[valid], minlength=len(feats))
    rural_tot = np.maximum(pop - u_by_c2, 0.15 * pop)

    # Ländlicher Rest nach Eignung verteilen
    suit = land * (1 - ice) * np.clip(npp, 0.02, 1) ** 0.8 * np.exp(-elev / 2.2)
    suit = np.where(valid, np.maximum(suit, 1e-6 * land), 0.0)
    s_by_c = np.bincount(cidx[valid], weights=suit[valid], minlength=len(feats))
    rural = np.where(valid, suit * (rural_tot / np.maximum(s_by_c, 1e-12))[np.maximum(cidx, 0)], 0.0)
    persons = urban_s + rural
    modern = persons / area  # Einwohner pro km²
    print("Bevölkerung Summe (Mrd.):", persons.sum() / 1e9)

    # ---------------- Muster
    # Bäuerlich: Land-Bevölkerung + gedämpfte Städte, über ~1° geglättet
    rural_d = ndimage.gaussian_filter((rural + 0.25 * urban_s) / area, 3.0, mode="wrap")
    rural_d *= land > 0.02
    # Jäger und Sammler: Produktivität, im Eiszeit-Mittel weniger im LGM-Eisgebiet; Schelfe teilweise
    _, (iy, ix) = ndimage.distance_transform_edt(land < 0.3, return_indices=True)
    npp_near = npp[iy, ix]
    habit = land * (1 - ice) * np.clip(npp, 0.03, 1) * (1 - 0.5 * lgm) + 0.4 * shelf * np.clip(npp_near, 0.03, 1) * (1 - lgm)
    habit = ndimage.gaussian_filter(habit, 1.0)
    # Weideland: breit, auch in trockeneren Gebieten
    pastoral = np.sqrt(ndimage.gaussian_filter(rural_d, 6.0, mode="wrap")) * land * (1 - ice) * (0.35 + 0.65 * np.clip(npp, 0, 1) ** 0.3)

    pats = {"habit": habit, "rural": rural_d, "modern": modern, "pastoral": pastoral}
    enc = {}
    for k, v in pats.items():
        # relative Skalierung: Maximum auf 10^4,5 setzen, damit der 8-Bit-Bereich genutzt wird
        v = v / np.percentile(v[v > 0], 99.99) * 10 ** 4.5
        enc[k] = encode(v)
        save_png_u8(f"{PUBLIC}/pattern_{k}.png", enc[k])
    save_png_u8(f"{PUBLIC}/region_q.png", region.astype(np.uint8))
    save_png_u8(f"{PUBLIC}/country_q.png", (cidx + 1).astype(np.uint8))
    save_json(f"{PUBLIC}/countries.json", [f["properties"].get("NAME_DE") or f["properties"]["NAME"] for f in feats])
    np.savez_compressed(f"{BUILD}/patterns.npz", region=region, area=area,
                        **{k: decode(e) for k, e in enc.items()}, persons=persons)
    save_json(f"{PUBLIC}/pattern_meta.json", {"nx": NX, "ny": NY, "res": RES, "logLo": LOG_LO, "logHi": LOG_HI,
                                             "names": list(pats.keys())})


if __name__ == "__main__":
    main()
