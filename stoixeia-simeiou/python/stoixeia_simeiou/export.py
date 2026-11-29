"""Εξαγωγή σε DXF (R12, κωδικοσελίδα 1253), KML και CSV."""
from __future__ import annotations

from xml.sax.saxutils import escape

LAYERS = [("TOPOMAP_SHMEIA", 1), ("TOPOMAP_KEIMENO", 4), ("TOPOMAP_POLYGONO", 3),
          ("TOPOMAP_KODIKOI", 7), ("TOPOMAP_EPIFANEIA", 8)]


class Dxf:
    def __init__(self):
        self.ents: list[str] = []

    def _p(self, *pairs):
        for c, v in pairs:
            self.ents += [str(c), str(v)]

    def point(self, x, y, z=0.0, layer="TOPOMAP_SHMEIA"):
        self._p((0, "POINT"), (8, layer), (10, f"{x:.3f}"), (20, f"{y:.3f}"), (30, f"{z or 0:.3f}"))

    def text(self, x, y, h, s, layer="TOPOMAP_KEIMENO"):
        self._p((0, "TEXT"), (8, layer), (10, f"{x:.3f}"), (20, f"{y:.3f}"), (30, "0.0"), (40, f"{h:.3f}"), (1, s))

    def pline(self, pts, closed=True, layer="TOPOMAP_POLYGONO"):
        self._p((0, "POLYLINE"), (8, layer), (66, 1), (10, "0.0"), (20, "0.0"), (30, "0.0"), (70, 1 if closed else 0))
        for x, y in pts:
            self._p((0, "VERTEX"), (8, layer), (10, f"{x:.3f}"), (20, f"{y:.3f}"), (30, "0.0"))
        self._p((0, "SEQEND"), (8, layer))

    def face3d(self, a, b, c, layer="TOPOMAP_EPIFANEIA"):
        self._p((0, "3DFACE"), (8, layer))
        for n, v in enumerate((a, b, c, c)):
            self._p((10 + n, f"{v[0]:.3f}"), (20 + n, f"{v[1]:.3f}"), (30 + n, f"{v[2]:.3f}"))

    def save(self, path):
        L = ["0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1009", "9", "$DWGCODEPAGE", "3", "ANSI_1253",
             "9", "$INSUNITS", "70", "6", "0", "ENDSEC", "0", "SECTION", "2", "TABLES", "0", "TABLE", "2", "LAYER", "70", str(len(LAYERS))]
        for n, c in LAYERS:
            L += ["0", "LAYER", "2", n, "70", "0", "62", str(c), "6", "CONTINUOUS"]
        L += ["0", "ENDTAB", "0", "ENDSEC", "0", "SECTION", "2", "ENTITIES"] + self.ents + ["0", "ENDSEC", "0", "EOF"]
        with open(path, "w", encoding="cp1253", errors="replace", newline="\r\n") as fh:
            fh.write("\n".join(L) + "\n")


def kml(path, name, points=(), polygon=None):
    """points: [(όνομα, περιγραφή, φ, λ)], polygon: (όνομα, περιγραφή, [(φ, λ)])."""
    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>',
           f"<name>{escape(name)}</name>",
           '<Style id="p"><IconStyle><color>ff00d7ff</color></IconStyle></Style>'
           '<Style id="g"><LineStyle><color>ff00d7ff</color><width>2</width></LineStyle><PolyStyle><color>4000d7ff</color></PolyStyle></Style>']
    if polygon:
        pn, pd, ll = polygon
        c = " ".join(f"{lo:.8f},{la:.8f},0" for la, lo in list(ll) + [ll[0]])
        out.append(f"<Placemark><name>{escape(pn)}</name><description>{escape(pd)}</description><styleUrl>#g</styleUrl>"
                   f"<Polygon><outerBoundaryIs><LinearRing><coordinates>{c}</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark>")
    for n, d, la, lo in points:
        out.append(f"<Placemark><name>{escape(n)}</name><description>{escape(d)}</description><styleUrl>#p</styleUrl>"
                   f"<Point><coordinates>{lo:.8f},{la:.8f},0</coordinates></Point></Placemark>")
    out.append("</Document></kml>")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")


def csv(path, header, rows):
    """CSV για ελληνικό Excel: «;» και UTF-8 με BOM."""
    with open(path, "w", encoding="utf-8-sig", newline="\r\n") as fh:
        fh.write("\n".join(";".join(map(str, r)) for r in [header] + rows) + "\n")
