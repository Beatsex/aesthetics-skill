import numpy as np
import pytest
from PIL import Image

import colors


# Reference pairs from Sharma, Wu, Dalal (2005), "The CIEDE2000 colour-difference formula".
@pytest.mark.parametrize("lab1,lab2,expected", [
    ((50.0, 2.6772, -79.7751), (50.0, 0.0, -82.7485), 2.0425),
    ((50.0, 3.1571, -77.2803), (50.0, 0.0, -82.7485), 2.8615),
    ((50.0, 2.5, 0.0), (73.0, 25.0, -18.0), 27.1492),
    ((60.2574, -34.0099, 36.2677), (60.4626, -34.1751, 39.4387), 1.2644),
    ((2.0776, 0.0795, -1.1350), (0.9033, -0.0636, -0.5514), 0.9082),
])
def test_ciede2000_matches_published_values(lab1, lab2, expected):
    got = colors.delta_e_2000(np.array([lab1]), np.array([lab2]))[0, 0]
    assert got == pytest.approx(expected, abs=1e-3)


def test_lab_roundtrip_and_known_values():
    lab = colors.srgb_to_lab(np.array([[255, 255, 255], [0, 0, 0], [255, 0, 0]]))
    assert lab[0] == pytest.approx([100, 0, 0], abs=0.05) and lab[1] == pytest.approx([0, 0, 0], abs=0.05)
    assert lab[2] == pytest.approx([53.24, 80.09, 67.20], abs=0.1)
    rgb = np.random.default_rng(1).integers(0, 256, (200, 3))
    assert np.abs(colors.lab_to_srgb(colors.srgb_to_lab(rgb)).astype(int) - rgb).max() <= 1


def test_tailwind_palette_is_complete_and_matches():
    names, lab = colors.tailwind_palette()
    assert len(names) == 22 * 11 + 2 and "rose-500" in names
    hit = colors.nearest_tailwind(colors.srgb_to_lab(np.array([[244, 63, 94]])))[0]   # exactly #f43f5e
    assert hit["name"] == "rose-500" and hit["delta_e"] == 0 and hit["hex"] == "#f43f5e"


def _two_tone(path=None):
    img = Image.new("RGB", (60, 40), (255, 0, 0))
    img.paste((0, 0, 255), (0, 0, 20, 40))          # left third blue, rest red
    return img


def test_palette_two_colours_with_shares_and_determinism():
    pal = colors.extract_palette(_two_tone(), k=2)
    assert [p["hex"] for p in pal] == ["#ff0000", "#0000ff"]
    assert pal[0]["share"] == pytest.approx(2 / 3, abs=0.02) and pal[1]["share"] == pytest.approx(1 / 3, abs=0.02)
    assert colors.extract_palette(_two_tone(), k=2) == pal                      # seeded -> identical
    assert colors.extract_palette(_two_tone(), k=5)                              # k > distinct colours is fine


def test_palette_ignores_transparency_and_rejects_empty():
    img = Image.new("RGBA", (10, 10), (0, 255, 0, 255))
    img.paste((255, 0, 0, 0), (0, 0, 10, 5))
    assert [p["hex"] for p in colors.extract_palette(img, k=3)] == ["#00ff00"]
    with pytest.raises(ValueError):
        colors.extract_palette(Image.new("RGBA", (4, 4), (0, 0, 0, 0)))
