"""Local colour maths: sRGB <-> CIELAB, CIEDE2000, seeded K-Means, Tailwind matching.

Pure numpy + Pillow, no network, no OpenCV.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

TAILWIND_JSON = Path(__file__).with_name("tailwind_colors.json")

# D65 reference white
_WHITE = np.array([0.95047, 1.0, 1.08883])
_M = np.array([[0.4124564, 0.3575761, 0.1804375],
               [0.2126729, 0.7151522, 0.0721750],
               [0.0193339, 0.1191920, 0.9503041]])


def srgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    """(N,3) uint8/float 0..255 sRGB -> (N,3) CIELAB (D65)."""
    c = np.asarray(rgb, dtype=np.float64) / 255.0
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    xyz = (lin @ _M.T) / _WHITE
    f = np.where(xyz > 216 / 24389, np.cbrt(xyz), (24389 / 27 * xyz + 16) / 116)
    return np.stack([116 * f[:, 1] - 16, 500 * (f[:, 0] - f[:, 1]), 200 * (f[:, 1] - f[:, 2])], axis=1)


def lab_to_srgb(lab: np.ndarray) -> np.ndarray:
    """(N,3) CIELAB -> (N,3) uint8 sRGB (clipped to gamut)."""
    lab = np.asarray(lab, dtype=np.float64)
    fy = (lab[:, 0] + 16) / 116
    fx = fy + lab[:, 1] / 500
    fz = fy - lab[:, 2] / 200
    f = np.stack([fx, fy, fz], axis=1)
    xyz = np.where(f ** 3 > 216 / 24389, f ** 3, (116 * f - 16) / (24389 / 27)) * _WHITE
    lin = np.clip(xyz @ np.linalg.inv(_M).T, 0, 1)
    c = np.where(lin <= 0.0031308, 12.92 * lin, 1.055 * np.power(lin, 1 / 2.4) - 0.055)
    return np.clip(np.rint(c * 255), 0, 255).astype(np.uint8)


def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def rgb_to_hex(rgb) -> str:
    return "#{:02x}{:02x}{:02x}".format(*(int(v) for v in rgb))


def delta_e_2000(lab1: np.ndarray, lab2: np.ndarray) -> np.ndarray:
    """CIEDE2000 between every row of lab1 (N,3) and lab2 (M,3) -> (N,M)."""
    L1, a1, b1 = (lab1[:, None, i] for i in range(3))
    L2, a2, b2 = (lab2[None, :, i] for i in range(3))
    C1, C2 = np.hypot(a1, b1), np.hypot(a2, b2)
    Cbar7 = ((C1 + C2) / 2) ** 7
    G = 0.5 * (1 - np.sqrt(Cbar7 / (Cbar7 + 25.0 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = np.hypot(a1p, b1), np.hypot(a2p, b2)
    h1p = np.degrees(np.arctan2(b1, a1p)) % 360
    h2p = np.degrees(np.arctan2(b2, a2p)) % 360

    dLp, dCp = L2 - L1, C2p - C1p
    dh = h2p - h1p
    dh = np.where(dh > 180, dh - 360, np.where(dh < -180, dh + 360, dh))
    zero_c = (C1p * C2p) == 0
    dh = np.where(zero_c, 0.0, dh)
    dHp = 2 * np.sqrt(C1p * C2p) * np.sin(np.radians(dh / 2))

    Lbp, Cbp = (L1 + L2) / 2, (C1p + C2p) / 2
    hsum = h1p + h2p
    hbp = np.where(np.abs(h1p - h2p) <= 180, hsum / 2, np.where(hsum < 360, (hsum + 360) / 2, (hsum - 360) / 2))
    hbp = np.where(zero_c, hsum, hbp)
    T = (1 - 0.17 * np.cos(np.radians(hbp - 30)) + 0.24 * np.cos(np.radians(2 * hbp))
         + 0.32 * np.cos(np.radians(3 * hbp + 6)) - 0.20 * np.cos(np.radians(4 * hbp - 63)))
    dtheta = 30 * np.exp(-(((hbp - 275) / 25) ** 2))
    Rc = 2 * np.sqrt(Cbp ** 7 / (Cbp ** 7 + 25.0 ** 7))
    Sl = 1 + 0.015 * (Lbp - 50) ** 2 / np.sqrt(20 + (Lbp - 50) ** 2)
    Sc, Sh = 1 + 0.045 * Cbp, 1 + 0.015 * Cbp * T
    Rt = -np.sin(np.radians(2 * dtheta)) * Rc
    return np.sqrt((dLp / Sl) ** 2 + (dCp / Sc) ** 2 + (dHp / Sh) ** 2 + Rt * (dCp / Sc) * (dHp / Sh))


def kmeans(x: np.ndarray, k: int, seed: int = 0, iters: int = 40) -> tuple[np.ndarray, np.ndarray]:
    """Deterministic K-Means (k-means++ init, seeded RNG). Returns (centers, labels)."""
    rng = np.random.default_rng(seed)
    n = len(x)
    k = max(1, min(k, n))
    centers = [x[rng.integers(n)]]
    for _ in range(1, k):
        d2 = np.min(((x[:, None, :] - np.array(centers)[None]) ** 2).sum(-1), axis=1)
        total = d2.sum()
        if total <= 0:                      # fewer distinct points than k
            break
        centers.append(x[rng.choice(n, p=d2 / total)])
    centers = np.array(centers)
    labels = np.zeros(n, dtype=int)
    for _ in range(iters):
        d = ((x[:, None, :] - centers[None]) ** 2).sum(-1)
        new_labels = d.argmin(1)
        new_centers = np.array([x[new_labels == j].mean(0) if (new_labels == j).any() else centers[j]
                                for j in range(len(centers))])
        if np.array_equal(new_labels, labels) and np.allclose(new_centers, centers):
            break
        labels, centers = new_labels, new_centers
    return centers, labels


@lru_cache(maxsize=1)
def tailwind_palette() -> tuple[list[str], np.ndarray]:
    """(names like 'rose-500', Lab array) for the Tailwind v3 default palette."""
    data = json.loads(TAILWIND_JSON.read_text())
    names, rgbs = [], []
    for family, shades in data.items():
        for shade, hexv in shades.items():
            names.append(family if shade == "DEFAULT" else f"{family}-{shade}")
            rgbs.append(hex_to_rgb(hexv))
    return names, srgb_to_lab(np.array(rgbs))


def nearest_tailwind(lab: np.ndarray) -> list[dict]:
    """Closest Tailwind colour (by CIEDE2000) for each Lab row."""
    names, tw_lab = tailwind_palette()
    de = delta_e_2000(np.atleast_2d(lab), tw_lab)
    out = []
    for row in de:
        j = int(row.argmin())
        out.append({"name": names[j], "hex": rgb_to_hex(lab_to_srgb(tw_lab[j:j + 1])[0]), "delta_e": round(float(row[j]), 2)})
    return out


def extract_palette(img: Image.Image, k: int = 5, seed: int = 0, max_side: int = 128) -> list[dict]:
    """Dominant colours of an image: K-Means in CIELAB, matched to Tailwind by dE2000."""
    k = max(1, min(int(k), 12))
    img = img.convert("RGBA")
    img.thumbnail((max_side, max_side), Image.Resampling.BILINEAR)
    px = np.asarray(img).reshape(-1, 4)
    px = px[px[:, 3] >= 128][:, :3]                       # ignore (semi-)transparent pixels
    if len(px) == 0:
        raise ValueError("image has no opaque pixels")
    lab = srgb_to_lab(px)
    centers, labels = kmeans(lab, k, seed=seed)
    counts = np.bincount(labels, minlength=len(centers)).astype(float)
    order = np.argsort(-counts)
    rgb = lab_to_srgb(centers)
    tw = nearest_tailwind(centers)
    return [
        {"hex": rgb_to_hex(rgb[i]), "share": round(float(counts[i] / counts.sum()), 3),
         "lab": [round(float(v), 1) for v in centers[i]], "tailwind": tw[i]}
        for i in order if counts[i] > 0
    ]
