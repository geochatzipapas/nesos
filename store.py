"""
store.py — τοπικές ρυθμίσεις του Dynamic Island (χωρίς κλειδιά API).

Αποθηκεύονται στο ~/.dynamic_island.json:
  modules : {id: True/False}     ποιες ενότητες χρησιμοποιείς
  follow  : {διοργάνωση: [ομάδες]} ποιες ομάδες ακολουθείς σε κάθε διοργάνωση
  theme, theme_auto, theme_anim, wp_*, worldclock, ...
"""
import json, threading
from pathlib import Path

SETTINGS_FILE = Path.home() / ".dynamic_island.json"
NOTES_FILE = Path.home() / ".dynamic_island_notes.txt"
_lock = threading.RLock()

# ------------------------- ΕΝΟΤΗΤΕΣ (modules) -------------------------
# id, εικονίδιο, τίτλος, περιγραφή, ενεργή από την αρχή, ομάδα
MODULES = [
    # --- σελίδες
    dict(id="weather", icon="🌤️", title="Καιρός", desc="Σελίδα 5 ημερών + αλλαγές καιρού, αέρας/UV, ανατολή/δύση", on=True, group="Σελίδες"),
    dict(id="calendar", icon="📅", title="Ημερολόγιο (Google)", desc="Επόμενα events και υπενθυμίσεις", on=True, group="Σελίδες"),
    dict(id="sports", icon="⚽", title="Σκορ", desc="Αγώνες και ειδοποιήσεις για τις ομάδες σου", on=True, group="Σελίδες"),
    dict(id="ai", icon="🤖", title="AI", desc="Ερωτήσεις σε δωρεάν AI (Groq / Gemini)", on=True, group="Σελίδες"),
    dict(id="system", icon="💻", title="Σύστημα", desc="Μπαταρία, Wi-Fi, ένταση, φωτεινότητα, CPU/RAM/δίσκος/δίκτυο", on=True, group="Σελίδες"),
    dict(id="clipboard", icon="📋", title="Ιστορικό clipboard", desc="Τα 5 τελευταία αντίγραφα (μόνο στη μνήμη)", on=True, group="Σελίδες"),
    dict(id="notes", icon="📝", title="Γρήγορες σημειώσεις", desc="Σημειώσεις αποθηκευμένες τοπικά", on=True, group="Σελίδες"),
    dict(id="worldclock", icon="🕒", title="Παγκόσμιο ρολόι", desc="Ώρα σε πόλεις της επιλογής σου", on=True, group="Σελίδες"),
    # --- στην Αρχική
    dict(id="music", icon="🎵", title="Μουσική", desc="Εξώφυλλο, έλεγχος, Spotify", on=True, group="Αρχική"),
    dict(id="files", icon="📄", title="Τελευταία αρχεία", desc="Τα 5 πιο πρόσφατα αρχεία", on=True, group="Αρχική"),
    dict(id="equalizer", icon="📊", title="Equalizer στο pill", desc="Κινούμενες μπάρες όταν παίζει μουσική", on=True, group="Αρχική"),
    # --- ειδοποιήσεις / υπηρεσίες παρασκηνίου
    dict(id="mail", icon="✉️", title="Νέα mail", desc="Ειδοποίηση για εισερχόμενα (IMAP, μόνο ανάγνωση)", on=True, group="Ειδοποιήσεις"),
    dict(id="mail_ai", icon="✨", title="AI σύνοψη mail (προαιρετικό)",
         desc="Μία γραμμή περίληψη του mail. ΠΡΟΣΟΧΗ: το περιεχόμενο του mail στέλνεται στον πάροχο AI (Groq/Gemini)", on=False, group="Ειδοποιήσεις"),
    dict(id="devices", icon="🔌", title="Συσκευές", desc="USB, Bluetooth, Wi-Fi + μπαταρία Bluetooth", on=True, group="Ειδοποιήσεις"),
    dict(id="battery", icon="🔋", title="Μπαταρία", desc="Φόρτιση / χαμηλή μπαταρία", on=True, group="Ειδοποιήσεις"),
    dict(id="locks", icon="⇪", title="Caps / Num Lock", desc="Ένδειξη όταν αλλάζουν", on=True, group="Ειδοποιήσεις"),
    dict(id="privacy", icon="🎙️", title="Μικρόφωνο / κάμερα σε χρήση", desc="Ένδειξη όταν κάποια εφαρμογή τα χρησιμοποιεί (Windows)", on=True, group="Ειδοποιήσεις"),
    dict(id="downloads", icon="⬇️", title="Ολοκλήρωση λήψης", desc="Ειδοποίηση όταν τελειώνει μια λήψη στο φάκελο Λήψεις", on=True, group="Ειδοποιήσεις"),
    dict(id="alerts", icon="🌡️", title="Συναγερμοί συστήματος", desc="Γεμάτος δίσκος, υψηλή CPU/RAM, υψηλή θερμοκρασία", on=True, group="Ειδοποιήσεις"),
    dict(id="volume", icon="🔊", title="Ένδειξη έντασης / φωτεινότητας", desc="Μπάρα όταν αλλάζει η ένταση ή η φωτεινότητα", on=True, group="Ειδοποιήσεις"),
    # --- άλλα
    dict(id="microbit", icon="🔌", title="micro:bit (USB)",
         desc="Κουμπιά micro:bit = έλεγχος μουσικής/wallpaper· οι ειδοποιήσεις εμφανίζονται στα LED (χρειάζεται pyserial και το microbit/main.py)",
         on=False, group="Άλλα"),
    dict(id="wallpaper", icon="🖼️", title="Wallpaper", desc="Εναλλαγή wallpaper (φάκελος εικόνων ή Wallpaper Engine)", on=True, group="Άλλα"),
]
MODULE_IDS = [m["id"] for m in MODULES]
PAGE_MODULES = ("weather", "calendar", "sports", "ai", "system", "clipboard", "notes", "worldclock")


def load_settings():
    with _lock:
        try:
            d = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            return d if isinstance(d, dict) else {}
        except Exception:
            return {}


def save_settings(**kw):
    with _lock:
        d = load_settings()
        d.update(kw)
        try:
            SETTINGS_FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        except Exception as e:
            print("settings error:", e)
    _cache.clear()


_cache = {}


def modules_state():
    """{id: bool} με τις προεπιλογές για ό,τι δεν έχει ρυθμιστεί."""
    if "m" not in _cache:
        saved = load_settings().get("modules") or {}
        _cache["m"] = {m["id"]: bool(saved.get(m["id"], m["on"])) for m in MODULES}
    return _cache["m"]


def module_on(mid):
    return modules_state().get(mid, True)


def set_modules(state):
    save_settings(modules={k: bool(v) for k, v in state.items() if k in MODULE_IDS})


# ------------------------- ΟΜΑΔΕΣ ΑΝΑ ΔΙΟΡΓΑΝΩΣΗ -------------------------
DEFAULT_FOLLOW = {
    "epl": ["Arsenal"], "fac": ["Arsenal"], "efl": ["Arsenal"],
    "gsl": ["Olympiacos"],
    "ucl": ["Arsenal", "Olympiacos"], "uel": ["Arsenal", "Olympiacos"], "uecl": ["Olympiacos"],
    "el": ["Olympiacos Piraeus"], "ec": ["London Lions"], "gbl": ["Olympiacos"],
}


def get_follow():
    """{διοργάνωση: [ονόματα ομάδων]} — την πρώτη φορά παίρνει τις προεπιλογές."""
    f = load_settings().get("follow")
    if not isinstance(f, dict):
        f = {k: list(v) for k, v in DEFAULT_FOLLOW.items()}
    return {k: [str(x) for x in v] for k, v in f.items() if isinstance(v, list)}


def set_follow(follow):
    save_settings(follow={k: list(dict.fromkeys(v)) for k, v in follow.items() if v})
