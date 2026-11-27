"""Schritt 2: Plattenrotationen (Merdith et al. 2021) als Quaternionen und Paläobreiten.

Für jede Platte, auf der ein Krustenstück liegt, wird die Gesamtrotation von heute
zu jedem Zeitschritt (0–1000 Mio. Jahre, alle 5 Mio. Jahre) berechnet.
"""
import numpy as np
import pygplates

from geo import RAW, BUILD, unit_vectors

STEPS = np.arange(0, 1001, 5, dtype=float)


def quat_from_rotation(r):
    if r is None or r.represents_identity_rotation():
        return np.array([1.0, 0.0, 0.0, 0.0])
    plat, plon, ang = r.get_lat_lon_euler_pole_and_angle_degrees()
    ax = unit_vectors(np.array(plat), np.array(plon))
    h = np.radians(ang) / 2
    return np.array([np.cos(h), *(ax * np.sin(h))])


def rotate(q, v):
    """q: (...,4) [w,x,y,z]; v: (...,3)"""
    w = q[..., :1]
    u = q[..., 1:]
    t = 2 * np.cross(u, v)
    return v + w * t + np.cross(u, t)


def main():
    d = np.load(f"{BUILD}/tracers.npz", allow_pickle=True)
    pid = d["pid"]
    pids, pidx = np.unique(pid, return_inverse=True)
    rot = pygplates.RotationModel(f"{RAW}/merdith_1000_0_rotfile_Merdith_et_al.rot")
    Q = np.zeros((len(pids), len(STEPS), 4))
    for a, p in enumerate(pids):
        last = np.array([1.0, 0, 0, 0])
        for k, t in enumerate(STEPS):
            r = rot.get_rotation(float(t), int(p), use_identity_for_missing_plate_ids=False)
            q = quat_from_rotation(r) if r is not None else last
            if np.dot(q, last) < 0:  # gleiche Hemisphäre für glatte Interpolation
                q = -q
            Q[a, k] = q
            last = q
    v = unit_vectors(d["lat"], d["lon"])
    plat = np.zeros((len(STEPS), len(pid)), np.float32)
    plon = np.zeros((len(STEPS), len(pid)), np.float32)
    for k in range(len(STEPS)):
        pv = rotate(Q[pidx, k], v)
        plat[k] = np.degrees(np.arcsin(np.clip(pv[:, 2], -1, 1)))
        plon[k] = np.degrees(np.arctan2(pv[:, 1], pv[:, 0]))
    np.savez_compressed(f"{BUILD}/rotations.npz", steps=STEPS, pids=pids, pidx=pidx, Q=Q)
    np.savez_compressed(f"{BUILD}/paleo.npz", steps=STEPS, plat=plat, plon=plon)
    print("Platten:", len(pids), "Schritte:", len(STEPS))


if __name__ == "__main__":
    main()
