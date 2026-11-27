"""
wallpapers.py — βιβλιοθήκη wallpaper για το Dynamic Island (χωρίς Qt).

Πηγές:
  • φάκελος εικόνων  <Εικόνες>/wallpaper  (jpg, png, bmp) — Windows και macOS
  • Wallpaper Engine (Steam, Windows): διαβάζει τα wallpapers του Workshop και τα δικά σου και τα εφαρμόζει
    με την επίσημη γραμμή εντολών του  (wallpaper64.exe -control openWallpaper -file …\\project.json).
    Το Wallpaper Engine πρέπει να είναι εγκατεστημένο· αν δεν τρέχει, ξεκινάει αυτόματα.
"""
import os, re, json, time, ctypes, platform, subprocess
from pathlib import Path
from dataclasses import dataclass

OS = platform.system()
WE_APP_ID = "431960"
IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp"}
PREVIEW_NAMES = ("preview.gif", "preview.jpg", "preview.png", "preview.jpeg")


@dataclass
class Item:
    key: str              # μοναδικό αναγνωριστικό (διαδρομή αρχείου / project.json)
    title: str
    path: str             # το αρχείο που εφαρμόζεται
    preview: str          # εικόνα προεπισκόπησης ή ""
    kind: str             # image | scene | video | web | application
    source: str           # folder | we


def pictures_wallpaper_dir():
    for name in ("Pictures", "Εικόνες", "Images"):
        p = Path.home() / name
        if p.exists():
            return p / "wallpaper"
    return Path.home() / "Pictures" / "wallpaper"


# ------------------------------ φάκελος εικόνων ------------------------------
def scan_folder(folder):
    try:
        files = sorted(p for p in Path(folder).iterdir() if p.suffix.lower() in IMG_EXT)
    except Exception:
        return []
    return [Item(str(p), p.stem, str(p), str(p), "image", "folder") for p in files]


# --------------------------- Wallpaper Engine (Steam) ---------------------------
def _steam_libraries():
    """Φάκελοι βιβλιοθήκης του Steam (Windows)."""
    roots = []
    if OS == "Windows":
        try:
            import winreg
            for hive, sub in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"),
                              (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam")):
                try:
                    with winreg.OpenKey(hive, sub) as k:
                        for name in ("SteamPath", "InstallPath"):
                            try:
                                roots.append(Path(winreg.QueryValueEx(k, name)[0]))
                            except OSError:
                                pass
                except OSError:
                    pass
        except Exception:
            pass
        for env in ("ProgramFiles(x86)", "ProgramFiles"):
            if os.environ.get(env):
                roots.append(Path(os.environ[env]) / "Steam")
    libs = []
    for r in roots:
        if r not in libs and r.exists():
            libs.append(r)
        vdf = r / "steamapps" / "libraryfolders.vdf"
        try:
            for m in re.finditer(r'"path"\s+"([^"]+)"', vdf.read_text("utf-8", "ignore")):
                lib = Path(m.group(1).replace("\\\\", "\\"))
                if lib not in libs and lib.exists():
                    libs.append(lib)
        except OSError:
            pass
    return libs


def find_we(custom_dir=None):
    """{'dir': εγκατάσταση, 'exe': wallpaper64.exe, 'libs': [...]} ή None."""
    cands = []
    for c in (custom_dir, os.getenv("WALLPAPER_ENGINE_DIR")):
        if c:
            cands.append(Path(c))
    libs = _steam_libraries()
    cands += [lib / "steamapps" / "common" / "wallpaper_engine" for lib in libs]
    for d in cands:
        for exe in ("wallpaper64.exe", "wallpaper32.exe"):
            if (d / exe).exists():
                return {"dir": d, "exe": d / exe, "libs": libs}
    return None


def _read_json(p):
    try:
        return json.loads(Path(p).read_text("utf-8-sig", "ignore"))
    except Exception:
        return None


def _project_item(project_json, base):
    js = _read_json(project_json)
    if not isinstance(js, dict):
        return None
    folder = Path(project_json).parent
    prev = ""
    p = js.get("preview")
    if p and (folder / p).exists():
        prev = str(folder / p)
    else:
        for n in PREVIEW_NAMES:
            if (folder / n).exists():
                prev = str(folder / n)
                break
    kind = str(js.get("type") or "").lower() or "scene"
    if kind == "preset":
        return None
    return Item(str(project_json), str(js.get("title") or folder.name), str(project_json), prev, kind, "we")


def scan_we(info):
    """Όλα τα wallpapers του Wallpaper Engine (Workshop + δικά σου + προεπιλεγμένα)."""
    if not info:
        return []
    dirs = [lib / "steamapps" / "workshop" / "content" / WE_APP_ID for lib in info["libs"]]
    dirs += [info["dir"] / "projects" / "myprojects", info["dir"] / "projects" / "defaultprojects"]
    items, seen = [], set()
    for d in dirs:
        try:
            subs = sorted(x for x in d.iterdir() if x.is_dir())
        except OSError:
            continue
        for sub in subs:
            pj = sub / "project.json"
            if pj.exists() and str(pj) not in seen:
                seen.add(str(pj))
                it = _project_item(pj, d)
                if it:
                    items.append(it)
    return sorted(items, key=lambda i: i.title.lower())


def library(folder, custom_we_dir=None):
    """(items, we_info) — πρώτα το Wallpaper Engine, μετά ο φάκελος εικόνων."""
    info = find_we(custom_we_dir) if OS == "Windows" else None
    return scan_we(info) + scan_folder(folder), info


# --------------------------------- εφαρμογή ---------------------------------
def _we_cmd(info, *args):
    r = subprocess.run([str(info["exe"]), "-control", *args], capture_output=True, timeout=15,
                       creationflags=0x08000000)
    return r.returncode == 0


def we_running():
    try:
        import psutil
        return any((p.info["name"] or "").lower() in ("wallpaper64.exe", "wallpaper32.exe")
                   for p in psutil.process_iter(["name"]))
    except Exception:
        return True


def ensure_we_running(info):
    if we_running():
        return True
    try:
        subprocess.Popen([str(info["exe"])], creationflags=0x08000000)
        for _ in range(20):
            time.sleep(0.5)
            if we_running():
                time.sleep(2.5)
                return True
    except Exception:
        pass
    return False


def set_image(path):
    try:
        if OS == "Windows":
            return bool(ctypes.windll.user32.SystemParametersInfoW(20, 0, str(path), 3))
        if OS == "Darwin":
            p = str(path).replace("\\", "\\\\").replace('"', '\\"')
            subprocess.run(["osascript", "-e",
                            f'tell application "System Events" to tell every desktop to set picture to "{p}"'],
                           timeout=10, check=True)
            return True
    except Exception as e:
        print("wallpaper error:", e)
    return False


def apply_item(item, we_info=None, custom_we_dir=None):
    """Εφαρμόζει ένα wallpaper. Επιστρέφει (ok, μήνυμα)."""
    if item.source == "we":
        info = we_info or find_we(custom_we_dir)
        if not info:
            return False, "Δεν βρέθηκε το Wallpaper Engine"
        try:
            ensure_we_running(info)
            if _we_cmd(info, "openWallpaper", "-file", item.path):
                return True, item.title
            return False, "Το Wallpaper Engine δεν δέχτηκε την εντολή"
        except Exception as e:
            return False, str(e)
    return (set_image(item.path), item.title)


def pick_next(items, index, shuffle, rnd=None):
    """Δείκτης του επόμενου στοιχείου (χωρίς επανάληψη του ίδιου όταν υπάρχουν >1)."""
    import random
    rnd = rnd or random
    n = len(items)
    if n == 0:
        return -1
    if n == 1:
        return 0
    if shuffle:
        return rnd.choice([i for i in range(n) if i != index])
    return (index + 1) % n
