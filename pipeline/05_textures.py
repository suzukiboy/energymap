"""Schritt 5: Texturen für den Globus.

  earth.jpg        NASA Blue Marble (gemeinfrei, über das MIT-Paket three-globe)
  landmask.png     Landmaske 4096×2048 (Natural Earth, für Küstenlinien)
  contmask.png     Kontinentalkruste 2048×1024 (GPlately continental grid), für die Urzeit-Darstellung
  relief.png       grobes Höhenrelief 2048×1024 (aus three-globe earth-topology.png)
"""
import netCDF4 as nc
import numpy as np
from PIL import Image

from geo import RAW, PUBLIC, load_geojson, rasterize


def main():
    Image.open(f"{RAW}/img/earth-blue-marble.jpg").convert("RGB").save(f"{PUBLIC}/earth.jpg", quality=86, optimize=True)

    land = rasterize(load_geojson(f"{RAW}/ne/ne_50m_land.geojson")["features"], 360 / 8192).astype(np.float32)
    lakes = rasterize(load_geojson(f"{RAW}/ne/ne_50m_lakes.geojson")["features"], 360 / 8192).astype(np.float32)
    land = np.clip(land - lakes, 0, 1)
    img = Image.fromarray((land * 255).astype(np.uint8)).resize((4096, 2048), Image.BOX)
    img.save(f"{PUBLIC}/landmask.png", optimize=True)

    c = nc.Dataset(f"{RAW}/continental_grid_0.nc")
    z = np.array(c["z"][:])
    cont = np.isfinite(z).astype(np.float32)[::-1]  # Zeile 0 = Norden
    cont = cont[:-1, :-1]  # 3600×1800
    Image.fromarray((cont * 255).astype(np.uint8)).resize((2048, 1024), Image.BOX).save(f"{PUBLIC}/contmask.png", optimize=True)

    Image.open(f"{RAW}/img/earth-topology.png").convert("L").save(f"{PUBLIC}/relief.png", optimize=True)

    # Meeresnamen (Natural Earth marine polys), 0,25°: Ozeane zuerst, Nebenmeere darüber; Lücken = nächster Name
    from scipy import ndimage
    from geo import save_png_u8, save_json
    feats = load_geojson(f"{RAW}/ne/ne_10m_geography_marine_polys.geojson")["features"]
    ocean_de = {"North Atlantic Ocean": "Nordatlantik", "South Atlantic Ocean": "Südatlantik", "North Pacific Ocean": "Nordpazifik",
                "South Pacific Ocean": "Südpazifik", "INDIAN OCEAN": "Indischer Ozean", "Arctic Ocean": "Nordpolarmeer",
                "SOUTHERN OCEAN": "Südpolarmeer"}
    keep = [f for f in feats if f["properties"].get("featurecla") in ("ocean", "sea", "gulf", "bay", "strait", "channel", "sound")]
    keep.sort(key=lambda f: (f["properties"]["featurecla"] != "ocean", f["properties"].get("scalerank") or 0))
    names = []
    for f in keep:
        p = f["properties"]
        names.append(ocean_de.get(p.get("name"), p.get("name_de") or p.get("name")))
    names = names[:254]
    keep = keep[:254]
    ras = rasterize(keep, 0.25, value_fn=lambda f: keep.index(f) + 1)
    _, (iy, ix) = ndimage.distance_transform_edt(ras == 0, return_indices=True)
    ras = ras[iy, ix]
    save_png_u8(f"{PUBLIC}/marine_q.png", ras)
    save_json(f"{PUBLIC}/marine.json", names)
    for f in ["earth.jpg", "landmask.png", "contmask.png", "relief.png"]:
        import os
        print(f, round(os.path.getsize(f"{PUBLIC}/{f}") / 1024), "KB")


if __name__ == "__main__":
    main()
