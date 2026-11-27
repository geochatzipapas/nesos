# Dynamic Island <-> micro:bit  (MicroPython, micro:bit v1 και v2)
# Φόρτωσέ το στο micro:bit από https://python.microbit.org  (Open -> main.py -> Send to micro:bit)
#
# Το micro:bit ΣΤΕΛΝΕΙ προς τον υπολογιστή (γραμμές κειμένου):
#   BTN:A  BTN:B  BTN:AB   κουμπιά        SHAKE  ανακίνηση      LOGO  άγγιγμα λογότυπου (μόνο v2)
#   TEMP:23  θερμοκρασία (κάθε 30")       HELLO:v1/v2 κατά την εκκίνηση          PONG:v2
# και ΔΕΧΕΤΑΙ εντολές:
#   MSG:κείμενο   κείμενο που κυλά        ICON:HEART   ενσωματωμένη εικόνα (HEART, HAPPY, SAD, YES, NO, SKULL,
#   VOL:0-100     κάθετη μπάρα (ένταση)   BAR:0-100    οριζόντια μπάρα (μπαταρία/φωτεινότητα)   GHOST, DUCK, ...)
#   NUM:n         αριθμός                 MIC:1 / MIC:0  αναβοσβήνει το κεντρικό LED όταν χρησιμοποιείται μικρόφωνο/κάμερα
#   BEEP          ήχος (v2, ή buzzer στο pin 0)           CLR  καθαρισμός           PING  απάντηση PONG
from microbit import *
import music

V2 = False
try:
    import microbit as _m
    V2 = hasattr(_m, "speaker")
except Exception:
    pass

uart.init(baudrate=115200)
buf = b""
hold_until = 0
mic = False
logo = False
shown = False
last_t = -30000


def say(s):
    uart.write(s + "\n")


def hold(ms):
    global hold_until, shown
    hold_until = running_time() + ms
    shown = True


def msg(t):
    display.scroll(t, delay=110, wait=False)
    hold(len(t) * 6 * 110 + 700)


def bar(p, vertical):
    p = max(0, min(100, p))
    n = (p * 5 + 99) // 100
    display.clear()
    for i in range(n):
        for j in range(5):
            if vertical:
                display.set_pixel(j, 4 - i, 9)
            else:
                display.set_pixel(i, j, 9)
    hold(1800)


def handle(line):
    global mic
    c, _, a = line.partition(":")
    c = c.strip().upper()
    a = a.strip()
    try:
        if c == "MSG":
            msg(a)
        elif c == "ICON":
            im = getattr(Image, a.upper(), None)
            if im:
                display.show(im)
                hold(2500)
        elif c == "VOL":
            bar(int(a), True)
        elif c == "BAR" or c == "BAT":
            bar(int(a), False)
        elif c == "NUM":
            if len(a) == 1:
                display.show(a)
                hold(2000)
            else:
                msg(a)
        elif c == "MIC":
            mic = (a == "1")
        elif c == "BEEP":
            music.play(music.POWER_UP, wait=False)
        elif c == "CLR":
            display.clear()
            hold(0)
        elif c == "PING":
            say("PONG:" + ("v2" if V2 else "v1"))
    except Exception:
        pass


say("HELLO:" + ("v2" if V2 else "v1"))
display.show(Image.YES)
hold(1200)

while True:
    now = running_time()
    if uart.any():
        data = uart.read()
        if data:
            buf += data
            if len(buf) > 300:
                buf = buf[-300:]
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            try:
                handle(str(line, "utf-8"))
            except Exception:
                pass
    a = button_a.was_pressed()
    b = button_b.was_pressed()
    if a and b:
        say("BTN:AB")
    elif a:
        say("BTN:A")
    elif b:
        say("BTN:B")
    if accelerometer.was_gesture("shake"):
        say("SHAKE")
    if V2:
        t = pin_logo.is_touched()
        if t and not logo:
            say("LOGO")
        logo = t
    if now - last_t > 30000:
        say("TEMP:%d" % temperature())
        last_t = now
    if now > hold_until:
        if shown:
            display.clear()
            shown = False
        if mic:
            display.set_pixel(2, 2, 9 if (now // 500) % 2 else 2)
        elif not shown:
            display.set_pixel(2, 2, 0)
    sleep(40)
