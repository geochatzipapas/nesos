"""
microbit_link.py — σύνδεση του Dynamic Island με micro:bit μέσω USB (σειριακή θύρα, πακέτο pyserial).
Το πρόγραμμα του micro:bit είναι το microbit/main.py. Η σύνδεση βρίσκεται αυτόματα και ξαναγίνεται αν βγάλεις το καλώδιο.
"""
import re, time, threading, unicodedata

_GR = {"α": "a", "β": "v", "γ": "g", "δ": "d", "ε": "e", "ζ": "z", "η": "i", "θ": "th", "ι": "i", "κ": "k",
       "λ": "l", "μ": "m", "ν": "n", "ξ": "x", "ο": "o", "π": "p", "ρ": "r", "σ": "s", "ς": "s", "τ": "t",
       "υ": "y", "φ": "f", "χ": "ch", "ψ": "ps", "ω": "o"}


def to_ascii(text, limit=70):
    """Τα LED του micro:bit δείχνουν μόνο ASCII: ελληνικά → λατινικά (greeklish), emoji/ειδικοί χαρακτήρες αφαιρούνται."""
    text = unicodedata.normalize("NFD", str(text))
    text = "".join(c for c in text if not unicodedata.combining(c))
    out = []
    for ch in text:
        low = ch.lower()
        if low in _GR:
            m = _GR[low]
            out.append(m.capitalize() if ch != low else m)
        elif 32 <= ord(ch) < 127:
            out.append(ch)
        elif ch in "\n\t":
            out.append(" ")
    return re.sub(r"\s+", " ", "".join(out)).strip()[:limit]


def parse_line(line):
    """'BTN:A' → ('BTN', 'A'). Άκυρες γραμμές → None."""
    line = (line or "").strip()
    if not line or not re.match(r"^[A-Z]{3,6}(:.*)?$", line):
        return None
    cmd, _, arg = line.partition(":")
    return cmd, arg


class MicroBitLink:
    VID, PID = 0x0D28, 0x0204            # micro:bit (DAPLink)

    def __init__(self, on_line, enabled=lambda: True):
        self.on_line, self.enabled = on_line, enabled
        self.ser, self.lock, self.warned = None, threading.Lock(), False

    @property
    def connected(self):
        return self.ser is not None

    def find_port(self):
        from serial.tools import list_ports
        for p in list_ports.comports():
            if (p.vid == self.VID and p.pid == self.PID) or "micro:bit" in (p.description or "").lower():
                return p.device
        return None

    def send(self, cmd):
        """Στέλνει μία εντολή (ήδη σε ASCII). Επιστρέφει True αν γράφτηκε."""
        with self.lock:
            if not self.ser:
                return False
            try:
                self.ser.write((cmd[:100] + "\n").encode("ascii", "replace"))
                return True
            except Exception:
                self._close()
                return False

    def _close(self):
        try:
            if self.ser:
                self.ser.close()
        except Exception:
            pass
        self.ser = None
        self.on_line("STATUS:0")

    def run(self):
        try:
            import serial
        except ImportError:
            print("ℹ️ micro:bit: λείπει το πακέτο pyserial (pip install pyserial)")
            return
        while True:
            if not self.enabled():
                if self.ser:
                    with self.lock:
                        self._close()
                time.sleep(3)
                continue
            if not self.ser:
                try:
                    port = self.find_port()
                    if port:
                        s = serial.Serial(port, 115200, timeout=0.3, write_timeout=1)
                        with self.lock:
                            self.ser = s
                        self.on_line("STATUS:1")
                        self.send("PING")
                    else:
                        time.sleep(3)
                        continue
                except Exception as e:
                    if not self.warned:
                        print("micro:bit:", e)
                        self.warned = True
                    time.sleep(4)
                    continue
            try:
                raw = self.ser.readline()
            except Exception:
                with self.lock:
                    self._close()
                time.sleep(2)
                continue
            if raw:
                parsed = parse_line(raw.decode("utf-8", "ignore"))
                if parsed:
                    self.on_line(parsed[0] + (":" + parsed[1] if parsed[1] != "" else ""))
