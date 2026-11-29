"""Υπολογισμοί: λίστες σημείων, απόσταση / 2ο θεμελιώδες, 1ο θεμελιώδες, εμβαδόν και επιφάνεια."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from . import geo
from .geo import D, fmt, dms


# ---------- ανάγνωση σημείων ----------
@dataclass
class Pt:
    id: str
    a: float
    b: float
    h: float | None


def _split(line: str) -> list[str]:
    if re.search(r"[;\t]", line):
        t = re.split(r"[;\t]+", line)
    elif "," in line and "." in line and not re.search(r"\s", line.strip()):
        t = line.split(",")
    else:
        t = line.split()
    return [x.strip() for x in t if x.strip()]


def parse_points(text: str, wgs: bool = False) -> tuple[list[Pt], list[int]]:
    """Γραμμές «[κωδικός] E N [H]» (ή φ λ [h]). Επιστρέφει (σημεία, αριθμοί γραμμών που δεν διαβάστηκαν)."""
    ok_a = (lambda v: 30 < v < 45) if wgs else (lambda v: 50000 < v < 1100000)
    ok_b = (lambda v: 15 < v < 33) if wgs else (lambda v: 3500000 < v < 5000000)
    pts, bad = [], []
    for ln, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        t = _split(line)
        nums = [geo.parse_num(x) for x in t]
        pid, a, b, h = "", math.nan, math.nan, math.nan
        if len(t) >= 4:
            pid, (a, b, h) = t[0], nums[1:4]
            if not ok_a(a) and ok_a(nums[0]) and ok_b(nums[1]):
                pid, (a, b, h) = "", nums[0:3]
        elif len(t) == 3:
            if ok_a(nums[0]) and ok_b(nums[1]):
                a, b, h = nums
            else:
                pid, (a, b) = t[0], nums[1:3]
        elif len(t) == 2:
            a, b = nums
        if not (math.isfinite(a) and math.isfinite(b) and ok_a(a) and ok_b(b)):
            bad.append(ln)
            continue
        pts.append(Pt(pid or str(len(pts) + 1), a, b, h if math.isfinite(h) else None))
    return pts, bad


def grad(rad: float) -> str:
    g = (rad * 200 / math.pi) % 400
    return fmt(g, 4, False) + "ᵍ"


def deg(rad: float) -> str:
    return dms((rad / D) % 360, 1)


# ---------- απόσταση / 2ο θεμελιώδες ----------
@dataclass
class Second:
    dE: float
    dN: float
    Sg: float
    k1: float
    km: float
    k2: float
    kbar: float
    Hm: float
    kh: float
    Sell: float
    S: float
    dH: float
    Ss: float
    a12: float
    a21: float
    g1: float
    g2: float


def second(E1, N1, H1, E2, N2, H2) -> Second:
    dE, dN = E2 - E1, N2 - N1
    Sg = math.hypot(dE, dN)
    p1, pm, p2 = geo.compute_egsa(E1, N1), geo.compute_egsa((E1 + E2) / 2, (N1 + N2) / 2), geo.compute_egsa(E2, N2)
    kbar = (p1.k + 4 * pm.k + p2.k) / 6
    Hm = (H1 + H2) / 2
    kh = pm.R / (pm.R + Hm)
    S = Sg / (kbar * kh)
    a12 = math.atan2(dE, dN)
    return Second(dE, dN, Sg, p1.k, pm.k, p2.k, kbar, Hm, kh, Sg / kbar, S, H2 - H1, math.hypot(S, H2 - H1),
                  a12, a12 + math.pi, p1.gamma, p2.gamma)


def second_rows(r: Second) -> list[tuple[str, str]]:
    A12, A21 = r.a12 + r.g1 * D, r.a21 + r.g2 * D
    return [
        ("ΔE, ΔN", f"{fmt(r.dE, 3)} m   {fmt(r.dN, 3)} m"),
        ("Απόσταση στο επίπεδο ΤΜ87", f"{fmt(r.Sg, 3)} m"),
        ("Γωνία διεύθυνσης α₁₂", f"{grad(r.a12)}   {deg(r.a12)}"),
        ("Γωνία διεύθυνσης α₂₁", f"{grad(r.a21)}   {deg(r.a21)}"),
        ("k₁ · k_μέσου · k₂", f"{fmt(r.k1, 9, False)} · {fmt(r.km, 9, False)} · {fmt(r.k2, 9, False)}"),
        ("Μέσος k̄ πλευράς (Simpson)", f"{fmt(r.kbar, 9, False)}  ({fmt((r.kbar - 1) * 1e6, 1)} ppm)"),
        (f"Υψομετρικός k_h (H μέσο = {fmt(r.Hm, 2)} m)", fmt(r.kh, 8, False)),
        ("Συνδυασμένος k̄ · k_h", f"{fmt(r.kbar * r.kh, 9, False)}  ({fmt((r.kbar * r.kh - 1) * 1e6, 1)} ppm)"),
        ("Απόσταση στο ελλειψοειδές", f"{fmt(r.Sell, 3)} m"),
        ("Οριζόντια απόσταση εδάφους", f"{fmt(r.S, 3)} m"),
        ("Διαφορά εδάφους − ΤΜ87", f"{fmt((r.S - r.Sg) * 100, 1)} cm"),
        ("Υψομετρική διαφορά ΔH", f"{fmt(r.dH, 3)} m"),
        ("Κεκλιμένη απόσταση εδάφους", f"{fmt(r.Ss, 3)} m"),
        ("Κλίση", f"{fmt(r.dH / r.S * 100 if r.S else 0, 2)} %"),
        ("Γεωδαιτικό αζιμούθιο A₁₂ ≈ α₁₂ + γ₁", f"{deg(A12)}   {grad(A12)}"),
        ("Γεωδαιτικό αζιμούθιο A₂₁ ≈ α₂₁ + γ₂", f"{deg(A21)}   {grad(A21)}"),
    ]


# ---------- 1ο θεμελιώδες ----------
def first(E1, N1, H1, alpha_rad, S, ground: bool, H2=None):
    """Επιστρέφει (E2, N2, Second)."""
    H2 = H1 if H2 is None else H2
    Sg = S
    E2 = N2 = 0.0
    for _ in range(4):
        E2, N2 = E1 + Sg * math.sin(alpha_rad), N1 + Sg * math.cos(alpha_rad)
        if not ground:
            break
        r = second(E1, N1, H1, E2, N2, H2)
        Sg = S * r.kbar * r.kh
    return E2, N2, second(E1, N1, H1, E2, N2, H2)


# ---------- εμβαδόν / επιφάνεια ----------
def _area2(P):
    return sum(P[i][0] * P[(i + 1) % len(P)][1] - P[(i + 1) % len(P)][0] * P[i][1] for i in range(len(P)))


def _in_tri(p, a, b, c):
    d = lambda u, v, w: (u[0] - w[0]) * (v[1] - w[1]) - (v[0] - w[0]) * (u[1] - w[1])
    d1, d2, d3 = d(p, a, b), d(p, b, c), d(p, c, a)
    return not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0))


def earclip(P):
    idx = list(range(len(P)))
    if _area2(P) < 0:
        idx.reverse()
    T = []
    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        cut = False
        for i in range(len(idx)):
            i0, i1, i2 = idx[i - 1], idx[i], idx[(i + 1) % len(idx)]
            a, b, c = P[i0], P[i1], P[i2]
            if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) <= 0:
                continue
            if any(_in_tri(P[j], a, b, c) for j in idx if j not in (i0, i1, i2)):
                continue
            T.append((i0, i1, i2))
            idx.pop(i)
            cut = True
            break
        if not cut:
            break
    if len(idx) == 3:
        T.append(tuple(idx))
    return T


def delaunay(P):
    n = len(P)
    xs, ys = [p[0] for p in P], [p[1] for p in P]
    dm = max(max(xs) - min(xs), max(ys) - min(ys)) * 20
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    V = list(P) + [(cx - dm, cy - dm), (cx, cy + dm), (cx + dm, cy - dm)]

    def cc(t):
        (ax, ay), (bx, by), (cx_, cy_) = (V[i] for i in t)
        d = 2 * (ax * (by - cy_) + bx * (cy_ - ay) + cx_ * (ay - by))
        ux = ((ax**2 + ay**2) * (by - cy_) + (bx**2 + by**2) * (cy_ - ay) + (cx_**2 + cy_**2) * (ay - by)) / d
        uy = ((ax**2 + ay**2) * (cx_ - bx) + (bx**2 + by**2) * (ax - cx_) + (cx_**2 + cy_**2) * (bx - ax)) / d
        return ux, uy, (ax - ux) ** 2 + (ay - uy) ** 2

    T = [(n, n + 1, n + 2)]
    for i in range(n):
        px, py = V[i]
        bad, keep = [], []
        for t in T:
            ux, uy, r2 = cc(t)
            (bad if (px - ux) ** 2 + (py - uy) ** 2 < r2 * (1 + 1e-12) else keep).append(t)
        edges = {}
        for t in bad:
            for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
                k = (min(a, b), max(a, b))
                edges[k] = None if k in edges else (a, b)
        T = keep + [(e[0], e[1], i) for e in edges.values() if e]
    return [t for t in T if all(i < n for i in t)]


def in_poly(x, y, P):
    ins = False
    j = len(P) - 1
    for i in range(len(P)):
        xi, yi = P[i]
        xj, yj = P[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            ins = not ins
        j = i
    return ins


def _tri3(a, b, c):
    u = [b[i] - a[i] for i in range(3)]
    v = [c[i] - a[i] for i in range(3)]
    return math.hypot(u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]) / 2


def _segs_cross(A, B, C, Dd):
    ccw = lambda P, Q, R: (R.b - P.b) * (Q.a - P.a) > (Q.b - P.b) * (R.a - P.a)
    return ccw(A, C, Dd) != ccw(B, C, Dd) and ccw(A, B, C) != ccw(A, B, Dd)


@dataclass
class AreaResult:
    n: int
    ccw: bool
    Ag: float
    Agr: float
    Pg: float
    Pgr: float
    CE: float
    CN: float
    k: float
    kh: float
    H: float
    H_auto: bool
    sides: list = field(default_factory=list)
    surface: float | None = None
    surface_note: str = ""
    tris: list = field(default_factory=list)
    SP: list = field(default_factory=list)
    n_int: int = 0
    n_int_skipped: int = 0
    self_intersect: bool = False


def area(pts: list[Pt], interior: list[Pt] | None = None, H: float | None = None) -> AreaResult:
    if len(pts) < 3:
        raise ValueError("Χρειάζονται τουλάχιστον 3 κορυφές.")
    interior = interior or []
    hs = [p.h for p in pts + interior if p.h is not None]
    H_auto = H is None or not math.isfinite(H)
    if H_auto:
        H = sum(hs) / len(hs) if hs else 0.0
    n = len(pts)
    E0, N0 = pts[0].a, pts[0].b
    A2 = cx = cy = 0.0
    for i in range(n):
        p, q = pts[i], pts[(i + 1) % n]
        x1, y1, x2, y2 = p.a - E0, p.b - N0, q.a - E0, q.b - N0
        cr = x1 * y2 - x2 * y1
        A2 += cr
        cx += (x1 + x2) * cr
        cy += (y1 + y2) * cr
    Ag = abs(A2) / 2
    CE, CN = E0 + cx / (3 * A2), N0 + cy / (3 * A2)
    C = geo.compute_egsa(CE, CN, H)
    f = C.k * C.kh
    Agr = Ag / (f * f)
    sides, Pg, Pgr = [], 0.0, 0.0
    for i in range(n):
        p, q = pts[i], pts[(i + 1) % n]
        s = second(p.a, p.b, H, q.a, q.b, H)
        Pg += s.Sg
        Pgr += s.S
        sides.append((f"{p.id} → {q.id}", s.Sg, s.S, s.a12, p.a, p.b))
    selfx = any(_segs_cross(pts[i], pts[(i + 1) % n], pts[j], pts[(j + 1) % n])
                for i in range(n) for j in range(i + 2, n) if not (i == 0 and j == n - 1))
    res = AreaResult(n, A2 > 0, Ag, Agr, Pg, Pgr, CE, CN, C.k, C.kh, H, H_auto, sides, self_intersect=selfx)
    # επιφάνεια
    poly = [(p.a - CE, p.b - CN) for p in pts]
    if all(p.h is not None for p in pts):
        inside = [p for p in interior if p.h is not None and in_poly(p.a - CE, p.b - CN, poly)]
        res.n_int, res.n_int_skipped = len(inside), len(interior) - len(inside)
        SP = [(p.a, p.b, p.h) for p in pts + inside]
        P2 = [(x - CE, y - CN) for x, y, _ in SP]
        if inside:
            tris = [t for t in delaunay(P2)
                    if in_poly(sum(P2[i][0] for i in t) / 3, sum(P2[i][1] for i in t) / 3, poly)]
        else:
            tris = earclip(P2)
        a3 = a2 = 0.0
        g = lambda q: (P2[q][0] / f, P2[q][1] / f, SP[q][2])
        for i, j, k in tris:
            a3 += _tri3(g(i), g(j), g(k))
            a2 += abs(_area2([P2[i], P2[j], P2[k]])) / 2
        res.surface, res.tris, res.SP = a3, tris, SP
        if Ag and abs(a2 - Ag) / Ag > 0.001:
            res.surface_note = "Η τριγωνοποίηση δεν ακολουθεί πλήρως το περίγραμμα. Η επιφάνεια είναι προσεγγιστική."
    else:
        res.surface_note = "Για την επιφάνεια χρειάζεται H σε όλες τις κορυφές."
    return res


def area_rows(r: AreaResult, s5: str, s50: str) -> list[tuple[str, str]]:
    rows = [
        ("Κορυφές", f"{r.n} ({'αντίστροφα από τους δείκτες του ρολογιού' if r.ccw else 'δεξιόστροφα'})"),
        ("Εμβαδόν στο επίπεδο ΤΜ87", f"{fmt(r.Ag, 2)} m²  ({fmt(r.Ag / 1000, 3)} στρ.)"),
        ("Εμβαδόν εδάφους", f"{fmt(r.Agr, 2)} m²  ({fmt(r.Agr / 1000, 3)} στρ.)"),
        ("Διαφορά εδάφους − ΤΜ87", f"{fmt(r.Agr - r.Ag, 2)} m²  ({fmt((r.Agr / r.Ag - 1) * 100, 4)} %)"),
    ]
    if r.surface is not None:
        sl = math.acos(min(1, r.Agr / r.surface))
        rows += [
            ("Επιφάνεια εδάφους (με υψόμετρα)", f"{fmt(r.surface, 2)} m²  ({fmt(r.surface / 1000, 3)} στρ.)"),
            ("Επιφάνεια / οριζόντιο εμβαδόν", f"{fmt(r.surface / r.Agr, 4, False)}  (+{fmt((r.surface / r.Agr - 1) * 100, 2)} %)"),
            ("Μέση κλίση", f"{fmt(sl / D, 2)}°  ({fmt(math.tan(sl) * 100, 1)} %)"),
            ("Τρίγωνα", f"{len(r.tris)} ({r.n_int} εσωτερικά σημεία"
                        + (f", {r.n_int_skipped} εκτός πολυγώνου αγνοήθηκαν" if r.n_int_skipped else "") + ")"),
        ]
    if r.surface_note:
        rows.append(("Επιφάνεια", r.surface_note))
    rows += [
        (f"Μέσο υψόμετρο H{' (μέσος όρος)' if r.H_auto else ''}", f"{fmt(r.H, 2)} m"),
        ("Περίμετρος ΤΜ87 / εδάφους", f"{fmt(r.Pg, 3)} m   {fmt(r.Pgr, 3)} m"),
        ("Κέντρο βάρους", f"E {fmt(r.CE, 3)}   N {fmt(r.CN, 3)}"),
        ("k · k_h στο κέντρο βάρους", f"{fmt(r.k, 9, False)} · {fmt(r.kh, 8, False)}"),
        ("Τοπογραφικό Διάγραμμα 1:5.000", s5),
        ("Φύλλο χάρτη 1:50.000", s50),
    ]
    if r.self_intersect:
        rows.append(("Προσοχή", "Το πολύγωνο αυτοτέμνεται. Ελέγξτε τη σειρά των κορυφών."))
    return rows


def point_lines(p: geo.PointInfo, s5: str, s50: str) -> list[str]:
    """Οι 8 γραμμές του τοπογραφικού."""
    return [
        f"Συντελεστής κλίμακας k: {fmt(p.k, 9, False)}",
        f"Παραμόρφωση: {fmt(p.ppm / 10, 1)} cm/km  ({fmt(p.ppm, 1)} ppm)",
        f"Απόσταση από τον ΚΜ (ΔX): {fmt(p.dX, 3)} m",
        f"Σύγκλιση μεσημβρινών γ: {dms(p.gamma, 1)}",
        f"Υψομετρικός συντελεστής (h = {fmt(p.h, 2)} m): {fmt(p.kh, 8, False)}",
        f"Συνδυασμένος k · h: {fmt(p.kc, 9, False)}  ({fmt((p.kc - 1) * 1e6, 1)} ppm)",
        f"Τοπογραφικό Διάγραμμα 1:5.000: {s5}",
        f"Φύλλο χάρτη 1:50.000: {s50}",
    ]


def maps_url(p: geo.PointInfo) -> str:
    return f"https://www.google.com/maps/search/?api=1&query={p.wphi:.7f},{p.wlam:.7f}"
