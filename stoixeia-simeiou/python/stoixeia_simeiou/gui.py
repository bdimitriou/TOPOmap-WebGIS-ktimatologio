"""Γραφικό περιβάλλον (tkinter) με πέντε καρτέλες."""
from __future__ import annotations

import json
import math
import tkinter as tk
import webbrowser
from datetime import datetime
from importlib import resources
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import threading

from . import __version__, calc, export, geo, sheets, update
from .geo import D, dms, fmt

SETTINGS = Path.home() / ".stoixeia_simeiou.json"
ACCENT = "#0b7285"
CAD_BG, CAD_FG = "#0b0f10", "#5ee6ea"


def _stamp():
    return datetime.now().strftime("%Y%m%d_%H%M")


def _load_settings():
    try:
        return json.loads(SETTINGS.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_settings(d):
    try:
        SETTINGS.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def _sheets(E, N):
    return sheets.sheet_5k(E, N), sheets.sheet_50k(E, N)


class KV(ttk.Frame):
    """Πίνακας δύο στηλών: περιγραφή / τιμή."""

    def __init__(self, parent, height=12, cols=(("Μέγεθος", 300), ("Τιμή", 420))):
        super().__init__(parent)
        self.tree = ttk.Treeview(self, columns=[c for c, _ in cols], show="headings", height=height)
        for c, w in cols:
            self.tree.heading(c, text=c, anchor="w")
            self.tree.column(c, width=w, anchor="w", stretch=True)
        sb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        sb.grid(row=0, column=1, sticky="ns")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

    def set(self, rows):
        self.tree.delete(*self.tree.get_children())
        for r in rows:
            self.tree.insert("", "end", values=r)

    def text(self, header=False):
        rows = [self.tree.item(i, "values") for i in self.tree.get_children()]
        if header:
            rows = [tuple(self.tree.heading(c, "text") for c in self.tree["columns"])] + rows
        return "\r\n".join("\t".join(map(str, r)) for r in rows)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"Στοιχεία Σημείου ΕΓΣΑ87 · topomap  v{__version__}")
        self.geometry("1020x760")
        self.minsize(820, 600)
        self.settings = _load_settings()
        self._set_icon()
        style = ttk.Style(self)
        if "vista" in style.theme_names():
            style.theme_use("vista")
        elif "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("Accent.TButton", foreground="white", background=ACCENT)
        style.configure("Status.TLabel", foreground="#2b8a3e")
        style.configure("Err.TLabel", foreground="#b35c00")

        top = ttk.Frame(self, padding=(12, 8))
        top.pack(fill="x")
        try:
            self._logo = tk.PhotoImage(file=str(resources.files(__package__).joinpath("data", "logo.png")))
            self._logo = self._logo.subsample(2, 2)
            ttk.Label(top, image=self._logo).pack(side="left")
        except Exception:
            pass
        ttk.Label(top, text="Στοιχεία Σημείου ΕΓΣΑ87", font=("Segoe UI", 16, "bold")).pack(side="left", padx=16)

        self.upd_bar = tk.Frame(self, bg="#fff3bf")
        self.upd_lbl = tk.Label(self.upd_bar, bg="#fff3bf", fg="#5c3c00", font=("Segoe UI", 10, "bold"))
        self.upd_lbl.pack(side="left", padx=12, pady=6)
        self.upd_btn = ttk.Button(self.upd_bar, text="Λήψη νέας έκδοσης")
        self.upd_btn.pack(side="left")
        ttk.Button(top, text="Έλεγχος για ενημέρωση", command=lambda: self.check_update(manual=True)).pack(side="right")

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self._nb = nb
        self.tab_point(nb)
        self.tab_batch(nb)
        self.tab_distance(nb)
        self.tab_first(nb)
        self.tab_area(nb)
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        if self.settings.get("check_updates", True):
            self.after(1500, self.check_update)

    def check_update(self, manual=False):
        def work():
            info = update.latest()
            self.after(0, lambda: self._show_update(info, manual))
        threading.Thread(target=work, daemon=True).start()

    def _show_update(self, info, manual):
        if info:
            self.upd_lbl.configure(text=f"Υπάρχει νέα έκδοση {info['version']} (έχετε την {__version__}).")
            self.upd_btn.configure(command=lambda: webbrowser.open(info["url"]))
            self.upd_bar.pack(fill="x", before=self._nb)
        elif manual:
            messagebox.showinfo("Ενημέρωση", f"Έχετε την τελευταία έκδοση ({__version__}) ή δεν υπάρχει σύνδεση στο internet.", parent=self)

    def _set_icon(self):
        try:
            ico = resources.files(__package__).joinpath("data", "icon.ico")
            self.iconbitmap(str(ico))
        except Exception:
            try:
                self._icon = tk.PhotoImage(file=str(resources.files(__package__).joinpath("data", "icon.png")))
                self.iconphoto(True, self._icon)
            except Exception:
                pass

    def on_close(self):
        self.settings["point"] = {"mode": self.p_mode.get(), "a": self.p_a.get(), "b": self.p_b.get(), "h": self.p_h.get()}
        _save_settings(self.settings)
        self.destroy()

    # ---------- κοινά ----------
    def copy(self, text, status=None):
        self.clipboard_clear()
        self.clipboard_append(text)
        if status is not None:
            status.configure(text="Αντιγράφηκε", style="Status.TLabel")

    def ask_save(self, default, ext, kind):
        return filedialog.asksaveasfilename(parent=self, initialfile=default, defaultextension=ext,
                                            filetypes=[(kind, "*" + ext), ("Όλα τα αρχεία", "*.*")])

    def open_into(self, text_widget, after):
        p = filedialog.askopenfilename(parent=self, filetypes=[("Σημεία", "*.txt *.csv *.xyz *.dat *.asc"), ("Όλα τα αρχεία", "*.*")])
        if not p:
            return
        raw = Path(p).read_bytes()
        try:
            txt = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            txt = raw.decode("cp1253", errors="replace")
        text_widget.delete("1.0", "end")
        text_widget.insert("1.0", txt)
        after()

    @staticmethod
    def entry(parent, label, value, row, col, width=18):
        ttk.Label(parent, text=label).grid(row=row, column=col, sticky="w", padx=(0, 6), pady=3)
        v = tk.StringVar(value=value)
        ttk.Entry(parent, textvariable=v, width=width, font=("Consolas", 11)).grid(row=row, column=col + 1, sticky="we", padx=(0, 14), pady=3)
        return v

    @staticmethod
    def textbox(parent, value, height):
        t = tk.Text(parent, height=height, font=("Consolas", 11), wrap="none", undo=True)
        t.insert("1.0", value)
        return t

    # ---------- Σημείο ----------
    def tab_point(self, nb):
        f = ttk.Frame(nb, padding=12)
        nb.add(f, text="Σημείο")
        s = self.settings.get("point", {})
        self.p_mode = tk.StringVar(value=s.get("mode", "egsa"))
        box = ttk.LabelFrame(f, text="Συντεταγμένες σημείου", padding=10)
        box.pack(fill="x")
        rb = ttk.Frame(box)
        rb.grid(row=0, column=0, columnspan=6, sticky="w", pady=(0, 6))
        ttk.Radiobutton(rb, text="ΕΓΣΑ87 (E, N)", value="egsa", variable=self.p_mode, command=lambda: self.p_switch()).pack(side="left")
        ttk.Radiobutton(rb, text="WGS84 (φ, λ)", value="wgs", variable=self.p_mode, command=lambda: self.p_switch()).pack(side="left", padx=12)
        self.p_la = ttk.Label(box)
        self.p_lb = ttk.Label(box)
        self.p_a = tk.StringVar(value=s.get("a", "372 872,781"))
        self.p_b = tk.StringVar(value=s.get("b", "4 457 642,561"))
        self.p_h = tk.StringVar(value=s.get("h", "31,10"))
        self.p_la.grid(row=1, column=0, sticky="w")
        ea = ttk.Entry(box, textvariable=self.p_a, width=20, font=("Consolas", 11))
        ea.grid(row=1, column=1, padx=(6, 14))
        self.p_lb.grid(row=1, column=2, sticky="w")
        eb = ttk.Entry(box, textvariable=self.p_b, width=20, font=("Consolas", 11))
        eb.grid(row=1, column=3, padx=(6, 14))
        ttk.Label(box, text="Υψόμετρο h (m)").grid(row=1, column=4, sticky="w")
        eh = ttk.Entry(box, textvariable=self.p_h, width=10, font=("Consolas", 11))
        eh.grid(row=1, column=5, padx=(6, 14))
        ttk.Button(box, text="Υπολογισμός", style="Accent.TButton", command=self.p_calc).grid(row=1, column=6)
        for e in (ea, eb, eh):
            e.bind("<Return>", lambda _e: self.p_calc())
        self.p_err = ttk.Label(box, text="", style="Err.TLabel")
        self.p_err.grid(row=2, column=0, columnspan=7, sticky="w", pady=(6, 0))
        self._p_labels()

        self.p_out = tk.Text(f, height=9, bg=CAD_BG, fg=CAD_FG, font=("Arial", 13), relief="flat", padx=14, pady=10, insertbackground=CAD_FG)
        self.p_out.pack(fill="x", pady=10)
        bar = ttk.Frame(f)
        bar.pack(fill="x")
        self.p_status = ttk.Label(bar, text="")
        ttk.Button(bar, text="Αντιγραφή κειμένου", command=lambda: self.last_point and self.copy(self.last_text, self.p_status)).pack(side="left")
        ttk.Button(bar, text="Αποθήκευση DXF", command=self.p_dxf).pack(side="left", padx=6)
        ttk.Button(bar, text="Αποθήκευση KML", command=self.p_kml).pack(side="left")
        ttk.Button(bar, text="Άνοιγμα στο Google Maps ↗", command=lambda: self.last_point and webbrowser.open(calc.maps_url(self.last_point))).pack(side="left", padx=6)
        self.p_status.pack(side="left", padx=10)
        ttk.Label(f, text="Συντεταγμένες σε όλα τα συστήματα", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(12, 4))
        self.p_kv = KV(f, height=7)
        self.p_kv.pack(fill="both", expand=True)
        self.last_point = None
        self.last_text = ""
        self.p_calc()

    def _p_labels(self):
        egsa = self.p_mode.get() == "egsa"
        self.p_la.configure(text="E (m)" if egsa else "φ (μοίρες)")
        self.p_lb.configure(text="N (m)" if egsa else "λ (μοίρες)")

    def p_switch(self):
        if self.last_point:
            p = self.last_point
            if self.p_mode.get() == "wgs":
                prev = (self.p_a.get(), self.p_b.get())
                self.p_a.set(dms(p.wphi, 4))
                self.p_b.set(dms(p.wlam, 4))
                self._p_back = (prev, (self.p_a.get(), self.p_b.get()))
            else:
                back = getattr(self, "_p_back", None)
                if back and back[1] == (self.p_a.get(), self.p_b.get()):
                    self.p_a.set(back[0][0])  # ίδιο σημείο: επαναφορά των αρχικών E, N
                    self.p_b.set(back[0][1])
                else:
                    self.p_a.set(fmt(p.E, 3))
                    self.p_b.set(fmt(p.N, 3))
        self._p_labels()
        self.p_calc()

    def p_calc(self):
        self.p_err.configure(text="")
        h = geo.parse_num(self.p_h.get())
        h = h if math.isfinite(h) else 0.0
        if self.p_mode.get() == "egsa":
            E, N = geo.parse_num(self.p_a.get()), geo.parse_num(self.p_b.get())
            if not (math.isfinite(E) and math.isfinite(N)):
                self.p_err.configure(text="Δώστε αριθμητικές τιμές για E και N.")
                return
            if not (-200000 < E < 1200000 and 3000000 < N < 5000000):
                self.p_err.configure(text="Οι E, N είναι εκτός των ορίων της Ελλάδας σε ΕΓΣΑ87. Ελέγξτε αν μπήκαν ανάποδα.")
            p = geo.compute_egsa(E, N, h)
        else:
            a, b = geo.parse_angle(self.p_a.get()), geo.parse_angle(self.p_b.get())
            if not (math.isfinite(a) and math.isfinite(b)):
                self.p_err.configure(text="Δώστε φ και λ σε μοίρες.")
                return
            if not (30 < a < 45 and 15 < b < 33):
                self.p_err.configure(text="Οι φ, λ είναι εκτός της περιοχής της Ελλάδας. Ελέγξτε αν μπήκαν ανάποδα.")
            p = geo.compute_wgs(a, b, h)
        s5, s50 = _sheets(p.E, p.N)
        lines = calc.point_lines(p, s5, s50)
        self.last_point, self.last_text = p, "\n".join(lines)
        self.p_out.configure(state="normal")
        self.p_out.delete("1.0", "end")
        self.p_out.insert("1.0", self.last_text)
        self.p_out.configure(state="disabled")
        self.p_kv.set([
            ("ΕΓΣΑ87 – E, N (m)", f"{fmt(p.E, 3)}   {fmt(p.N, 3)}"),
            ("ΕΓΣΑ87 – φ, λ", f"{dms(p.phi, 4)}   {dms(p.lam, 4)}"),
            ("ΕΓΣΑ87 – φ, λ (δεκαδικές)", f"{fmt(p.phi, 8, False)}   {fmt(p.lam, 8, False)}"),
            ("WGS84 – φ, λ", f"{dms(p.wphi, 4)}   {dms(p.wlam, 4)}"),
            ("WGS84 – φ, λ (δεκαδικές)", f"{fmt(p.wphi, 8, False)}   {fmt(p.wlam, 8, False)}"),
            ("Σύγκλιση γ (μοίρες / grad)", f"{fmt(p.gamma, 7, False)}°   {fmt(p.gamma * 400 / 360, 6, False)} grad"),
            ("Μέση ακτίνα R = √(M·N)", f"{fmt(p.R, 1)} m"),
        ])

    def p_dxf(self):
        if not self.last_point:
            return
        path = self.ask_save(f"stoixeia_simeiou_{_stamp()}.dxf", ".dxf", "DXF")
        if not path:
            return
        p, d, H = self.last_point, export.Dxf(), 2.5
        d.point(p.E, p.N, p.h)
        for i, s in enumerate(self.last_text.split("\n")):
            d.text(p.E + H, p.N - H - i * H * 1.6, H, s)
        d.save(path)
        self.p_status.configure(text=f"Αποθηκεύτηκε: {Path(path).name}", style="Status.TLabel")

    def p_kml(self):
        if not self.last_point:
            return
        path = self.ask_save(f"simeio_{_stamp()}.kml", ".kml", "KML")
        if path:
            p = self.last_point
            export.kml(path, "Στοιχεία σημείου", [(f"E {fmt(p.E, 3)} N {fmt(p.N, 3)}", self.last_text, p.wphi, p.wlam)])
            self.p_status.configure(text=f"Αποθηκεύτηκε: {Path(path).name}", style="Status.TLabel")

    # ---------- Πολλά σημεία ----------
    B_COLS = ["Κωδικός", "E (m)", "N (m)", "H (m)", "φ WGS84", "λ WGS84", "k", "ppm", "γ", "k_h", "k·k_h", "1:5.000", "1:50.000"]

    def tab_batch(self, nb):
        f = ttk.Frame(nb, padding=12)
        nb.add(f, text="Πολλά σημεία")
        self.b_mode = tk.StringVar(value="egsa")
        top = ttk.Frame(f)
        top.pack(fill="x")
        ttk.Radiobutton(top, text="ΕΓΣΑ87 (E, N)", value="egsa", variable=self.b_mode).pack(side="left")
        ttk.Radiobutton(top, text="WGS84 (φ, λ)", value="wgs", variable=self.b_mode).pack(side="left", padx=12)
        ttk.Label(f, text="Ένα σημείο ανά γραμμή: κωδικός, E, N, H (το H είναι προαιρετικό). Διαχωριστικά: κενό, tab ή «;».").pack(anchor="w", pady=(8, 2))
        self.b_in = self.textbox(f, "Σ1 372872.781 4457642.561 31.10\nΣ2 373105.420 4457518.090 28.75\nΣ3 372950.000 4457300.000 35.40", 7)
        self.b_in.pack(fill="x")
        bar = ttk.Frame(f)
        bar.pack(fill="x", pady=8)
        ttk.Button(bar, text="Υπολογισμός", style="Accent.TButton", command=self.b_calc).pack(side="left")
        ttk.Button(bar, text="Άνοιγμα αρχείου…", command=lambda: self.open_into(self.b_in, self.b_calc)).pack(side="left", padx=6)
        ttk.Separator(bar, orient="vertical").pack(side="left", fill="y", padx=8)
        ttk.Button(bar, text="Αντιγραφή για Excel", command=lambda: self.b_rows and self.copy(self.b_kv.text(True), self.b_status)).pack(side="left")
        ttk.Button(bar, text="CSV", command=self.b_csv).pack(side="left", padx=4)
        ttk.Button(bar, text="DXF", command=self.b_dxf).pack(side="left")
        ttk.Button(bar, text="KML", command=self.b_kml).pack(side="left", padx=4)
        self.b_status = ttk.Label(bar, text="")
        self.b_status.pack(side="left", padx=10)
        self.b_kv = KV(f, height=14, cols=[(c, 95 if i else 80) for i, c in enumerate(self.B_COLS)])
        xs = ttk.Scrollbar(self.b_kv, orient="horizontal", command=self.b_kv.tree.xview)
        self.b_kv.tree.configure(xscrollcommand=xs.set)
        xs.grid(row=1, column=0, sticky="we")
        self.b_kv.pack(fill="both", expand=True)
        self.b_rows = []
        self.b_calc()

    def b_calc(self):
        pts, bad = calc.parse_points(self.b_in.get("1.0", "end"), self.b_mode.get() == "wgs")
        self.b_rows = []
        for p in pts:
            r = geo.compute_wgs(p.a, p.b, p.h or 0) if self.b_mode.get() == "wgs" else geo.compute_egsa(p.a, p.b, p.h or 0)
            self.b_rows.append((p, r, *_sheets(r.E, r.N)))
        self.b_kv.set([(p.id, fmt(r.E, 3, False), fmt(r.N, 3, False), "" if p.h is None else fmt(r.h, 2, False),
                        fmt(r.wphi, 8, False), fmt(r.wlam, 8, False), fmt(r.k, 9, False), fmt(r.ppm, 1), dms(r.gamma, 1),
                        "" if p.h is None else fmt(r.kh, 8, False), fmt(r.kc, 9, False), s5, s50)
                       for p, r, s5, s50 in self.b_rows])
        msg = f"{len(pts)} σημεία"
        if bad:
            msg += f" · δεν διαβάστηκαν οι γραμμές {', '.join(map(str, bad[:15]))}"
        self.b_status.configure(text=msg, style="Err.TLabel" if bad else "TLabel")

    def b_csv(self):
        if not self.b_rows:
            return
        path = self.ask_save(f"simeia_{_stamp()}.csv", ".csv", "CSV")
        if path:
            rows = [self.b_kv.tree.item(i, "values") for i in self.b_kv.tree.get_children()]
            export.csv(path, self.B_COLS, rows)
            self.b_status.configure(text=f"Αποθηκεύτηκε: {Path(path).name}", style="Status.TLabel")

    def b_dxf(self):
        if not self.b_rows:
            return
        path = self.ask_save(f"simeia_{_stamp()}.dxf", ".dxf", "DXF")
        if path:
            d = export.Dxf()
            for p, r, *_ in self.b_rows:
                d.point(r.E, r.N, r.h)
                d.text(r.E + 0.5, r.N + 0.5, 1.0, p.id, layer="TOPOMAP_KODIKOI")
            d.save(path)
            self.b_status.configure(text=f"Αποθηκεύτηκε: {Path(path).name}", style="Status.TLabel")

    def b_kml(self):
        if not self.b_rows:
            return
        path = self.ask_save(f"simeia_{_stamp()}.kml", ".kml", "KML")
        if path:
            export.kml(path, "Σημεία", [(p.id, f"ΕΓΣΑ87 E {fmt(r.E, 3)} N {fmt(r.N, 3)}\nk {fmt(r.k, 9, False)}\n1:5.000 {s5}\n1:50.000 {s50}",
                                         r.wphi, r.wlam) for p, r, s5, s50 in self.b_rows])
            self.b_status.configure(text=f"Αποθηκεύτηκε: {Path(path).name}", style="Status.TLabel")

    # ---------- Απόσταση ----------
    def tab_distance(self, nb):
        f = ttk.Frame(nb, padding=12)
        nb.add(f, text="Απόσταση · 2ο θεμελιώδες")
        box = ttk.LabelFrame(f, text="Δύο σημεία σε ΕΓΣΑ87", padding=10)
        box.pack(fill="x")
        ttk.Label(box, text="Σημείο 1", font=("Segoe UI", 10, "bold")).grid(row=0, column=0, sticky="w")
        self.d_v = [self.entry(box, "E₁", "372 872,781", 1, 0), self.entry(box, "N₁", "4 457 642,561", 1, 2), self.entry(box, "H₁", "31,10", 1, 4, 10)]
        ttk.Label(box, text="Σημείο 2", font=("Segoe UI", 10, "bold")).grid(row=2, column=0, sticky="w", pady=(6, 0))
        self.d_v += [self.entry(box, "E₂", "374 210,350", 3, 0), self.entry(box, "N₂", "4 458 315,900", 3, 2), self.entry(box, "H₂", "44,60", 3, 4, 10)]
        ttk.Button(box, text="Υπολογισμός", style="Accent.TButton", command=self.d_calc).grid(row=3, column=6)
        self.d_err = ttk.Label(box, text="", style="Err.TLabel")
        self.d_err.grid(row=4, column=0, columnspan=7, sticky="w")
        bar = ttk.Frame(f)
        bar.pack(fill="x", pady=8)
        self.d_status = ttk.Label(bar, text="")
        ttk.Button(bar, text="Αντιγραφή", command=lambda: self.copy(self.d_kv.text(), self.d_status)).pack(side="left")
        self.d_status.pack(side="left", padx=10)
        self.d_kv = KV(f, height=17)
        self.d_kv.pack(fill="both", expand=True)
        self.d_calc()

    def d_calc(self):
        v = [geo.parse_num(x.get()) for x in self.d_v]
        if not all(math.isfinite(v[i]) for i in (0, 1, 3, 4)):
            self.d_err.configure(text="Συμπληρώστε E και N και για τα δύο σημεία.")
            return
        self.d_err.configure(text="")
        v = [x if math.isfinite(x) else 0.0 for x in v]
        self.d_kv.set(calc.second_rows(calc.second(*v)))

    # ---------- 1ο θεμελιώδες ----------
    def tab_first(self, nb):
        f = ttk.Frame(nb, padding=12)
        nb.add(f, text="1ο θεμελιώδες")
        box = ttk.LabelFrame(f, text="Νέο σημείο από γνωστό σημείο, γωνία διεύθυνσης και απόσταση", padding=10)
        box.pack(fill="x")
        self.t_e = self.entry(box, "E₁ (m)", "372 872,781", 0, 0)
        self.t_n = self.entry(box, "N₁ (m)", "4 457 642,561", 0, 2)
        self.t_h1 = self.entry(box, "H₁ (m)", "31,10", 0, 4, 10)
        self.t_a = self.entry(box, "Γωνία α₁₂", "72,3456", 1, 0)
        ttk.Label(box, text="Μονάδα").grid(row=1, column=2, sticky="w")
        self.t_au = ttk.Combobox(box, state="readonly", values=["grad (gon)", "μοίρες"], width=16)
        self.t_au.current(0)
        self.t_au.grid(row=1, column=3, sticky="w")
        self.t_s = self.entry(box, "Απόσταση S (m)", "1 250,000", 2, 0)
        ttk.Label(box, text="Η απόσταση είναι").grid(row=2, column=2, sticky="w")
        self.t_st = ttk.Combobox(box, state="readonly", values=["οριζόντια εδάφους", "στο επίπεδο ΤΜ87"], width=18)
        self.t_st.current(0)
        self.t_st.grid(row=2, column=3, sticky="w")
        self.t_h2 = self.entry(box, "H₂ (m)", "31,10", 2, 4, 10)
        ttk.Button(box, text="Υπολογισμός", style="Accent.TButton", command=self.t_calc).grid(row=2, column=6)
        self.t_err = ttk.Label(box, text="Η γωνία διεύθυνσης μετριέται από τον βορρά του καννάβου, δεξιόστροφα.")
        self.t_err.grid(row=3, column=0, columnspan=7, sticky="w", pady=(6, 0))
        bar = ttk.Frame(f)
        bar.pack(fill="x", pady=8)
        self.t_status = ttk.Label(bar, text="")
        ttk.Button(bar, text="Αντιγραφή", command=lambda: self.copy(self.t_kv.text(), self.t_status)).pack(side="left")
        ttk.Button(bar, text="Google Maps ↗", command=lambda: self.t_point and webbrowser.open(calc.maps_url(self.t_point))).pack(side="left", padx=6)
        self.t_status.pack(side="left", padx=10)
        self.t_kv = KV(f, height=12)
        self.t_kv.pack(fill="both", expand=True)
        self.t_point = None
        self.t_calc()

    def t_calc(self):
        E1, N1, S = geo.parse_num(self.t_e.get()), geo.parse_num(self.t_n.get()), geo.parse_num(self.t_s.get())
        H1, H2 = geo.parse_num(self.t_h1.get()), geo.parse_num(self.t_h2.get())
        g = self.t_au.current() == 0
        ang = geo.parse_num(self.t_a.get()) if g else geo.parse_angle(self.t_a.get())
        if not all(math.isfinite(x) for x in (E1, N1, S, ang)):
            self.t_err.configure(text="Συμπληρώστε E₁, N₁, γωνία διεύθυνσης και απόσταση.", style="Err.TLabel")
            return
        self.t_err.configure(text="Η γωνία διεύθυνσης μετριέται από τον βορρά του καννάβου, δεξιόστροφα.", style="TLabel")
        H1 = H1 if math.isfinite(H1) else 0.0
        H2 = H2 if math.isfinite(H2) else H1
        a = ang * math.pi / 200 if g else ang * D
        E2, N2, r = calc.first(E1, N1, H1, a, S, self.t_st.current() == 0, H2)
        P = geo.compute_egsa(E2, N2, H2)
        self.t_point = P
        s5, s50 = _sheets(E2, N2)
        self.t_kv.set([
            ("E₂", f"{fmt(E2, 3)} m"), ("N₂", f"{fmt(N2, 3)} m"),
            ("Απόσταση στο επίπεδο ΤΜ87", f"{fmt(r.Sg, 3)} m"),
            ("Οριζόντια απόσταση εδάφους", f"{fmt(r.S, 3)} m"),
            ("Μέσος k̄ (Simpson) · k_h", f"{fmt(r.kbar, 9, False)} · {fmt(r.kh, 8, False)}"),
            ("ΔE, ΔN", f"{fmt(r.dE, 3)} m   {fmt(r.dN, 3)} m"),
            ("Γωνία διεύθυνσης α₂₁", f"{calc.grad(r.a21)}   {calc.deg(r.a21)}"),
            ("WGS84 φ, λ", f"{fmt(P.wphi, 8, False)}   {fmt(P.wlam, 8, False)}"),
            ("Τοπογραφικό Διάγραμμα 1:5.000", s5), ("Φύλλο χάρτη 1:50.000", s50),
        ])

    # ---------- Εμβαδόν ----------
    def tab_area(self, nb):
        f = ttk.Frame(nb, padding=12)
        nb.add(f, text="Εμβαδόν · Επιφάνεια")
        left = ttk.Frame(f)
        left.pack(side="left", fill="y")
        ttk.Label(left, text="Κορυφές: κωδικός, E, N, H (με τη σειρά του περιγράμματος)").pack(anchor="w")
        self.a_in = self.textbox(left, "Κ1 372850.00 4457660.00 31.10\nΚ2 372905.30 4457671.25 36.80\nΚ3 372921.80 4457612.40 33.40\nΚ4 372866.10 4457598.70 27.90", 10)
        self.a_in.configure(width=42)
        self.a_in.pack(fill="x")
        ttk.Label(left, text="Εσωτερικά σημεία με υψόμετρο (προαιρετικά)").pack(anchor="w", pady=(8, 0))
        self.a_int = self.textbox(left, "Ε1 372884.00 4457640.00 34.20", 4)
        self.a_int.configure(width=42)
        self.a_int.pack(fill="x")
        hrow = ttk.Frame(left)
        hrow.pack(fill="x", pady=6)
        ttk.Label(hrow, text="Μέσο υψόμετρο H (κενό = αυτόματα)").pack(side="left")
        self.a_h = tk.StringVar(value="")
        ttk.Entry(hrow, textvariable=self.a_h, width=10, font=("Consolas", 11)).pack(side="left", padx=6)
        bar = ttk.Frame(left)
        bar.pack(fill="x")
        ttk.Button(bar, text="Υπολογισμός", style="Accent.TButton", command=self.a_calc).pack(side="left")
        ttk.Button(bar, text="Άνοιγμα αρχείου…", command=lambda: self.open_into(self.a_in, self.a_calc)).pack(side="left", padx=6)
        bar2 = ttk.Frame(left)
        bar2.pack(fill="x", pady=6)
        ttk.Button(bar2, text="Αντιγραφή για Excel", command=lambda: self.copy(self.a_kv.text() + "\r\n\r\n" + self.a_sides.text(True), self.a_status)).pack(side="left")
        ttk.Button(bar2, text="DXF", command=self.a_dxf).pack(side="left", padx=4)
        ttk.Button(bar2, text="KML", command=self.a_kml).pack(side="left")
        self.a_status = ttk.Label(left, text="", wraplength=330)
        self.a_status.pack(anchor="w")
        right = ttk.Frame(f)
        right.pack(side="left", fill="both", expand=True, padx=(12, 0))
        self.a_kv = KV(right, height=14, cols=(("Μέγεθος", 270), ("Τιμή", 280)))
        self.a_kv.pack(fill="both", expand=True)
        self.a_sides = KV(right, height=6, cols=(("Πλευρά", 80), ("S ΤΜ87 (m)", 85), ("S εδάφους (m)", 95), ("α", 90), ("E αρχής", 95), ("N αρχής", 105)))
        self.a_sides.pack(fill="both", expand=True, pady=(8, 0))
        self.a_res = None
        self.a_pts = []
        self.a_calc()

    def a_calc(self):
        pts, bad = calc.parse_points(self.a_in.get("1.0", "end"))
        inner, bad2 = calc.parse_points(self.a_int.get("1.0", "end"))
        if len(pts) < 3:
            self.a_status.configure(text="Χρειάζονται τουλάχιστον 3 κορυφές.", style="Err.TLabel")
            return
        r = calc.area(pts, inner, geo.parse_num(self.a_h.get()))
        self.a_res, self.a_pts = r, pts
        self.a_kv.set(calc.area_rows(r, *_sheets(r.CE, r.CN)))
        self.a_sides.set([(s[0], fmt(s[1], 3), fmt(s[2], 3), calc.grad(s[3]), fmt(s[4], 3), fmt(s[5], 3)) for s in r.sides])
        msg = []
        if bad:
            msg.append(f"Δεν διαβάστηκαν οι γραμμές κορυφών {', '.join(map(str, bad))}.")
        if bad2:
            msg.append(f"Δεν διαβάστηκαν οι γραμμές εσωτερικών σημείων {', '.join(map(str, bad2))}.")
        self.a_status.configure(text=" ".join(msg), style="Err.TLabel")

    def a_dxf(self):
        r = self.a_res
        if not r:
            return
        path = self.ask_save(f"polygono_{_stamp()}.dxf", ".dxf", "DXF")
        if not path:
            return
        d = export.Dxf()
        d.pline([(p.a, p.b) for p in self.a_pts])
        for p in self.a_pts:
            d.point(p.a, p.b, p.h or 0)
            d.text(p.a + 0.3, p.b + 0.3, 0.8, p.id, layer="TOPOMAP_KODIKOI")
        for i, j, k in r.tris if r.surface is not None else []:
            d.face3d(r.SP[i], r.SP[j], r.SP[k])
        d.text(r.CE, r.CN, 1.2, f"E = {fmt(r.Ag, 2)} m²")
        d.text(r.CE, r.CN - 2, 1.0, f"Eεδ = {fmt(r.Agr, 2)} m²")
        if r.surface is not None:
            d.text(r.CE, r.CN - 4, 1.0, f"Επιφ. = {fmt(r.surface, 2)} m²")
        d.save(path)
        self.a_status.configure(text=f"Αποθηκεύτηκε: {Path(path).name}", style="Status.TLabel")

    def a_kml(self):
        r = self.a_res
        if not r:
            return
        path = self.ask_save(f"polygono_{_stamp()}.kml", ".kml", "KML")
        if not path:
            return
        ll = []
        for p in self.a_pts:
            w = geo.compute_egsa(p.a, p.b)
            ll.append((w.wphi, w.wlam))
        export.kml(path, "Πολύγωνο", [(p.id, "", la, lo) for p, (la, lo) in zip(self.a_pts, ll)],
                   ("Πολύγωνο", f"Εμβαδόν ΤΜ87 {fmt(r.Ag, 2)} m²", ll))
        self.a_status.configure(text=f"Αποθηκεύτηκε: {Path(path).name}", style="Status.TLabel")


def main():
    try:
        import ctypes  # καθαρά γράμματα σε οθόνες υψηλής ανάλυσης (Windows)
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    App().mainloop()
