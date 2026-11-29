import math

import pytest

from stoixeia_simeiou import calc, geo, sheets
from stoixeia_simeiou.geo import fmt


def test_point_matches_cad_example():
    p = geo.compute_egsa(372872.781, 4457642.561, 31.10)
    lines = calc.point_lines(p, sheets.sheet_5k(p.E, p.N), sheets.sheet_50k(p.E, p.N))
    assert lines == [
        "Συντελεστής κλίμακας k: 0,999798945",
        "Παραμόρφωση: -20,1 cm/km  (-201,1 ppm)",
        "Απόσταση από τον ΚΜ (ΔX): -127 127,219 m",
        "Σύγκλιση μεσημβρινών γ: -0°57'58,5\"",
        "Υψομετρικός συντελεστής (h = 31,10 m): 0,99999512",
        "Συνδυασμένος k · h: 0,999794067  (-205,9 ppm)",
        "Τοπογραφικό Διάγραμμα 1:5.000: 43224",
        "Φύλλο χάρτη 1:50.000: ΚΑΤΕΡΙΝΗ",
    ]


@pytest.mark.parametrize("E,N", [(372872.781, 4457642.561), (650000, 3900000), (200000, 4500000), (500000, 4200000)])
def test_roundtrip_wgs(E, N):
    p = geo.compute_egsa(E, N)
    q = geo.compute_wgs(p.wphi, p.wlam)
    assert abs(q.E - E) < 0.001 and abs(q.N - N) < 0.001


def test_sheets_other_places():
    assert sheets.sheet_5k(407512.30, 4202345.10) == "63573"
    assert sheets.sheet_50k(407512.30, 4202345.10) == "ΚΟΡΙΝΘΟΣ"
    p = geo.compute_wgs(40.6401, 22.9444)
    assert (sheets.sheet_5k(p.E, p.N), sheets.sheet_50k(p.E, p.N)) == ("33875", "ΘΕΣΣΑΛΟΝΙΚΗ")


def test_distance_matches_pyproj_ellipsoid():
    r = calc.second(372872.781, 4457642.561, 31.10, 374210.350, 4458315.900, 44.60)
    assert r.Sell == pytest.approx(1497.7942, abs=0.0005)  # pyproj Geod (GRS80)
    assert fmt(r.S, 3) == "1 497,803"


def test_first_fundamental_closes():
    a = 72.3456 * math.pi / 200
    E2, N2, r = calc.first(372872.781, 4457642.561, 31.10, a, 1250.0, ground=True, H2=31.10)
    assert r.S == pytest.approx(1250.0, abs=1e-4)
    assert (fmt(E2, 3), fmt(N2, 3)) == ("374 006,452", "4 458 168,528")


def test_parse_points_formats():
    pts, bad = calc.parse_points("Σ1 372872.781 4457642.561 31.10\nΣ2;372872,781;4457642,561\n372872.781 4457642.561\nάσχετο\n# σχόλιο")
    assert [p.id for p in pts] == ["Σ1", "Σ2", "3"] and pts[0].h == 31.10 and pts[1].h is None and bad == [4]


def test_area_and_surface():
    pts, _ = calc.parse_points("Κ1 372850.00 4457660.00 31.10\nΚ2 372905.30 4457671.25 36.80\nΚ3 372921.80 4457612.40 33.40\nΚ4 372866.10 4457598.70 27.90")
    inner, _ = calc.parse_points("Ε1 372884.00 4457640.00 34.20")
    assert calc.area(pts).Ag == pytest.approx(3537.505, abs=0.001)
    assert round(calc.area(pts).surface, 1) == 3561.9
    assert round(calc.area(pts, inner).surface, 1) == 3567.7


def test_flat_concave_surface_equals_ground_area():
    pts, _ = calc.parse_points("1 400000 4400000 10\n2 400100 4400000 10\n3 400100 4400050 10\n4 400050 4400050 10\n5 400050 4400100 10\n6 400000 4400100 10")
    r = calc.area(pts)
    assert r.Ag == pytest.approx(7500) and r.surface == pytest.approx(r.Agr, rel=1e-9) and not r.self_intersect


def test_parse_helpers():
    assert geo.parse_num("4 457 642,561") == 4457642.561
    assert geo.parse_num("4.457.642,56") == 4457642.56
    assert geo.parse_angle("40°15'23,1\"") == pytest.approx(40 + 15 / 60 + 23.1 / 3600)
    assert geo.dms(-0.9662, 1) == "-0°57'58,3\""


def test_dxf_and_kml(tmp_path):
    from stoixeia_simeiou import export
    d = export.Dxf()
    d.point(372872.781, 4457642.561, 31.1)
    d.text(372875, 4457640, 2.5, "Σύγκλιση μεσημβρινών γ: -0°57'58,5\"")
    d.pline([(0, 0), (1, 0), (1, 1)])
    d.face3d((0, 0, 1), (1, 0, 2), (1, 1, 3))
    f = tmp_path / "t.dxf"
    d.save(f)
    ezdxf = pytest.importorskip("ezdxf")
    doc = ezdxf.readfile(f)
    types = [e.dxftype() for e in doc.modelspace()]
    assert types == ["POINT", "TEXT", "POLYLINE", "3DFACE"]
    assert doc.modelspace()[1].dxf.text.startswith("Σύγκλιση")
    export.kml(tmp_path / "t.kml", "Σημεία", [("Σ1", "", 40.26, 22.5)])
    assert "<coordinates>22.50000000,40.26000000,0</coordinates>" in (tmp_path / "t.kml").read_text(encoding="utf-8")


def test_update_version_compare(monkeypatch):
    from stoixeia_simeiou import update
    assert update.is_newer("v1.10.0", "1.9.3") and not update.is_newer("v1.4.0", "1.4.0") and not update.is_newer("", "1.0.0")

    class Resp:
        def __init__(self, body): self.body = body
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self, *a): return self.body
    import json as _j
    monkeypatch.setattr(update.urllib.request, "urlopen", lambda *a, **k: Resp(_j.dumps({"tag_name": "v99.0.0", "html_url": "https://x"}).encode()))
    assert update.latest() == {"version": "99.0.0", "url": "https://x", "notes": ""}
    def boom(*a, **k): raise OSError("offline")
    monkeypatch.setattr(update.urllib.request, "urlopen", boom)
    assert update.latest() is None
