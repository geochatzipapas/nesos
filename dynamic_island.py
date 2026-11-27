"""
Nesos για Windows & macOS (PySide6)

Αρθρωτό (modular): από τις Ρυθμίσεις → «🧩 Ενότητες» διαλέγεις τι θα χρησιμοποιείς· ό,τι κλείνεις δεν τρέχει.
- Σελίδες (τροχός ποντικιού ή τελίτσες): Αρχική, Καιρός (+ανατολή/δύση, UV, αέρας), Ημερολόγιο, Σκορ (ομάδες ανά διοργάνωση),
  AI, Σύστημα (μπαταρία, Wi-Fi, ένταση, φωτεινότητα, CPU/RAM/δίσκος/δίκτυο, μπαταρία Bluetooth), Clipboard (5),
  Σημειώσεις, Παγκόσμιο ρολόι
- Ειδοποιήσεις: μουσική, mail (προαιρετικά με περίληψη AI), μπαταρία, USB/Bluetooth/Wi-Fi, λήψεις, συναγερμοί συστήματος,
  μικρόφωνο/κάμερα σε χρήση, ένταση/φωτεινότητα (με μπάρα), events ημερολογίου, γκολ/τελικοί
- Equalizer στο pill, 19 θέματα με δική τους μορφή (Χριστούγεννα, Halloween, Matrix, Harry Potter…)
- Wallpaper: φάκελος εικόνων ή Wallpaper Engine (Steam) με επιλογέα, tray icon, αυτόματη εκκίνηση

Εγκατάσταση:   pip install -r requirements.txt
Κλειδιά / κωδικοί: δεξί κλικ στο island → «⚙️ Ρυθμίσεις…» (αποθηκεύονται στο dynamic_island.env, εκτός git).
"""
import sys, os, re, math, time, html, weakref, tempfile, threading, platform, imaplib, email, json, subprocess, asyncio, ctypes
import urllib.request
import random
from pathlib import Path
from collections import deque
from datetime import datetime, date
from email.header import decode_header, make_header

import psutil
if platform.system() == "Windows":
    import ctypes.wintypes

# ΠΡΕΠΕΙ να φορτώνεται πριν διαβαστούν τα MAIL_* (φορτώνει και το ~/.dynamic_island.env)
from integrations import (spotify, google, ai, sports, ensure_env_file, team_view, league_view,
                          shown_leagues, FEEDS, FEED_BY_KEY, get_location, get_forecast, get_air, run_test,
                          save_env, reload_config, ENV_FILE)
import store
from store import (SETTINGS_FILE, NOTES_FILE, load_settings, save_settings, module_on, modules_state,
                   MODULES, PAGE_MODULES, get_follow, set_follow)
import features
import wallpapers
import microbit_link

from PySide6.QtCore import (Qt, QTimer, QRect, QRectF, QPointF, QPropertyAnimation, QAbstractAnimation,
                            QEasingCurve, QObject, Signal, QSize)
from PySide6.QtGui import (QPainter, QColor, QGuiApplication, QFont, QActionGroup,
                           QPixmap, QPainterPath, QCursor, QLinearGradient, QPen, QBrush, QIcon)
from PySide6.QtWidgets import (QApplication, QWidget, QLabel, QHBoxLayout, QVBoxLayout,
                               QMenu, QPushButton, QLayout, QProgressBar,
                               QStackedWidget, QComboBox, QLineEdit, QTextBrowser, QScrollArea, QFrame,
                               QCheckBox, QPlainTextEdit, QListWidget, QListWidgetItem, QFileDialog,
                               QSystemTrayIcon)

# ============================== ΘΕΜΑΤΑ ==============================
# Το island ζωγραφίζεται από δικό μας κώδικα, οπότε κάθε θέμα ορίζει χρώματα + διακοσμητικά εφέ.
# Όλα τα σχέδια είναι ΔΙΚΑ ΜΑΣ (χρώματα, σωματίδια, απλά σχήματα) — κανένα επίσημο λογότυπο ή εικόνα.
_THEMED = weakref.WeakSet()
CUR = None            # το ενεργό θέμα (Theme)


def _hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    """Χρώμα a μετακινημένο κατά t (0..1) προς το b."""
    ra, rb = _hex2rgb(a), _hex2rgb(b)
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(ra, rb))


def qc(hex_, alpha=255):
    c = QColor(hex_)
    c.setAlpha(alpha)
    return c


SERIF = ("Palatino Linotype", "Palatino", "Georgia", "Times New Roman")
MONO = ("Consolas", "Menlo", "Courier New")
SANS = ("Segoe UI", "Helvetica Neue", "Arial")
HEAVY = ("Arial Black", "Impact", "Helvetica Neue")
COMIC = ("Comic Sans MS", "Chalkboard SE", "Segoe Print")
HAND = ("Segoe Print", "Chalkduster", "Comic Sans MS")


class Theme:
    """Κάθε θέμα έχει δικά του: χρώματα, σχήμα (pill / round / sharp / cut), γραμματοσειρά, πάχος περιγράμματος,
    κατεύθυνση διαβάθμισης και εφέ — ώστε να φαίνονται όλα διαφορετικά."""

    def __init__(self, tid, label, bg, fg, accent, bg2=None, border=None, fx=(), extra=None, identity=False,
                 shape="pill", radius=26, font=None, bw=1.4, grad="v"):
        self.id, self.label, self.bg, self.fg, self.accent = tid, label, bg, fg, accent
        self.bg2, self.border, self.fx, self.extra = bg2, border, list(fx), extra
        self.shape, self.radius, self.font, self.bw, self.grad = shape, radius, font, bw, grad
        # αντιστοίχιση των αρχικών (σκούρων) χρωμάτων των stylesheets → χρώματα του θέματος
        self.map = {} if identity else {
            "#ffffff": fg, "white": fg,
            "#dddddd": mix(fg, bg, .14), "#bbbbbb": mix(fg, bg, .28), "#aaaaaa": mix(fg, bg, .38),
            "#8e8e93": mix(fg, bg, .50), "#888888": mix(fg, bg, .50), "#777777": mix(fg, bg, .58),
            "#666666": mix(fg, bg, .66), "#555555": mix(fg, bg, .60),
            "#262628": mix(bg, fg, .13), "#3a3a3d": mix(bg, fg, .21), "#4a4a4e": mix(bg, fg, .29),
            "#1c1c1e": mix(bg, fg, .07), "#333333": mix(bg, fg, .17), "#2a2a2c": mix(bg, fg, .13),
            "#1db954": accent}


THEME_LIST = (
    Theme("default", "⚫ Προεπιλογή (μαύρο)", "#000000", "#ffffff", "#1db954", identity=True),
    Theme("christmas", "🎄 Χριστούγεννα — χιόνι και λαμπάκια", "#0d2b1a", "#ffffff", "#34c759",
          bg2="#2b0d0d", border="#d9363e", fx=[{"k": "snow"}, {"k": "lights"}], extra="xmas",
          font=("Georgia", "Times New Roman")),
    Theme("halloween", "🎃 Halloween — νυχτερίδες και αράχνες", "#1a0b2e", "#ffe8d6", "#ff7518",
          bg2="#0d0518", border="#ff7518", fx=[{"k": "bats"}, {"k": "spiders"}],
          shape="cut", radius=10, font=("Trebuchet MS", "Verdana"), bw=2.0),
    Theme("matrix", "🟩 Matrix — πράσινος κώδικας", "#000a02", "#c9ffd6", "#00ff41",
          border="#0f7a2a", fx=[{"k": "matrix", "c": "#00ff41"}], shape="sharp", radius=4, font=MONO, bw=1.0),
    Theme("neon", "🌈 Neon — εναλλαγή χρωμάτων", "#07070f", "#eaf9ff", "#00e5ff",
          fx=[{"k": "neon", "hue": True}], font=("Segoe UI Semibold", "Helvetica Neue", "Arial"), grad="d"),
    Theme("olympiacos", "🔴 Ολυμπιακός", "#7a0008", "#ffffff", "#ffffff",
          bg2="#3d0004", border="#ffffff", fx=[{"k": "stripes", "c": "#ffffff"},
                                              {"k": "embers", "colors": ["#ffffff", "#ff6b6b"], "n": 22}],
          shape="round", radius=12, font=HEAVY, bw=2.4),
    Theme("arsenal", "🔴 Άρσεναλ", "#b3001b", "#ffffff", "#ffd166", bg2="#6e0011", border="#ffd166",
          fx=[{"k": "lines", "c": "#ffd166", "gap": 9, "a": 30}, {"k": "shine", "c": "#ffe9a8", "a": 70}],
          shape="sharp", radius=7, font=("Georgia", "Times New Roman"), bw=2.2, grad="d"),
    Theme("light", "☀️ Ανοιχτό", "#f5f5f7", "#1c1c1e", "#0a84ff", bg2="#e5e5ea", border="#c7c7cc",
          fx=[{"k": "shine", "c": "#ffffff", "a": 130}], shape="round", radius=18, font=SANS, bw=1.0),
    Theme("stranger", "🔦 Stranger Things (εμπνευσμένο)", "#06060f", "#ffe9e9", "#ff2d3a", bg2="#14020a",
          fx=[{"k": "spores", "colors": ["#ff3b30", "#ff9f0a"], "up": True},
              {"k": "lights", "colors": ["#ff2d3a", "#ffe0b0", "#ff9f0a", "#ff2d3a"]},
              {"k": "neon", "c1": "#ff2d3a", "c2": "#ff2d3a", "flicker": True}],
          shape="cut", radius=8, font=("Georgia", "Times New Roman"), bw=1.6),
    Theme("lotr", "💍 Lord of the Rings (εμπνευσμένο)", "#15100a", "#f3e6c4", "#d4a017", bg2="#1e2a14",
          fx=[{"k": "spores", "colors": ["#ffb84d", "#ffd98a"], "up": True},
              {"k": "runner", "c": "#ffd24d", "speed": 0.09}],
          shape="round", radius=20, font=SERIF, bw=1.8, grad="h", border="#6b5314"),
    Theme("spiderman", "🕷️ Spider-Man (εμπνευσμένο)", "#0a1030", "#ffffff", "#e41e26", bg2="#2a0a12",
          border="#e41e26", fx=[{"k": "hexgrid", "c": "#6aa0ff", "size": 9, "a": 32}, {"k": "web", "c": "#ffffff"}],
          shape="round", radius=14, font=COMIC, bw=2.0, grad="d"),
    Theme("venom", "🖤 Venom (εμπνευσμένο)", "#1c2030", "#f2f4ff", "#8fb0ff", bg2="#07080d",
          border="#cfd8ff", fx=[{"k": "drips", "c": "#000000", "edge": "#ffffff"},
                               {"k": "tendrils", "c": "#000000"}],
          shape="cut", radius=12, font=HEAVY, bw=1.6),
    Theme("carnage", "🩸 Carnage (εμπνευσμένο)", "#2a0508", "#ffe5e7", "#ff1f2d", bg2="#0e0204",
          border="#ff1f2d", fx=[{"k": "drips", "c": "#d4001a", "edge": "#400008"},
                               {"k": "embers", "colors": ["#ff1f2d", "#ff7a7a"], "n": 26}],
          shape="sharp", radius=3, font=HAND, bw=2.4),
    # ---- Harry Potter (εμπνευσμένα· μόνο δικά μας χρώματα και σχέδια, χωρίς λογότυπα ή εικόνες)
    Theme("gryffindor", "🦁 Harry Potter — Γκρίφιντορ (εμπνευσμένο)", "#4a0a0f", "#fff1d0", "#e8b923", bg2="#1c0407",
          border="#e8b923", fx=[{"k": "embers", "colors": ["#ffcf4d", "#ff8a1f"], "n": 30},
                               {"k": "shine", "c": "#ffe08a", "a": 60}],
          shape="round", radius=16, font=SERIF, bw=2.0, grad="d"),
    Theme("slytherin", "🐍 Harry Potter — Σλίθεριν (εμπνευσμένο)", "#06231a", "#e3f0ea", "#c3cdd1", bg2="#020d09",
          border="#2e8b57", fx=[{"k": "spores", "colors": ["#2e8b57", "#7fd6a2"], "up": True, "n": 20},
                               {"k": "snake", "c": "#b9c4c9"}],
          shape="cut", radius=10, font=("Georgia", "Times New Roman"), bw=1.8),
    Theme("ravenclaw", "🦅 Harry Potter — Ρέιβενκλο (εμπνευσμένο)", "#0e1a4a", "#eaf0ff", "#d09a55", bg2="#060b25",
          border="#c28a4b", fx=[{"k": "stars", "colors": ["#cfe0ff", "#ffffff"]}, {"k": "shooting", "c": "#ffffff"}],
          shape="pill", font=SERIF, bw=1.6, grad="d"),
    Theme("hufflepuff", "🦡 Harry Potter — Χάφλπαφ (εμπνευσμένο)", "#f2c61f", "#1f1a05", "#1f1a05", bg2="#d9a50b",
          border="#1f1a05", fx=[{"k": "hexgrid", "c": "#1f1a05", "size": 14, "a": 40, "fill": True},
                               {"k": "spores", "colors": ["#fff3b0"], "up": True, "n": 14}],
          shape="round", radius=22, font=("Trebuchet MS", "Verdana"), bw=2.0),
    Theme("marauders", "🗺️ Harry Potter — Χάρτης των Ιπποτών (εμπνευσμένο)", "#d8c496", "#33220f", "#8b2a1d",
          bg2="#c7b07c", border="#6b4a22", fx=[{"k": "footprints", "c": "#4a3318"}],
          shape="sharp", radius=5, font=("Palatino Linotype", "Palatino", "Georgia"), bw=2.0),
    Theme("patronus", "✨ Harry Potter — Πάτρονους (εμπνευσμένο)", "#04111f", "#e8f6ff", "#9fdcff", bg2="#0a2a44",
          border="#9fdcff", fx=[{"k": "wisps", "c": "#9fdcff"}, {"k": "neon", "c1": "#9fdcff", "c2": "#ffffff"}],
          shape="pill", font=SANS, bw=1.2, grad="h"),
)
THEMES = {t.id: t for t in THEME_LIST}
THEME_ORDER = [t.id for t in THEME_LIST]
CUR = THEMES["default"]

_COLOR_RE = re.compile(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b|\bwhite\b")


def th(s):
    """Αντικαθιστά τα βασικά χρώματα ενός stylesheet / HTML με αυτά του ενεργού θέματος."""
    if not CUR.map:
        return s

    def rep(m):
        t = m.group(0).lower()
        if len(t) == 4 and t[0] == "#":
            t = "#" + "".join(c * 2 for c in t[1:])
        return CUR.map.get(t, m.group(0))
    return _COLOR_RE.sub(rep, s)


def _themed(cls, text=False):
    """Δίνει στην κλάση Qt τη δυνατότητα να αλλάζει χρώματα όταν αλλάζει το θέμα."""
    class T(cls):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self._qss, self._raw = "", None
            _THEMED.add(self)

        def setStyleSheet(self, s):
            self._qss = s
            super().setStyleSheet(th(s))

        if text:
            def setText(self, t):
                self._raw = t
                super().setText(th(t) if "<" in t else t)

        def restyle(self):
            if self._qss:
                super().setStyleSheet(th(self._qss))
            if text and self._raw is not None and "<" in self._raw:
                super().setText(th(self._raw))
    T.__name__ = cls.__name__
    return T


QLabel = _themed(QLabel, text=True)
QPushButton = _themed(QPushButton)
QLineEdit = _themed(QLineEdit)
QTextBrowser = _themed(QTextBrowser)
QProgressBar = _themed(QProgressBar)
QComboBox = _themed(QComboBox)
QPlainTextEdit = _themed(QPlainTextEdit)


def xmas_countdown():
    t = date.today()
    d = (date(t.year, 12, 25) - t).days
    if d == 0:
        return "🎄 Χρόνια πολλά!"
    return f"🎄 {d} ημ." if 0 < d <= 60 else ""


def seasonal_theme(today=None):
    md = ((today or date.today()).month, (today or date.today()).day)
    if md >= (12, 1) or md <= (1, 6):
        return "christmas"
    if (10, 24) <= md <= (11, 1):
        return "halloween"
    return None


def theme_extra():
    return xmas_countdown() if CUR.extra == "xmas" else ""


class FX:
    """Διακοσμητικά εφέ του θέματος· ζωγραφίζονται μέσα στο pill (χωρίς εικόνες, μόνο σχήματα)."""

    def __init__(self):
        self.t, self.kinds, self.s, self.rng = 0.0, [], {}, random.Random(11)

    def reset(self, kinds):
        self.kinds, self.s, self.rng = list(kinds), {}, random.Random(11)

    def draw(self, p, w, h, path, animate, dt):
        if animate:
            self.t += dt
        for k in self.kinds:
            fn = getattr(self, "_" + k["k"], None)
            if fn:
                fn(p, w, h, k, path)

    def _init(self, name, make):
        v = self.s.get(name)
        if v is None:
            v = self.s[name] = make(self.rng)
        return v

    # ---- χιόνι
    def _snow(self, p, w, h, k, path):
        fl = self._init("snow", lambda r: [(r.random(), r.uniform(0, 400), r.uniform(0.8, 2.6),
                                            r.uniform(16, 44), r.uniform(0, 6.28)) for _ in range(70)])
        n = max(6, min(70, int(w * h / 5500)))
        p.setPen(Qt.NoPen)
        for xf, y0, rad, v, ph in fl[:n]:
            y = (y0 + v * self.t) % (h + 6) - 3
            x = xf * w + math.sin(self.t * 0.9 + ph) * 6
            p.setBrush(qc("#ffffff", min(235, int(110 + 90 * rad / 2.6))))
            p.drawEllipse(QPointF(x, y), rad, rad)

    # ---- λαμπάκια γύρω από το pill
    def _lights(self, p, w, h, k, path):
        cols = k.get("colors") or ["#ff3b30", "#34c759", "#ffcc00", "#0a84ff"]
        n = max(8, int(path.length() / 17))
        p.setPen(Qt.NoPen)
        for i in range(n):
            pt = path.pointAtPercent(i / n)
            a = 0.55 + 0.45 * math.sin(self.t * 3.2 + i * 1.7)
            c = cols[i % len(cols)]
            p.setBrush(qc(c, int(60 * a)))
            p.drawEllipse(pt, 5.0, 5.0)
            p.setBrush(qc(c, int(120 + 135 * a)))
            p.drawEllipse(pt, 2.2, 2.2)

    # ---- λάμψη στο περίγραμμα (neon / τρεμόπαιγμα)
    def _neon(self, p, w, h, k, path):
        c1, c2 = k.get("c1", "#00e5ff"), k.get("c2", "#ff2bd6")
        if k.get("hue"):                                  # το χρώμα γυρνάει συνεχώς στον κύκλο των χρωμάτων
            hh = (self.t * 0.09) % 1.0
            c1, c2 = QColor.fromHsvF(hh, .85, 1).name(), QColor.fromHsvF((hh + .45) % 1.0, .85, 1).name()
        if k.get("flicker"):
            st = self._init("flick", lambda r: {"until": 0.0, "last": -1.0})
            if self.t > st["until"] and int(self.t * 7) != int(st["last"] * 7):
                st["last"] = self.t
                if self.rng.random() < 0.18:
                    st["until"] = self.t + self.rng.uniform(0.06, 0.22)
            f = 0.25 if self.t < st["until"] else 0.85 + 0.15 * math.sin(self.t * 2.3)
        else:
            f = 0.72 + 0.28 * math.sin(self.t * 2.0)
        p.setBrush(Qt.NoBrush)
        for width, alpha in ((10, 26), (6, 55), (2.2, 235)):
            g = QLinearGradient(0, 0, w, h)
            g.setColorAt(0, qc(c1, int(alpha * f)))
            g.setColorAt(1, qc(c2, int(alpha * f)))
            p.setPen(QPen(QBrush(g), width))
            p.drawPath(path)

    # ---- «βροχή» κώδικα
    def _matrix(self, p, w, h, k, path):
        col = k.get("c", "#00ff41")
        cols = self._init("mx", lambda r: [(r.uniform(0, 300), r.uniform(35, 95), r.randint(5, 9)) for _ in range(48)])
        f = QFont("Consolas" if OS == "Windows" else "Menlo")
        f.setPixelSize(10)
        p.setFont(f)
        chars = "01ABCDEF<>/+*=#$%"
        for i in range(min(len(cols), max(3, w // 12))):
            y0, v, ln = cols[i]
            head = (y0 + v * self.t) % (h + ln * 11 + 6)
            x = i * 12 + 3
            for j in range(ln):
                y = head - j * 11
                if y < 0 or y > h + 6:
                    continue
                a = int(255 * (1 - j / ln) ** 1.6)
                p.setPen(qc("#e6ffe9" if j == 0 else col, 255 if j == 0 else max(30, a)))
                p.drawText(QPointF(x, y), chars[(i * 7 + int(y // 11) + int(self.t * 3)) % len(chars)])

    # ---- νυχτερίδες
    def _bats(self, p, w, h, k, path):
        bats = self._init("bats", lambda r: [(r.random(), r.uniform(0.2, 0.8), r.uniform(26, 60) * r.choice((-1, 1)),
                                              r.uniform(0, 6.28)) for _ in range(3)])
        s = max(4.0, min(9.0, h / 9))
        p.setPen(Qt.NoPen)
        p.setBrush(qc("#000000", 215))
        for x0, yf, vx, ph in bats:
            x = (x0 * (w + 60) + vx * self.t) % (w + 60) - 30
            y = yf * h + math.sin(self.t * 1.7 + ph) * 3
            flap = math.sin(self.t * 11 + ph)
            p.drawEllipse(QPointF(x, y), s * 0.45, s * 0.6)
            for d in (-1, 1):
                wing = QPainterPath()
                wing.moveTo(x + d * s * 0.3, y)
                wing.quadTo(x + d * s * 1.4, y - s * (0.9 + 0.6 * flap), x + d * s * 2.2, y + s * 0.2)
                wing.quadTo(x + d * s * 1.4, y + s * 0.1, x + d * s * 0.3, y + s * 0.5)
                wing.closeSubpath()
                p.drawPath(wing)

    # ---- αράχνες που κρέμονται
    def _spiders(self, p, w, h, k, path):
        sp = self._init("spiders", lambda r: [(r.uniform(0.12, 0.88), r.uniform(0, 6.28), r.uniform(0.5, 0.9)) for _ in range(2)])
        r_ = max(2.5, min(5.5, h / 14))
        for xf, ph, spd in sp:
            x = xf * w
            y = h * (0.28 + 0.26 * (0.5 + 0.5 * math.sin(self.t * spd + ph)))
            p.setPen(QPen(qc("#ff9b4a", 110), 1))
            p.drawLine(QPointF(x, 0), QPointF(x, y))
            p.setPen(Qt.NoPen)
            p.setBrush(qc("#0b0b0b", 235))
            p.drawEllipse(QPointF(x, y), r_, r_ * 0.9)
            p.setPen(QPen(qc("#0b0b0b", 230), 1))
            for j in range(4):
                dy = (j - 1.5) * r_ * 0.6
                p.drawLine(QPointF(x, y + dy * 0.3), QPointF(x - r_ * 1.9, y + dy - r_ * 0.2))
                p.drawLine(QPointF(x, y + dy * 0.3), QPointF(x + r_ * 1.9, y + dy - r_ * 0.2))

    # ---- σωματίδια που αιωρούνται
    def _spores(self, p, w, h, k, path):
        sp = self._init("spores", lambda r: [(r.random(), r.uniform(0, 400), r.uniform(1.0, 2.8), r.uniform(6, 20),
                                              r.uniform(0, 6.28), r.random()) for _ in range(40)])
        cols, sign = k.get("colors", ["#ffb84d"]), (-1 if k.get("up", True) else 1)
        n = max(8, min(k.get("n", 34), int(w * h / 4200)))
        p.setPen(Qt.NoPen)
        for xf, y0, rad, v, ph, cr in sp[:n]:
            y = (y0 + sign * v * self.t) % (h + 8) - 4
            x = xf * w + math.sin(self.t * 0.7 + ph) * 8
            a = 0.5 + 0.5 * math.sin(self.t * 1.3 + ph)
            c = cols[int(cr * len(cols)) % len(cols)]
            p.setBrush(qc(c, int(35 * a)))
            p.drawEllipse(QPointF(x, y), rad * 3.2, rad * 3.2)
            p.setBrush(qc(c, int(90 + 140 * a)))
            p.drawEllipse(QPointF(x, y), rad, rad)

    # ---- αστέρια που τρεμοπαίζουν
    def _stars(self, p, w, h, k, path):
        st = self._init("stars", lambda r: [(r.random(), r.random(), r.uniform(1.6, 3.8), r.uniform(0, 6.28), r.random())
                                            for _ in range(26)])
        cols, n = k.get("colors", ["#ffffff"]), max(6, min(26, int(w * h / 3600)))
        for xf, yf, s, ph, cr in st[:n]:
            a = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(self.t * 2.1 + ph))
            x, y, c = xf * w, yf * h, cols[int(cr * len(cols)) % len(cols)]
            p.setPen(QPen(qc(c, int(70 + 185 * a)), 1.0))
            p.drawLine(QPointF(x - s, y), QPointF(x + s, y))
            p.drawLine(QPointF(x, y - s), QPointF(x, y + s))
            p.setPen(Qt.NoPen)
            p.setBrush(qc("#ffffff", int(120 + 135 * a)))
            p.drawEllipse(QPointF(x, y), 0.9, 0.9)

    # ---- ιστός αράχνης στη γωνία
    def _web(self, p, w, h, k, path):
        c, R = k.get("c", "#ffffff"), min(h * 1.15, 70.0)
        ox, oy = w - 2.0, 2.0
        angs = [math.pi / 2 + i * (math.pi / 2) / 5 for i in range(6)]
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(qc(c, 70), 1))
        for a in angs:
            p.drawLine(QPointF(ox, oy), QPointF(ox + R * math.cos(a), oy + R * math.sin(a)))
        for rr in (0.3, 0.55, 0.8, 1.0):
            pts = [(ox + R * rr * math.cos(a), oy + R * rr * math.sin(a)) for a in angs]
            for i in range(len(pts) - 1):
                (x1, y1), (x2, y2) = pts[i], pts[i + 1]
                cx, cy = (x1 + x2) / 2 * 0.9 + ox * 0.1, (y1 + y2) / 2 * 0.9 + oy * 0.1     # κρέμεται προς τη γωνία
                q = QPainterPath(QPointF(x1, y1))
                q.quadTo(QPointF(cx, cy), QPointF(x2, y2))
                p.drawPath(q)

    # ---- «σταγόνες» συμβιωτικού από το πάνω άκρο
    def _drips(self, p, w, h, k, path):
        col, edge = k.get("c", "#000000"), k.get("edge")
        n = max(4, int(w / 46))
        p.setBrush(qc(col, 245))
        for i in range(n):
            ph = (i * 2.399) % 6.28
            x = ((i + 0.5) / n + 0.03 * math.sin(ph * 3)) * w
            ln = h * (0.18 + 0.42 * (0.5 + 0.5 * math.sin(self.t * (0.5 + 0.1 * (i % 3)) + ph)))
            wd = 3.2 + (i % 3) * 1.4
            d = QPainterPath()
            d.moveTo(x - wd * 2.2, 0)
            d.quadTo(x - wd * 0.6, wd * 1.5, x - wd * 0.6, wd * 3)
            d.lineTo(x - wd * 0.6, ln)
            d.quadTo(x - wd * 0.6, ln + wd * 1.1, x, ln + wd * 1.1)
            d.quadTo(x + wd * 0.6, ln + wd * 1.1, x + wd * 0.6, ln)
            d.lineTo(x + wd * 0.6, wd * 3)
            d.quadTo(x + wd * 0.6, wd * 1.5, x + wd * 2.2, 0)
            d.closeSubpath()
            p.setPen(QPen(qc(edge, 150), 1) if edge else Qt.NoPen)
            p.drawPath(d)

    # ---- σπίθες που ανεβαίνουν και σβήνουν
    def _embers(self, p, w, h, k, path):
        em = self._init("embers", lambda r: [(r.random(), r.uniform(0, 300), r.uniform(0.9, 2.1), r.uniform(18, 46),
                                              r.uniform(0, 6.28), r.random()) for _ in range(34)])
        cols = k.get("colors", ["#ff9f0a"])
        n = max(6, min(k.get("n", 30), int(w * h / 4200)))
        p.setPen(Qt.NoPen)
        for xf, y0, rad, v, ph, cr in em[:n]:
            life = ((y0 + v * self.t) % (h + 10)) / (h + 10)
            y = h + 4 - life * (h + 10)
            x = xf * w + math.sin(self.t * 1.6 + ph) * 5
            a = (1 - life) ** 0.8
            c = cols[int(cr * len(cols)) % len(cols)]
            p.setBrush(qc(c, int(45 * a)))
            p.drawEllipse(QPointF(x, y), rad * 2.6, rad * 2.6)
            p.setBrush(qc(c, int(70 + 185 * a)))
            r2 = rad * (1 - 0.5 * life)
            p.drawEllipse(QPointF(x, y), r2, r2)

    # ---- λάμψη που διασχίζει διαγώνια το island
    def _shine(self, p, w, h, k, path):
        c, period = k.get("c", "#ffffff"), 5.0
        x = -h + (w + 2 * h) * ((self.t % period) / period)
        g = QLinearGradient(x, 0, x + h * 1.2, h)
        g.setColorAt(0, qc(c, 0))
        g.setColorAt(0.5, qc(c, k.get("a", 60)))
        g.setColorAt(1, qc(c, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(g))
        p.drawRect(QRectF(0, 0, w, h))

    # ---- λεπτές διαγώνιες γραμμές
    def _lines(self, p, w, h, k, path):
        gap = k.get("gap", 9)
        p.setPen(QPen(qc(k.get("c", "#ffffff"), k.get("a", 22)), 1))
        for x in range(-int(h), int(w), gap):
            p.drawLine(QPointF(x, h), QPointF(x + h, 0))

    # ---- φωτεινό σημείο που τρέχει γύρω από το περίγραμμα
    def _runner(self, p, w, h, k, path):
        c, n = k.get("c", "#ffd166"), 26
        head = (self.t * k.get("speed", 0.12)) % 1.0
        p.setPen(Qt.NoPen)
        for i in range(n):
            pt = path.pointAtPercent((head - i * 0.011) % 1.0)
            a = int(255 * (1 - i / n) ** 1.5)
            r = 3.4 * (1 - i / n) + 0.8
            p.setBrush(qc(c, max(0, a // 4)))
            p.drawEllipse(pt, r * 2.2, r * 2.2)
            p.setBrush(qc(c, a))
            p.drawEllipse(pt, r, r)

    # ---- εξάγωνα (κυψέλη / ύφασμα στολής)
    def _hexgrid(self, p, w, h, k, path):
        c, s, a = k.get("c", "#ffffff"), k.get("size", 11), k.get("a", 26)
        dx, dy = s * 1.732, s * 1.5
        pts = [(s * math.cos(math.radians(60 * i - 30)), s * math.sin(math.radians(60 * i - 30))) for i in range(6)]
        p.setPen(QPen(qc(c, a), 1))
        row, y = 0, 0.0
        while y < h + s:
            x = -dx + (dx / 2 if row % 2 else 0)
            while x < w + dx:
                hp = QPainterPath()
                hp.moveTo(x + pts[0][0], y + pts[0][1])
                for px, py in pts[1:]:
                    hp.lineTo(x + px, y + py)
                hp.closeSubpath()
                if k.get("fill"):
                    pulse = 0.5 + 0.5 * math.sin(self.t * 1.1 + x * 0.05 + y * 0.08)
                    p.setBrush(qc(c, int(a * 0.55 * pulse)))
                else:
                    p.setBrush(Qt.NoBrush)
                p.drawPath(hp)
                x += dx
            y += dy
            row += 1

    # ---- φίδι που γλιστρά
    def _snake(self, p, w, h, k, path):
        c, n = k.get("c", "#b9c4c9"), 44
        head = (self.t * 46) % (w + 120) - 30
        p.setPen(Qt.NoPen)
        for i in range(n):
            x = head - i * 3.6
            y = h * 0.74 + math.sin(x / 15 + self.t * 4) * h * 0.13
            f = 1 - i / n
            p.setBrush(qc(c, int(30 + 215 * f)))
            r = 3.4 * f + 0.7
            p.drawEllipse(QPointF(x, y), r, r)
        hx = head
        hy = h * 0.74 + math.sin(hx / 15 + self.t * 4) * h * 0.13
        p.setBrush(qc("#ff3b30", 240))
        p.drawEllipse(QPointF(hx + 2, hy - 1), 0.9, 0.9)

    # ---- αχνάρια που περπατούν
    def _footprints(self, p, w, h, k, path):
        c, step = k.get("c", "#4a3318"), 24.0
        off = (self.t * 24) % (step * 2)
        p.setPen(Qt.NoPen)
        for i in range(int(w / step) + 4):
            x = i * step - off
            if x < -6 or x > w + 6:
                continue
            a = max(0.0, min(1.0, x / (w * 0.9)))
            y = h * (0.72 if i % 2 == 0 else 0.46)
            p.setBrush(qc(c, int(25 + 150 * a)))
            p.drawEllipse(QPointF(x, y), 3.6, 2.1)
            for j in range(4):
                p.drawEllipse(QPointF(x + 5.2, y + (j - 1.5) * 1.3), 0.9, 0.9)

    # ---- λαμπερές «ανάσες» (Patronus)
    def _wisps(self, p, w, h, k, path):
        c = k.get("c", "#9fdcff")
        p.setBrush(Qt.NoBrush)
        for j in range(3):
            q = QPainterPath()
            for i in range(0, 41):
                x = i / 40 * w
                y = h * (0.3 + 0.22 * j) + math.sin(i * 0.33 + self.t * (0.9 + 0.3 * j) + j * 2.1) * h * 0.17
                q.moveTo(x, y) if i == 0 else q.lineTo(x, y)
            for width, alpha in ((7, 20), (3.4, 50), (1.2, 150)):
                p.setPen(QPen(qc(c, alpha), width))
                p.drawPath(q)

    # ---- πεφταστέρια
    def _shooting(self, p, w, h, k, path):
        c = k.get("c", "#ffffff")
        for j in range(2):
            per = 4.6 + j * 2.4
            ph = ((self.t + j * 1.9) % per) / per
            if ph > 0.3:
                continue
            f = ph / 0.3
            x0, y0 = w * (0.12 + 0.4 * j), -4.0
            x, y = x0 + f * w * 0.45, y0 + f * h * 1.3
            g = QLinearGradient(x, y, x - 34, y - 20)
            g.setColorAt(0, qc(c, int(235 * (1 - f * 0.5))))
            g.setColorAt(1, qc(c, 0))
            p.setPen(QPen(QBrush(g), 1.6))
            p.drawLine(QPointF(x, y), QPointF(x - 34, y - 20))

    # ---- πλοκάμια από το κάτω άκρο
    def _tendrils(self, p, w, h, k, path):
        c, n = k.get("c", "#000000"), max(3, int(w / 75))
        p.setBrush(Qt.NoBrush)
        for i in range(n):
            x0, ph = (i + 0.5) / n * w, i * 1.9
            ln = h * (0.34 + 0.24 * math.sin(self.t * 0.9 + ph))
            sw = math.sin(self.t * 1.7 + ph) * 7
            q = QPainterPath(QPointF(x0, h + 2))
            q.cubicTo(x0 + sw, h - ln * 0.4, x0 - sw, h - ln * 0.8, x0 + sw * 0.6, h - ln)
            p.setPen(QPen(qc(c, 235), 3.4, Qt.SolidLine, Qt.RoundCap))
            p.drawPath(q)
            p.setPen(QPen(qc("#ffffff", 40), 1.0, Qt.SolidLine, Qt.RoundCap))
            p.drawPath(q)

    # ---- κάθετες ρίγες
    def _stripes(self, p, w, h, k, path):
        c = k.get("c", "#ffffff")
        p.setPen(Qt.NoPen)
        p.setBrush(qc(c, 16))
        for x in range(0, int(w) + 14, 14):
            p.drawRect(QRectF(x, 0, 7, h))


# ----------------------------- ΡΥΘΜΙΣΕΙΣ -----------------------------
WEATHER_EVERY = 15 * 60       # δευτερόλεπτα
MUSIC_EVERY = 2
MAIL_EVERY = 60
NOTIFY_MS = 3500
CAL_REMINDER_MIN = 10          # υπενθύμιση events: πόσα λεπτά πριν


# Φάκελος wallpapers: <Εικόνες>/wallpaper  (δημιουργείται αυτόματα)
WALLPAPER_DIR = wallpapers.pictures_wallpaper_dir()
# ---------------------------------------------------------------------

OS = platform.system()  # 'Windows' | 'Darwin'


mail_enabled = threading.Event()          # διακόπτης για τον έλεγχο mail (δεξί κλικ)
if load_settings().get("mail_enabled", True):
    mail_enabled.set()


class Bus(QObject):
    notify = Signal(str, str, str, int)   # icon, title, subtitle, ms
    forecast = Signal(object)             # dict: καιρός τώρα + πρόγνωση 5 ημερών
    music = Signal(str, bool)             # "Τίτλος — Καλλιτέχνης", playing
    recent = Signal(list)                 # τελευταία αρχεία (διαδρομές)
    cover = Signal(object)                # bytes εξωφύλλου ('' = κανένα)
    wifi = Signal(str)                    # όνομα δικτύου ('' = αποσυνδεδεμένο)
    sp_state = Signal(object)             # dict με πληροφορίες Spotify ({} = τοπική μουσική)
    events = Signal(object)               # λίστα events Google Calendar
    games = Signal(object)                # dict: {'games': [...], 'status': '...'}
    ai = Signal(str, bool)                # απάντηση AI, επιτυχία
    notify_bar = Signal(str, str, int, int, str)   # icon, τίτλος, ποσοστό 0..100, ms, είδος (vol/bright)
    stats = Signal(object)                # CPU/RAM/δίσκος/δίκτυο
    privacy = Signal(object)              # {"mic": [...], "cam": [...]}
    btbat = Signal(object)                # {συσκευή: ποσοστό μπαταρίας}
    wp_library = Signal(object, object)   # items, we_info  (για τον επιλογέα wallpaper)
    team_names = Signal(str, object, str) # διοργάνωση, ονόματα ομάδων, σφάλμα
    bright = Signal(object)               # φωτεινότητα οθόνης 0..100 ή None
    microbit = Signal(str)                # γραμμή από το micro:bit (BTN:A, SHAKE, TEMP:23, STATUS:1…)


bus = Bus()


# ----------------------------- LOCK KEYS -----------------------------
def lock_states():
    """Επιστρέφει (caps, num). Το num είναι None σε macOS."""
    if OS == "Windows":
        import ctypes
        gks = ctypes.windll.user32.GetKeyState
        return bool(gks(0x14) & 1), bool(gks(0x90) & 1)
    if OS == "Darwin":
        try:
            import Quartz
            flags = Quartz.CGEventSourceFlagsState(Quartz.kCGEventSourceStateHIDSystemState)
            return bool(flags & Quartz.kCGEventFlagMaskAlphaShift), None
        except Exception:
            return False, None
    return False, None


# ------------------------------ ΚΑΙΡΟΣ ------------------------------
def wmo(code):
    table = [
        ({0}, "☀️", "Καθαρός"), ({1, 2}, "🌤️", "Λίγα σύννεφα"), ({3}, "☁️", "Συννεφιά"),
        ({45, 48}, "🌫️", "Ομίχλη"), ({51, 53, 55, 56, 57}, "🌦️", "Ψιλόβροχο"),
        ({61, 63, 65, 66, 67, 80, 81, 82}, "🌧️", "Βροχή"), ({71, 73, 75, 77, 85, 86}, "❄️", "Χιόνι"),
        ({95, 96, 99}, "⛈️", "Καταιγίδα"),
    ]
    for codes, icon, text in table:
        if code in codes:
            return icon, text
    return "🌡️", "—"


weather_wake = threading.Event()   # ξυπνάει το νήμα όταν αλλάξουν οι ρυθμίσεις τοποθεσίας


def weather_loop():
    loc, loc_checked, last_text = None, 0.0, None
    while True:
        wait = WEATHER_EVERY
        if not module_on("weather"):
            time.sleep(4)
            continue
        if weather_wake.is_set():
            weather_wake.clear()
            loc, last_text = None, None
        try:
            if loc is None or time.time() - loc_checked > 1800:      # ξανα-εντοπισμός κάθε 30'
                new = get_location()
                if new:
                    loc = new
                loc_checked = time.time()
            if loc:
                lat, lon, city, auto = loc
                fc = get_forecast(lat, lon)
                if fc:
                    try:
                        fc["air"] = get_air(lat, lon)
                    except Exception:
                        fc["air"] = None
                    fc.update(city=city, auto=auto)
                    bus.forecast.emit(fc)
                    icon, text = wmo(int(fc.get("code") or 0))
                    if last_text is not None and last_text != text:
                        bus.notify.emit(icon, f"{round(fc['temp'])}°C", f"{text} · {city}".strip(" ·"), NOTIFY_MS)
                    last_text = text
                else:
                    wait = 60
            else:
                print("weather: δεν βρέθηκε τοποθεσία (δες WEATHER_LAT/LON στο .env)")
                wait = 60
        except Exception as e:
            print("weather error:", e)
            wait = 60
        weather_wake.wait(wait)


# ------------------------------ ΜΟΥΣΙΚΗ ------------------------------
_mac_app = None   # ποια εφαρμογή παίζει τώρα (Spotify / Music)


async def _win_cover(info):
    """Εξώφυλλο άλμπουμ από το Windows media session (bytes) ή None."""
    try:
        from winsdk.windows.storage.streams import Buffer, DataReader, InputStreamOptions
        ref = info.thumbnail
        if not ref:
            return None
        stream = await ref.open_read_async()
        buf = Buffer(5_000_000)
        await stream.read_async(buf, buf.capacity, InputStreamOptions.READ_AHEAD)
        data = bytearray(buf.length)
        DataReader.from_buffer(buf).read_bytes(data)
        return bytes(data) or None
    except Exception:
        return None


async def _win_media(have_cover_for=None):
    from winsdk.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as MM)
    mgr = await MM.request_async()
    s = mgr.get_current_session()
    if not s:
        return None
    info = await s.try_get_media_properties_async()
    playing = s.get_playback_info().playback_status == 4  # PLAYING
    label = f"{info.title} — {info.artist}" if info.artist else info.title
    cover = await _win_cover(info) if label != have_cover_for else None
    return info.title, info.artist, playing, cover


async def _win_control(cmd):
    from winsdk.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as MM)
    mgr = await MM.request_async()
    s = mgr.get_current_session()
    if not s:
        return
    if cmd == "next":
        await s.try_skip_next_async()
    elif cmd == "prev":
        await s.try_skip_previous_async()
    else:
        await s.try_toggle_play_pause_async()


def _mac_media():
    global _mac_app
    for app in ("Spotify", "Music"):
        script = (f'if application "{app}" is running then\n'
                  f'tell application "{app}"\n'
                  'if player state is playing or player state is paused then\n'
                  'return (player state as text) & "|" & (name of current track) & "|" & (artist of current track)\n'
                  'end if\nend tell\nend if')
        try:
            out = subprocess.run(["osascript", "-e", script], capture_output=True,
                                 text=True, timeout=3).stdout.strip()
        except Exception:
            continue
        if out.count("|") >= 2:
            state, title, artist = out.split("|", 2)
            _mac_app = app
            return title, artist, state == "playing"
    return None


def _mac_cover():
    try:
        if _mac_app == "Spotify":
            url = subprocess.run(
                ["osascript", "-e", 'tell application "Spotify" to return artwork url of current track'],
                capture_output=True, text=True, timeout=3).stdout.strip()
            if url.startswith("http"):
                with urllib.request.urlopen(url, timeout=5) as r:
                    return r.read()
        elif _mac_app == "Music":
            tmp = os.path.join(tempfile.gettempdir(), "di_cover.bin")
            if os.path.exists(tmp):
                os.remove(tmp)
            script = ('tell application "Music" to set d to raw data of artwork 1 of current track\n'
                      f'set f to open for access POSIX file "{tmp}" with write permission\n'
                      'set eof f to 0\nwrite d to f\nclose access f')
            subprocess.run(["osascript", "-e", script], capture_output=True, timeout=5)
            if os.path.exists(tmp):
                with open(tmp, "rb") as fh:
                    return fh.read()
    except Exception as e:
        print("cover error:", e)
    return None


_using_spotify = False   # True όταν το κομμάτι που φαίνεται προέρχεται από το Spotify API


def media_control(cmd):
    """cmd: 'prev' | 'toggle' | 'next' — τρέχει σε νήμα για να μη κολλάει το UI."""
    def run():
        try:
            if _using_spotify:
                spotify.control(cmd)
            elif OS == "Windows":
                asyncio.run(_win_control(cmd))
            elif OS == "Darwin" and _mac_app:
                verb = {"prev": "previous track", "next": "next track", "toggle": "playpause"}[cmd]
                subprocess.run(["osascript", "-e", f'tell application "{_mac_app}" to {verb}'],
                               timeout=3)
        except Exception as e:
            print("media control error:", e)
    threading.Thread(target=run, daemon=True).start()


_winsdk_missing = False


def _local_media(cover_label):
    """Μουσική από το λειτουργικό: (τίτλος, καλλιτέχνης, playing, cover_fn) ή None."""
    global _winsdk_missing
    if OS == "Windows":
        if _winsdk_missing:
            return None
        try:
            import winsdk  # noqa: F401
        except ImportError:
            _winsdk_missing = True
            print("ℹ️ Το πακέτο winsdk δεν είναι εγκατεστημένο: η μουσική από το σύστημα και οι ειδοποιήσεις "
                  "Bluetooth είναι απενεργοποιημένες. Το Spotify API δουλεύει κανονικά. "
                  "Για πλήρεις λειτουργίες χρησιμοποίησε Python 3.12 (δες README).")
            return None
    r = asyncio.run(_win_media(cover_label)) if OS == "Windows" else _mac_media()
    if not (r and r[0]):
        return None
    cover_fn = (lambda: r[3]) if OS == "Windows" else _mac_cover
    return r[0], r[1], r[2], cover_fn


def music_loop():
    global _using_spotify
    last_track = cur_label = cover_label = None
    tries = 0
    while True:
        if not module_on("music"):
            time.sleep(3)
            continue
        res, extra = None, {}
        try:   # 1) Spotify Web API (παίζει σε οποιαδήποτε συσκευή)
            if spotify.connected():
                sp = spotify.playback()
                if sp:
                    res = (sp["title"], sp["artist"], sp["playing"],
                           lambda sp=sp: spotify.cover(sp.get("cover_url")))
                    extra = sp
        except Exception as e:
            print("spotify error:", e)
        if res is None or not res[2]:   # 2) Spotify σε παύση/ανενεργό → δες την τοπική μουσική
            try:
                loc = _local_media(cover_label)
                if loc and (res is None or loc[2]):
                    res, extra = loc, {}
            except Exception as e:
                print("music error:", e)
        _using_spotify = bool(extra)
        bus.sp_state.emit(extra)

        if res:
            title, artist, playing, cover_fn = res
            label = f"{title} — {artist}" if artist else title
            bus.music.emit(label, playing)

            if label != cur_label:                 # νέο κομμάτι: καθάρισε το εξώφυλλο
                cur_label, tries = label, 0
                bus.cover.emit(b"")
            if label != cover_label:
                cover = cover_fn() if cover_fn else None
                if cover:
                    bus.cover.emit(cover)
                    cover_label = label
                else:
                    tries += 1
                    if tries >= 4:                 # σταμάτα να ξαναδοκιμάζεις
                        cover_label = label

            if playing and label != last_track:
                bus.notify.emit("🎵", title, artist or "", NOTIFY_MS)
            if playing:
                last_track = label
        else:
            bus.music.emit("", False)
            cur_label = cover_label = None

        if spotify.oauth.pop_expired():
            bus.notify.emit("🎧", "Spotify", "Η σύνδεση έληξε — ξανασυνδέσου (δεξί κλικ)", 6000)
        time.sleep(3 if spotify.connected() else MUSIC_EVERY)


# ---------------------- ΗΜΕΡΟΛΟΓΙΟ & ΣΚΟΡ (νήματα) -----------------------
calendar_wake = threading.Event()   # ξυπνάει το νήμα αμέσως μετά τη σύνδεση


def calendar_loop():
    while True:
        if not module_on("calendar"):
            time.sleep(4)
            continue
        try:
            if google.oauth.connected():
                ev = google.upcoming()
                if ev is not None:
                    bus.events.emit(ev)
            else:
                bus.events.emit([])
            if google.oauth.pop_expired():
                bus.notify.emit("📅", "Google Calendar", "Η σύνδεση έληξε — ξανασυνδέσου (δεξί κλικ)", 6000)
        except Exception as e:
            print("calendar error:", e)
        calendar_wake.wait(300)
        calendar_wake.clear()


def sports_loop():
    while True:
        if not module_on("sports"):
            time.sleep(4)
            continue
        try:
            games = sports.fetch_all()
            bus.games.emit({"games": games, "status": sports.status_text()})
            for icon, title, sub in sports.changes(games):
                bus.notify.emit(icon, title, sub, 6000)
        except Exception as e:
            print("sports error:", e)
        time.sleep(30)


# ------------------------------- MAIL -------------------------------
def _dec(v):
    try:
        return str(make_header(decode_header(v or "")))
    except Exception:
        return v or ""


def _imap_close(m):
    try:
        m.logout()
    except Exception:
        pass


def mail_cfg():
    """(server, email, κωδικός) — διαβάζονται κάθε φορά, ώστε οι αλλαγές από τις Ρυθμίσεις να ισχύουν αμέσως."""
    return (os.getenv("MAIL_HOST") or "imap.gmail.com", os.getenv("MAIL_USER", ""), os.getenv("MAIL_PASS", ""))


def _mail_summary(m, uid, subject):
    """Περίληψη ενός mail σε μία γραμμή. Το περιεχόμενο στέλνεται στον πάροχο AI (Groq/Gemini) — μόνο αν το ενεργοποίησες."""
    try:
        _, data = m.uid("FETCH", uid, "(BODY.PEEK[HEADER.FIELDS (CONTENT-TYPE CONTENT-TRANSFER-ENCODING MIME-VERSION)] "
                                       "BODY.PEEK[TEXT]<0.6000>)")
        parts = [x for x in data if isinstance(x, tuple)]
        if len(parts) < 2:
            return ""
        text = features.mail_text(parts[0][1], parts[1][1])
        if len(text) < 20:
            return ""
        out = ai.ask([{"role": "user", "content": f"Θέμα: {subject}\n\n{text}"}], features.MAIL_SUMMARY_SYSTEM)
        return re.sub(r"\s+", " ", out).strip().strip('"«»')[:110]
    except Exception as e:
        print("mail summary error:", e)
        return ""


def mail_loop():
    """Μία μόνιμη σύνδεση IMAP (μόνο ανάγνωση) — δεν κάνει login κάθε λεπτό και δεν αλλάζει τίποτα στο mailbox."""
    seen, first, m = set(), True, None
    auth_fails, delay, used_cfg, blocked_cfg = 0, MAIL_EVERY, None, None
    while True:
        cfg = mail_cfg()
        host, user, pw = cfg
        if not mail_enabled.is_set() or not module_on("mail"):   # σε παύση: κλείσε τη σύνδεση και περίμενε
            if m is not None:
                _imap_close(m)
                m = None
            seen, first = set(), True
            mail_enabled.wait(5)
            continue
        if not (user and pw) or cfg == blocked_cfg:      # δεν έχει ρυθμιστεί (ή απέτυχε): περίμενε νέες ρυθμίσεις
            if m is not None:
                _imap_close(m)
                m = None
            seen, first = set(), True
            time.sleep(5)
            continue
        if cfg != used_cfg:                              # νέες ρυθμίσεις → ξεκίνα από την αρχή
            if m is not None:
                _imap_close(m)
                m = None
            seen, first, auth_fails, delay, used_cfg = set(), True, 0, MAIL_EVERY, cfg
        try:
            if m is None:
                m = imaplib.IMAP4_SSL(host, timeout=30)
                m.login(user, pw)
                auth_fails = 0
            m.select("INBOX", readonly=True)                   # readonly: τα mail δεν σημειώνονται ως διαβασμένα
            _, data = m.uid("SEARCH", None, "UNSEEN")
            ids = data[0].split()
            if not first:
                for uid in [i for i in ids if i not in seen][-3:]:
                    _, msg = m.uid("FETCH", uid, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT)])")
                    em = email.message_from_bytes(msg[0][1])
                    sender = _dec(em["From"]).split("<")[0].strip().strip('"') or "Νέο mail"
                    subject = _dec(em["Subject"]) or "(χωρίς θέμα)"
                    sub, ms = subject, NOTIFY_MS + 1500
                    if module_on("mail_ai") and ai.ready():          # προαιρετικό: μία γραμμή περίληψη από AI
                        summary = _mail_summary(m, uid, subject)
                        if summary:
                            sub, ms = "✨ " + summary, NOTIFY_MS + 3500
                    bus.notify.emit("✉️", sender, sub, ms)
            seen, first, delay = set(ids), False, MAIL_EVERY
        except imaplib.IMAP4.error as e:
            _imap_close(m)
            m = None
            if any(w in str(e).upper() for w in ("AUTHENTICATIONFAILED", "INVALID", "LOGIN", "CREDENTIALS")):
                auth_fails += 1
                if auth_fails >= 3:      # σταματάμε για να μη «κλειδώσει» ο λογαριασμός από επαναλαμβανόμενα λάθη
                    blocked_cfg = cfg
                    bus.notify.emit("✉️", "Mail: αποτυχία σύνδεσης",
                                    "Έλεγξε τα στοιχεία στις Ρυθμίσεις (κωδικός εφαρμογής)", 9000)
                    continue
            delay = min(delay * 2, 900)
        except Exception:
            _imap_close(m)
            m = None
            delay = min(delay * 2, 900)
        time.sleep(delay)


# ------------- ΣΤΑΤΙΣΤΙΚΑ, ΣΥΝΑΓΕΡΜΟΙ, ΜΙΚΡΟΦΩΝΟ/ΚΑΜΕΡΑ, ΛΗΨΕΙΣ -------------
STATS_EVERY = 3


def system_loop():
    sampler, tracker, n = features.SysSampler(), features.AlertTracker(STATS_EVERY), 0
    while True:
        want_stats, want_alerts = module_on("system"), module_on("alerts")
        if want_stats or want_alerts:
            try:
                st = sampler.sample()
                n += 1
                if want_stats:
                    bus.stats.emit(st)
                if want_alerts:
                    temp = features.cpu_temp() if n % 10 == 1 else None
                    for icon, title, sub in tracker.check(st, temp):
                        bus.notify.emit(icon, title, sub, 6000)
            except Exception as e:
                print("system stats error:", e)
        time.sleep(STATS_EVERY)


def privacy_loop():
    prev = {"mic": [], "cam": []}
    while True:
        if not module_on("privacy"):
            time.sleep(4)
            continue
        cur = features.privacy_in_use()
        if cur is None:
            return                                   # δεν υποστηρίζεται (macOS)
        bus.privacy.emit(cur)
        for key, icon, name in (("mic", "🎙️", "Μικρόφωνο"), ("cam", "📷", "Κάμερα")):
            if cur[key] and not prev[key]:                  # μόνο ότι χρησιμοποιείται — χωρίς όνομα εφαρμογής
                bus.notify.emit(icon, f"{name} σε χρήση", "", 3000)
        prev = cur
        time.sleep(2)


def downloads_loop():
    watcher = features.DownloadWatcher()
    while True:
        if module_on("downloads"):
            try:
                for name, size in watcher.poll():
                    bus.notify.emit("⬇️", "Η λήψη ολοκληρώθηκε", f"{short(name, 30)} · {features.fmt_size(size)}", 5000)
            except Exception as e:
                print("downloads error:", e)
            time.sleep(3)
        else:
            watcher.ready = False
            time.sleep(4)


# ----------------------- ΣΥΣΚΕΥΕΣ (USB / BT / WI-FI) ------------------
device_event = threading.Event()   # τίθεται από το WM_DEVICECHANGE (Windows)
_bt_warned = False


def _win_wifi():
    out = subprocess.run(["netsh", "wlan", "show", "interfaces"], capture_output=True,
                         timeout=5, creationflags=0x08000000).stdout
    text = out.decode(f"cp{ctypes.windll.kernel32.GetOEMCP()}", "ignore")
    m = re.search(r"^\s*SSID\s*:\s*(.+?)\s*$", text, re.M)
    return m.group(1) if m else None


_VIRTUAL_IF = re.compile(r"vethernet|virtual|vmware|vbox|hyper-v|loopback|bluetooth|tap|tun|vpn|wsl|docker|"
                         r"npcap|pseudo|isatap|teredo|utun|awdl|llw|bridge|vmnet", re.I)


def _has_ipv4(addrs):
    import socket
    for a in addrs:
        if a.family == socket.AF_INET and a.address and not a.address.startswith(("169.254.", "127.", "0.")):
            return True
    return False


def _eth_connected():
    """Όνομα ενσύρματης σύνδεσης (Ethernet) αν υπάρχει ενεργή με έγκυρη IP, αλλιώς None."""
    try:
        stats, addrs = psutil.net_if_stats(), psutil.net_if_addrs()
    except Exception:
        return None
    wired = None
    if OS == "Darwin":
        try:
            out = subprocess.run(["networksetup", "-listallhardwareports"],
                                 capture_output=True, text=True, timeout=5).stdout
            wired = set()
            for port, dev in re.findall(r"Hardware Port: (.+)\nDevice: (\w+)", out):
                if not re.search(r"Wi-Fi|AirPort|Bluetooth|Bridge|iPhone|iPad|VPN", port, re.I):
                    wired.add(dev)
        except Exception:
            wired = None
    for name, st in stats.items():
        if not st.isup or _VIRTUAL_IF.search(name):
            continue
        if wired is not None:
            if name not in wired:
                continue
        elif not re.search(r"ethernet|\blan\b|local area|^eth\d|^en\d|ενσ|σύνδεση τοπικού", name, re.I):
            continue
        if re.search(r"wi-?fi|wireless|wlan|ασύρματ", name, re.I):
            continue
        if _has_ipv4(addrs.get(name, [])):
            return name
    return None


def _net_status():
    """'eth:<όνομα>' (προτεραιότητα στο καλώδιο), 'wifi:<SSID>' ή '' όταν δεν υπάρχει δίκτυο."""
    eth = _eth_connected()
    if eth:
        return "eth:" + eth
    w = _win_wifi() if OS == "Windows" else _mac_wifi()
    return ("wifi:" + w) if w else ""


_mac_wifi_dev = None


def _mac_wifi():
    global _mac_wifi_dev
    if _mac_wifi_dev is None:
        out = subprocess.run(["networksetup", "-listallhardwareports"],
                             capture_output=True, text=True, timeout=5).stdout
        m = re.search(r"Hardware Port: (?:Wi-Fi|AirPort)\s*\nDevice: (\w+)", out)
        _mac_wifi_dev = m.group(1) if m else ""
    if not _mac_wifi_dev:
        return None
    ip = subprocess.run(["ipconfig", "getifaddr", _mac_wifi_dev],
                        capture_output=True, text=True, timeout=5).stdout.strip()
    if not ip:
        return None
    out = subprocess.run(["networksetup", "-getairportnetwork", _mac_wifi_dev],
                         capture_output=True, text=True, timeout=5).stdout
    m = re.search(r"Network:\s*(.+)", out)
    return m.group(1).strip() if m else "Wi-Fi"


def _win_usb():
    ps = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
          "Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue "
          "-Class Mouse,Keyboard,DiskDrive,WPD,Camera,Image,Printer,USB | "
          "Where-Object { $_.FriendlyName -and ($_.Class -ne 'USB' -or "
          "$_.FriendlyName -notmatch 'Hub|Composite|Root|Host Controller|Generic|Mass Storage') } | "
          "ForEach-Object { $_.FriendlyName }")
    out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True,
                         timeout=25, creationflags=0x08000000).stdout.decode("utf-8", "ignore")
    return {l.strip() for l in out.splitlines() if l.strip()}


async def _win_bt():
    from winsdk.windows.devices.enumeration import DeviceInformation
    from winsdk.windows.devices.bluetooth import (
        BluetoothDevice, BluetoothLEDevice, BluetoothConnectionStatus)

    async def find(sel):
        # Η ονομασία της μεθόδου αλλάζει ανά έκδοση winsdk. Η απλή find_all_async δέχεται ΑΚΕΡΑΙΟ (DeviceClass),
        # όχι κείμενο — γι' αυτό δοκιμάζουμε μόνο τις μεθόδους που δέχονται φίλτρο (string).
        last = None
        for name, args in (("find_all_async_aqs_filter", (sel,)),
                           ("find_all_async_aqs_filter_and_additional_properties", (sel, [])),
                           ("find_all_async_with_filter", (sel,))):
            fn = getattr(DeviceInformation, name, None)
            if not fn:
                continue
            try:
                return await fn(*args)
            except TypeError as e:
                last = e
        raise RuntimeError(f"δεν υπάρχει συμβατή μέθοδος αναζήτησης στο winsdk ({last})")

    names = set()
    for cls in (BluetoothDevice, BluetoothLEDevice):
        sel = cls.get_device_selector_from_connection_status(BluetoothConnectionStatus.CONNECTED)
        for d in await find(sel):
            if d.name:
                names.add(d.name)
    return names


def _win_bt_ps():
    """Εφεδρική μέθοδος (PowerShell): συνδεδεμένες συσκευές Bluetooth, όταν το winsdk δεν δουλεύει."""
    ps = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
          "Get-PnpDevice -Class Bluetooth -PresentOnly -ErrorAction SilentlyContinue | "
          "Where-Object { $_.FriendlyName -and ($_.InstanceId -like 'BTHENUM\\DEV_*' -or $_.InstanceId -like 'BTHLE\\DEV_*') } | "
          "ForEach-Object { $p = Get-PnpDeviceProperty -InstanceId $_.InstanceId "
          "-KeyName '{83DA6326-97A6-4088-9453-A1923F573B29} 15' -ErrorAction SilentlyContinue; "
          "if ($p -and $p.Data -eq $true) { $_.FriendlyName } }")
    out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True,
                         timeout=25, creationflags=0x08000000).stdout.decode("utf-8", "ignore")
    return {l.strip() for l in out.splitlines() if l.strip()}


def _mac_profiler():
    for types in (["SPUSBDataType", "SPUSBHostDataType", "SPBluetoothDataType"],
                  ["SPUSBDataType", "SPBluetoothDataType"]):
        try:
            out = subprocess.run(["system_profiler", "-json", *types],
                                 capture_output=True, text=True, timeout=25).stdout
            data = json.loads(out)
        except Exception:
            continue
        usb = set()

        def walk(items):
            for it in items:
                nm = it.get("_name")
                if nm and not re.search(r"Hub|Bus|Controller|Host", nm):
                    usb.add(nm)
                walk(it.get("_items", []))

        for key in ("SPUSBDataType", "SPUSBHostDataType"):
            walk(data.get(key, []))
        bt = set()
        for sec in data.get("SPBluetoothDataType", []):
            for entry in sec.get("device_connected", []):
                bt.update(entry.keys())
        return usb, bt
    return None, None


def devices_loop():
    global _bt_warned
    _bt_use_ps = False
    prev_usb = prev_bt = None
    prev_wifi, wifi_init = None, False
    n, bat_next = 0, 0.0
    while True:
        if not module_on("devices"):
            time.sleep(4)
            continue
        fired = device_event.wait(timeout=5)
        if fired:
            time.sleep(1.0)            # άσε τη συσκευή να «κάτσει»
            device_event.clear()
        n += 1
        try:   # --- Wi-Fi
            wifi = _net_status()
            bus.wifi.emit(wifi)
            if wifi_init and wifi != prev_wifi:
                kind, _, nm = wifi.partition(":")
                if kind == "eth":
                    bus.notify.emit("🔌", "Ethernet", "Συνδέθηκε καλώδιο δικτύου", 3000)
                elif kind == "wifi":
                    bus.notify.emit("📶", "Wi-Fi", f"Συνδέθηκε: {nm}", 3000)
                else:
                    bus.notify.emit("📵", "Δίκτυο", "Χωρίς σύνδεση", 3000)
            prev_wifi, wifi_init = wifi, True
        except Exception as e:
            print("wifi error:", e)

        usb = bt = None
        try:   # --- USB / Bluetooth
            if OS == "Windows":
                try:
                    if _bt_use_ps:
                        raise RuntimeError("ps")
                    bt = asyncio.run(_win_bt())
                except Exception:
                    _bt_use_ps = True                      # το winsdk δεν δουλεύει εδώ → σιωπηλά PowerShell από εδώ και πέρα
                    try:
                        bt = _win_bt_ps()
                    except Exception as e2:
                        bt = None
                        if not _bt_warned:
                            print("bluetooth error:", e2)
                            _bt_warned = True
                if fired or n % 3 == 1 or prev_usb is None:
                    usb = _win_usb()
            elif OS == "Darwin" and (n % 2 == 1 or prev_usb is None):
                usb, bt = _mac_profiler()
        except Exception as e:
            print("devices error:", e)

        if time.time() >= bat_next:                     # μπαταρία Bluetooth συσκευών (κάθε 5′, βαριά εντολή)
            bat_next = time.time() + 300
            try:
                bus.btbat.emit(features.bluetooth_batteries())
            except Exception as e:
                print("bt battery error:", e)

        if usb is not None:
            if prev_usb is not None:
                for nm in sorted(usb - prev_usb)[:3]:
                    bus.notify.emit("🔌", "Συνδέθηκε συσκευή", nm, 3500)
                for nm in sorted(prev_usb - usb)[:3]:
                    bus.notify.emit("⏏️", "Αφαιρέθηκε συσκευή", nm, 3000)
            prev_usb = usb
        if bt is not None:
            if prev_bt is not None:
                for nm in sorted(bt - prev_bt)[:3]:
                    bus.notify.emit("🎧", "Bluetooth", f"Συνδέθηκε: {nm}", 3500)
                for nm in sorted(prev_bt - bt)[:3]:
                    bus.notify.emit("🎧", "Bluetooth", f"Αποσυνδέθηκε: {nm}", 3000)
            prev_bt = bt


def rounded_pixmap(data, size=56, radius=9):
    """Στρογγυλεμένο εξώφυλλο από bytes εικόνας, ή None."""
    pm = QPixmap()
    if not data or not pm.loadFromData(data):
        return None
    pm = pm.scaled(size, size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    out = QPixmap(size, size)
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(0, 0, size, size, radius, radius)
    p.setClipPath(path)
    p.drawPixmap((size - pm.width()) // 2, (size - pm.height()) // 2, pm)
    p.end()
    return out


# ------------------------- ΠΡΟΣΦΑΤΑ ΑΡΧΕΙΑ --------------------------
def open_path(path):
    try:
        if OS == "Windows":
            os.startfile(path)
        else:
            subprocess.run(["open", path])
    except Exception as e:
        print("open error:", e)


def recent_files(n=5):
    paths = []
    try:
        if OS == "Windows":
            ps = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
                  "$s=New-Object -ComObject WScript.Shell;"
                  "Get-ChildItem \"$env:APPDATA\\Microsoft\\Windows\\Recent\" -Filter *.lnk |"
                  " Sort-Object LastWriteTime -Descending | Select-Object -First 60 |"
                  " ForEach-Object { $s.CreateShortcut($_.FullName).TargetPath }")
            out = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                                 capture_output=True, timeout=20,
                                 creationflags=0x08000000).stdout.decode("utf-8", "ignore")
            paths = [l.strip() for l in out.splitlines() if l.strip()]
        elif OS == "Darwin":
            cands = []
            for days in (2, 30):
                out = subprocess.run(
                    ["mdfind", "-onlyin", str(Path.home()),
                     f"kMDItemLastUsedDate >= $time.now(-{days * 86400})"],
                    capture_output=True, text=True, timeout=15).stdout
                cands = [l for l in out.splitlines()
                         if l and "/Library/" not in l and "/." not in l
                         and ".app/" not in l and os.path.isfile(l)]
                if len(cands) >= n:
                    break
            scored = []
            for c in cands[:80]:
                r = subprocess.run(["mdls", "-name", "kMDItemLastUsedDate", "-raw", c],
                                   capture_output=True, text=True, timeout=5).stdout.strip()
                if r and r != "(null)":
                    scored.append((r, c))
            scored.sort(reverse=True)
            paths = [c for _, c in scored]
    except Exception as e:
        print("recent files error:", e)
    out, seen = [], set()
    for pth in paths:
        if pth not in seen and os.path.isfile(pth):
            seen.add(pth)
            out.append(pth)
    return out[:n]


def recent_loop():
    while True:
        if module_on("files"):
            bus.recent.emit(recent_files())
            time.sleep(20)
        else:
            time.sleep(4)


class FileLabel(QLabel):
    def __init__(self):
        super().__init__()
        self.path = None
        self.setCursor(Qt.PointingHandCursor)
        self.setStyleSheet("QLabel{color:#bbb;font-size:12px;} QLabel:hover{color:white;}")

    def set_file(self, path, text=None):
        self.path = path
        name = text or os.path.basename(path)
        self.setText("📄 " + (name if len(name) <= 40 else name[:37] + "…"))
        self.setToolTip(path or "")

    def mousePressEvent(self, e):
        if self.path and e.button() == Qt.LeftButton:
            open_path(self.path)

    def mouseDoubleClickEvent(self, e):
        e.accept()   # να μην αλλάζει wallpaper με διπλό κλικ πάνω σε αρχείο


# --------------------------- WALLPAPER ENGINE ----------------------
class WallpaperEngine(QObject):
    """Εναλλαγή wallpaper: από το φάκελο εικόνων ή από το Wallpaper Engine (Steam), με επιλογή δική σου."""
    changed = Signal(str)   # τίτλος wallpaper · "EMPTY" αν δεν υπάρχει τίποτα · "ERR:…" σε αποτυχία

    def __init__(self):
        super().__init__()
        cfg = load_settings()
        self.enabled = cfg.get("wp_enabled", False)
        self.minutes = cfg.get("wp_minutes", 10)
        self.shuffle = cfg.get("wp_shuffle", False)
        self.selected = list(cfg.get("wp_selected", []))
        self.we_dir = cfg.get("wp_we_dir", "")
        self.index, self._busy = -1, False
        try:
            WALLPAPER_DIR.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            print("wallpaper dir error:", e)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.next)
        self._apply_timer()

    def _save(self):
        save_settings(wp_enabled=self.enabled, wp_minutes=self.minutes, wp_shuffle=self.shuffle,
                      wp_selected=self.selected, wp_we_dir=self.we_dir)

    def _apply_timer(self):
        self.timer.stop()
        if self.enabled:
            self.timer.start(self.minutes * 60 * 1000)

    def set_enabled(self, on):
        self.enabled = bool(on)
        self._save()
        self._apply_timer()
        if self.enabled:
            self.next()

    def set_minutes(self, m):
        self.minutes = m
        self._save()
        self._apply_timer()

    def set_shuffle(self, on):
        self.shuffle = bool(on)
        self._save()

    def set_selected(self, keys):
        self.selected, self.index = list(keys), -1
        self._save()

    def set_we_dir(self, path):
        self.we_dir = str(path or "")
        self._save()

    def items(self):
        """(wallpapers προς εναλλαγή, πληροφορίες Wallpaper Engine). Αν δεν έχεις επιλέξει κάτι → οι εικόνες του φακέλου."""
        lib, info = wallpapers.library(WALLPAPER_DIR, self.we_dir or None)
        if self.selected:
            by = {i.key: i for i in lib}
            chosen = [by[k] for k in self.selected if k in by]
            if chosen:
                return chosen, info
        return [i for i in lib if i.source == "folder"], info

    def next(self):
        if self._busy:
            return
        self._busy = True

        def work():
            try:
                items, info = self.items()
                if not items:
                    self.changed.emit("EMPTY")
                    return
                self.index = wallpapers.pick_next(items, self.index, self.shuffle)
                it = items[self.index]
                ok, msg = wallpapers.apply_item(it, info, self.we_dir or None)
                self.changed.emit(it.title if ok else "ERR:" + msg)
            except Exception as e:
                self.changed.emit("ERR:" + str(e))
            finally:
                self._busy = False
        threading.Thread(target=work, daemon=True).start()

    def apply(self, item):
        """Εφαρμογή ενός συγκεκριμένου wallpaper τώρα (από τον επιλογέα)."""
        def work():
            ok, msg = wallpapers.apply_item(item, None, self.we_dir or None)
            self.changed.emit(item.title if ok else "ERR:" + msg)
        threading.Thread(target=work, daemon=True).start()


class WallpaperPicker(QWidget):
    """Επιλογέας wallpaper: Wallpaper Engine (Steam) + φάκελος εικόνων· τσεκάρεις όσα θες να εναλλάσσονται."""

    CSS = """
        QWidget{background:#1c1c1e;color:#f2f2f7;font-size:13px;}
        QLabel#help{color:#8e8e93;font-size:11px;}
        QLineEdit{background:#2c2c2e;border:1px solid #3a3a3c;border-radius:8px;padding:6px 8px;color:white;}
        QPushButton{background:#3a3a3c;border:none;border-radius:8px;padding:7px 12px;color:white;}
        QPushButton:hover{background:#48484a;}
        QPushButton#primary{background:#0a84ff;}
        QListWidget{background:#1c1c1e;border:none;}
        QListWidget::item{color:#ddd;padding:4px;}
        QListWidget::item:selected{background:#3a3a3d;border-radius:8px;}
    """

    def __init__(self, engine):
        super().__init__()
        self.engine, self.items_by_key, self._todo = engine, {}, []
        self.setWindowTitle("Nesos — Επιλογή wallpaper")
        self.resize(760, 620)
        self.setStyleSheet(self.CSS)
        lay = QVBoxLayout(self)
        self.status = QLabel("⏳ Αναζήτηση wallpapers…")
        self.status.setWordWrap(True)
        self.status.setObjectName("help")
        lay.addWidget(self.status)
        hint = QLabel("Τσέκαρε όσα θες να εναλλάσσονται (Wallpaper Engine + δικές σου εικόνες). Αν δεν τσεκάρεις κανένα, "
                      "εναλλάσσονται οι εικόνες του φακέλου wallpaper. Διπλό κλικ = εφαρμογή αμέσως.")
        hint.setWordWrap(True)
        hint.setObjectName("help")
        lay.addWidget(hint)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Αναζήτηση…")
        self.search.textChanged.connect(self._filter)
        lay.addWidget(self.search)
        self.grid = QListWidget()
        self.grid.setViewMode(QListWidget.ViewMode.IconMode)
        self.grid.setIconSize(QSize(144, 82))
        self.grid.setGridSize(QSize(164, 128))
        self.grid.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.grid.setMovement(QListWidget.Movement.Static)
        self.grid.setWordWrap(True)
        self.grid.itemDoubleClicked.connect(self._apply_item)
        lay.addWidget(self.grid, 1)
        bar = QHBoxLayout()
        for text, slot in (("⟳ Ανανέωση", self.reload), ("Όλα", lambda: self._check_all(True)),
                           ("Κανένα", lambda: self._check_all(False)),
                           ("📁 Φάκελος Wallpaper Engine…", self._pick_we_dir)):
            b = QPushButton(text)
            b.clicked.connect(lambda _=False, f=slot: f())
            bar.addWidget(b)
        bar.addStretch(1)
        save = QPushButton("💾 Αποθήκευση επιλογής")
        save.setObjectName("primary")
        save.clicked.connect(lambda _=False: self._save())
        bar.addWidget(save)
        lay.addLayout(bar)
        self.tick = QTimer(self)
        self.tick.timeout.connect(self._load_icons)

    def reload(self):
        self.status.setText("⏳ Αναζήτηση wallpapers…")
        we_dir = self.engine.we_dir or None
        threading.Thread(target=lambda: bus.wp_library.emit(*wallpapers.library(WALLPAPER_DIR, we_dir)),
                         daemon=True).start()

    def fill(self, items, info):
        self.grid.clear()
        self.items_by_key = {i.key: i for i in items}
        chosen = set(self.engine.selected)
        for it in items:
            li = QListWidgetItem(("🌐 " if it.source == "we" else "🖼️ ") + it.title)
            li.setFlags(li.flags() | Qt.ItemIsUserCheckable)
            li.setCheckState(Qt.Checked if it.key in chosen else Qt.Unchecked)
            li.setData(Qt.UserRole, it.key)
            li.setToolTip(f"{it.kind} · {it.path}")
            self.grid.addItem(li)
        n_we = sum(1 for i in items if i.source == "we")
        if info:
            msg = f"✓ Wallpaper Engine βρέθηκε ({info['dir']}) — {n_we} wallpapers · {len(items) - n_we} εικόνες φακέλου"
        elif OS == "Windows":
            msg = ("Το Wallpaper Engine δεν βρέθηκε (πρέπει να είναι εγκατεστημένο μέσω Steam). Αν είναι σε άλλο φάκελο, "
                   "πάτα «Φάκελος Wallpaper Engine…». Προς το παρόν φαίνονται μόνο οι εικόνες του φακέλου wallpaper.")
        else:
            msg = "Το Wallpaper Engine υπάρχει μόνο σε Windows — εδώ χρησιμοποιείται ο φάκελος εικόνων wallpaper."
        self.status.setText(msg)
        self._todo = list(range(self.grid.count()))
        self.tick.start(15)

    def _load_icons(self):
        for _ in range(10):
            if not self._todo:
                self.tick.stop()
                return
            row = self._todo.pop(0)
            li = self.grid.item(row)
            it = self.items_by_key.get(li.data(Qt.UserRole)) if li else None
            if not it or not it.preview:
                continue
            try:
                if os.path.getsize(it.preview) > 12_000_000:
                    continue
                pm = QPixmap(it.preview)
                if not pm.isNull():
                    li.setIcon(QIcon(pm.scaled(144, 82, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)))
            except Exception:
                pass

    def _filter(self, text):
        t = text.strip().lower()
        for i in range(self.grid.count()):
            li = self.grid.item(i)
            li.setHidden(bool(t) and t not in li.text().lower())

    def _check_all(self, on):
        for i in range(self.grid.count()):
            li = self.grid.item(i)
            if not li.isHidden():
                li.setCheckState(Qt.Checked if on else Qt.Unchecked)

    def _apply_item(self, li):
        it = self.items_by_key.get(li.data(Qt.UserRole))
        if it:
            self.engine.apply(it)

    def _pick_we_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Φάκελος εγκατάστασης Wallpaper Engine (περιέχει το wallpaper64.exe)")
        if d:
            self.engine.set_we_dir(d)
            self.reload()

    def _save(self):
        keys = [self.grid.item(i).data(Qt.UserRole) for i in range(self.grid.count())
                if self.grid.item(i).checkState() == Qt.Checked]
        self.engine.set_selected(keys)
        self.status.setText(f"✓ Αποθηκεύτηκε: {len(keys)} wallpaper στην εναλλαγή." if keys else
                            "✓ Αποθηκεύτηκε: καμία επιλογή — θα εναλλάσσονται οι εικόνες του φακέλου wallpaper.")


# ------------------------ ΒΟΗΘΗΤΙΚΑ ΓΙΑ ΤΑ PAGES -----------------------
DAYS = ("Δευ", "Τρί", "Τετ", "Πέμ", "Παρ", "Σάβ", "Κυρ")


def parse_dt(s):
    d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return d if d.tzinfo else d.astimezone()      # χωρίς ζώνη ώρας → τοπική


def fmt_when(dt, allday=False):
    dt, now = dt.astimezone(), datetime.now().astimezone()
    delta = (dt.date() - now.date()).days
    day = {0: "Σήμερα", 1: "Αύριο", -1: "Χθες"}.get(delta, f"{DAYS[dt.weekday()]} {dt:%d/%m}")
    return day if allday else f"{day} {dt:%H:%M}"


def short(name, n=15):
    return name if len(name) <= n else name[:n - 1] + "…"


def sc(x):
    return "–" if x is None else x


class LinkLabel(QLabel):
    """Ετικέτα (rich text) που ανοίγει έναν σύνδεσμο με κλικ."""

    def __init__(self):
        super().__init__()
        self.url = ""
        self.setTextFormat(Qt.RichText)
        self.setStyleSheet("QLabel{color:#ddd;font-size:12px;}")

    def set_link(self, html_text, url="", tip=""):
        self.url = url
        self.setText(html_text)
        self.setToolTip(tip or url)
        self.setCursor(Qt.PointingHandCursor if url else Qt.ArrowCursor)

    def mousePressEvent(self, e):
        if self.url and e.button() == Qt.LeftButton:
            open_path(self.url)

    def mouseDoubleClickEvent(self, e):
        e.accept()


class Dot(QLabel):
    """Κλικαριζόμενη τελίτσα δείκτη σελίδας."""

    def __init__(self, callback):
        super().__init__("●")
        self.cb = callback
        self.setCursor(Qt.PointingHandCursor)
        self.setContentsMargins(3, 2, 3, 2)
        self.set_active(False)

    def set_active(self, on):
        self.setStyleSheet(f"color:{'#ffffff' if on else '#555555'};font-size:{'11px' if on else '8px'};")

    def mousePressEvent(self, e):
        self.cb()

    def mouseDoubleClickEvent(self, e):
        e.accept()


class ClipLabel(QLabel):
    """Γραμμή του ιστορικού clipboard: κλικ = αντιγραφή ξανά."""

    def __init__(self, callback):
        super().__init__()
        self.cb = callback
        self.setCursor(Qt.PointingHandCursor)
        self.setStyleSheet("QLabel{color:#ddd;font-size:12px;padding:2px 0;} QLabel:hover{color:white;}")

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.cb()

    def mouseDoubleClickEvent(self, e):
        e.accept()


class NoWheelCombo(QComboBox):
    """Το dropdown δεν «τρώει» τον τροχό — ώστε να κυλούν οι σελίδες."""

    def wheelEvent(self, e):
        e.ignore()


# ------------------------------- UI --------------------------------
SERVICES = [   # id, τίτλος, βοήθεια, πεδία (ENV κλειδί, ετικέτα, τύπος: text | secret | choice:a,b)
    dict(id="spotify", title="🎧 Spotify", button="Σύνδεση / Έλεγχος",
         help="Φτιάξε εφαρμογή στο <a href='https://developer.spotify.com/dashboard'>developer.spotify.com/dashboard</a> "
              "με Redirect URI <b>http://127.0.0.1:8888/callback</b>. Ο ιδιοκτήτης χρειάζεται Premium. "
              "Το κουμπί ανοίγει τον browser για την άδεια.",
         fields=[("SPOTIFY_CLIENT_ID", "Client ID", "text")]),
    dict(id="google", title="📅 Google Calendar", button="Σύνδεση / Έλεγχος",
         help="Google Cloud Console → Credentials → OAuth client τύπου <b>Desktop app</b> "
              "(<a href='https://console.cloud.google.com/apis/credentials'>άνοιγμα</a>). "
              "Ενεργοποίησε το Calendar API και πάτα «Publish app» για να μη λήγει η σύνδεση σε 7 ημέρες.",
         fields=[("GOOGLE_CLIENT_ID", "Client ID", "text"), ("GOOGLE_CLIENT_SECRET", "Client Secret", "secret")]),
    dict(id="groq", title="🤖 AI — Groq", button="Έλεγχος σύνδεσης",
         help="Δωρεάν κλειδί, χωρίς κάρτα: <a href='https://console.groq.com/keys'>console.groq.com/keys</a>",
         fields=[("GROQ_API_KEY", "API key", "secret")]),
    dict(id="gemini", title="🤖 AI — Gemini", button="Έλεγχος σύνδεσης",
         help="Δωρεάν κλειδί: <a href='https://aistudio.google.com/apikey'>aistudio.google.com/apikey</a>. "
              "Όταν ο πρώτος πάροχος αποτύχει, δοκιμάζεται ο άλλος.",
         fields=[("GEMINI_API_KEY", "API key", "secret"), ("AI_PROVIDER", "Πρώτος πάροχος", "choice:groq,gemini")]),
    dict(id="apib", title="🏀 API-Basketball (προαιρετικό)", button="Έλεγχος σύνδεσης",
         help="<a href='https://dashboard.api-football.com'>dashboard.api-football.com</a>. Το δωρεάν πλάνο συνήθως "
              "δεν καλύπτει την τρέχουσα σεζόν — ο έλεγχος σου λέει αν το κλειδί σου την καλύπτει.",
         fields=[("API_BASKETBALL_KEY", "API key", "secret")]),
    dict(id="mail", title="✉️ Mail (IMAP, μόνο ανάγνωση)", button="Έλεγχος σύνδεσης",
         help="Για Gmail: server <b>imap.gmail.com</b> και <a href='https://myaccount.google.com/apppasswords'>"
              "κωδικός εφαρμογής</a> (όχι ο κανονικός κωδικός). Η εφαρμογή δεν αλλάζει ούτε διαγράφει τίποτα.",
         fields=[("MAIL_HOST", "IMAP server", "text"), ("MAIL_USER", "Email", "text"),
                 ("MAIL_PASS", "Κωδικός εφαρμογής", "secret")]),
    dict(id="weather", title="🌤️ Τοποθεσία καιρού", button="Έλεγχος",
         help="Άφησέ τα <b>κενά</b> για αυτόματη τοποθεσία (από τη διεύθυνση IP). Συμπλήρωσέ τα μόνο αν θες συγκεκριμένο μέρος.",
         fields=[("WEATHER_LAT", "Γεωγραφικό πλάτος", "text"), ("WEATHER_LON", "Γεωγραφικό μήκος", "text"),
                 ("WEATHER_CITY", "Όνομα πόλης", "text")]),
]


class SettingsWindow(QWidget):
    """Παράθυρο ρυθμίσεων: πεδία για κάθε υπηρεσία, «Έλεγχος σύνδεσης» ανά υπηρεσία και «Αποθήκευση»."""
    result = Signal(str, bool, str)      # υπηρεσία, επιτυχία, μήνυμα (από νήμα → UI)
    saved = Signal()
    theme_changed = Signal()
    open_picker = Signal()

    CSS = """
        QWidget{background:#1c1c1e;color:#f2f2f7;font-size:13px;}
        QLabel#title{font-size:15px;font-weight:600;}
        QLabel#help{color:#8e8e93;font-size:11px;}
        QFrame#card{background:#2c2c2e;border-radius:12px;}
        QLineEdit,QComboBox{background:#1c1c1e;border:1px solid #3a3a3c;border-radius:8px;padding:6px 8px;color:white;}
        QPushButton{background:#3a3a3c;border:none;border-radius:8px;padding:7px 14px;color:white;}
        QPushButton:hover{background:#48484a;}
        QPushButton#primary{background:#0a84ff;}
        QPushButton#primary:hover{background:#2a94ff;}
        QPushButton:disabled{color:#777;}
        QCheckBox{spacing:8px;}
        QScrollArea{border:none;}
        QListWidget{background:#1c1c1e;border:1px solid #3a3a3c;border-radius:8px;}
        QListWidget::item{padding:3px;}
    """

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Nesos — Ρυθμίσεις")
        self.resize(620, 800)
        self.setStyleSheet(self.CSS)
        self.fields, self.status, self.buttons = {}, {}, {}
        outer = QVBoxLayout(self)
        intro = QLabel(f"Τα κλειδιά αποθηκεύονται τοπικά στο αρχείο <b>{html.escape(ENV_FILE.name)}</b>. "
                       "Δοκίμασε κάθε υπηρεσία με «Έλεγχος σύνδεσης» και μετά πάτα <b>Αποθήκευση</b> — "
                       "εφαρμόζονται αμέσως, χωρίς επανεκκίνηση.")
        intro.setWordWrap(True)
        intro.setTextFormat(Qt.RichText)
        intro.setObjectName("help")
        outer.addWidget(intro)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        bl = QVBoxLayout(body)
        bl.setSpacing(10)
        bl.addWidget(self._modules_card())
        bl.addWidget(self._theme_card())
        bl.addWidget(self._teams_card())
        bl.addWidget(self._misc_card())
        for spec in SERVICES:
            bl.addWidget(self._card(spec))
        bl.addStretch(1)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)
        bar = QHBoxLayout()
        self.save_msg = QLabel("")
        self.save_msg.setWordWrap(True)
        btn_save = QPushButton("💾 Αποθήκευση")
        btn_save.setObjectName("primary")
        btn_save.clicked.connect(lambda _=False: self._save())
        btn_close = QPushButton("Κλείσιμο")
        btn_close.clicked.connect(lambda _=False: self.close())
        bar.addWidget(self.save_msg, 1)
        bar.addWidget(btn_save)
        bar.addWidget(btn_close)
        outer.addLayout(bar)
        self.result.connect(self._on_result)
        bus.team_names.connect(self._on_team_names)

    def _new_card(self, title, help_text=None):
        card = QFrame()
        card.setObjectName("card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)
        t = QLabel(title)
        t.setObjectName("title")
        lay.addWidget(t)
        if help_text:
            h = QLabel(help_text)
            h.setObjectName("help")
            h.setWordWrap(True)
            h.setTextFormat(Qt.RichText)
            lay.addWidget(h)
        return card, lay

    # ---- 🧩 ενότητες
    def _modules_card(self):
        card, lay = self._new_card("🧩 Ενότητες — διάλεξε τι θα χρησιμοποιείς",
                                   "Ό,τι κλείνεις δεν εμφανίζεται και δεν τρέχει στο παρασκήνιο (καμία αίτηση, καμία μέτρηση). "
                                   "Η αλλαγή εφαρμόζεται με το «Αποθήκευση».")
        self.mod_checks, group = {}, None
        for m in MODULES:
            if m["group"] != group:
                group = m["group"]
                g = QLabel(group.upper())
                g.setObjectName("help")
                lay.addWidget(g)
            cb = QCheckBox(f"{m['icon']}  {m['title']}")
            cb.setToolTip(m["desc"])
            self.mod_checks[m["id"]] = cb
            lay.addWidget(cb)
            d = QLabel(m["desc"])
            d.setObjectName("help")
            d.setWordWrap(True)
            d.setContentsMargins(26, 0, 0, 2)
            lay.addWidget(d)
        return card

    # ---- ⭐ ομάδες ανά διοργάνωση
    def _teams_card(self):
        card, lay = self._new_card("⭐ Οι ομάδες μου ανά διοργάνωση",
                                   "Διάλεξε διοργάνωση και τσέκαρε τις ομάδες που θες να ακολουθείς <b>εκεί</b>. "
                                   "Π.χ. Άρσεναλ στην Premier League και στο Champions League, Ολυμπιακός μόνο στη Super League. "
                                   "Διοργανώσεις όπου ακολουθείς ομάδα εμφανίζονται και στα Σκορ.")
        self.follow = get_follow()
        self.feed_combo = NoWheelCombo()
        for f in FEEDS:
            self.feed_combo.addItem(f"{f['icon']} {f['label']}", f["key"])
        self.feed_combo.currentIndexChanged.connect(lambda _=0: self._teams_refill())
        lay.addWidget(self.feed_combo)
        self.team_list = QListWidget()
        self.team_list.setFixedHeight(170)
        self.team_list.itemChanged.connect(self._team_toggled)
        lay.addWidget(self.team_list)
        row = QHBoxLayout()
        self.team_add = QLineEdit()
        self.team_add.setPlaceholderText("Δεν τη βλέπεις; Γράψε το όνομά της (όπως φαίνεται στη διοργάνωση)")
        self.team_add.returnPressed.connect(self._team_add)
        b_add = QPushButton("Προσθήκη")
        b_add.clicked.connect(lambda _=False: self._team_add())
        row.addWidget(self.team_add, 1)
        row.addWidget(b_add)
        lay.addLayout(row)
        row2 = QHBoxLayout()
        self.team_load = QPushButton("⟳ Φόρτωση ομάδων της διοργάνωσης")
        self.team_load.clicked.connect(lambda _=False: self._teams_load())
        self.team_status = QLabel("")
        self.team_status.setObjectName("help")
        self.team_status.setWordWrap(True)
        row2.addWidget(self.team_load)
        row2.addWidget(self.team_status, 1)
        lay.addLayout(row2)
        self._teams_refill()
        return card

    def _feed_key(self):
        return self.feed_combo.currentData()

    def _teams_refill(self):
        key = self._feed_key()
        chosen = self.follow.get(key, [])
        names = sorted(set(sports.team_names(key)) | set(chosen), key=str.lower)
        self.team_list.blockSignals(True)
        self.team_list.clear()
        for n in names:
            li = QListWidgetItem(n)
            li.setFlags(li.flags() | Qt.ItemIsUserCheckable)
            li.setCheckState(Qt.Checked if n in chosen else Qt.Unchecked)
            self.team_list.addItem(li)
        self.team_list.blockSignals(False)
        if not names:
            self.team_status.setText("Πάτα «Φόρτωση ομάδων» για να δεις τις ομάδες της διοργάνωσης.")
        elif not sports.team_names(key):
            self.team_status.setText("Μόνο οι ομάδες που έχεις ήδη επιλέξει — πάτα «Φόρτωση» για την πλήρη λίστα.")
        else:
            self.team_status.setText(f"{len(names)} ομάδες · {len(chosen)} επιλεγμένες")

    def _team_toggled(self, _item):
        key = self._feed_key()
        self.follow[key] = [self.team_list.item(i).text() for i in range(self.team_list.count())
                            if self.team_list.item(i).checkState() == Qt.Checked]
        if not self.follow[key]:
            self.follow.pop(key, None)

    def _team_add(self):
        name = self.team_add.text().strip()
        if not name:
            return
        key = self._feed_key()
        lst = self.follow.setdefault(key, [])
        if name not in lst:
            lst.append(name)
        self.team_add.clear()
        self._teams_refill()

    def _teams_load(self):
        key = self._feed_key()
        self.team_load.setEnabled(False)
        self.team_status.setText("⏳ Φόρτωση…")

        def work():
            try:
                bus.team_names.emit(key, sports.load_feed(key), "")
            except Exception as e:
                bus.team_names.emit(key, [], str(e))
        threading.Thread(target=work, daemon=True).start()

    def _on_team_names(self, key, names, err):
        self.team_load.setEnabled(True)
        if err:
            self.team_status.setText(f"⚠️ Δεν φορτώθηκε: {err[:90]}")
        if key == self._feed_key():
            self._teams_refill()

    # ---- 🕒 ρολόι, εκκίνηση, tray, wallpaper
    def _misc_card(self):
        card, lay = self._new_card("🛠️ Ρολόι, εκκίνηση και wallpaper")
        lab = QLabel("Παγκόσμιο ρολόι — πόλεις (έως 6), χωρισμένες με κόμμα, μορφή «Όνομα=Ζώνη»:")
        lab.setObjectName("help")
        lay.addWidget(lab)
        self.clock_edit = QLineEdit()
        self.clock_edit.setPlaceholderText(features.DEFAULT_CITIES)
        lay.addWidget(self.clock_edit)
        self.chk_tray = QCheckBox("🔔 Εικονίδιο στην περιοχή ειδοποιήσεων (tray) — εμφάνιση/απόκρυψη, ρυθμίσεις, έξοδος")
        self.chk_auto_start = QCheckBox("🚀 Αυτόματη εκκίνηση με τον υπολογιστή")
        lay.addWidget(self.chk_tray)
        lay.addWidget(self.chk_auto_start)
        b = QPushButton("🖼️ Επιλογή wallpaper (Wallpaper Engine / φάκελος εικόνων)…")
        b.clicked.connect(lambda _=False: self.open_picker.emit())
        lay.addWidget(b)
        return card

    def _theme_card(self):
        card = QFrame()
        card.setObjectName("card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)
        title = QLabel("🎨 Θέμα εμφάνισης")
        title.setObjectName("title")
        lay.addWidget(title)
        hlp = QLabel("Αλλάζει αμέσως το island — δες το πάνω στην οθόνη. Τα θέματα «εμπνευσμένο» χρησιμοποιούν "
                     "δικά μας χρώματα και σχέδια, όχι επίσημες εικόνες ή λογότυπα.")
        hlp.setObjectName("help")
        hlp.setWordWrap(True)
        lay.addWidget(hlp)
        row = QHBoxLayout()
        lab = QLabel("Θέμα")
        lab.setFixedWidth(150)
        self.theme_combo = NoWheelCombo()
        for tid in THEME_ORDER:
            self.theme_combo.addItem(THEMES[tid].label, tid)
        row.addWidget(lab)
        row.addWidget(self.theme_combo, 1)
        lay.addLayout(row)
        self.chk_auto = QCheckBox("Αυτόματο εποχιακό θέμα (Χριστούγεννα 1/12–6/1, Halloween 24/10–1/11)")
        self.chk_anim = QCheckBox("Κινούμενα εφέ (χιόνι, λαμπάκια, σωματίδια…)")
        lay.addWidget(self.chk_auto)
        lay.addWidget(self.chk_anim)
        self.theme_combo.currentIndexChanged.connect(lambda _=0: self.theme_changed.emit())
        self.chk_auto.toggled.connect(lambda _=False: self.theme_changed.emit())
        self.chk_anim.toggled.connect(lambda _=False: self.theme_changed.emit())
        return card

    def theme_state(self):
        return self.theme_combo.currentData() or "default", self.chk_auto.isChecked(), self.chk_anim.isChecked()

    def _load_theme_controls(self):
        s = load_settings()
        ctrls = (self.theme_combo, self.chk_auto, self.chk_anim)
        for c in ctrls:
            c.blockSignals(True)
        tid = s.get("theme")
        self.theme_combo.setCurrentIndex(THEME_ORDER.index(tid) if tid in THEME_ORDER else 0)
        self.chk_auto.setChecked(bool(s.get("theme_auto", False)))
        self.chk_anim.setChecked(bool(s.get("theme_anim", True)))
        for c in ctrls:
            c.blockSignals(False)

    def _card(self, spec):
        card = QFrame()
        card.setObjectName("card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)
        title = QLabel(spec["title"])
        title.setObjectName("title")
        lay.addWidget(title)
        hlp = QLabel(spec["help"])
        hlp.setObjectName("help")
        hlp.setWordWrap(True)
        hlp.setTextFormat(Qt.RichText)
        hlp.setOpenExternalLinks(True)
        lay.addWidget(hlp)
        for key, label, kind in spec["fields"]:
            row = QHBoxLayout()
            lab = QLabel(label)
            lab.setFixedWidth(150)
            if kind.startswith("choice:"):
                w = NoWheelCombo()
                w.addItems(kind.split(":", 1)[1].split(","))
            else:
                w = QLineEdit()
                if kind == "secret":
                    w.setEchoMode(QLineEdit.EchoMode.Password)
            self.fields[key] = w
            row.addWidget(lab)
            row.addWidget(w, 1)
            if kind == "secret":
                eye = QPushButton("👁")
                eye.setCheckable(True)
                eye.setFixedWidth(40)
                eye.setToolTip("Εμφάνιση / απόκρυψη")
                eye.toggled.connect(lambda on, w=w: w.setEchoMode(
                    QLineEdit.EchoMode.Normal if on else QLineEdit.EchoMode.Password))
                row.addWidget(eye)
            lay.addLayout(row)
        bar = QHBoxLayout()
        btn = QPushButton(spec.get("button", "Έλεγχος σύνδεσης"))
        btn.clicked.connect(lambda _=False, sid=spec["id"]: self._run_test(sid))
        st = QLabel("")
        st.setWordWrap(True)
        bar.addWidget(btn)
        bar.addWidget(st, 1)
        lay.addLayout(bar)
        self.buttons[spec["id"]], self.status[spec["id"]] = btn, st
        return card

    # ---- τιμές πεδίων
    def load_values(self):
        for key, w in self.fields.items():
            v = os.getenv(key, "")
            if isinstance(w, QComboBox):
                w.setCurrentText(v or "groq")
            else:
                w.setText(v)
        for sid in self.status:
            self.status[sid].setText("")
        self.save_msg.setText("")
        self._load_theme_controls()
        st = modules_state()
        for mid, cb in self.mod_checks.items():
            cb.setChecked(st.get(mid, True))
        self.follow = get_follow()
        self._teams_refill()
        cfg = load_settings()
        self.clock_edit.setText(cfg.get("worldclock", features.DEFAULT_CITIES))
        self.chk_tray.setChecked(bool(cfg.get("tray", True)))
        self.chk_auto_start.setChecked(features.autostart_enabled())

    def _values(self):
        return {k: (w.currentText() if isinstance(w, QComboBox) else w.text()).strip()
                for k, w in self.fields.items()}

    # ---- έλεγχος σύνδεσης (σε νήμα, για να μη «παγώνει» το παράθυρο)
    def _set_status(self, sid, text, color):
        self.status[sid].setText(text)
        self.status[sid].setStyleSheet(f"color:{color};font-size:12px;")

    def _run_test(self, sid):
        vals = self._values()
        self.buttons[sid].setEnabled(False)
        self._set_status(sid, "⏳ Έλεγχος… (στο Spotify/Google ολοκλήρωσε την άδεια στον browser)", "#aeaeb2")

        def work():
            try:
                ok, msg = run_test(sid, vals)
            except Exception as e:
                ok, msg = False, str(e)
            self.result.emit(sid, ok, msg)

        threading.Thread(target=work, daemon=True).start()

    def _on_result(self, sid, ok, msg):
        self.buttons[sid].setEnabled(True)
        color = "#ff9f0a" if (ok and "⚠" in msg) else ("#30d158" if ok else "#ff453a")
        self._set_status(sid, ("✓ " if ok else "✗ ") + msg, color)

    # ---- αποθήκευση
    def _save(self):
        try:
            save_env(self._values())
            reload_config()
        except Exception as e:
            self.save_msg.setStyleSheet("color:#ff453a;")
            self.save_msg.setText(f"✗ Δεν αποθηκεύτηκε: {e}")
            return
        msg = "✓ Αποθηκεύτηκε και εφαρμόστηκε."
        color = "#30d158"
        try:
            store.set_modules({mid: cb.isChecked() for mid, cb in self.mod_checks.items()})
            set_follow(self.follow)
            sports.refresh_follow()
            save_settings(worldclock=self.clock_edit.text().strip() or features.DEFAULT_CITIES,
                          tray=self.chk_tray.isChecked())
            want = self.chk_auto_start.isChecked()
            if want != features.autostart_enabled():
                ok, why = features.set_autostart(want)
                if not ok:
                    msg, color = f"✓ Αποθηκεύτηκε · ⚠️ Η αυτόματη εκκίνηση δεν άλλαξε: {why}", "#ff9f0a"
                    self.chk_auto_start.setChecked(features.autostart_enabled())
        except Exception as e:
            msg, color = f"⚠️ Μερική αποθήκευση: {e}", "#ff9f0a"
        self.save_msg.setStyleSheet(f"color:{color};")
        self.save_msg.setText(msg)
        self.saved.emit()


class Island(QWidget):
    WIDTH = 400
    EXPANDED = (400, 86)          # ύψος για ειδοποιήσεις
    COVER_CSS = "background:#1c1c1e;border-radius:9px;font-size:22px;color:#777;"

    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        if OS == "Darwin":
            self.setAttribute(Qt.WA_MacAlwaysShowToolWindow)

        HEAD = "color:#777;font-size:11px;font-weight:600;"
        ROW = "color:#ddd;font-size:12px;"

        # ---- κεφαλίδα (compact + ειδοποιήσεις)
        self.icon = QLabel()
        self.icon.setFont(QFont("Segoe UI Emoji" if OS == "Windows" else "Apple Color Emoji", 26))
        tf = QFont()
        tf.setPixelSize(15)
        tf.setWeight(QFont.Weight.DemiBold)
        self.title = QLabel()
        self.title.setFont(tf)
        self.title.setStyleSheet("color:white;")
        self.sub = QLabel()
        self.sub.setStyleSheet("color:#aaa;font-size:12px;")
        self.nbar = QProgressBar()                # μπάρα έντασης / φωτεινότητας στις ειδοποιήσεις
        self.nbar.setTextVisible(False)
        self.nbar.setRange(0, 100)
        self.nbar.setFixedHeight(6)
        self.nbar.setStyleSheet("QProgressBar{background:#2a2a2c;border:none;border-radius:3px;}"
                                "QProgressBar::chunk{background:#1db954;border-radius:3px;}")
        self.nbar.hide()
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(self.title)
        col.addWidget(self.sub)
        col.addWidget(self.nbar)
        top = QHBoxLayout()
        top.addWidget(self.icon)
        top.addLayout(col, 1)

        # ---- μουσική: εξώφυλλο + έλεγχος (+ ♡ και πρόοδος όταν παίζει από Spotify)
        self.music_box = QWidget()
        ml = QHBoxLayout(self.music_box)
        ml.setContentsMargins(4, 0, 0, 0)
        ml.setSpacing(12)
        self.cover = QLabel("🎵")
        self.cover.setFixedSize(56, 56)
        self.cover.setAlignment(Qt.AlignCenter)
        self.cover.setStyleSheet(self.COVER_CSS)
        mv = QVBoxLayout()
        mv.setSpacing(6)
        self.music_title = QLabel()
        self.music_title.setStyleSheet("color:white;font-size:13px;font-weight:600;")
        ctl = QHBoxLayout()
        ctl.setSpacing(6)
        self.btn_prev = self._btn("⏮", lambda: media_control("prev"))
        self.btn_toggle = self._btn("▶", self._toggle_music)
        self.btn_next = self._btn("⏭", lambda: media_control("next"))
        self.btn_like = self._btn("♡", self._toggle_like)
        self.btn_like.hide()
        for b in (self.btn_prev, self.btn_toggle, self.btn_next, self.btn_like):
            ctl.addWidget(b)
        ctl.addStretch(1)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(4)
        self.progress.setStyleSheet(
            "QProgressBar{background:#2a2a2c;border:none;border-radius:2px;}"
            "QProgressBar::chunk{background:#1db954;border-radius:2px;}")
        self.progress.hide()
        mv.addWidget(self.music_title)
        mv.addLayout(ctl)
        mv.addWidget(self.progress)
        ml.addWidget(self.cover)
        ml.addLayout(mv, 1)

        # ---- ιστορικό ειδοποιήσεων
        self.notif_box = QWidget()
        nl = QVBoxLayout(self.notif_box)
        nl.setContentsMargins(4, 0, 0, 0)
        nl.setSpacing(3)
        nh = QLabel("Ειδοποιήσεις")
        nh.setStyleSheet(HEAD)
        nl.addWidget(nh)
        self.notif_rows = [QLabel() for _ in range(3)]
        for r in self.notif_rows:
            r.setTextFormat(Qt.RichText)
            r.setStyleSheet(ROW)
            nl.addWidget(r)

        # ---- τελευταία αρχεία
        self.files_box = QWidget()
        fl = QVBoxLayout(self.files_box)
        fl.setContentsMargins(4, 0, 0, 0)
        fl.setSpacing(3)
        head = QLabel("Τελευταία αρχεία")
        head.setStyleSheet(HEAD)
        fl.addWidget(head)
        self.file_labels = [FileLabel() for _ in range(5)]
        for fl_label in self.file_labels:
            fl.addWidget(fl_label)

        # ---- σελίδα 0: Αρχική = μουσική + ειδοποιήσεις + αρχεία
        self.page_home = QWidget()
        hl = QVBoxLayout(self.page_home)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(10)
        for w in (self.music_box, self.notif_box, self.files_box):
            hl.addWidget(w)
        hl.addStretch(1)

        # ---- σελίδα 1: Καιρός
        self.page_wx = QWidget()
        wl = QVBoxLayout(self.page_wx)
        wl.setContentsMargins(4, 0, 0, 0)
        wl.setSpacing(8)
        self.wx_now = QLabel()
        self.wx_now.setTextFormat(Qt.RichText)
        self.wx_now.setStyleSheet("color:white;")
        wl.addWidget(self.wx_now)
        self.wx_rows = [QLabel() for _ in range(5)]
        for r in self.wx_rows:
            r.setTextFormat(Qt.RichText)
            r.setStyleSheet("color:#ddd;font-size:13px;")
            wl.addWidget(r)
        self.wx_extra = QLabel()
        self.wx_extra.setTextFormat(Qt.RichText)
        self.wx_extra.setStyleSheet("color:#ddd;font-size:12px;")
        wl.addWidget(self.wx_extra)
        self.wx_loc = QLabel()
        self.wx_loc.setStyleSheet("color:#777;font-size:11px;")
        wl.addWidget(self.wx_loc)
        wl.addStretch(1)

        # ---- σελίδα 2: Ημερολόγιο
        self.page_cal = QWidget()
        cl = QVBoxLayout(self.page_cal)
        cl.setContentsMargins(4, 0, 0, 0)
        cl.setSpacing(6)
        self.cal_head = QLabel()
        self.cal_head.setStyleSheet(HEAD)
        cl.addWidget(self.cal_head)
        self.cal_rows = [LinkLabel() for _ in range(6)]
        for r in self.cal_rows:
            cl.addWidget(r)
        cl.addStretch(1)

        # ---- σελίδα 3: Σκορ (5 προηγούμενοι + 5 επόμενοι ανά ομάδα/πρωτάθλημα)
        self.page_sports = QWidget()
        sl = QVBoxLayout(self.page_sports)
        sl.setContentsMargins(4, 0, 0, 0)
        sl.setSpacing(4)
        self.sport_combo = NoWheelCombo()
        self.sport_choices = []
        self.sport_combo.setStyleSheet(
            "QComboBox{background:#1c1c1e;color:white;border:1px solid #333;border-radius:8px;"
            "padding:3px 8px;font-size:12px;}"
            "QComboBox QAbstractItemView{background:#1c1c1e;color:white;"
            "selection-background-color:#3a3a3d;}")
        self.sport_combo.currentIndexChanged.connect(lambda _=0: self._render_sports())
        self._rebuild_sport_combo()
        sl.addWidget(self.sport_combo)
        self.sport_rows = [QLabel() for _ in range(16)]
        for r in self.sport_rows:
            r.setTextFormat(Qt.RichText)
            r.setStyleSheet(ROW)
            sl.addWidget(r)
        self.sport_status = QLabel()
        self.sport_status.setWordWrap(True)
        self.sport_status.setStyleSheet("color:#666;font-size:10px;")
        sl.addWidget(self.sport_status)
        sl.addStretch(1)

        # ---- σελίδα 4: AI (δωρεάν πάροχος)
        self.page_ai = QWidget()
        al = QVBoxLayout(self.page_ai)
        al.setContentsMargins(4, 0, 0, 0)
        al.setSpacing(6)
        self.ask_input = QLineEdit()
        self.ask_input.setPlaceholderText("Ρώτα το AI… Enter για αποστολή")
        self.ask_input.setStyleSheet(
            "QLineEdit{background:#1c1c1e;color:white;border:1px solid #333;border-radius:10px;"
            "padding:6px 10px;font-size:13px;}")
        self.ask_input.returnPressed.connect(self._send_ai)
        self.ai_out = QTextBrowser()
        self.ai_out.setOpenExternalLinks(True)
        self.ai_out.setFixedHeight(190)
        self.ai_out.setStyleSheet("QTextBrowser{background:transparent;color:#ddd;border:none;font-size:13px;}")
        self.ai_out.setMarkdown("*Γράψε μια ερώτηση και πάτα Enter.*")
        clr = QHBoxLayout()
        clr.addWidget(self._btn("🗑 Νέα συζήτηση", self._clear_ai))
        clr.addStretch(1)
        self.ai_combo = NoWheelCombo()
        for pname in ai.available():
            self.ai_combo.addItem("🤖 " + ai.name(pname))
        if ai.available():
            self.ai_combo.setCurrentIndex(ai.available().index(ai.current))
        self.ai_combo.setStyleSheet(
            "QComboBox{background:#1c1c1e;color:white;border:1px solid #333;border-radius:8px;"
            "padding:3px 8px;font-size:12px;}"
            "QComboBox QAbstractItemView{background:#1c1c1e;color:white;selection-background-color:#3a3a3d;}")
        self.ai_combo.currentIndexChanged.connect(lambda i=0: self._set_ai_provider(i))
        self.ai_combo.setVisible(len(ai.available()) > 0)
        al.addWidget(self.ai_combo)
        self.ai_status = QLabel(ai.status_text() or ai.missing_hint())
        self.ai_status.setWordWrap(True)
        self.ai_status.setStyleSheet("color:#666;font-size:10px;")
        al.addWidget(self.ai_status)
        al.addWidget(self.ask_input)
        al.addWidget(self.ai_out)
        al.addLayout(clr)
        al.addStretch(1)

        # ---- σελίδα 5: Σύστημα (μπαταρία, Wi-Fi, ένταση, φωτεινότητα, CPU/RAM/δίσκος/δίκτυο)
        self.page_sys = QWidget()
        yl = QVBoxLayout(self.page_sys)
        yl.setContentsMargins(4, 0, 0, 0)
        yl.setSpacing(6)
        self.sys_label = QLabel()
        self.sys_label.setTextFormat(Qt.RichText)
        self.sys_label.setStyleSheet("color:#ddd;font-size:13px;")
        yl.addWidget(self.sys_label)
        self.vol_row, self.vol_icon, self.vol_bar = self._bar_row("🔊")
        self.bri_row, self.bri_icon, self.bri_bar = self._bar_row("☀️")
        yl.addWidget(self.vol_row)
        yl.addWidget(self.bri_row)
        self.stats_label = QLabel()
        self.stats_label.setTextFormat(Qt.RichText)
        self.stats_label.setStyleSheet("color:#ddd;font-size:12px;")
        yl.addWidget(self.stats_label)
        yl.addStretch(1)

        # ---- σελίδα 6: Ιστορικό clipboard (μόνο στη μνήμη)
        self.page_clip = QWidget()
        kl = QVBoxLayout(self.page_clip)
        kl.setContentsMargins(4, 0, 0, 0)
        kl.setSpacing(5)
        self.clip_head = QLabel("Κάνε κλικ σε ένα για να το αντιγράψεις ξανά")
        self.clip_head.setStyleSheet(HEAD)
        kl.addWidget(self.clip_head)
        self.clip_rows = [ClipLabel(lambda i=i: self._clip_pick(i)) for i in range(5)]
        for r in self.clip_rows:
            kl.addWidget(r)
        ck = QHBoxLayout()
        ck.addWidget(self._btn("🗑 Καθαρισμός", self._clip_clear))
        ck.addStretch(1)
        kl.addLayout(ck)
        self.clip_note = QLabel("Δεν αποθηκεύεται στον δίσκο. Αγνοούνται οι κωδικοί από διαχειριστές κωδικών.")
        self.clip_note.setWordWrap(True)
        self.clip_note.setStyleSheet("color:#666;font-size:10px;")
        kl.addWidget(self.clip_note)
        kl.addStretch(1)
        self.clip_hist, self._clip_self = [], False

        # ---- σελίδα 7: Γρήγορες σημειώσεις (τοπικό αρχείο)
        self.page_notes = QWidget()
        nl2 = QVBoxLayout(self.page_notes)
        nl2.setContentsMargins(4, 0, 0, 0)
        nl2.setSpacing(5)
        self.notes_edit = QPlainTextEdit()
        self.notes_edit.setPlaceholderText("Γράψε μια σημείωση… αποθηκεύεται αυτόματα")
        self.notes_edit.setFixedHeight(200)
        self.notes_edit.setStyleSheet(
            "QPlainTextEdit{background:#1c1c1e;color:white;border:1px solid #333;border-radius:10px;"
            "padding:6px 8px;font-size:13px;}")
        try:
            self.notes_edit.setPlainText(NOTES_FILE.read_text("utf-8"))
        except Exception:
            pass
        self.notes_state = QLabel("")
        self.notes_state.setStyleSheet("color:#666;font-size:10px;")
        self.notes_timer = QTimer(self)
        self.notes_timer.setSingleShot(True)
        self.notes_timer.timeout.connect(self._save_notes)
        self.notes_edit.textChanged.connect(lambda: self.notes_timer.start(700))
        nl2.addWidget(self.notes_edit)
        nl2.addWidget(self.notes_state)
        nl2.addStretch(1)

        # ---- σελίδα 8: Παγκόσμιο ρολόι
        self.page_clock = QWidget()
        tl = QVBoxLayout(self.page_clock)
        tl.setContentsMargins(4, 0, 0, 0)
        tl.setSpacing(8)
        self.clock_rows = [QLabel() for _ in range(6)]
        for r in self.clock_rows:
            r.setTextFormat(Qt.RichText)
            r.setStyleSheet("color:#ddd;font-size:14px;")
            tl.addWidget(r)
        self.clock_note = QLabel("Οι πόλεις αλλάζουν από τις Ρυθμίσεις → Παγκόσμιο ρολόι.")
        self.clock_note.setStyleSheet("color:#666;font-size:10px;")
        tl.addWidget(self.clock_note)
        tl.addStretch(1)

        # ---- στοίβα σελίδων + τελίτσες στο κάτω μέρος (οι σελίδες εξαρτώνται από τις ενεργές ενότητες)
        self.stack = QStackedWidget()
        self.page_defs = [("home", "🏠", "Αρχική", self.page_home), ("weather", "🌤️", "Καιρός", self.page_wx),
                          ("calendar", "📅", "Ημερολόγιο", self.page_cal), ("sports", "⚽", "Σκορ", self.page_sports),
                          ("ai", "🤖", "AI", self.page_ai), ("system", "💻", "Σύστημα", self.page_sys),
                          ("clipboard", "📋", "Clipboard", self.page_clip), ("notes", "📝", "Σημειώσεις", self.page_notes),
                          ("worldclock", "🕒", "Παγκόσμιο ρολόι", self.page_clock)]
        self.pages, self.dots = [], []
        self.page_title = QLabel()
        self.page_title.setStyleSheet("color:#888;font-size:11px;font-weight:600;")
        self.dots_layout = QHBoxLayout()
        self.dots_layout.setSpacing(2)
        self.dots_layout.addStretch(1)
        self.dots_layout.addStretch(1)
        self.body = QWidget()
        bl = QVBoxLayout(self.body)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(8)
        bl.addWidget(self.page_title)
        bl.addWidget(self.stack)
        bl.addLayout(self.dots_layout)
        self.body.hide()

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 10, 20, 10)
        lay.setSpacing(8)
        lay.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        lay.addLayout(top)
        lay.addWidget(self.body)

        # ---- κατάσταση
        self.queue, self.busy, self.hover = deque(), False, False
        self.track, self.playing = "", False
        self.recent, self.wifi, self.bat = [], "", None
        self.bat_state = {"plugged": None, "w20": False, "w10": False, "full": False}
        self.spot, self.events, self.games = {}, [], []
        self.forecast, self.sports_status = None, ""
        self.notif_log = deque(maxlen=30)
        self.ai_history, self.ai_q = [], ""
        self.cal_notified, self.tab = set(), 0
        self.stats, self.priv, self.btbat, self.bt_warned = None, {"mic": [], "cam": []}, {}, set()
        self.vol, self.bri, self.cur_kind = None, None, None
        self.mb_temp = None
        self.mb = microbit_link.MicroBitLink(lambda line: bus.microbit.emit(line), lambda: module_on("microbit"))
        self.eq, self.eq_last = [0.1] * 5, 0.0
        self.settings_win, self.picker_win, self.tray = None, None, None
        self.next_timer = QTimer(self)
        self.next_timer.setSingleShot(True)
        self.next_timer.timeout.connect(self._next)
        self.fx, self.anim_on, self._last_paint = FX(), True, time.monotonic()
        self.fx_timer = QTimer(self)
        self.fx_timer.setInterval(40)
        self.fx_timer.timeout.connect(self.update)
        self._wheel_acc, self._wheel_t = 0, 0.0
        self.locks = lock_states()

        self.wp = WallpaperEngine()
        self.wp.changed.connect(self._on_wallpaper)
        try:
            self.audio = features.Audio()               # ένταση (+ peak για τον equalizer) — στο κύριο νήμα (COM)
        except Exception as e:
            print("audio error:", e)
            self.audio = None
        self.clip = QGuiApplication.clipboard()
        self.clip.dataChanged.connect(self._on_clipboard)

        self.anim = QPropertyAnimation(self, b"geometry")
        self.anim.setDuration(380)
        self.anim.setEasingCurve(QEasingCurve.OutBack)

        bus.notify.connect(self.push)
        bus.forecast.connect(self._on_forecast)
        bus.music.connect(self._on_music)
        bus.cover.connect(self._on_cover)
        bus.sp_state.connect(self._on_spotify)
        bus.recent.connect(self._on_recent)
        bus.wifi.connect(self._on_wifi)
        bus.events.connect(self._on_events)
        bus.games.connect(self._on_games)
        bus.ai.connect(self._on_ai)
        bus.notify_bar.connect(self.push_bar)
        bus.stats.connect(self._on_stats)
        bus.privacy.connect(self._on_privacy)
        bus.btbat.connect(self._on_btbat)
        bus.wp_library.connect(self._on_wp_library)
        bus.bright.connect(self._on_brightness)
        bus.microbit.connect(self._on_microbit)

        for interval, slot in ((200, self._poll_locks), (100, self._poll_hover),
                               (5000, self._poll_battery), (30000, self._check_reminders),
                               (600000, self._check_season), (350, self._poll_audio),
                               (60, self._tick_eq), (15000, self._tick_clock)):
            t = QTimer(self)
            t.timeout.connect(slot)
            t.start(interval)

        self._rebuild_pages()
        self._set_compact()
        self.setGeometry(self._target(self._compact_size()))
        self._poll_battery()
        self._apply_theme()
        self._poll_brightness_timer = QTimer(self)
        self._poll_brightness_timer.timeout.connect(self._poll_brightness)
        self._poll_brightness_timer.start(6000)
        self._setup_tray()

    # ---- βοηθητικά UI
    def _btn(self, text, slot):
        b = QPushButton(text)
        b.setCursor(Qt.PointingHandCursor)
        b.setFocusPolicy(Qt.NoFocus)
        b.setStyleSheet(
            "QPushButton{color:white;background:#262628;border:none;border-radius:11px;"
            "padding:3px 12px;font-size:14px;} QPushButton:hover{background:#3a3a3d;}"
            "QPushButton:checked{background:#4a4a4e;}"
            "QPushButton::menu-indicator{image:none;width:0px;}")
        if slot:
            b.clicked.connect(lambda _=False: slot())
        return b

    # ---- γεωμετρία / ζωγραφική
    def _target(self, size):
        sg = QGuiApplication.primaryScreen().geometry()
        w, h = size
        return QRect(sg.x() + (sg.width() - w) // 2, sg.y() + 6, w, h)

    def _animate(self, size):
        self.anim.stop()
        self.anim.setStartValue(self.geometry())
        self.anim.setEndValue(self._target(size))
        self.anim.start()

    def _shape_path(self, w, h):
        t = CUR
        rect = QRectF(0.75, 0.75, w - 1.5, h - 1.5)
        path = QPainterPath()
        if t.shape == "cut":                                    # λοξοκομμένες γωνίες
            c = min(t.radius, rect.height() / 2)
            x, y, W, H = rect.x(), rect.y(), rect.width(), rect.height()
            path.moveTo(x + c, y)
            for px, py in ((x + W - c, y), (x + W, y + c), (x + W, y + H - c), (x + W - c, y + H),
                           (x + c, y + H), (x, y + H - c), (x, y + c)):
                path.lineTo(px, py)
            path.closeSubpath()
        else:
            r = min(26 if t.shape == "pill" else t.radius, h / 2)
            path.addRoundedRect(rect, r, r)
        return path

    def _eq_visible(self):
        return (self.playing and module_on("equalizer") and not self.body.isVisible() and not self.busy)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        t = CUR
        path = self._shape_path(w, h)
        if t.bg2:
            g = {"v": QLinearGradient(0, 0, 0, h), "d": QLinearGradient(0, 0, w, h),
                 "h": QLinearGradient(0, 0, w, 0)}.get(t.grad, QLinearGradient(0, 0, 0, h))
            g.setColorAt(0, qc(t.bg))
            g.setColorAt(1, qc(t.bg2))
            p.fillPath(path, QBrush(g))
        else:
            p.fillPath(path, QBrush(qc(t.bg)))
        now = time.monotonic()
        dt, self._last_paint = min(now - self._last_paint, 0.1), now
        if t.fx:
            p.save()
            p.setClipPath(path)
            self.fx.draw(p, w, h, path, self.anim_on, dt)
            p.restore()
        if t.border:
            p.setPen(QPen(qc(t.border, 200), t.bw))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)
        if self._eq_visible():                                  # equalizer στο αριστερό άκρο του pill
            p.setPen(Qt.NoPen)
            p.setBrush(qc(t.accent, 230))
            bw_, gap, x0 = 3.0, 2.5, 16.0
            for i, v in enumerate(self.eq):
                bh = max(3.0, v * (h - 14))
                p.drawRoundedRect(QRectF(x0 + i * (bw_ + gap), (h - bh) / 2, bw_, bh), 1.4, 1.4)

    # ---- compact (pill)
    def _compact_text(self):
        parts = []
        if module_on("locks"):
            if self.locks[0]:
                parts.append("⇪ Caps")
            if self.locks[1]:
                parts.append("① Num")
        if module_on("privacy"):
            if self.priv.get("mic"):
                parts.append("🎙️")
            if self.priv.get("cam"):
                parts.append("📷")
        live = [g for g in self.games if g["fav"] and g["state"] == "live"] if module_on("sports") else []
        if live:
            g = live[0]
            parts.append(f"🔴 {g['home'][:3].upper()} {sc(g['hs'])}–{sc(g['as'])} {g['away'][:3].upper()}")
        mins = self._next_event_minutes() if module_on("calendar") else None
        if mins is not None and mins <= 15:
            parts.append(f"📅 {mins}'")
        if self.bat and module_on("battery"):
            pct, plugged, _ = self.bat
            if plugged and pct < 100:
                parts.append("⚡")
            elif not plugged and pct <= 20:
                parts.append(f"🪫 {pct}%")
        if self.playing and not module_on("equalizer"):
            parts.append("🎵")
        if self.wp.enabled and module_on("wallpaper"):
            parts.append("🖼️")
        extra = theme_extra()
        if extra:
            parts.append(extra)
        return "  ".join(parts) or "●"

    def _compact_size(self):
        w = self.title.fontMetrics().horizontalAdvance(self._compact_text()) + 70
        if self.playing and module_on("equalizer"):
            w += 36
        return (max(110, min(w, 400)), 36)

    def _set_compact(self):
        for w in (self.body, self.icon, self.sub, self.nbar):
            w.hide()
        self.title.show()
        self.title.setAlignment(Qt.AlignCenter)
        self.title.setText(self._compact_text())

    def _refresh_compact(self):
        self._set_compact()
        size = self._compact_size()
        if abs(self.width() - size[0]) > 6 and self.anim.state() != QAbstractAnimation.State.Running:
            self._animate(size)

    def _collapse(self):
        self._set_compact()
        self._animate(self._compact_size())

    # ---- expanded (ειδοποίηση / λεπτομέρειες)
    def _show_content(self, icon, title, sub, pct=None):
        self.body.hide()
        self.nbar.setVisible(pct is not None)
        if pct is not None:
            self.nbar.setValue(max(0, min(100, int(pct))))
        self.icon.setText(icon)
        self.icon.show()
        self.title.show()
        self.title.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.title.setText(title)
        self.sub.setText(sub)
        self.sub.setVisible(bool(sub))

    def _details_open(self):
        return self.body.isVisible()

    def _tall_height(self):
        lay = self.layout()
        lay.activate()
        return max(self.EXPANDED[1], lay.sizeHint().height())

    def _show_idle_details(self):
        for w in (self.icon, self.title, self.sub, self.nbar):
            w.hide()
        self._update_music_ui()
        self.music_box.setVisible(bool(self.track) and module_on("music"))
        self.files_box.setVisible(module_on("files"))
        self._render_notifs()
        self._fill_files()
        self._render_weather()
        self._render_calendar()
        self._render_sports()
        self._render_system()
        self._render_clip()
        self._render_clock()
        self._apply_tab()
        self.body.show()
        self._animate((self.WIDTH, self._tall_height()))

    def _update_music_ui(self):
        t = self.track
        self.music_title.setText(t if len(t) <= 34 else t[:33] + "…")
        self.music_title.setToolTip(t)
        self.btn_toggle.setText("⏸" if self.playing else "▶")
        sp = self.spot or {}
        liked = sp.get("liked")
        self.btn_like.setVisible(liked is not None)
        self.btn_like.setText("♥" if liked else "♡")
        dur = sp.get("duration") or 0
        self.progress.setVisible(dur > 0)
        if dur > 0:
            self.progress.setMaximum(dur)
            self.progress.setValue(min(sp.get("progress") or 0, dur))

    def _fill_files(self):
        for i, lab in enumerate(self.file_labels):
            if i < len(self.recent):
                lab.set_file(self.recent[i])
                lab.show()
            elif i == 0:
                lab.set_file("", "Δεν βρέθηκαν πρόσφατα αρχεία")
                lab.show()
            else:
                lab.hide()

    # ---- notifications
    def _mb_mirror(self, icon, title, sub, pct, kind):
        """Αντιγράφει την ειδοποίηση στα LED του micro:bit (αν είναι συνδεδεμένο)."""
        if not (self.mb.connected and module_on("microbit")) or title == "micro:bit":
            return
        if kind == "vol" and pct is not None:
            self.mb.send(f"VOL:{int(pct)}")
        elif kind == "bright" and pct is not None:
            self.mb.send(f"BAR:{int(pct)}")
        else:
            text = microbit_link.to_ascii(f"{title} {sub}".strip())
            if text:
                self.mb.send("MSG:" + text)

    def _on_microbit(self, line):
        cmd, _, arg = line.partition(":")
        if cmd == "BTN" and arg == "A":
            media_control("prev")
        elif cmd == "BTN" and arg == "B":
            media_control("next")
        elif cmd == "BTN" and arg == "AB":
            self._toggle_music()
        elif cmd == "SHAKE" and module_on("wallpaper"):
            self.wp.next()
        elif cmd == "LOGO":                                   # εμφάνιση κατάστασης στα LED
            bits = [f"{datetime.now():%H:%M}"]
            if self.bat:
                bits.append(f"BAT {self.bat[0]}%")
            if self.stats:
                bits.append(f"CPU {self.stats['cpu']:.0f}%")
            self.mb.send("MSG:" + " ".join(bits))
        elif cmd == "TEMP":
            try:
                self.mb_temp = int(arg)
            except ValueError:
                pass
            if self._details_open() and self._page_id() == "system":
                self._render_system()
        elif cmd == "STATUS":
            self.push("🔌", "micro:bit", "Συνδέθηκε" if arg == "1" else "Αποσυνδέθηκε", 2500)
            if arg == "1" and (self.priv.get("mic") or self.priv.get("cam")):
                self.mb.send("MIC:1")

    def push(self, icon, title, sub, ms, pct=None, kind=None):
        self._mb_mirror(icon, title, sub, pct, kind)
        self.notif_log.appendleft((datetime.now(), icon, title, sub))
        item = (icon, title, sub, ms, pct, kind)
        if kind and self.busy and self.cur_kind == kind:        # π.χ. συνεχόμενες αλλαγές έντασης → ενημέρωσε την ίδια
            self._show_content(icon, title, sub, pct)
            self.next_timer.start(ms)
            return
        if kind:
            for i, q in enumerate(self.queue):
                if q[5] == kind:
                    self.queue[i] = item
                    return
        self.queue.append(item)
        if not self.busy:
            self._next()

    def push_bar(self, icon, title, pct, ms, kind):
        self.push(icon, title, f"{pct}%", ms, pct, kind)

    def _next(self):
        if self.queue:
            self.busy = True
            icon, title, sub, ms, pct, kind = self.queue.popleft()
            self.cur_kind = kind
            self._show_content(icon, title, sub, pct)
            self._animate(self.EXPANDED)
            self.next_timer.start(ms)
        else:
            self.busy, self.cur_kind = False, None
            self._show_idle_details() if self.hover else self._collapse()

    # ---- γεγονότα
    def _on_music(self, label, playing):
        had = bool(self.track)
        self.track, was = label, self.playing
        self.playing = playing
        if self._details_open():
            self._update_music_ui()
            if had != bool(label):
                self._show_idle_details()
        elif was != playing and not self.busy and not self.hover:
            self._refresh_compact()

    def _on_cover(self, data):
        pm = rounded_pixmap(data)
        if pm:
            self.cover.setPixmap(pm)
        else:
            self.cover.clear()
            self.cover.setText("🎵")

    def _toggle_music(self):
        media_control("toggle")
        self.playing = not self.playing     # άμεση ανατροφοδότηση· το νήμα θα το διορθώσει
        self._update_music_ui()

    def _on_recent(self, lst):
        self.recent = lst
        if self._details_open():
            self._fill_files()

    def _on_wifi(self, name):
        self.wifi = name
        if self._details_open():
            self._render_system()

    def _bat_estimate(self, pct, plugged):
        """Εκτίμηση υπόλοιπου χρόνου (δευτερόλεπτα) από τον ρυθμό αλλαγής του ποσοστού, όταν το σύστημα δεν τον δίνει.
        Αποφόρτιση → ώρα μέχρι 0%, φόρτιση → ώρα μέχρι 100%."""
        now = time.time()
        hist = getattr(self, "_bat_hist", None)
        if hist is None or hist["plugged"] != plugged:
            hist = self._bat_hist = {"plugged": plugged, "pts": deque(maxlen=120)}
        pts = hist["pts"]
        if not pts or pts[-1][1] != pct:
            pts.append((now, pct))
        if len(pts) < 2:
            return None
        t0, p0 = pts[0]
        dt, dp = now - t0, pct - p0
        if dt < 180 or dp == 0:
            return None
        rate = dp / dt                                  # % ανά δευτερόλεπτο
        remaining = (100 - pct) if plugged else pct
        if (plugged and rate <= 0) or (not plugged and rate >= 0):
            return None
        secs = int(remaining / abs(rate))
        return secs if 0 < secs < 48 * 3600 else None

    def _poll_battery(self):
        try:
            b = psutil.sensors_battery()
        except Exception:
            b = None
        if b is None:
            self.bat = None
            return
        pct, plugged = int(b.percent), bool(b.power_plugged)
        st = self.bat_state
        notify = module_on("battery")
        if notify and st["plugged"] is not None and plugged != st["plugged"]:
            if plugged:
                self.push("⚡", "Φόρτιση", f"Συνδέθηκε φορτιστής · {pct}%", 3000)
            else:
                self.push("🔋", "Αποσύνδεση φορτιστή", f"{pct}% μπαταρία", 3000)
        st["plugged"] = plugged
        if plugged or pct > 25:
            st["w20"] = st["w10"] = False
        if not plugged and notify:
            if pct <= 10 and not st["w10"]:
                st["w10"] = st["w20"] = True
                self.push("🪫", "Κρίσιμη μπαταρία", f"{pct}% — συνδέστε φορτιστή", 6000)
            elif pct <= 20 and not st["w20"]:
                st["w20"] = True
                self.push("🪫", "Χαμηλή μπαταρία", f"{pct}% απομένουν", 5000)
        if notify and plugged and pct >= 100 and not st["full"]:
            st["full"] = True
            self.push("🔋", "Πλήρης φόρτιση", "100%", 3000)
        if pct < 95 or not plugged:
            st["full"] = False
        secs = b.secsleft if (b.secsleft and b.secsleft > 0 and not plugged) else None
        if secs is None:
            secs = self._bat_estimate(pct, plugged)
        new = (pct, plugged, secs)
        changed, self.bat = (new != self.bat), new
        if changed:
            if self._details_open():
                self._render_system()
            elif not self.busy and not self.hover:
                self._refresh_compact()

    def _poll_locks(self):
        if not module_on("locks"):
            self.locks = (False, False)
            return
        new = lock_states()
        if new[0] != self.locks[0]:
            self.push("⇪", "Caps Lock", "Ενεργό" if new[0] else "Ανενεργό", 1500)
        if new[1] is not None and new[1] != self.locks[1]:
            self.push("①", "Num Lock", "Ενεργό" if new[1] else "Ανενεργό", 1500)
        self.locks = new
        if not self.busy and not self.hover:
            self._refresh_compact()

    def _poll_hover(self):
        """Έλεγχος hover με τη θέση του δείκτη (ανθεκτικός σε μενού, dropdowns και dialogs)."""
        if not self.isVisible():
            return
        inside = (self.frameGeometry().adjusted(-3, -6, 3, 3).contains(QCursor.pos())
                  or QApplication.activePopupWidget() is not None
                  or QApplication.activeModalWidget() is not None
                  or self.ask_input.hasFocus() or self.notes_edit.hasFocus())
        if inside != self.hover:
            self.hover = inside
            if not self.busy:
                self._show_idle_details() if inside else self._collapse()

    # ---- καρτέλες / σελίδες (εμφανίζονται μόνο οι ενεργές ενότητες)
    def _rebuild_pages(self):
        cur_id = self.pages[self.tab][0] if self.pages and self.tab < len(self.pages) else "home"
        while self.stack.count():
            self.stack.removeWidget(self.stack.widget(0))
        for pid, icon, name, w in self.page_defs:
            w.hide()
        self.pages = [pd for pd in self.page_defs if pd[0] == "home" or module_on(pd[0])]
        for pd in self.pages:
            self.stack.addWidget(pd[3])
        for d in self.dots:
            self.dots_layout.removeWidget(d)
            d.deleteLater()
        self.dots = []
        for i in range(len(self.pages)):
            d = Dot(lambda i=i: self._set_tab(i))
            self.dots.append(d)
            self.dots_layout.insertWidget(1 + i, d)
        ids = [pd[0] for pd in self.pages]
        self.tab = ids.index(cur_id) if cur_id in ids else 0
        for d in self.dots:
            d.setVisible(len(self.pages) > 1)
        self._apply_tab()

    def _page_id(self):
        return self.pages[self.tab][0] if self.pages else "home"

    def _apply_tab(self):
        if not self.pages:
            return
        self.tab = max(0, min(self.tab, len(self.pages) - 1))
        pid, icon, name, w = self.pages[self.tab]
        self.stack.setCurrentWidget(w)
        w.show()
        self.page_title.setText(f"{icon}  {name}")
        for j, d in enumerate(self.dots):
            d.set_active(j == self.tab)

    def _set_tab(self, i):
        self.tab = max(0, min(i, len(self.pages) - 1))
        self._apply_tab()
        pid = self._page_id()
        if pid in ("ai", "notes"):     # χρειάζεται focus για να πληκτρολογείς
            self.activateWindow()
            self.raise_()
            (self.ask_input if pid == "ai" else self.notes_edit).setFocus()
        elif pid == "worldclock":
            self._render_clock()
        elif pid == "clipboard":
            self._render_clip()

    def _render_calendar(self):
        connected = google.oauth.connected()
        if not google.oauth.configured():
            head = "Λείπει το GOOGLE_CLIENT_ID — δεξί κλικ → Ρυθμίσεις"
        elif not connected:
            head = "Δεξί κλικ → «Google Calendar: σύνδεση…»"
        elif not self.events:
            head = "Κανένα event τις επόμενες 7 ημέρες 🎉"
        else:
            head = "Επόμενα events"
        self.cal_head.setText(head)
        shown = self.events[:len(self.cal_rows)] if connected else []
        for i, r in enumerate(self.cal_rows):
            if i >= len(shown):
                r.hide()
                continue
            ev = shown[i]
            try:
                when = fmt_when(parse_dt(ev["start"]), ev["allday"])
            except Exception:
                when = ""
            title = html.escape(short(ev["title"], 34))
            loc = (f" <span style='color:#777'>· {html.escape(short(ev['location'], 22))}</span>"
                   if ev.get("location") else "")
            r.set_link(f"📅 <span style='color:#888'>{when}</span>&nbsp; {title}{loc}",
                       ev.get("link", ""), ev["title"])
            r.show()

    def _fmt_game(self, g, with_lg=False):
        h, a = html.escape(short(g["home"], 14)), html.escape(short(g["away"], 14))
        grey = lambda s: f"<span style='color:#888'>{s}</span>"
        dt = datetime.fromtimestamp(g["start"]).astimezone() if g.get("start") else None
        lg = f" · {html.escape(g['abbr'])}" if with_lg and g.get("abbr") else ""
        if g["state"] == "live":
            return f"🔴 <b>{h} {sc(g['hs'])}–{sc(g['as'])} {a}</b> {grey(html.escape(g['detail']) + lg)}"
        if g["state"] == "post":
            when = f"{dt:%d/%m}" if dt else ""
            return f"{g['icon']} {h} <b>{sc(g['hs'])}–{sc(g['as'])}</b> {a} {grey('· ' + when + lg)}"
        when = fmt_when(dt) if dt else ""
        return f"{g['icon']} {h} – {a} {grey('· ' + when + lg)}"

    def _rebuild_sport_combo(self):
        """Dropdown σκορ: οι ομάδες σου (όπως τις όρισες ανά διοργάνωση) + οι διοργανώσεις."""
        old = self.sport_choices[self.sport_combo.currentIndex()][:2] if (
            self.sport_choices and 0 <= self.sport_combo.currentIndex() < len(self.sport_choices)) else None
        self.sport_choices = ([("team", g["label"], f"⭐ {g['label']}") for g in sports.followed()]
                              + [("league", f["key"], f"{f['icon']} {f['label']}") for f in shown_leagues()])
        self.sport_combo.blockSignals(True)
        self.sport_combo.clear()
        for _, _, label in self.sport_choices:
            self.sport_combo.addItem(label)
        idx = next((i for i, c in enumerate(self.sport_choices) if old and c[:2] == old), 0)
        self.sport_combo.setCurrentIndex(idx)
        self.sport_combo.blockSignals(False)

    def _sport_choice(self):
        idx = self.sport_combo.currentIndex()
        if 0 <= idx < len(self.sport_choices):
            return self.sport_choices[idx][:2]
        return "league", "epl"

    def _render_sports(self):
        kind, key = self._sport_choice()
        head = lambda t: f"<span style='color:#777;font-size:10px;font-weight:600'>{t}</span>"
        dash = "<span style='color:#666'>—</span>"
        if not self.games:
            rows = ["⏳ Φόρτωση αγώνων…"]
        else:
            past, live, nxt = team_view(self.games, key) if kind == "team" else league_view(self.games, key)
            lg = kind == "team"
            rows = []
            if live:
                rows += [head("ΣΕ ΕΞΕΛΙΞΗ")] + [self._fmt_game(g, lg) for g in live[:3]]
            rows += [head("ΠΡΟΗΓΟΥΜΕΝΟΙ")] + ([self._fmt_game(g, lg) for g in past] or [dash])
            rows += [head("ΕΠΟΜΕΝΟΙ")] + ([self._fmt_game(g, lg) for g in nxt] or [dash])
        for i, lab in enumerate(self.sport_rows):
            if i < len(rows):
                lab.setText(rows[i])
                lab.show()
            else:
                lab.hide()
        self.sport_status.setText(sports.limit_note(kind, key, self.games) or self.sports_status)

    def _on_games(self, payload):
        self.games = payload.get("games", [])
        self.sports_status = payload.get("status", "")
        if self._details_open():
            self._render_sports()
        elif not self.busy and not self.hover:
            self._refresh_compact()

    # ---- ημερολόγιο
    def _next_event_minutes(self):
        now, best = datetime.now().astimezone(), None
        for ev in self.events:
            if ev.get("allday"):
                continue
            try:
                mins = (parse_dt(ev["start"]) - now).total_seconds() / 60
            except Exception:
                continue
            if mins >= 0 and (best is None or mins < best):
                best = mins
        return None if best is None else int(best + 0.5)

    def _on_events(self, events):
        self.events = events
        if self._details_open():
            self._render_calendar()
        self._check_reminders()

    def _check_reminders(self):
        if not module_on("calendar"):
            return
        now = datetime.now().astimezone()
        for ev in self.events:
            if ev.get("allday"):
                continue
            try:
                st = parse_dt(ev["start"])
            except Exception:
                continue
            mins = (st - now).total_seconds() / 60
            key = (ev.get("id"), ev.get("start"))
            if 0 < mins <= CAL_REMINDER_MIN and key not in self.cal_notified:
                self.cal_notified.add(key)
                loc = f" · {ev['location']}" if ev.get("location") else ""
                self.push("📅", ev["title"], f"σε {int(mins + 0.5)}' · {st:%H:%M}{loc}", 7000)
        if not self.busy and not self.hover:
            self._refresh_compact()

    # ---- Spotify
    def _on_spotify(self, d):
        before = (bool(self.spot.get("duration")), self.spot.get("liked") is not None)
        self.spot = d or {}
        after = (bool(self.spot.get("duration")), self.spot.get("liked") is not None)
        if self._details_open():
            self._update_music_ui()
            if before != after and self.music_box.isVisible():
                self._show_idle_details()

    def _toggle_like(self):
        uri, liked = self.spot.get("uri"), self.spot.get("liked")
        if not uri or liked is None:
            return
        self.spot["liked"] = not liked
        self._update_music_ui()
        threading.Thread(target=lambda: spotify.set_liked(uri, not liked), daemon=True).start()
        self.push("💚" if not liked else "🤍", "Spotify",
                  "Προστέθηκε στα Liked Songs" if not liked else "Αφαιρέθηκε από τα Liked Songs", 1800)

    # ---- Claude
    def _send_ai(self):
        q = self.ask_input.text().strip()
        if not q:
            return
        if not ai.ready():
            self.ai_out.setMarkdown("⚠️ " + ai.missing_hint())
            return
        self.ask_input.clear()
        self.ai_q = q
        self.ai_history.append({"role": "user", "content": q})
        self.ai_out.setMarkdown(f"**{q}**\n\n⏳ Σκέφτομαι…")
        hist = self.ai_history[-8:]
        while hist and hist[0]["role"] != "user":
            hist = hist[1:]
        now = datetime.now()
        system = ("Είσαι ο βοηθός ενός Nesos στην επιφάνεια εργασίας. Απάντα σύντομα (έως ~120 λέξεις), "
                  "στη γλώσσα του χρήστη (συνήθως ελληνικά), με απλό markdown. "
                  f"Τώρα: {DAYS[now.weekday()]} {now:%d/%m/%Y %H:%M}.")

        def work():
            try:
                bus.ai.emit(ai.ask(hist, system), True)
            except Exception as e:
                bus.ai.emit(str(e), False)

        threading.Thread(target=work, daemon=True).start()

    def _on_ai(self, text, ok):
        if ok:
            self.ai_history.append({"role": "assistant", "content": text})
            note = f"\n\n⚠️ {ai.last_note}" if ai.last_note else ""
            self.ai_out.setMarkdown(f"**{self.ai_q}**\n\n{text}\n\n*— {ai.name(ai.last_used)}*{note}")
            if not (self._details_open() and self._page_id() == "ai"):
                self.push("🤖", "AI", text if len(text) <= 140 else text[:137] + "…", 7000)
        else:
            if self.ai_history and self.ai_history[-1]["role"] == "user":
                self.ai_history.pop()
            self.ai_out.setMarkdown(f"⚠️ {text}")

    def _set_ai_provider(self, i):
        av = ai.available()
        if 0 <= i < len(av):
            ai.current = av[i]

    def _toggle_mail(self, on):
        mail_enabled.set() if on else mail_enabled.clear()
        save_settings(mail_enabled=bool(on))
        self.push("✉️", "Έλεγχος mail", "Ενεργός" if on else "Σε παύση", 2000)

    def _clear_ai(self):
        self.ai_history, self.ai_q = [], ""
        self.ai_out.setMarkdown("*Νέα συζήτηση. Γράψε μια ερώτηση και πάτα Enter.*")

    # ---- λογαριασμοί / ρυθμίσεις
    def _connect(self, oauth, name, after=None):
        if not oauth.configured():
            self.push("⚙️", f"Λείπει το Client ID του {name}", "Δεξί κλικ → Ρυθμίσεις (API keys)", 5000)
            return
        self.push("🌐", f"Σύνδεση {name}", "Ολοκλήρωσε την άδεια στον browser…", 4000)

        def run():
            ok, msg = oauth.authorize()
            bus.notify.emit("✅" if ok else "⚠️", name, "Συνδέθηκε!" if ok else f"Αποτυχία: {msg}", 4500)
            if ok and after:
                after()

        threading.Thread(target=run, daemon=True).start()

    def _disconnect(self, oauth, name):
        oauth.disconnect()
        if name == "Google Calendar":
            self.events = []
            self._render_calendar()
        self.push("🔌", name, "Αποσυνδέθηκε", 2500)

    def _open_settings_window(self):
        if self.settings_win is None:
            self.settings_win = SettingsWindow()
            self.settings_win.saved.connect(self._on_settings_saved)
            self.settings_win.theme_changed.connect(self._on_theme_changed)
            self.settings_win.open_picker.connect(self._open_picker)
        self.settings_win.load_values()
        self.settings_win.show()
        self.settings_win.raise_()
        self.settings_win.activateWindow()

    def _on_settings_saved(self):
        """Μετά την αποθήκευση: ανανέωση της καρτέλας AI, του ημερολογίου, του καιρού και των σκορ."""
        avail = ai.available()
        self.ai_combo.blockSignals(True)
        self.ai_combo.clear()
        for pname in avail:
            self.ai_combo.addItem("🤖 " + ai.name(pname))
        if avail:
            self.ai_combo.setCurrentIndex(avail.index(ai.current))
        self.ai_combo.blockSignals(False)
        self.ai_combo.setVisible(bool(avail))
        self.ai_status.setText(ai.status_text() or ai.missing_hint())
        calendar_wake.set()
        weather_wake.set()
        self._rebuild_pages()
        self._rebuild_sport_combo()
        self._apply_tray()
        self._render_calendar()
        self._render_sports()
        if self._details_open():
            self._show_idle_details()
        else:
            self._refresh_compact()
        self.push("⚙️", "Ρυθμίσεις", "Αποθηκεύτηκαν και εφαρμόστηκαν", 3000)

    def _open_settings(self):
        try:
            path = ensure_env_file()
            if OS == "Windows":
                subprocess.Popen(["notepad", str(path)])
            else:
                subprocess.run(["open", "-t", str(path)])
            self.push("⚙️", "Ρυθμίσεις", "Αποθήκευσε και κάνε επανεκκίνηση του προγράμματος", 5000)
        except Exception as e:
            print("settings error:", e)

    # ---- καιρός
    def _on_forecast(self, fc):
        self.forecast = fc
        if self._details_open():
            self._render_weather()

    def _render_weather(self):
        fc = self.forecast
        if not fc:
            self.wx_now.setText("⏳ Εντοπισμός τοποθεσίας και καιρού…")
            for r in self.wx_rows:
                r.hide()
            self.wx_loc.setText("")
            self.wx_extra.setText("")
            return
        icon, text = wmo(int(fc.get("code") or 0))
        self.wx_now.setText(
            f"<span style='font-size:28px'>{icon} {round(fc.get('temp') or 0)}°C</span>&nbsp;&nbsp;"
            f"<span style='color:#aaa;font-size:13px'>{text} · 💨 {round(fc.get('wind') or 0)} km/h</span>")
        days = fc.get("days", [])
        for i, lab in enumerate(self.wx_rows):
            if i >= len(days):
                lab.hide()
                continue
            d = days[i]
            try:
                dt = datetime.fromisoformat(d["date"])
                name = "Σήμερα" if i == 0 else f"{DAYS[dt.weekday()]} {dt:%d/%m}"
            except Exception:
                name = str(d.get("date", ""))
            ic, _ = wmo(int(d.get("code") or 0))
            rain = f"💧 {round(d['rain'])}%" if d.get("rain") is not None else ""
            lab.setText(f"<table><tr><td width='88'>{name}</td><td width='34'>{ic}</td>"
                        f"<td width='100'><b>{round(d['tmax'])}°</b> / {round(d['tmin'])}°</td>"
                        f"<td>{rain}</td></tr></table>")
            lab.show()
        hm = lambda x: x[11:16] if x and len(x) >= 16 else "—"
        extra = [f"🌅 {hm(fc.get('sunrise'))} &nbsp;&nbsp; 🌇 {hm(fc.get('sunset'))}"]
        uv = fc.get("uv")
        if uv is not None:
            extra.append(f"🔆 UV {round(uv)} ({features.uv_label(uv)})")
        air = fc.get("air") or {}
        if air.get("aqi") is not None:
            extra.append(f"🍃 Ποιότητα αέρα: {features.aqi_label(air['aqi'])} (AQI {round(air['aqi'])})")
        self.wx_extra.setText("<br>".join(extra))
        where = fc.get("city") or f"{fc['lat']:.2f}, {fc['lon']:.2f}"
        self.wx_loc.setText(f"📍 {where} · " + ("αυτόματη τοποθεσία" if fc.get("auto") else "χειροκίνητη τοποθεσία"))

    # ---- Σύστημα / ειδοποιήσεις (Αρχική)
    def _render_system(self):
        parts = []
        if self.bat:                                    # μόνο σε φορητά· στα desktop δεν υπάρχει γραμμή μπαταρίας
            pct, plugged, secs = self.bat
            icon = "⚡" if plugged else ("🪫" if pct <= 20 else "🔋")
            s_ = f"{icon}&nbsp; <b>{pct}%</b> · " + ("φορτίζει" if plugged else "σε μπαταρία")
            if pct >= 100 and plugged:
                s_ = f"🔋&nbsp; <b>100%</b> · πλήρως φορτισμένη"
            elif secs:
                h, m = secs // 3600, secs % 3600 // 60
                t = (f"{h} ώρ {m:02d} λ" if h else f"{m} λ")
                s_ += f" · ~{t} " + ("μέχρι πλήρη φόρτιση" if plugged else "απομένουν")
            else:
                s_ += " · υπολογισμός χρόνου…"
            parts.append(s_)
        kind, _, nm = (self.wifi or "").partition(":")
        if kind == "eth":
            parts.append("🔌&nbsp; Ethernet: <b>συνδεδεμένο</b>")
        elif kind == "wifi":
            parts.append(f"📶&nbsp; Wi-Fi: <b>{html.escape(nm)}</b>")
        else:
            parts.append("📵&nbsp; Χωρίς δίκτυο")
        for name, pct in list(self.btbat.items())[:3]:
            parts.append(f"🎧&nbsp; {html.escape(short(name, 24))}: <b>{pct}%</b>")
        if self.priv.get("mic") or self.priv.get("cam"):
            what = " και ".join(x for x, k in (("μικρόφωνο", "mic"), ("κάμερα", "cam")) if self.priv.get(k))
            icons = ("🎙️" if self.priv.get("mic") else "") + ("📷" if self.priv.get("cam") else "")
            parts.append(f"{icons}&nbsp; Σε χρήση: {what}")
        if self.mb_temp is not None and self.mb.connected:
            parts.append(f"🔌&nbsp; micro:bit: <b>{self.mb_temp}°C</b>")
        self.sys_label.setText("<br>".join(parts))
        vol_on = self.vol is not None and module_on("volume")
        self.vol_row.setVisible(vol_on)
        if vol_on:
            pct, mute = self.vol
            self.vol_icon.setText("🔇" if mute else "🔊")
            self.vol_bar.setValue(0 if mute else pct)
        self.bri_row.setVisible(self.bri is not None and module_on("volume"))
        if self.bri is not None:
            self.bri_bar.setValue(self.bri)
        st = self.stats
        if st:
            self.stats_label.setText(
                f"🧠 CPU <b>{st['cpu']:.0f}%</b> &nbsp;·&nbsp; RAM <b>{st['ram']:.0f}%</b> &nbsp;·&nbsp; "
                f"💾 <b>{st['disk']:.0f}%</b> <span style='color:#888'>({features.fmt_size(st['disk_free'])} ελεύθερα)</span><br>"
                f"⬇️ <b>{features.fmt_rate(st['down'])}</b> &nbsp;&nbsp; ⬆️ <b>{features.fmt_rate(st['up'])}</b>")
        else:
            self.stats_label.setText("")

    def _bar_row(self, icon):
        row = QWidget()
        hl = QHBoxLayout(row)
        hl.setContentsMargins(0, 0, 0, 0)
        ic = QLabel(icon)
        ic.setFixedWidth(26)
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setTextVisible(True)
        bar.setFixedHeight(14)
        bar.setStyleSheet("QProgressBar{background:#2a2a2c;border:none;border-radius:7px;color:white;font-size:10px;}"
                          "QProgressBar::chunk{background:#1db954;border-radius:7px;}")
        hl.addWidget(ic)
        hl.addWidget(bar, 1)
        return row, ic, bar

    # ---- νέες λειτουργίες: στατιστικά, ένταση, φωτεινότητα, μικρόφωνο/κάμερα, μπαταρία BT, clipboard, σημειώσεις, ρολόι
    def _on_stats(self, st):
        self.stats = st
        if self._details_open() and self._page_id() == "system":
            self._render_system()

    def _on_privacy(self, d):
        changed = d != self.priv
        self.priv = d
        if changed:
            self.mb.send("MIC:1" if (d.get("mic") or d.get("cam")) else "MIC:0")
        if changed:
            if self._details_open():
                self._render_system()
            elif not self.busy and not self.hover:
                self._refresh_compact()

    def _on_btbat(self, d):
        self.btbat = d
        for name, pct in d.items():
            if pct <= 20 and name not in self.bt_warned:
                self.bt_warned.add(name)
                self.push("🪫", name, f"Χαμηλή μπαταρία {pct}%", 5000)
            elif pct > 30:
                self.bt_warned.discard(name)
        if self._details_open() and self._page_id() == "system":
            self._render_system()

    def _poll_audio(self):
        if not module_on("volume") or not self.audio or not self.audio.ok:
            return
        if OS == "Darwin":
            now = time.monotonic()
            if now - getattr(self, "_vol_t", 0) < 1.5:
                return
            self._vol_t = now
        v = self.audio.volume()
        if v is None:
            return
        prev, self.vol = self.vol, v
        if prev is not None and prev != v:
            pct, mute = v
            shown = 0 if mute else pct
            icon = "🔇" if mute else ("🔈" if pct < 34 else "🔉" if pct < 67 else "🔊")
            self.push_bar(icon, "Ένταση", shown, 1500, "vol")
            if self._details_open():
                self._render_system()

    def _poll_brightness(self):
        if not module_on("volume") or getattr(self, "_bri_busy", False):
            return
        self._bri_busy = True

        def work():
            try:
                bus.bright.emit(features.brightness())
            finally:
                self._bri_busy = False
        threading.Thread(target=work, daemon=True).start()

    def _on_brightness(self, v):
        if v is None:
            return
        prev, self.bri = self.bri, int(v)
        if prev is not None and abs(prev - self.bri) >= 2:
            self.push_bar("☀️", "Φωτεινότητα", self.bri, 1500, "bright")
        if self._details_open() and self._page_id() == "system":
            self._render_system()

    def _tick_eq(self):
        if not self._eq_visible():
            return
        real = self.audio.peak() if (self.audio and getattr(self.audio, "meter", None)) else None
        for i in range(5):
            if real is not None:
                tgt = min(1.0, real * 1.7 * (0.55 + 0.45 * random.random()))
            else:
                tgt = 0.15 + 0.8 * random.random()
            self.eq[i] += (tgt - self.eq[i]) * 0.5
        self.update()

    def _on_clipboard(self):
        if self._clip_self or not module_on("clipboard"):
            return
        try:
            md = self.clip.mimeData()
            if md is None or not md.hasText():
                return
            for fmt in ("ExcludeClipboardContentFromMonitorProcessing", "org.nspasteboard.ConcealedType",
                        "org.nspasteboard.TransientType", "x-kde-passwordManagerHint"):
                if md.hasFormat(fmt):                         # κωδικοί από διαχειριστές κωδικών: δεν καταγράφονται
                    return
            txt = md.text().strip()
        except Exception:
            return
        if not txt:
            return
        if txt in self.clip_hist:
            self.clip_hist.remove(txt)
        self.clip_hist.insert(0, txt[:5000])
        del self.clip_hist[5:]
        if self._details_open() and self._page_id() == "clipboard":
            self._render_clip()

    def _render_clip(self):
        for i, r in enumerate(self.clip_rows):
            if i < len(self.clip_hist):
                one = " ".join(self.clip_hist[i].split())
                r.setText("📋 " + (one if len(one) <= 46 else one[:45] + "…"))
                r.setToolTip(self.clip_hist[i][:500])
                r.show()
            elif i == 0:
                r.setText("<span style='color:#666'>Κανένα αντίγραφο ακόμα</span>")
                r.setToolTip("")
                r.show()
            else:
                r.hide()

    def _clip_pick(self, i):
        if i >= len(self.clip_hist):
            return
        txt = self.clip_hist[i]
        self._clip_self = True
        self.clip.setText(txt)
        QTimer.singleShot(400, lambda: setattr(self, "_clip_self", False))
        self.push("📋", "Αντιγράφηκε ξανά", short(" ".join(txt.split()), 30), 1400)

    def _clip_clear(self):
        self.clip_hist = []
        self._render_clip()

    def _save_notes(self):
        try:
            NOTES_FILE.write_text(self.notes_edit.toPlainText(), encoding="utf-8")
            self.notes_state.setText(f"💾 Αποθηκεύτηκε {datetime.now():%H:%M:%S} · {NOTES_FILE.name}")
        except Exception as e:
            self.notes_state.setText(f"⚠️ Δεν αποθηκεύτηκε: {e}")

    def _render_clock(self):
        cities = features.parse_cities(load_settings().get("worldclock", features.DEFAULT_CITIES))
        rows = features.world_clock(cities)
        for i, lab in enumerate(self.clock_rows):
            if i < len(rows):
                name, hm, day, ok = rows[i]
                lab.setText(f"<table><tr><td width='150'>🕒 {html.escape(short(name, 18))}</td>"
                            f"<td width='70'><b>{hm}</b></td><td><span style='color:#888'>{html.escape(day)}</span></td></tr></table>")
                lab.show()
            else:
                lab.hide()

    def _tick_clock(self):
        if self._details_open() and self._page_id() == "worldclock":
            self._render_clock()

    def _render_notifs(self):
        for i, lab in enumerate(self.notif_rows):
            if i < len(self.notif_log):
                t, ic, title, sub = self.notif_log[i]
                extra = f" <span style='color:#888'>· {html.escape(short(sub, 26))}</span>" if sub else ""
                lab.setText(f"<span style='color:#777'>{t:%H:%M}</span>&nbsp; {ic} "
                            f"{html.escape(short(title, 24))}{extra}")
                lab.show()
            elif i == 0:
                lab.setText("<span style='color:#666'>Καμία ειδοποίηση ακόμα</span>")
                lab.show()
            else:
                lab.hide()

    # ---- κύλιση σελίδων με τροχό / trackpad
    def wheelEvent(self, e):
        if not self._details_open():
            e.ignore()
            return
        d = e.angleDelta()
        delta = d.x() if abs(d.x()) > abs(d.y()) else d.y()
        self._wheel_acc += delta
        now = time.monotonic()
        if abs(self._wheel_acc) >= 100 and now - self._wheel_t > 0.22:
            self._set_tab(self.tab + (1 if self._wheel_acc < 0 else -1))
            self._wheel_acc, self._wheel_t = 0, now
        e.accept()

    # ---- θέματα
    def _effective_theme(self):
        s = load_settings()
        tid = {"hp": "gryffindor"}.get(s.get("theme", "default"), s.get("theme", "default"))
        if s.get("theme_auto"):
            tid = seasonal_theme() or tid
        return tid if tid in THEMES else "default"

    def _apply_theme(self):
        global CUR
        self.anim_on = bool(load_settings().get("theme_anim", True))
        CUR = THEMES[self._effective_theme()]
        for w in list(_THEMED):                 # ξαναβάφει όλα τα widgets με τα νέα χρώματα
            try:
                w.restyle()
            except RuntimeError:
                pass
        f = QFont(self.font())
        if f.pointSize() <= 0:                  # γραμματοσειρά με pixel size → απόφυγε το «Point size <= 0»
            f.setPointSize(10)
        f.setFamilies(list(CUR.font) if CUR.font else [QFont().defaultFamily()])
        self.setFont(f)                         # κάθε θέμα έχει δική του γραμματοσειρά
        self.fx.reset(CUR.fx)
        if CUR.fx and self.anim_on:
            self.fx_timer.start()
        else:
            self.fx_timer.stop()
        if not self._details_open() and not self.busy:
            self._refresh_compact()
        self.update()

    def _check_season(self):
        if CUR is not THEMES[self._effective_theme()]:
            self._apply_theme()

    def _on_theme_changed(self):
        tid, auto, anim = self.settings_win.theme_state()
        save_settings(theme=tid, theme_auto=auto, theme_anim=anim)
        self._apply_theme()

    def nativeEvent(self, eventType, message):
        # Windows: ειδοποίηση όταν συνδέεται/αφαιρείται υλικό (WM_DEVICECHANGE)
        if OS == "Windows":
            try:
                if bytes(eventType) == b"windows_generic_MSG":
                    msg = ctypes.wintypes.MSG.from_address(int(message))
                    if msg.message == 0x0219:
                        device_event.set()
            except Exception:
                pass
        return False, 0

    # ---- wallpaper
    def _on_wallpaper(self, name):
        if name == "EMPTY":
            self.push("🖼️", "Δεν βρέθηκαν wallpapers", f"Βάλε εικόνες στο {WALLPAPER_DIR} ή διάλεξε από «Επιλογή wallpaper»", 6000)
        elif name.startswith("ERR:"):
            self.push("⚠️", "Wallpaper", name[4:][:60], 5000)
        else:
            self.push("🖼️", "Wallpaper", name, 2500)

    def _open_wp_folder(self):
        try:
            if OS == "Windows":
                os.startfile(str(WALLPAPER_DIR))
            else:
                subprocess.run(["open", str(WALLPAPER_DIR)])
        except Exception as e:
            print("open folder error:", e)

    def _open_picker(self):
        if self.picker_win is None:
            self.picker_win = WallpaperPicker(self.wp)
        self.picker_win.show()
        self.picker_win.raise_()
        self.picker_win.activateWindow()
        self.picker_win.reload()

    def _on_wp_library(self, items, info):
        if self.picker_win is not None:
            self.picker_win.fill(items, info)

    # ---- tray
    def _tray_icon(self):
        pm = QPixmap(32, 32)
        pm.fill(Qt.transparent)
        pp = QPainter(pm)
        pp.setRenderHint(QPainter.Antialiasing)
        pp.setPen(Qt.NoPen)
        pp.setBrush(QColor("#111111"))
        pp.drawRoundedRect(QRectF(1, 8, 30, 16), 8, 8)
        pp.setBrush(QColor(CUR.accent if CUR.accent else "#1db954"))
        pp.drawEllipse(QPointF(16, 16), 4, 4)
        pp.end()
        return QIcon(pm)

    def _setup_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(self._tray_icon(), self)
        self.tray.setToolTip("Nesos")
        menu = QMenu()
        menu.addAction("👁 Εμφάνιση / απόκρυψη", self._toggle_visible)
        menu.addAction("⚙️ Ρυθμίσεις…", self._open_settings_window)
        menu.addAction("🖼️ Επιλογή wallpaper…", self._open_picker)
        menu.addAction("⏭ Επόμενο wallpaper", self.wp.next)
        menu.addSeparator()
        menu.addAction("Έξοδος", QApplication.quit)
        self.tray_menu = menu                       # να μη σβηστεί από τον garbage collector
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda reason: self._toggle_visible()
                                    if reason == QSystemTrayIcon.ActivationReason.Trigger else None)
        self._apply_tray()

    def _apply_tray(self):
        if self.tray is None:
            return
        self.tray.setIcon(self._tray_icon())
        self.tray.setVisible(bool(load_settings().get("tray", True)))

    def _toggle_visible(self):
        self.setVisible(not self.isVisible())

    def mouseDoubleClickEvent(self, _):
        if module_on("wallpaper"):
            self.wp.next()   # διπλό κλικ = επόμενο wallpaper

    def contextMenuEvent(self, e):
        menu = QMenu(self)

        # --- λογαριασμοί
        for label, oauth, name, after in (
                ("🎧 Spotify", spotify.oauth, "Spotify", None),
                ("📅 Google Calendar", google.oauth, "Google Calendar", calendar_wake.set)):
            if oauth.connected():
                menu.addAction(f"{label}: αποσύνδεση",
                               lambda _=False, o=oauth, n=name: self._disconnect(o, n))
            else:
                menu.addAction(f"{label}: σύνδεση…",
                               lambda _=False, o=oauth, n=name, a=after: self._connect(o, n, a))
        if all(mail_cfg()[1:]) and module_on("mail"):
            ma = menu.addAction("✉️ Έλεγχος νέων mail")
            ma.setCheckable(True)
            ma.setChecked(mail_enabled.is_set())
            ma.toggled.connect(self._toggle_mail)
        menu.addAction("⚙️ Ρυθμίσεις, ενότητες & ομάδες…", self._open_settings_window)
        menu.addAction("📄 Άνοιγμα αρχείου ρυθμίσεων", self._open_settings)
        menu.addSeparator()

        # --- wallpaper
        if module_on("wallpaper"):
            act = menu.addAction("🖼️ Αυτόματη εναλλαγή wallpaper")
            act.setCheckable(True)
            act.setChecked(self.wp.enabled)
            act.toggled.connect(self.wp.set_enabled)
            menu.addAction("🖼️ Επιλογή wallpaper (Wallpaper Engine)…", self._open_picker)
            menu.addAction("Επόμενο wallpaper τώρα", self.wp.next)

            sub = menu.addMenu("Αλλαγή κάθε…")
            group = QActionGroup(sub)
            for m in (1, 5, 10, 30, 60):
                a_ = sub.addAction(f"{m} λεπτά")
                a_.setCheckable(True)
                a_.setChecked(m == self.wp.minutes)
                group.addAction(a_)
                a_.triggered.connect(lambda _=False, m=m: self.wp.set_minutes(m))

            shuf = menu.addAction("Τυχαία σειρά")
            shuf.setCheckable(True)
            shuf.setChecked(self.wp.shuffle)
            shuf.toggled.connect(self.wp.set_shuffle)

            menu.addAction("Άνοιγμα φακέλου wallpaper", self._open_wp_folder)
        menu.addSeparator()
        menu.addAction("Έξοδος", QApplication.quit)
        self.tray_menu = menu                       # να μη σβηστεί από τον garbage collector
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda reason: self._toggle_visible()
                                    if reason == QSystemTrayIcon.ActivationReason.Trigger else None)
        self._apply_tray()

    def _apply_tray(self):
        if self.tray is None:
            return
        self.tray.setIcon(self._tray_icon())
        self.tray.setVisible(bool(load_settings().get("tray", True)))

    def _toggle_visible(self):
        self.setVisible(not self.isVisible())

    def mouseDoubleClickEvent(self, _):
        if module_on("wallpaper"):
            self.wp.next()   # διπλό κλικ = επόμενο wallpaper

    def contextMenuEvent(self, e):
        menu = QMenu(self)

        # --- λογαριασμοί
        for label, oauth, name, after in (
                ("🎧 Spotify", spotify.oauth, "Spotify", None),
                ("📅 Google Calendar", google.oauth, "Google Calendar", calendar_wake.set)):
            if oauth.connected():
                menu.addAction(f"{label}: αποσύνδεση",
                               lambda _=False, o=oauth, n=name: self._disconnect(o, n))
            else:
                menu.addAction(f"{label}: σύνδεση…",
                               lambda _=False, o=oauth, n=name, a=after: self._connect(o, n, a))
        if all(mail_cfg()[1:]) and module_on("mail"):
            ma = menu.addAction("✉️ Έλεγχος νέων mail")
            ma.setCheckable(True)
            ma.setChecked(mail_enabled.is_set())
            ma.toggled.connect(self._toggle_mail)
        menu.addAction("⚙️ Ρυθμίσεις, ενότητες & ομάδες…", self._open_settings_window)
        menu.addAction("📄 Άνοιγμα αρχείου ρυθμίσεων", self._open_settings)
        menu.addSeparator()

        # --- wallpaper
        act = menu.addAction("🖼️ Wallpaper Engine")
        act.setCheckable(True)
        act.setChecked(self.wp.enabled)
        act.toggled.connect(self.wp.set_enabled)

        menu.addAction("Επόμενο wallpaper τώρα", self.wp.next)

        sub = menu.addMenu("Αλλαγή κάθε…")
        group = QActionGroup(sub)
        for m in (1, 5, 10, 30, 60):
            a = sub.addAction(f"{m} λεπτά")
            a.setCheckable(True)
            a.setChecked(m == self.wp.minutes)
            group.addAction(a)
            a.triggered.connect(lambda _=False, m=m: self.wp.set_minutes(m))

        shuf = menu.addAction("Τυχαία σειρά")
        shuf.setCheckable(True)
        shuf.setChecked(self.wp.shuffle)
        shuf.toggled.connect(self.wp.set_shuffle)

        menu.addAction("Άνοιγμα φακέλου wallpaper", self._open_wp_folder)
        menu.addSeparator()
        menu.addAction("Έξοδος", QApplication.quit)
        menu.exec(e.globalPos())


def _qt_filter(mode, ctx, msg):
    # αβλαβή μηνύματα της Qt (προφίλ χρώματος οθόνης, pixel-size γραμματοσειρές) — δεν χρειάζεται να εμφανίζονται
    if "icc" in msg.lower() or "Point size <= 0" in msg:
        return
    print(msg)


def main():
    from PySide6.QtCore import qInstallMessageHandler
    qInstallMessageHandler(_qt_filter)
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)        # το island μένει ζωντανό και όταν κλείνει το παράθυρο ρυθμίσεων / κρύβεται
    island = Island()
    island.show()
    threading.Thread(target=island.mb.run, daemon=True).start()
    for fn in (weather_loop, music_loop, mail_loop, recent_loop, devices_loop,
               calendar_loop, sports_loop, system_loop, privacy_loop, downloads_loop):
        threading.Thread(target=fn, daemon=True).start()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
