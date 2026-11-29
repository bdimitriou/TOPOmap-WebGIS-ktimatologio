"""Προβολή ΤΜ87 (σειρές Krüger), συντελεστής κλίμακας, σύγκλιση και μετατροπή ΕΓΣΑ87 ↔ WGS84."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

D = math.pi / 180
GRS80 = (6378137.0, 1 / 298.257222101)
WGS84 = (6378137.0, 1 / 298.257223563)
LON0, K0, E0, N0 = 24.0, 0.9996, 500000.0, 0.0
TOWGS84 = (-199.87, 74.79, 246.62)  # ΕΓΣΑ87 -> WGS84 (m)

_a, _f = GRS80
_n = _f / (2 - _f)
_n2, _n3 = _n * _n, _n ** 3
_A = _a / (1 + _n) * (1 + _n2 / 4 + _n2 * _n2 / 64)
_AL = (_n / 2 - 2 * _n2 / 3 + 5 * _n3 / 16, 13 * _n2 / 48 - 3 * _n3 / 5, 61 * _n3 / 240)
_BE = (_n / 2 - 2 * _n2 / 3 + 37 * _n3 / 96, _n2 / 48 + _n3 / 15, 17 * _n3 / 480)
_DE = (2 * _n - 2 * _n2 / 3 - 2 * _n3, 7 * _n2 / 3 - 8 * _n3 / 5, 56 * _n3 / 15)
_e2 = _f * (2 - _f)
_e = math.sqrt(_e2)


def tm_forward(phi_deg: float, lam_deg: float) -> tuple[float, float, float, float]:
    """Γεωδαιτικές ΕΓΣΑ87 -> (E, N, k, γ σε μοίρες)."""
    phi, dl = phi_deg * D, (lam_deg - LON0) * D
    t = math.sinh(math.atanh(math.sin(phi)) - _e * math.atanh(_e * math.sin(phi)))
    xi1 = math.atan2(t, math.cos(dl))
    eta1 = math.atanh(math.sin(dl) / math.sqrt(1 + t * t))
    xi, eta, sig, tau = xi1, eta1, 1.0, 0.0
    for j, a in enumerate(_AL, 1):
        c2, s2 = math.cos(2 * j * xi1), math.sin(2 * j * xi1)
        ch, sh = math.cosh(2 * j * eta1), math.sinh(2 * j * eta1)
        xi += a * s2 * ch
        eta += a * c2 * sh
        sig += 2 * j * a * c2 * ch
        tau += 2 * j * a * s2 * sh
    E = E0 + K0 * _A * eta
    N = N0 + K0 * _A * xi
    tp = math.tan(phi)
    k = K0 * _A / _a * math.sqrt((1 + ((1 - _n) / (1 + _n) * tp) ** 2) * (sig * sig + tau * tau) / (t * t + math.cos(dl) ** 2))
    sq, td = math.sqrt(1 + t * t), math.tan(dl)
    g = math.atan2(tau * sq + sig * t * td, sig * sq - tau * t * td) / D
    return E, N, k, g


def tm_inverse(E: float, N: float) -> tuple[float, float]:
    """ΤΜ87 -> γεωδαιτικές ΕΓΣΑ87 (φ, λ σε μοίρες)."""
    xi = (N - N0) / (K0 * _A)
    eta = (E - E0) / (K0 * _A)
    xi1, eta1 = xi, eta
    for j, b in enumerate(_BE, 1):
        xi1 -= b * math.sin(2 * j * xi) * math.cosh(2 * j * eta)
        eta1 -= b * math.cos(2 * j * xi) * math.sinh(2 * j * eta)
    chi = math.asin(math.sin(xi1) / math.cosh(eta1))
    phi = chi + sum(d * math.sin(2 * j * chi) for j, d in enumerate(_DE, 1))
    lam = LON0 * D + math.atan2(math.sinh(eta1), math.cos(xi1))
    return phi / D, lam / D


def _to_ecef(phi, lam, h, ell):
    a, f = ell
    e2 = f * (2 - f)
    p, l = phi * D, lam * D
    Nn = a / math.sqrt(1 - e2 * math.sin(p) ** 2)
    return ((Nn + h) * math.cos(p) * math.cos(l), (Nn + h) * math.cos(p) * math.sin(l), (Nn * (1 - e2) + h) * math.sin(p))


def _from_ecef(X, Y, Z, ell):
    a, f = ell
    e2 = f * (2 - f)
    p = math.hypot(X, Y)
    lam = math.atan2(Y, X)
    phi = math.atan2(Z, p * (1 - e2))
    h = 0.0
    for _ in range(10):
        Nn = a / math.sqrt(1 - e2 * math.sin(phi) ** 2)
        h = p / math.cos(phi) - Nn
        phi = math.atan2(Z, p * (1 - e2 * Nn / (Nn + h)))
    return phi / D, lam / D, h


def wgs_to_egsa(phi, lam):
    """WGS84 φ, λ -> ΕΓΣΑ87 φ, λ (σημεία στην επιφάνεια του ελλειψοειδούς ΕΓΣΑ87)."""
    h = 0.0
    for _ in range(3):
        X, Y, Z = _to_ecef(phi, lam, h, WGS84)
        r = _from_ecef(X - TOWGS84[0], Y - TOWGS84[1], Z - TOWGS84[2], GRS80)
        h -= r[2]
    return r[0], r[1]


def egsa_to_wgs(phi, lam, h=0.0):
    X, Y, Z = _to_ecef(phi, lam, h, GRS80)
    r = _from_ecef(X + TOWGS84[0], Y + TOWGS84[1], Z + TOWGS84[2], WGS84)
    return r[0], r[1]


def mean_radius(phi_deg: float) -> float:
    s = math.sin(phi_deg * D) ** 2
    M = _a * (1 - _e2) / (1 - _e2 * s) ** 1.5
    Nn = _a / math.sqrt(1 - _e2 * s)
    return math.sqrt(M * Nn)


@dataclass
class PointInfo:
    E: float
    N: float
    phi: float      # ΕΓΣΑ87
    lam: float
    wphi: float     # WGS84
    wlam: float
    k: float
    gamma: float    # μοίρες
    h: float
    R: float
    kh: float

    @property
    def dX(self):
        return self.E - E0

    @property
    def kc(self):
        return self.k * self.kh

    @property
    def ppm(self):
        return (self.k - 1) * 1e6


def compute_egsa(E: float, N: float, h: float = 0.0) -> PointInfo:
    phi, lam = tm_inverse(E, N)
    wphi, wlam = egsa_to_wgs(phi, lam)
    _, _, k, g = tm_forward(phi, lam)
    R = mean_radius(phi)
    return PointInfo(E, N, phi, lam, wphi, wlam, k, g, h, R, R / (R + h))


def compute_wgs(wphi: float, wlam: float, h: float = 0.0) -> PointInfo:
    phi, lam = wgs_to_egsa(wphi, wlam)
    E, N, k, g = tm_forward(phi, lam)
    R = mean_radius(phi)
    return PointInfo(E, N, phi, lam, wphi, wlam, k, g, h, R, R / (R + h))


# ---------- μορφοποίηση / ανάγνωση ----------
def fmt(v: float, dec: int, group: bool = True) -> str:
    """Ελληνική μορφή: δεκαδικό κόμμα, κενό στις χιλιάδες."""
    if v is None or not math.isfinite(v):
        return "—"
    s = f"{abs(v):.{dec}f}"
    i, _, f = s.partition(".")
    if group:
        i = re.sub(r"\B(?=(\d{3})+(?!\d))", " ", i)
    neg = v < 0 and float(s) != 0
    return ("-" if neg else "") + i + ("," + f if f else "")


def dms(v: float, sec_dec: int = 1) -> str:
    sign = "-" if v < 0 else ""
    v = abs(v)
    d = int(v)
    m = int((v - d) * 60)
    s = round(((v - d) * 60 - m) * 60, sec_dec)
    if s >= 60:
        s -= 60
        m += 1
    if m >= 60:
        m -= 60
        d += 1
    width = 3 + sec_dec if sec_dec else 2
    return f"{sign}{d}°{m:02d}'{s:0{width}.{sec_dec}f}\"".replace(".", ",")


def parse_num(s: str) -> float:
    if s is None:
        return math.nan
    s = re.sub(r"\s", "", str(s))
    if not s:
        return math.nan
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    else:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return math.nan


def parse_angle(s: str) -> float:
    """Δεκαδικές μοίρες ή μοίρες-λεπτά-δεύτερα (40°15'23,1" ή 40 15 23.1)."""
    if s is None:
        return math.nan
    s = str(s).strip().replace(",", ".")
    if not s:
        return math.nan
    neg = s.startswith("-") or s[-1:] in "SsWwΝνΔδ"
    nums = re.findall(r"\d+(?:\.\d+)?", s)
    if not nums:
        return math.nan
    vals = [float(x) for x in nums] + [0, 0]
    v = vals[0] + vals[1] / 60 + vals[2] / 3600
    return -v if neg else v
