"""
integrations.py — Spotify Web API, Google Calendar, δωρεάν AI, καιρός/τοποθεσία και αθλητικά σκορ
για το dynamic_island.py.  Χρησιμοποιεί μόνο την standard library.

Τα κλειδιά διαβάζονται από μεταβλητές περιβάλλοντος ή από το αρχείο
~/.dynamic_island.env  (γραμμές ΚΛΕΙΔΙ=τιμή).  Από το δεξί κλικ στο island
→ «Ρυθμίσεις» το αρχείο δημιουργείται και ανοίγει αυτόματα.
"""
import os, re, json, time, base64, hashlib, secrets, threading, webbrowser
import urllib.request, urllib.parse, urllib.error
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import unicodedata

import store

# Αρχείο ρυθμίσεων: ΠΡΩΤΑ ψάχνει το dynamic_island.env δίπλα στα .py, ΜΕΤΑ το ~/.dynamic_island.env
ENV_LOCAL = Path(__file__).resolve().parent / "dynamic_island.env"
ENV_HOME = Path.home() / ".dynamic_island.env"
ENV_FILE = ENV_HOME if (ENV_HOME.exists() and not ENV_LOCAL.exists()) else ENV_LOCAL
TOKEN_FILE = Path.home() / ".dynamic_island_tokens.json"

ENV_TEMPLATE = """# Ρυθμίσεις Dynamic Island — αυτό είναι το αρχείο dynamic_island.env (ΟΧΙ κώδικας Python).
# Γραμμές της μορφής ΚΛΕΙΔΙ=τιμή, χωρίς εισαγωγικά.
# Μετά την αποθήκευση κάνε επανεκκίνηση το πρόγραμμα.

# --- Spotify (https://developer.spotify.com/dashboard) ---
# Redirect URI της εφαρμογής: http://127.0.0.1:8888/callback
SPOTIFY_CLIENT_ID=

# --- Google Calendar (Google Cloud Console -> Credentials -> OAuth client "Desktop app") ---
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=

# --- AI (δωρεάν) για την καρτέλα 🤖 — βάλε ένα ή και τα δύο κλειδιά ---
# Groq:   κλειδί από https://console.groq.com  (API Keys), χωρίς κάρτα
GROQ_API_KEY=
# Gemini: κλειδί από https://aistudio.google.com  (Get API key), χωρίς κάρτα
GEMINI_API_KEY=
# Ποιος πάροχος να χρησιμοποιείται πρώτος (groq ή gemini). Αν αποτύχει, δοκιμάζεται ο άλλος.
AI_PROVIDER=groq
# Προαιρετικά: AI_ENABLE_OLLAMA=1 (τοπικό Ollama, χωρίς κλειδί) και GROQ_MODEL / GEMINI_MODEL / OLLAMA_MODEL

# --- Αθλητικά ---
# Για Greek Basketball League + London Lions + Olympiacos BC (όλες οι διοργανώσεις):
# δωρεάν κλειδί από https://dashboard.api-football.com  (100 αιτήματα/ημέρα)
API_BASKETBALL_KEY=
# ESPN_GREEK_SLUG=gre.1

# --- Καιρός: η τοποθεσία βρίσκεται αυτόματα. Για χειροκίνητη τοποθεσία: ---
# WEATHER_LAT=37.98
# WEATHER_LON=23.73
# WEATHER_CITY=Αθήνα

# --- Mail (IMAP) ---
# MAIL_HOST=imap.gmail.com
# MAIL_USER=
# MAIL_PASS=
"""


def _read_env_text(path):
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "cp1253", "cp1252"):          # το Σημειωματάριο μπορεί να σώσει ANSI ή UTF-8 με BOM
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "ignore")


def load_env():
    found = [p for p in (ENV_LOCAL, ENV_HOME) if p.exists()]
    if not found:
        print(f"env: δεν υπάρχει αρχείο ρυθμίσεων. Φτιάξε το {ENV_LOCAL.name} δίπλα στα .py "
              f"(ή δεξί κλικ στο island → Ρυθμίσεις)")
        return
    loaded = []
    for path in found:
        try:
            for line in _read_env_text(path).splitlines():
                line = line.strip().lstrip("\ufeff")
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                v = v.strip()
                if v and v[0] in "\"'":
                    v = v.strip(v[0])
                elif " #" in v:                                  # σχόλιο στο τέλος της γραμμής
                    v = v.split(" #", 1)[0].strip()
                if v:
                    os.environ.setdefault(k.strip(), v)
                    loaded.append(k.strip())
        except Exception as e:
            print(f"env error ({path.name}):", e)
    print("env:", ", ".join(p.name for p in found), "→ κλειδιά:", ", ".join(loaded) or "(κανένα)")


load_env()
DEBUG = os.getenv("DI_DEBUG") == "1"       # DI_DEBUG=1 στο .env → τεχνικά μηνύματα στο terminal και στα Σκορ


def _log(*a):
    if DEBUG:
        print(*a)


def ensure_env_file():
    path = next((p for p in (ENV_LOCAL, ENV_HOME) if p.exists()), ENV_LOCAL)
    if not path.exists():
        path.write_text(ENV_TEMPLATE, encoding="utf-8")
    return path


# ------------------------------- HTTP --------------------------------
def http_json(method, url, headers=None, params=None, json_body=None, form=None, timeout=12):
    """Επιστρέφει (status, json|None, headers με πεζά κλειδιά)."""
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
    data, hdrs = None, dict(headers or {})
    if json_body is not None:
        data = json.dumps(json_body).encode()
        hdrs["Content-Type"] = "application/json"
    elif form is not None:
        data = urllib.parse.urlencode(form).encode()
        hdrs["Content-Type"] = "application/x-www-form-urlencoded"
    elif method in ("PUT", "POST", "DELETE"):
        data = b""                       # ώστε να σταλεί Content-Length: 0
    hdrs.setdefault("User-Agent", "Mozilla/5.0 (DynamicIsland/1.0)")
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw, status, rh = r.read(), r.status, r.headers
    except urllib.error.HTTPError as e:
        raw, status, rh = e.read(), e.code, e.headers
    js = None
    if raw:
        try:
            js = json.loads(raw)
        except Exception:
            js = None
    return status, js, {k.lower(): v for k, v in dict(rh).items()}


def _b64url(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


# ------------------------------- OAUTH -------------------------------
class OAuth:
    """Authorization Code + PKCE με loopback redirect (Spotify, Google)."""

    def __init__(self, name, client_id, client_secret, auth_url, token_url, scopes, port, extra=None):
        self.name, self.client_id, self.client_secret = name, client_id, client_secret
        self.auth_url, self.token_url, self.scopes = auth_url, token_url, scopes
        self.port, self.extra = port, extra or {}
        self.lock = threading.Lock()
        self._expired = False

    # αποθήκευση tokens
    def _load(self):
        try:
            return json.loads(TOKEN_FILE.read_text("utf-8")).get(self.name, {})
        except Exception:
            return {}

    def _save(self, tok):
        allt = {}
        try:
            allt = json.loads(TOKEN_FILE.read_text("utf-8"))
        except Exception:
            pass
        if tok:
            allt[self.name] = tok
        else:
            allt.pop(self.name, None)
        TOKEN_FILE.write_text(json.dumps(allt), "utf-8")
        try:
            os.chmod(TOKEN_FILE, 0o600)
        except Exception:
            pass

    def configured(self):
        return bool(self.client_id)

    def connected(self):
        return bool(self._load().get("refresh_token"))

    def disconnect(self):
        self._save(None)

    def pop_expired(self):
        v, self._expired = self._expired, False
        return v

    def access_token(self):
        with self.lock:
            tok = self._load()
            if not tok.get("refresh_token"):
                return None
            if tok.get("access_token") and time.time() < tok.get("expires_at", 0):
                return tok["access_token"]
            form = {"grant_type": "refresh_token", "refresh_token": tok["refresh_token"],
                    "client_id": self.client_id}
            if self.client_secret:
                form["client_secret"] = self.client_secret
            try:
                st, js, _ = http_json("POST", self.token_url, form=form)
            except Exception as e:
                print(f"{self.name} token error:", e)
                return None
            if st != 200 or not js or "access_token" not in js:
                if js and js.get("error") in ("invalid_grant", "invalid_client"):
                    self._save(None)          # ανακλήθηκε / έληξε
                    self._expired = True
                return None
            tok["access_token"] = js["access_token"]
            tok["expires_at"] = time.time() + int(js.get("expires_in", 3600)) - 60
            if js.get("refresh_token"):
                tok["refresh_token"] = js["refresh_token"]
            self._save(tok)
            return tok["access_token"]

    def authorize(self, timeout=180):
        """Ανοίγει τον browser και περιμένει το callback. Καλείται από νήμα. -> (ok, μήνυμα)"""
        verifier = _b64url(os.urandom(64))
        challenge = _b64url(hashlib.sha256(verifier.encode()).digest())
        state = secrets.token_urlsafe(16)
        result = {}

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                u = urllib.parse.urlparse(self.path)
                if u.path != "/callback":
                    self.send_response(404)
                    self.end_headers()
                    return
                result.update({k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()})
                body = ("<html><meta charset='utf-8'><body style='font-family:sans-serif;"
                        "text-align:center;margin-top:15vh'><h2>✔ Έτοιμο! "
                        "Μπορείς να κλείσεις αυτή την καρτέλα.</h2></body></html>").encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass

        try:
            srv = HTTPServer(("127.0.0.1", self.port), Handler)
        except OSError:
            return False, f"η θύρα {self.port} είναι κατειλημμένη"
        redirect = f"http://127.0.0.1:{srv.server_port}/callback"
        params = {"client_id": self.client_id, "response_type": "code", "redirect_uri": redirect,
                  "scope": " ".join(self.scopes), "state": state,
                  "code_challenge_method": "S256", "code_challenge": challenge, **self.extra}
        webbrowser.open(self.auth_url + "?" + urllib.parse.urlencode(params))
        srv.timeout = 2
        deadline = time.time() + timeout
        while "code" not in result and "error" not in result and time.time() < deadline:
            srv.handle_request()
        srv.server_close()
        if result.get("state") != state or "code" not in result:
            return False, result.get("error", "έληξε ο χρόνος")
        form = {"grant_type": "authorization_code", "code": result["code"], "redirect_uri": redirect,
                "client_id": self.client_id, "code_verifier": verifier}
        if self.client_secret:
            form["client_secret"] = self.client_secret
        try:
            st, js, _ = http_json("POST", self.token_url, form=form)
        except Exception as e:
            return False, str(e)
        if st != 200 or not js or "refresh_token" not in js:
            return False, (js or {}).get("error_description") or f"HTTP {st}"
        self._save({"access_token": js["access_token"], "refresh_token": js["refresh_token"],
                    "expires_at": time.time() + int(js.get("expires_in", 3600)) - 60})
        self._expired = False
        return True, "OK"


# ------------------------------ SPOTIFY ------------------------------
SPOTIFY_SCOPES = ["user-read-playback-state", "user-modify-playback-state",
                  "user-read-currently-playing", "user-library-read", "user-library-modify"]


class Spotify:
    BASE = "https://api.spotify.com/v1"

    def __init__(self):
        self.oauth = OAuth("spotify", os.getenv("SPOTIFY_CLIENT_ID", ""), "",
                           "https://accounts.spotify.com/authorize",
                           "https://accounts.spotify.com/api/token", SPOTIFY_SCOPES, 8888)
        self.block_until = 0.0
        self.last_playing = False
        self._liked = {}
        self._cover = ("", None)

    def connected(self):
        return self.oauth.connected()

    def _call(self, method, path, **kw):
        if time.time() < self.block_until:
            return 429, None
        tok = self.oauth.access_token()
        if not tok:
            return 401, None
        st, js, hd = http_json(method, self.BASE + path, headers={"Authorization": "Bearer " + tok}, **kw)
        if st == 429:
            try:
                self.block_until = time.time() + int(hd.get("retry-after", 5)) + 1
            except ValueError:
                self.block_until = time.time() + 6
        return st, js

    def playback(self):
        """Τρέχον κομμάτι (οποιαδήποτε συσκευή) ή None."""
        st, js = self._call("GET", "/me/player", params={"additional_types": "track,episode"})
        if st != 200 or not js:
            return None
        item = js.get("item")
        if not item:
            if js.get("currently_playing_type") == "ad":
                item = {"name": "Διαφήμιση", "uri": "", "artists": []}
            else:
                return None
        uri = item.get("uri", "")
        artist = ", ".join(a.get("name", "") for a in item.get("artists", [])) \
            or (item.get("show") or {}).get("name", "")
        imgs = (item.get("album") or {}).get("images") or item.get("images") or []
        url = (imgs[1] if len(imgs) > 1 else imgs[0]).get("url") if imgs else None
        if uri.startswith("spotify:track:") and uri not in self._liked:
            s2, j2 = self._call("GET", "/me/library/contains", params={"uris": uri})
            self._liked[uri] = bool(j2[0]) if s2 == 200 and isinstance(j2, list) and j2 else False
        self.last_playing = bool(js.get("is_playing"))
        return {"title": item.get("name", ""), "artist": artist, "playing": self.last_playing,
                "uri": uri, "liked": self._liked.get(uri),
                "progress": js.get("progress_ms") or 0, "duration": item.get("duration_ms") or 0,
                "device": (js.get("device") or {}).get("name", ""), "cover_url": url}

    def cover(self, url):
        if not url:
            return None
        if self._cover[0] == url:
            return self._cover[1]
        try:
            with urllib.request.urlopen(url, timeout=8) as r:
                data = r.read()
        except Exception:
            return None
        self._cover = (url, data)
        return data

    def control(self, cmd):
        if cmd == "next":
            self._call("POST", "/me/player/next")
        elif cmd == "prev":
            self._call("POST", "/me/player/previous")
        else:
            self._call("PUT", "/me/player/pause" if self.last_playing else "/me/player/play")
            self.last_playing = not self.last_playing

    def set_liked(self, uri, like):
        st, _ = self._call("PUT" if like else "DELETE", "/me/library", params={"uris": uri})
        if st in (200, 201, 204):
            self._liked[uri] = like
        return st


# --------------------------- GOOGLE CALENDAR ---------------------------
class GoogleCalendar:
    def __init__(self):
        self.oauth = OAuth("google", os.getenv("GOOGLE_CLIENT_ID", ""), os.getenv("GOOGLE_CLIENT_SECRET", ""),
                           "https://accounts.google.com/o/oauth2/v2/auth",
                           "https://oauth2.googleapis.com/token",
                           ["https://www.googleapis.com/auth/calendar.readonly"], 0,
                           extra={"access_type": "offline", "prompt": "consent"})

    def upcoming(self, n=6, days=7):
        tok = self.oauth.access_token()
        if not tok:
            return None
        now = datetime.now(timezone.utc)
        fmt = lambda d: d.strftime("%Y-%m-%dT%H:%M:%SZ")
        st, js, _ = http_json(
            "GET", "https://www.googleapis.com/calendar/v3/calendars/primary/events",
            headers={"Authorization": "Bearer " + tok},
            params={"timeMin": fmt(now), "timeMax": fmt(now + timedelta(days=days)),
                    "singleEvents": "true", "orderBy": "startTime", "maxResults": n})
        if st != 200 or not js:
            return None
        out = []
        for it in js.get("items", []):
            if it.get("status") == "cancelled":
                continue
            s = it.get("start", {})
            out.append({"id": it.get("id", ""), "title": it.get("summary") or "(χωρίς τίτλο)",
                        "start": s.get("dateTime") or s.get("date"),
                        "allday": "dateTime" not in s, "link": it.get("htmlLink", ""),
                        "location": it.get("location", "")})
        return out


# ---------------------------- ΔΩΡΕΑΝ AI ----------------------------
class AIError(RuntimeError):
    def __init__(self, msg, code=None):
        super().__init__(msg)
        self.code = code


class FreeAI:
    """Groq και Gemini (και προαιρετικά Ollama) μέσω του OpenAI-compatible API.
    Αν ο πάροχος που διάλεξες αποτύχει, δοκιμάζει αυτόματα τον επόμενο — και σου δείχνει ΓΙΑΤΙ απέτυχε."""
    PRESETS = {
        "groq": dict(name="Groq", base="https://api.groq.com/openai/v1", keyvar="GROQ_API_KEY",
                     modelvar="GROQ_MODEL", model="openai/gpt-oss-120b"),
        "gemini": dict(name="Gemini", base="https://generativelanguage.googleapis.com/v1beta/openai",
                       keyvar="GEMINI_API_KEY", modelvar="GEMINI_MODEL", model="gemini-flash-latest"),
        "ollama": dict(name="Ollama (τοπικά)", base="http://localhost:11434/v1", keyvar="",
                       modelvar="OLLAMA_MODEL", model="llama3.2"),
    }

    def __init__(self):
        self._picked = {}                 # μοντέλο που επιλέχθηκε αυτόματα όταν το προεπιλεγμένο δεν υπάρχει πια
        self.last_note = ""
        self.refresh()
        self.last_used = self.current

    def refresh(self):
        """Υπολογίζει ξανά ποιοι πάροχοι είναι διαθέσιμοι (μετά από αλλαγή κλειδιών)."""
        avail = self.available()
        pref = os.getenv("AI_PROVIDER", "groq").strip().lower()
        self.current = pref if pref in avail else (avail[0] if avail else "groq")
        self._picked.clear()

    def available(self):
        out = []
        for p, c in self.PRESETS.items():
            if (c["keyvar"] and os.getenv(c["keyvar"])) or (p == "ollama" and os.getenv("AI_ENABLE_OLLAMA") == "1"):
                out.append(p)
        return out

    def ready(self):
        return bool(self.available())

    def name(self, p):
        return self.PRESETS.get(p, {}).get("name", p)

    def model(self, p):
        c = self.PRESETS[p]
        return os.getenv(c["modelvar"]) or self._picked.get(p) or c["model"]

    def status_text(self):
        parts = []
        for p, c in self.PRESETS.items():
            if p in self.available():
                parts.append(f"{c['name']} ✓ {self.model(p)}")
            elif c["keyvar"]:
                parts.append(f"{c['name']} ✗ λείπει {c['keyvar']}")
        return " · ".join(parts)

    @staticmethod
    def missing_hint():
        return ("Βάλε GROQ_API_KEY ή GEMINI_API_KEY στο .env (δεξί κλικ → Ρυθμίσεις) και κάνε επανεκκίνηση. "
                "Στο terminal γράφει ποια κλειδιά φορτώθηκαν.")

    def _headers(self, p):
        c = self.PRESETS[p]
        key = os.getenv(c["keyvar"], "") if c["keyvar"] else ""
        return {"Authorization": "Bearer " + key} if key else {}

    @staticmethod
    def _err_text(st, js):
        err = (js or {}).get("error") if isinstance(js, dict) else None
        if isinstance(js, list) and js and isinstance(js[0], dict):      # το Gemini επιστρέφει μερικές φορές λίστα
            err = js[0].get("error")
        msg = err.get("message") if isinstance(err, dict) else err
        return f"HTTP {st}" + (f" — {str(msg)[:170]}" if msg else "")

    def _pick_model(self, p):
        """Το προεπιλεγμένο μοντέλο δεν υπάρχει πια → διάλεξε ένα διαθέσιμο από τη λίστα του παρόχου."""
        c = self.PRESETS[p]
        st, js, _ = http_json("GET", c["base"] + "/models", headers=self._headers(p), timeout=20)
        if st != 200 or not isinstance(js, dict):
            return None
        ids = [str(m.get("id", "")).replace("models/", "") for m in js.get("data", [])]
        bad = re.compile(r"whisper|tts|guard|orpheus|embed|safeguard|compound|image|live|lite|vision|audio", re.I)
        ids = [i for i in ids if i and not bad.search(i)]
        prefs = {"groq": ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "llama-3.3-70b-versatile", "llama-3.1-8b-instant"],
                 "gemini": ["gemini-flash-latest"]}.get(p, [])
        for want in prefs:
            if want in ids:
                return want
        if p == "gemini":
            flash = sorted((i for i in ids if "flash" in i), reverse=True)
            return flash[0] if flash else (ids[0] if ids else None)
        return ids[0] if ids else None

    def _call(self, p, history, system, retry=True):
        c = self.PRESETS[p]
        model = self.model(p)
        body = {"model": model, "max_tokens": 1500,
                "messages": [{"role": "system", "content": system}] + history}
        if p == "groq" and "gpt-oss" in model:
            body["reasoning_effort"] = "low"                       # πιο γρήγορες απαντήσεις
        try:
            st, js, _ = http_json("POST", c["base"] + "/chat/completions", headers=self._headers(p),
                                  json_body=body, timeout=60)
        except Exception as e:
            raise AIError(f"{c['name']}: δεν βρέθηκε σύνδεση ({e})")
        if st == 200 and isinstance(js, dict):
            txt = (((js.get("choices") or [{}])[0]).get("message") or {}).get("content") or ""
            return txt.strip() or "(κενή απάντηση)"
        detail = self._err_text(st, js)
        if retry and st in (400, 404) and "model" in detail.lower():
            new = self._pick_model(p)
            if new and new != model:
                self._picked[p] = new
                return self._call(p, history, system, retry=False)
        if st in (401, 403):
            detail += " (έλεγξε το κλειδί)"
        elif st == 429:
            detail += " (όριο δωρεάν πλάνου)"
        raise AIError(f"{c['name']} [{self.model(p)}]: {detail}", st)

    def ask(self, history, system):
        order = [self.current] + [p for p in self.available() if p != self.current]
        errors = []
        for p in order:
            try:
                txt = self._call(p, history, system)
                self.last_used = p
                self.last_note = " · ".join(errors)               # π.χ. «Groq … απέτυχε» όταν απάντησε ο άλλος
                return txt
            except AIError as e:
                print("ai error:", e)
                errors.append(str(e))
        raise AIError("\n".join(errors) or self.missing_hint())


# ------------------------------- ΑΘΛΗΤΙΚΑ -------------------------------
CACHE_FILE = Path.home() / ".dynamic_island_cache.json"
_OLY = ("olympiacos", "olympiakos", "ολυμπιακ")

# Οι ομάδες που ακολουθείς ορίζονται ΑΝΑ ΔΙΟΡΓΑΝΩΣΗ από τις Ρυθμίσεις (store.get_follow()).
_STOP = {"fc", "bc", "bk", "cf", "afc", "club", "the"}
_ALIAS = {"olympiakos": "olympiacos", "ολυμπιακος": "olympiacos", "ολυμπιακοσ": "olympiacos"}


def norm(s):
    s = unicodedata.normalize("NFD", str(s).lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    toks = [_ALIAS.get(t, t) for t in re.findall(r"\w+", s) if t not in _STOP]
    return " ".join(toks)


def same_team(a, b):
    na, nb = norm(a), norm(b)
    if not na or not nb:
        return False
    if na == nb:
        return True
    ta, tb = set(na.split()), set(nb.split())
    return (ta <= tb or tb <= ta) and min(len(na), len(nb)) >= 4


FEEDS = [   # hidden=True: χρησιμοποιούνται μόνο για το πρόγραμμα των ομάδων σου
    dict(key="epl", label="Premier League", abbr="PL", sport="soccer", icon="⚽", src="espn",
         path="soccer/eng.1", back=50, fwd=50),
    dict(key="gsl", label="Super League", abbr="SL", sport="soccer", icon="⚽", src="espn",
         path="soccer/" + os.getenv("ESPN_GREEK_SLUG", "gre.1"), back=50, fwd=50),
    dict(key="gbl", label="Greek Basketball League", abbr="GBL", sport="basketball", icon="🏀",
         src="apib", country="Greece", pattern=r"^A1$|basket league|a1 ethniki|a1 greek"),
    dict(key="el", label="EuroLeague", abbr="EL", sport="basketball", icon="🏀", src="euro", comp="E"),
    dict(key="ec", label="EuroCup", abbr="EC", sport="basketball", icon="🏀", src="euro", comp="U"),
    dict(key="nba", label="NBA", abbr="NBA", sport="basketball", icon="🏀", src="espn",
         path="basketball/nba", back=1, fwd=1),
    dict(key="ucl", label="Champions League", abbr="UCL", sport="soccer", icon="⚽", src="espn",
         path="soccer/uefa.champions", back=50, fwd=50, hidden=True),
    dict(key="uel", label="Europa League", abbr="UEL", sport="soccer", icon="⚽", src="espn",
         path="soccer/uefa.europa", back=50, fwd=50, hidden=True),
    dict(key="uecl", label="Conference League", abbr="UECL", sport="soccer", icon="⚽", src="espn",
         path="soccer/uefa.europa.conf", back=50, fwd=50, hidden=True),
    dict(key="fac", label="FA Cup", abbr="FAC", sport="soccer", icon="⚽", src="espn",
         path="soccer/eng.fa", back=50, fwd=50, hidden=True),
    dict(key="efl", label="League Cup", abbr="EFL", sport="soccer", icon="⚽", src="espn",
         path="soccer/eng.league_cup", back=50, fwd=50, hidden=True),
]
FEED_BY_KEY = {f["key"]: f for f in FEEDS}
LEAGUES = [f for f in FEEDS if not f.get("hidden")]        # διοργανώσεις που φαίνονται πάντα


def shown_leagues(follow=None):
    """Διοργανώσεις για το dropdown: οι κανονικές + οι «κρυφές» (UCL, UEL, κύπελλα…) αν έχεις ομάδες σε αυτές."""
    follow = store.get_follow() if follow is None else follow
    return [f for f in FEEDS if not f.get("hidden") or follow.get(f["key"])]


def team_groups(follow=None):
    """Ενώνει την ίδια ομάδα από διαφορετικές διοργανώσεις: [{label, sport, icon, members{(feed,όνομα)}, feeds}]."""
    follow = store.get_follow() if follow is None else follow
    groups = []
    for fk, names in follow.items():
        feed = FEED_BY_KEY.get(fk)
        if not feed:
            continue
        for n in names:
            g = next((g for g in groups if g["sport"] == feed["sport"]
                      and any(same_team(n, m) for _, m in g["members"])), None)
            if g is None:
                g = dict(label=n, sport=feed["sport"], icon=feed["icon"], members=set(), feeds=set(), names=[])
                groups.append(g)
            g["members"].add((fk, n))
            g["feeds"].add(fk)
            if n not in g["names"]:
                g["names"].append(n)
            if len(n) < len(g["label"]):
                g["label"] = n
    seen = {}
    for g in groups:
        seen[g["label"]] = seen.get(g["label"], 0) + 1
    for g in groups:             # ίδιο όνομα σε διαφορετικά αθλήματα (π.χ. Olympiacos) → διευκρίνιση
        if seen[g["label"]] > 1:
            g["label"] += " (μπάσκετ)" if g["sport"] == "basketball" else " (ποδόσφαιρο)"
    return groups
TTL = {"espn": (1800, 90), "euro": (900, 120), "apib": (5400, 600)}   # (ηρεμία, με live) σε sec


def _dt(s):
    if not s:
        return None
    try:
        s = s.replace("Z", "+00:00")
        if "T" not in s:
            s = s.replace(" ", "T", 1)
        d = datetime.fromisoformat(s)
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _int(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def _mk(feed, gid, home, away, hs, as_, state, detail, start, abbr=None, teamfeed=False, fav=None):
    if state == "pre":
        hs = as_ = None
    return {"id": f"{'t' if teamfeed else feed['key']}:{gid}", "key": feed["key"], "league": feed["label"],
            "abbr": abbr or feed.get("abbr", ""), "sport": feed["sport"], "icon": feed["icon"],
            "home": home, "away": away, "hs": hs, "as": as_, "state": state, "detail": detail or "",
            "start": start.timestamp() if start else None, "teamfeed": teamfeed,
            "fav": fav if fav is not None else []}


def _espn_queries(now, back, fwd):
    """Το scoreboard του ESPN ΔΕΝ δέχεται εύρος 'από-έως' (400). Δέχεται μία ημέρα (YYYYMMDD)
    ή έναν μήνα (YYYYMM) — κάνουμε μία αίτηση ανά ημέρα (λίγες ημέρες) ή ανά μήνα."""
    start, end = now - timedelta(days=back), now + timedelta(days=fwd)
    qs = []
    if back + fwd <= 6:
        d = start
        while d.date() <= end.date():
            qs.append(f"{d:%Y%m%d}")
            d += timedelta(days=1)
    else:
        y, m = start.year, start.month
        while (y, m) <= (end.year, end.month):
            qs.append(f"{y}{m:02d}")
            y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return qs, start - timedelta(days=1), end + timedelta(days=1)


def _espn(feed, now):
    qs, lo, hi = _espn_queries(now, feed.get("back", 1), feed.get("fwd", 1))
    seen, out = set(), []
    for q in qs:
        st, js, _ = http_json("GET", f"https://site.api.espn.com/apis/site/v2/sports/{feed['path']}/scoreboard",
                              params={"dates": q, "limit": 1000}, timeout=25)
        if st != 200:
            raise RuntimeError(f"HTTP {st}")
        for ev in (js or {}).get("events", []):
            if ev.get("id") in seen:
                continue
            seen.add(ev.get("id"))
            start = _dt(ev.get("date"))
            if start and not (lo <= start <= hi):
                continue
            comp = (ev.get("competitions") or [{}])[0]
            cs = comp.get("competitors", [])
            h = next((c for c in cs if c.get("homeAway") == "home"), None)
            a = next((c for c in cs if c.get("homeAway") == "away"), None)
            if not (h and a):
                continue
            t = (ev.get("status") or {}).get("type", {})
            if t.get("name") in ("STATUS_CANCELED", "STATUS_CANCELLED", "STATUS_POSTPONED", "STATUS_SUSPENDED"):
                continue
            state = {"pre": "pre", "in": "live", "post": "post"}.get(t.get("state"), "pre")
            out.append(_mk(feed, ev.get("id"), h["team"].get("displayName", "?"), a["team"].get("displayName", "?"),
                           _int(h.get("score")), _int(a.get("score")), state,
                           t.get("shortDetail") if state != "pre" else "", start))
    return out


def http_text(url, params=None, timeout=20):
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (DynamicIsland/1.0)"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "ignore")
    except urllib.error.HTTPError as e:
        return e.code, ""


def _cet_to_utc(naive):
    """Ώρα Κεντρικής Ευρώπης (CET/CEST) → UTC, χωρίς εξαρτήσεις από tzdata."""
    def last_sunday(y, m):
        d = datetime(y, m, 31, 1, tzinfo=timezone.utc)
        while d.weekday() != 6:
            d -= timedelta(days=1)
        return d
    asutc = naive.replace(tzinfo=timezone.utc)
    guess = asutc - timedelta(hours=1)
    off = 2 if last_sunday(naive.year, 3) <= guess < last_sunday(naive.year, 10) else 1
    return asutc - timedelta(hours=off)


def _euro_v2(comp, code):
    rows, offset = [], 0
    while True:
        st, js, _ = http_json("GET", f"https://api-live.euroleague.net/v2/competitions/{comp}/seasons/{code}/games",
                              params={"limit": 500, "offset": offset}, timeout=30)
        if st != 200 or not isinstance(js, dict):
            raise RuntimeError(f"v2 HTTP {st}")
        data = js.get("data", [])
        rows += data
        offset += len(data)
        if not data or offset >= (js.get("total") or 0):
            break
    out = []
    for g in rows:
        loc, road = g.get("local"), g.get("road")
        if not isinstance(loc, dict) or not isinstance(road, dict):
            raise RuntimeError("v2: άγνωστη μορφή δεδομένων")
        name = lambda t: (t.get("club") or {}).get("name") or (t.get("club") or {}).get("code") or "?"
        out.append((g.get("gameCode") or g.get("identifier"), name(loc), name(road), _int(loc.get("score")),
                    _int(road.get("score")), bool(g.get("played")), _dt(g.get("date")),
                    str(g.get("gameStatus") or "").lower()))
    return out


def _euro_v1(comp, code):
    import xml.etree.ElementTree as ET
    st, text = http_text("https://api-live.euroleague.net/v1/schedules", {"seasonCode": code}, timeout=30)
    if st != 200 or not text:
        raise RuntimeError(f"v1 HTTP {st}")
    out = []
    for it in ET.fromstring(text).iter("item"):
        d = {c.tag.lower(): (c.text or "").strip() for c in it}
        start = None
        for fmt in ("%b %d, %Y", "%d/%m/%Y", "%Y-%m-%d"):
            try:
                day = datetime.strptime(d.get("date", ""), fmt)
                hh, mm = (d.get("startime") or d.get("starttime") or d.get("time") or "00:00").split(":")[:2]
                start = _cet_to_utc(day.replace(hour=int(hh), minute=int(mm)))
                break
            except Exception:
                continue
        out.append((d.get("gamecode"), d.get("hometeam", "?"), d.get("awayteam", "?"), _int(d.get("homescore")),
                    _int(d.get("awayscore")), d.get("played", "").lower() == "true", start, ""))
    return out


def _euro(feed, now):
    year = now.year if now.month >= 8 else now.year - 1
    code = f"{feed['comp']}{year}"
    errs, games = [], None
    for fn in (_euro_v2, _euro_v1):
        try:
            games = fn(feed["comp"], code)
            break
        except Exception as e:
            errs.append(str(e))
    if games is None:
        raise RuntimeError("; ".join(errs))
    out = []
    for gid, home, away, hs, as_, played, start, status in games:
        if played:
            state = "post"
        elif "live" in status or "progress" in status or (
                start and hs is not None and as_ is not None and (hs or as_)
                and 0 <= (now - start).total_seconds() <= 3 * 3600):
            state = "live"
        else:
            state = "pre"
        out.append(_mk(feed, gid, home, away, hs, as_, state, "LIVE" if state == "live" else "Τελικό", start))
    return out


class PlanError(RuntimeError):
    pass


class APIBasketball:
    """api-sports.io (API-Basketball): δωρεάν κλειδί, 100 αιτήματα/ημέρα."""
    BASE = "https://v1.basketball.api-sports.io"
    LIVE = {"Q1", "Q2", "Q3", "Q4", "OT", "BT", "HT"}

    def __init__(self):
        self.key = os.getenv("API_BASKETBALL_KEY", "") or os.getenv("API_SPORTS_KEY", "")
        self.remaining = None
        self.blocked_until = 0.0          # το πλάνο δεν καλύπτει την τρέχουσα σεζόν → μην ξαναρωτάς για λίγο
        try:
            self.cache = json.loads(CACHE_FILE.read_text("utf-8"))
        except Exception:
            self.cache = {}

    def _save(self):
        try:
            CACHE_FILE.write_text(json.dumps(self.cache), "utf-8")
        except Exception:
            pass

    def usable(self):
        return bool(self.key) and time.time() >= self.blocked_until and (self.remaining is None or self.remaining >= 8)

    @staticmethod
    def season(now):
        y = now.year if now.month >= 8 else now.year - 1
        return f"{y}-{y + 1}"

    def call(self, path, params):
        st, js, hd = http_json("GET", self.BASE + path, headers={"x-apisports-key": self.key},
                               params=params, timeout=25)
        try:
            self.remaining = int(hd.get("x-ratelimit-requests-remaining", self.remaining))
        except (TypeError, ValueError):
            pass
        if st != 200:
            raise RuntimeError(f"HTTP {st}")
        errs = (js or {}).get("errors")
        if errs:
            if "plan" in str(errs).lower():          # "Free plans do not have access to this season…"
                self.blocked_until = time.time() + 6 * 3600
                raise PlanError("το πλάνο δεν καλύπτει τη σεζόν")
            raise RuntimeError(str(errs)[:90])
        return (js or {}).get("response", [])

    def team_id(self, team):
        ids = self.cache.setdefault("teams", {})
        if team["label"] in ids:
            return ids[team["label"]]
        country = "Greece" if "gbl" in team["feeds"] else None
        for q in team["names"]:
            for t in self.call("/teams", {"search": q}):
                name = t.get("name") or ""
                if re.search(r"( B| W| II)$|\bU\d+\b|Women|Youth", name):
                    continue
                cn = ((t.get("country") or {}).get("name") or "")
                if country and country.lower() not in cn.lower():
                    continue
                ids[team["label"]] = t["id"]
                self._save()
                return t["id"]
        raise RuntimeError(f"δεν βρέθηκε η ομάδα {team['label']}")

    def league_id(self, feed):
        ids = self.cache.setdefault("leagues", {})
        if feed["key"] in ids:
            return ids[feed["key"]]
        for lg in self.call("/leagues", {"country": feed["country"]}):
            name = lg.get("name") or ""
            if re.search(feed["pattern"], name, re.I) and "women" not in name.lower():
                ids[feed["key"]] = lg["id"]
                self._save()
                return lg["id"]
        raise RuntimeError("δεν βρέθηκε το πρωτάθλημα")

    def parse(self, resp, feed, teamfeed=False, fav=None):
        out = []
        for g in resp:
            stt = (g.get("status") or {}).get("short") or ""
            if stt in ("CANC", "ABD"):
                continue
            state = "post" if stt in ("FT", "AOT") else "live" if stt in self.LIVE else "pre"
            ts = g.get("timestamp")
            start = datetime.fromtimestamp(ts, timezone.utc) if ts else _dt(g.get("date"))
            tm, sc = g.get("teams") or {}, g.get("scores") or {}
            lgname = (g.get("league") or {}).get("name") or feed["label"]
            timer = (g.get("status") or {}).get("timer")
            out.append(_mk(feed, g.get("id"), (tm.get("home") or {}).get("name", "?"),
                           (tm.get("away") or {}).get("name", "?"),
                           _int((sc.get("home") or {}).get("total")), _int((sc.get("away") or {}).get("total")),
                           state, (f"{stt} {timer}'" if timer else stt) if state == "live" else "Τελικό",
                           start, abbr=lgname[:6], teamfeed=teamfeed, fav=fav))
        return out


class SportsFeed:
    def __init__(self):
        self.cache, self.prev, self._init, self.status = {}, {}, False, {}
        self.apib = APIBasketball()
        self.groups = team_groups()
        self.follow = store.get_follow()

    def refresh_follow(self):
        """Καλείται όταν αλλάζουν οι ομάδες ανά διοργάνωση (Ρυθμίσεις)."""
        self.follow = store.get_follow()
        self.groups = team_groups(self.follow)
        self.cache = {k: v for k, v in self.cache.items() if not k.startswith("team:")}
        self._init = False

    def followed(self):
        return self.groups

    def _jobs(self, now):
        jobs = []
        for f in FEEDS:
            if f.get("hidden") and not self.follow.get(f["key"]):
                continue                                  # δεν ακολουθείς ομάδα εκεί → καμία αίτηση
            if f["src"] == "espn":
                jobs.append((f["key"], "espn", lambda f=f: _espn(f, now)))
            elif f["src"] == "euro":
                jobs.append((f["key"], "euro", lambda f=f: _euro(f, now)))
            elif f["src"] == "apib" and self.apib.key:
                jobs.append((f["key"], "apib", lambda f=f: self._apib_league(f, now)))
        if self.apib.key:
            for g in self.groups:
                if g["sport"] == "basketball" and g["feeds"] & {"gbl", "el", "ec"}:
                    jobs.append((f"team:{g['label']}", "apib", lambda g=g: self._apib_team(g, now)))
        return jobs

    def _apib_league(self, feed, now):
        resp = self.apib.call("/games", {"league": self.apib.league_id(feed), "season": self.apib.season(now)})
        return self.apib.parse(resp, feed)

    def _apib_team(self, team, now):
        feed = next(f for f in FEEDS if f["sport"] == "basketball" and f["src"] == "euro")   # μόνο για τα πεδία label/icon
        feed = dict(feed, key="team", label=team["label"], abbr="")
        resp = self.apib.call("/games", {"team": self.apib.team_id(team), "season": self.apib.season(now)})
        return self.apib.parse(resp, feed, teamfeed=True, fav=[team["label"]])

    # ---- λίστα ομάδων μιας διοργάνωσης (για τις Ρυθμίσεις)
    def _note_names(self, key, games):
        names = sorted({n for g in games if not g.get("teamfeed") for n in (g["home"], g["away"]) if n and n != "?"},
                       key=str.lower)
        if names:
            self.apib.cache.setdefault("names", {})[key] = names
            self.apib._save()

    def team_names(self, key):
        return list((self.apib.cache.get("names") or {}).get(key, []))

    def load_feed(self, key):
        """Κατεβάζει τη διοργάνωση ΤΩΡΑ (ανεξάρτητα από το αν την ακολουθείς) και επιστρέφει τα ονόματα των ομάδων."""
        feed = FEED_BY_KEY[key]
        now = datetime.now(timezone.utc)
        if feed["src"] == "espn":
            games = _espn(feed, now)
        elif feed["src"] == "euro":
            games = _euro(feed, now)
        else:
            if not self.apib.key:
                raise RuntimeError("χρειάζεται API_BASKETBALL_KEY")
            games = self._apib_league(feed, now)
        self.cache[key] = (time.time(), games)
        self._note_names(key, games)
        return self.team_names(key)

    def _annotate(self, g):
        if g.get("teamfeed"):
            return
        g["fav"] = [grp["label"] for grp in self.groups if grp["sport"] == g["sport"]
                    and any(fk == g["key"] and (same_team(m, g["home"]) or same_team(m, g["away"]))
                            for fk, m in grp["members"])]

    def fetch_all(self):
        now = datetime.now(timezone.utc)
        out = []
        for key, src, fn in self._jobs(now):
            idle, live = TTL[src]
            ts, cached = self.cache.get(key, (0.0, []))
            ttl = live if any(g["state"] == "live" for g in cached) else idle
            if time.time() - ts >= ttl and (src != "apib" or self.apib.usable()):
                try:
                    cached = fn()
                    self.cache[key] = (time.time(), cached)
                    self.status[key] = {"src": src, "ok": True, "n": len(cached), "err": ""}
                    if not key.startswith("team:"):
                        self._note_names(key, cached)
                except Exception as e:
                    _log(f"sports ({key}) error:", e)
                    self.cache[key] = (time.time() - ttl + 60, cached)      # νέα προσπάθεια σε ~1'
                    self.status[key] = {"src": src, "ok": False, "n": len(cached), "err": str(e)}
            hidden = FEED_BY_KEY.get(key, {}).get("hidden")
            for g in cached:
                self._annotate(g)
                if not (hidden and not g["fav"]):
                    out.append(g)
        return out

    def status_text(self):
        """Τεχνική κατάσταση πηγών — εμφανίζεται ΜΟΝΟ αν DI_DEBUG=1."""
        if not DEBUG:
            return ""
        parts = []
        for src, name in (("espn", "ESPN"), ("euro", "EuroLeague API"), ("apib", "API-Basketball")):
            items = [(k, v) for k, v in self.status.items() if v["src"] == src]
            if not items:
                continue
            bad = [(k, v) for k, v in items if not v["ok"]]
            parts.append(f"{name} ✗ ({bad[0][0]}: {bad[0][1]['err'][:34]})" if bad
                         else f"{name} ✓ {sum(v['n'] for _, v in items)}")
        return " · ".join(parts)

    def limit_note(self, kind, key, games):
        """Σύντομη, ήρεμη εξήγηση όταν λείπουν δεδομένα επειδή δεν υπάρχει δωρεάν πηγή."""
        if kind == "team":
            t = next((x for x in self.groups if x["label"] == key), None)
            if (t and t["sport"] == "basketball" and "gbl" in t["feeds"]
                    and not any(g["teamfeed"] for g in team_games(games, key))):
                return ("ℹ️ Greek Basketball League / BBL: δεν υπάρχει δωρεάν πηγή για την τρέχουσα σεζόν — "
                        "εμφανίζονται μόνο οι αγώνες EuroLeague/EuroCup.")
        elif key == "gbl" and not any(g["key"] == "gbl" for g in games):
            return "ℹ️ Greek Basketball League: δεν υπάρχει δωρεάν πηγή για την τρέχουσα σεζόν."
        return ""

    def changes(self, games):
        """Ειδοποιήσεις για τις ομάδες σου: έναρξη, γκολ (ποδόσφαιρο), τελικό."""
        out, cur = [], {}
        for t in self.groups:
            for g in team_games(games, t["label"]):
                cur[g["id"]] = g
        if self._init:
            for gid, g in cur.items():
                p = self.prev.get(gid)
                if not p:
                    continue
                pstate, phs, pas = p
                title = f"{g['home']} {sc_(g['hs'])}–{sc_(g['as'])} {g['away']}"
                if g["state"] == "post" and pstate != "post":
                    out.append(("🏁", "Τελικό: " + title, g["league"]))
                elif g["state"] == "live" and pstate == "pre":
                    out.append(("🏁", "Ξεκίνησε", f"{g['home']} – {g['away']} · {g['league']}"))
                elif (g["state"] == "live" and g["sport"] == "soccer"
                      and (g["hs"], g["as"]) != (phs, pas) and pstate == "live"):
                    out.append(("⚽", title, "Γκολ! " + g["detail"]))
        self.prev = {gid: (g["state"], g["hs"], g["as"]) for gid, g in cur.items()}
        self._init = True
        return out


def sc_(x):
    return "–" if x is None else x


def split_view(gs, n=5):
    """(προηγούμενοι ≤n νεότερος πρώτα, live, επόμενοι ≤n πλησιέστερος πρώτα)."""
    now = time.time()
    live = [g for g in gs if g["state"] == "live"]
    post = sorted((g for g in gs if g["state"] == "post"), key=lambda g: g["start"] or 0, reverse=True)[:n]
    pre = sorted((g for g in gs if g["state"] == "pre" and g["start"] and g["start"] >= now - 3 * 3600),
                 key=lambda g: g["start"])[:n]
    return post, live, pre


def team_games(games, label):
    mine = [g for g in games if label in g["fav"]]
    full = [g for g in mine if g["teamfeed"]]       # πλήρες πρόγραμμα όλων των διοργανώσεων (API-Basketball)
    return full or mine


def team_view(games, label):
    return split_view(team_games(games, label))


def league_view(games, key):
    return split_view([g for g in games if g["key"] == key and not g["teamfeed"]])


# --------------------- ΤΟΠΟΘΕΣΙΑ & ΚΑΙΡΟΣ (χωρίς κλειδιά) ---------------------
def get_location():
    """(lat, lon, πόλη, αυτόματη?) — από WEATHER_LAT/LON ή από τη διεύθυνση IP."""
    lat, lon = os.getenv("WEATHER_LAT"), os.getenv("WEATHER_LON")
    if lat and lon:
        return float(lat), float(lon), os.getenv("WEATHER_CITY", ""), False
    return _ip_location()


def _ip_location():
    sources = (
        ("https://ipwho.is/", lambda j: j.get("success", True) and (j["latitude"], j["longitude"], j.get("city", ""))),
        ("https://ipapi.co/json/", lambda j: not j.get("error") and (j["latitude"], j["longitude"], j.get("city", ""))),
        ("http://ip-api.com/json/", lambda j: j.get("status") == "success" and (j["lat"], j["lon"], j.get("city", ""))),
    )
    for url, parse in sources:
        try:
            st, js, _ = http_json("GET", url, timeout=8)
            r = parse(js) if st == 200 and js else None
            if r:
                return float(r[0]), float(r[1]), os.getenv("WEATHER_CITY") or r[2] or "", True
        except Exception:
            continue
    return None


def get_forecast(lat, lon, days=5):
    st, js, _ = http_json("GET", "https://api.open-meteo.com/v1/forecast", params={
        "latitude": lat, "longitude": lon, "current_weather": "true", "timezone": "auto",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset,uv_index_max",
        "forecast_days": days}, timeout=12)
    if st != 200 or not js:
        return None
    cw, d = js.get("current_weather") or {}, js.get("daily") or {}
    codes = d.get("weather_code") or d.get("weathercode") or []
    rain = d.get("precipitation_probability_max") or [None] * len(codes)
    def _first(key):
        v = d.get(key) or []
        return v[0] if v else None

    return {"temp": cw.get("temperature"), "wind": cw.get("windspeed", 0),
            "sunrise": _first("sunrise"), "sunset": _first("sunset"), "uv": _first("uv_index_max"),
            "code": cw.get("weathercode", cw.get("weather_code", 0)), "lat": lat, "lon": lon,
            "days": [{"date": d["time"][i], "code": codes[i], "tmax": d["temperature_2m_max"][i],
                      "tmin": d["temperature_2m_min"][i], "rain": rain[i]} for i in range(len(codes))]}


def get_air(lat, lon):
    """Ποιότητα αέρα (Open-Meteo, χωρίς κλειδί): {'aqi','pm25','pm10'} ή None."""
    st, js, _ = http_json("GET", "https://air-quality-api.open-meteo.com/v1/air-quality", params={
        "latitude": lat, "longitude": lon, "current": "european_aqi,pm2_5,pm10", "timezone": "auto"}, timeout=12)
    if st != 200 or not js:
        return None
    c = js.get("current") or {}
    return {"aqi": c.get("european_aqi"), "pm25": c.get("pm2_5"), "pm10": c.get("pm10")}


# ------------------- ΡΥΘΜΙΣΕΙΣ: αποθήκευση, ανανέωση, έλεγχοι σύνδεσης -------------------
def save_env(values):
    """Γράφει τα κλειδιά στο αρχείο ρυθμίσεων (κρατά σχόλια/σειρά) και τα εφαρμόζει αμέσως."""
    path = ENV_FILE
    lines = _read_env_text(path).splitlines() if path.exists() else ENV_TEMPLATE.splitlines()
    added = []
    for key, val in values.items():
        k = re.escape(key)
        active = [i for i, ln in enumerate(lines) if re.match(rf"^\s*{k}\s*=", ln)]
        if active:
            lines[active[0]] = f"{key}={val}"
            for i in reversed(active[1:]):            # διπλότυπες γραμμές του ίδιου κλειδιού
                del lines[i]
            continue
        commented = next((i for i, ln in enumerate(lines) if re.match(rf"^\s*#\s*{k}\s*=", ln)), None)
        if val and commented is not None:
            lines[commented] = f"{key}={val}"
        elif val:
            added.append(f"{key}={val}")
    if added:
        if lines and lines[-1].strip():
            lines.append("")
        lines.append("# --- Προστέθηκαν από το παράθυρο Ρυθμίσεων ---")
        lines += added
    path.write_text("\n".join(lines).rstrip("\n") + "\n", encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except Exception:
        pass
    for key, val in values.items():
        if val:
            os.environ[key] = val
        else:
            os.environ.pop(key, None)


def reload_config():
    """Εφαρμόζει τις τρέχουσες τιμές (os.environ) στα αντικείμενα των υπηρεσιών — χωρίς επανεκκίνηση."""
    for oauth, cid, sec in ((spotify.oauth, os.getenv("SPOTIFY_CLIENT_ID", ""), None),
                            (google.oauth, os.getenv("GOOGLE_CLIENT_ID", ""), os.getenv("GOOGLE_CLIENT_SECRET", ""))):
        if cid != oauth.client_id:
            if oauth.client_id:
                oauth.disconnect()                    # τα tokens ανήκουν στο παλιό Client ID
            oauth.client_id = cid
        if sec is not None:
            oauth.client_secret = sec
    sports.apib.key = os.getenv("API_BASKETBALL_KEY", "") or os.getenv("API_SPORTS_KEY", "")
    sports.apib.blocked_until = 0.0
    sports.cache = {k: v for k, v in sports.cache.items() if not k.startswith("team:") and k != "gbl"}
    sports.refresh_follow()
    ai.refresh()


def _net_err(e):
    return f"Δεν υπάρχει σύνδεση ή ο server δεν απαντά ({e})"


def test_ai(provider, key):
    c = FreeAI.PRESETS[provider]
    if not key:
        return False, "Βάλε πρώτα το κλειδί."
    try:
        st, js, _ = http_json("GET", c["base"] + "/models", headers={"Authorization": "Bearer " + key}, timeout=20)
    except Exception as e:
        return False, _net_err(e)
    if st == 200 and isinstance(js, dict):
        return True, f"Το κλειδί δουλεύει ({len(js.get('data', []))} διαθέσιμα μοντέλα)."
    if st in (401, 403):
        return False, "Το κλειδί δεν έγινε δεκτό (401/403)."
    return False, FreeAI._err_text(st, js)


def test_apib(key):
    if not key:
        return False, "Βάλε πρώτα το κλειδί."
    hdr = {"x-apisports-key": key}
    try:
        st, js, _ = http_json("GET", APIBasketball.BASE + "/status", headers=hdr, timeout=20)
        if st != 200 or not isinstance(js, dict):
            return False, f"HTTP {st}"
        if js.get("errors"):
            return False, "Μη έγκυρο κλειδί: " + str(js["errors"])[:100]
        resp = js.get("response") or {}
        plan = (resp.get("subscription") or {}).get("plan", "?")
        rq = resp.get("requests") or {}
        msg = f"Το κλειδί δουλεύει · πλάνο {plan} · {rq.get('current', '?')}/{rq.get('limit_day', '?')} αιτήματα σήμερα."
        season = APIBasketball.season(datetime.now(timezone.utc))
        st2, js2, _ = http_json("GET", APIBasketball.BASE + "/games", headers=hdr,
                                params={"league": 117, "season": season}, timeout=20)
        if isinstance(js2, dict) and "plan" in str(js2.get("errors") or "").lower():
            return True, msg + f" ⚠️ Το πλάνο σου ΔΕΝ καλύπτει τη σεζόν {season} — δεν θα εμφανίζονται αγώνες Greek League/BBL."
        return True, msg
    except Exception as e:
        return False, _net_err(e)


def test_spotify(client_id):
    client_id = client_id.strip()
    if not client_id:
        return False, "Βάλε πρώτα το Client ID."
    if client_id != spotify.oauth.client_id:
        if spotify.oauth.client_id:
            spotify.oauth.disconnect()
        spotify.oauth.client_id = client_id
    if not spotify.oauth.connected():
        ok, msg = spotify.oauth.authorize(timeout=120)      # ανοίγει ο browser για την άδεια
        if not ok:
            return False, f"Η σύνδεση δεν ολοκληρώθηκε ({msg}). Έλεγξε το Client ID και το Redirect URI (http://127.0.0.1:8888/callback)."
    tok = spotify.oauth.access_token()
    if not tok:
        return False, "Δεν βγήκε token — δοκίμασε ξανά."
    try:
        st, js, _ = http_json("GET", "https://api.spotify.com/v1/me", headers={"Authorization": "Bearer " + tok}, timeout=15)
    except Exception as e:
        return False, _net_err(e)
    if st == 200 and isinstance(js, dict):
        return True, f"Συνδεδεμένο ως {js.get('display_name') or js.get('id')}."
    if st == 403:
        return False, "403: ο λογαριασμός δεν έχει πρόσβαση — χρειάζεται Premium στον ιδιοκτήτη της εφαρμογής ή πρόσθεσέ τον στο User Management."
    return False, f"HTTP {st}"


def test_google(client_id, client_secret):
    client_id, client_secret = client_id.strip(), client_secret.strip()
    if not (client_id and client_secret):
        return False, "Βάλε Client ID και Client Secret."
    if client_id != google.oauth.client_id:
        if google.oauth.client_id:
            google.oauth.disconnect()
        google.oauth.client_id = client_id
    google.oauth.client_secret = client_secret
    if not google.oauth.connected():
        ok, msg = google.oauth.authorize(timeout=120)
        if not ok:
            return False, f"Η σύνδεση δεν ολοκληρώθηκε ({msg})."
    try:
        ev = google.upcoming(n=3)
    except Exception as e:
        return False, _net_err(e)
    if ev is None:
        return False, "Συνδέθηκε, αλλά δεν διαβάστηκε το ημερολόγιο — έλεγξε ότι το Google Calendar API είναι ενεργό στο project."
    return True, f"Συνδεδεμένο — {len(ev)} event(s) τις επόμενες 7 ημέρες."


def test_mail(host, user, password):
    import imaplib
    if not (user and password):
        return False, "Βάλε email και κωδικό εφαρμογής."
    try:
        m = imaplib.IMAP4_SSL(host or "imap.gmail.com", timeout=20)
        m.login(user, password)
        m.select("INBOX", readonly=True)
        _, data = m.uid("SEARCH", None, "UNSEEN")
        n = len(data[0].split())
        m.logout()
        return True, f"Η σύνδεση πέτυχε ({n} μη διαβασμένα). Διαβάζει μόνο, δεν αλλάζει τίποτα."
    except imaplib.IMAP4.error as e:
        return False, f"Ο server απέρριψε τη σύνδεση: {e}. Στο Gmail χρειάζεται κωδικός εφαρμογής (app password)."
    except Exception as e:
        return False, _net_err(e)


def test_weather(lat, lon, city):
    try:
        if lat and lon:
            loc = (float(lat), float(lon), city, False)
        else:
            loc = _ip_location()
            if not loc:
                return False, "Δεν βρέθηκε αυτόματη τοποθεσία — βάλε χειροκίνητα πλάτος/μήκος."
        fc = get_forecast(loc[0], loc[1])
        if not fc:
            return False, "Δεν ήρθε πρόγνωση καιρού."
        return True, f"📍 {loc[2] or (str(round(loc[0], 2)) + ', ' + str(round(loc[1], 2)))} · {round(fc['temp'])}°C" + \
                     (" (αυτόματη τοποθεσία)" if loc[3] else "")
    except ValueError:
        return False, "Το πλάτος/μήκος πρέπει να είναι αριθμοί (π.χ. 37.95 και 23.70)."
    except Exception as e:
        return False, _net_err(e)


def run_test(service, v):
    """v: dict με τις τιμές των πεδίων (όπως είναι στη φόρμα, αποθηκευμένες ή όχι)."""
    if service == "spotify":
        return test_spotify(v.get("SPOTIFY_CLIENT_ID", ""))
    if service == "google":
        return test_google(v.get("GOOGLE_CLIENT_ID", ""), v.get("GOOGLE_CLIENT_SECRET", ""))
    if service == "groq":
        return test_ai("groq", v.get("GROQ_API_KEY", ""))
    if service == "gemini":
        return test_ai("gemini", v.get("GEMINI_API_KEY", ""))
    if service == "apib":
        return test_apib(v.get("API_BASKETBALL_KEY", ""))
    if service == "mail":
        return test_mail(v.get("MAIL_HOST", ""), v.get("MAIL_USER", ""), v.get("MAIL_PASS", ""))
    if service == "weather":
        return test_weather(v.get("WEATHER_LAT", ""), v.get("WEATHER_LON", ""), v.get("WEATHER_CITY", ""))
    return False, "Άγνωστη υπηρεσία."


# --- κοινά αντικείμενα ---
spotify = Spotify()
google = GoogleCalendar()
ai = FreeAI()
sports = SportsFeed()
