"""Gemeinsame Hilfsfunktionen für die Datenpipeline (Raster, Geometrie, Dateien)."""
import json
import os

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.environ.get("RAW", os.path.join(HERE, "raw"))
BUILD = os.path.join(HERE, "build")
PUBLIC = os.path.join(HERE, "..", "public", "data")
os.makedirs(BUILD, exist_ok=True)
os.makedirs(PUBLIC, exist_ok=True)

EARTH_AREA_KM2 = 510_072_000.0
R_EARTH_KM = 6371.0


def grid(res_deg):
    """Zellmitten eines globalen Gitters. Zeile 0 = Norden, Spalte 0 = -180°."""
    nx, ny = int(round(360 / res_deg)), int(round(180 / res_deg))
    lons = -180 + res_deg * (np.arange(nx) + 0.5)
    lats = 90 - res_deg * (np.arange(ny) + 0.5)
    return lons, lats


def cell_area_km2(res_deg):
    """Fläche jeder Zelle (Zeilenvektor) in km²."""
    _, lats = grid(res_deg)
    lat1 = np.radians(lats + res_deg / 2)
    lat0 = np.radians(lats - res_deg / 2)
    return (R_EARTH_KM ** 2) * np.radians(res_deg) * (np.sin(lat1) - np.sin(lat0))


def unit_vectors(lats, lons):
    la, lo = np.radians(lats), np.radians(lons)
    return np.stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)], axis=-1)


def load_geojson(path):
    with open(path) as f:
        return json.load(f)


def _rings(geom):
    t = geom["type"]
    if t == "Polygon":
        yield geom["coordinates"]
    elif t == "MultiPolygon":
        for p in geom["coordinates"]:
            yield p


def rasterize(features, res_deg, value_fn=None, supersample=1, dtype=np.uint8):
    """Rastert GeoJSON-Polygone in ein equirektangulares Gitter (Zeile 0 = Norden).

    value_fn(feature) -> int (0..255) bestimmt den Füllwert (Standard 1).
    Löcher werden mit 0 gefüllt.
    """
    nx, ny = int(round(360 / res_deg)) * supersample, int(round(180 / res_deg)) * supersample
    img = Image.new("L", (nx, ny), 0)
    dr = ImageDraw.Draw(img)
    sx, sy = nx / 360.0, ny / 180.0
    for feat in features:
        g = feat.get("geometry")
        if not g:
            continue
        val = 1 if value_fn is None else int(value_fn(feat))
        if val <= 0:
            continue
        for poly in _rings(g):
            for j, ring in enumerate(poly):
                pts = [((x + 180) * sx, (90 - y) * sy) for x, y in ring[:]]
                if len(pts) < 3:
                    continue
                dr.polygon(pts, fill=val if j == 0 else 0)
    arr = np.array(img, dtype=dtype)
    return arr


def block_mean(a, f):
    """Mittelwert über f×f-Blöcke (Herunterskalieren)."""
    ny, nx = a.shape
    return a.reshape(ny // f, f, nx // f, f).mean(axis=(1, 3))


def save_png_u8(path, arr):
    Image.fromarray(np.asarray(arr, dtype=np.uint8)).save(path, optimize=True)


def save_json(path, obj):
    with open(path, "w") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
