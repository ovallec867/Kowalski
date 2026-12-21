"""Isla de escritorio. Recibe el estado del reproductor por stdin y emite solo controles."""
import json
import math
import os
import queue
import sys
import threading
import time
import tkinter as tk
from tkinter import font

STATUS = {"loading": "Cargando…", "playing": "Reproduciendo", "paused": "En pausa",
          "ended": "Finalizado", "blocked": "Pulsa reproducir", "error": "Revisa YouTube",
          "waiting": "En espera", "idle": "Isla dinámica", "listening": "Escuchando…",
          "working": "Buscando…", "authorize": "Autoriza la voz en Mark", "retry": "Inténtalo desde Mark"}
HELP = {"back": "Retroceder 10 segundos", "forward": "Avanzar 10 segundos",
        "close": "Cerrar la isla", "size": "Compactar", "place": "Mover arriba", "mic": "Pedir música por voz"}
BG = "#111118"
EDGE = "#756693"
KEY = "#010203"


def clock(value):
    minutes, seconds = divmod(int(value), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02}:{seconds:02}" if hours else f"{minutes}:{seconds:02}"


def seconds(value):
    return value if type(value) in (int, float) and 0 <= value < 10**9 else 0


def read_messages(inbox):
    # El descriptor privado permite salir aunque el servidor siga manteniendo abierto stdin.
    try:
        with os.fdopen(os.dup(sys.stdin.fileno()), "rb") as stream:
            while raw := stream.readline(16385):
                if len(raw) > 16384:
                    break
                try:
                    message = json.loads(raw)
                except (ValueError, RecursionError):
                    continue
                if isinstance(message, dict):
                    if message.get("close") is True:
                        break
                    inbox.put(message)
    finally:
        inbox.put(None)


def shape_x11(root, width, height):
    """Recorta el marco de Tk con Shape cuando la extensión de X11 está disponible."""
    import ctypes as c
    try:
        x = c.CDLL("libX11.so.6")
        ext = c.CDLL("libXext.so.6")
    except OSError:
        return
    x.XOpenDisplay.restype = c.c_void_p
    display = c.c_void_p(x.XOpenDisplay(None))
    if not display:
        return
    try:
        first, error = c.c_int(), c.c_int()
        if not ext.XShapeQueryExtension(display, c.byref(first), c.byref(error)):
            return
        # En Tk/X11 la ventana sin decoración tiene un marco propio bajo la raíz.
        screen, parent, children, count = c.c_ulong(), c.c_ulong(), c.c_void_p(), c.c_uint()
        xid = c.c_ulong(root.winfo_id())
        if not x.XQueryTree(display, xid, c.byref(screen), c.byref(parent),
                            c.byref(children), c.byref(count)):
            return
        if children:
            x.XFree(children)
        if not parent.value or not screen.value:
            return
        frame = parent if parent.value != screen.value else xid
        radius = height / 2
        rows = (c.c_short * 4 * height)()
        for y in range(height):
            inset = round(radius - math.sqrt(radius**2 - (y + .5 - radius)**2))
            rows[y][:] = (inset, y, width - 2 * inset, 1)
        ext.XShapeCombineRectangles(display, frame, 0, 0, 0, rows, height, 0, 3)
    finally:
        x.XCloseDisplay(display)


class Island:
    def __init__(self, root):
        self.root = root
        root.withdraw()
        root.title("Mark · Isla dinámica")
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        self.platform = root.tk.call("tk", "windowingsystem")
        background = BG
        if self.platform == "win32":
            root.attributes("-transparentcolor", KEY)
            background = KEY
        elif self.platform == "aqua":
            try:
                root.attributes("-transparent", True)
                root.configure(bg="systemTransparent")
                background = "systemTransparent"
            except tk.TclError:
                pass
        self.canvas = tk.Canvas(root, borderwidth=0, highlightthickness=0, bg=background)
        self.canvas.pack(fill="both", expand=True)
        self.scale = min(2, max(1, round(float(root.tk.call("tk", "scaling")) * 3) / 4))
        faces = set(font.families())
        face = next((s for s in ("Inter", "Segoe UI", "Helvetica Neue", "Noto Sans", "DejaVu Sans")
                     if s in faces), "Helvetica")
        self.heading = font.Font(family=face, size=-round(14*self.scale), weight="bold")
        self.caption = font.Font(family=face, size=-round(12*self.scale))
        self.number = font.Font(family=face, size=-round(9*self.scale), weight="bold")
        self.title, self.state = "Mark · YouTube", "waiting"
        self.time = self.duration = 0
        self.drag = self.pressed = self.hover = None
        self.small = self.top = self.mic = False
        self.inbox = queue.Queue(maxsize=2)
        self.canvas.bind("<Motion>", self.motion)
        self.canvas.bind("<Leave>", lambda e: self.highlight(None))
        self.canvas.bind("<ButtonPress-1>", self.press)
        self.canvas.bind("<B1-Motion>", self.move)
        self.canvas.bind("<ButtonRelease-1>", self.release)
        for key, name in (("Escape", "close"), ("space", "toggle"), ("Left", "back"), ("Right", "forward")):
            root.bind("<" + key + ">", lambda e, key=name: self.activate(key))
        root.protocol("WM_DELETE_WINDOW", lambda: self.activate("close"))
        self.resize()
        self.emit("ready")
        threading.Thread(target=read_messages, args=(self.inbox,), daemon=True).start()
        root.after(20, self.tick)

    def resize(self):
        room = int((self.root.winfo_screenwidth() - 12) / self.scale)
        if room < 440:
            self.small = True
        self.width = min(room, 310 if self.small else 532)
        self.height = 58 if self.small else 82
        self.w, self.h = round(self.width*self.scale), round(self.height*self.scale)
        self.canvas.configure(width=self.w, height=self.h)
        self.root.geometry(f"{self.w}x{self.h}")
        self.position()
        self.root.deiconify()
        self.root.update_idletasks()
        if self.platform == "x11":
            shape_x11(self.root, self.w, self.h)
        self.draw()

    def position(self, x=None, y=None):
        sw = self.root.winfo_screenwidth() - self.w
        sh = self.root.winfo_screenheight() - self.h
        if x is None:
            x, y = sw // 2, round(34*self.scale) if self.top else sh // 2
        self.root.geometry(f"+{max(0, min(x, sw))}+{max(0, min(y, sh))}")

    def emit(self, name):
        print(json.dumps({"event": name}), flush=True)

    def tick(self):
        while True:
            try:
                state = self.inbox.get_nowait()
            except queue.Empty:
                break
            if state is None:
                self.root.destroy()
                return
            title, status = state.get("title"), state.get("state")
            if not isinstance(title, str) or not isinstance(status, str) or status not in STATUS:
                continue
            self.title = " ".join(title.replace("\0", "").split())[:500] or "Mark · YouTube"
            self.time, self.duration = seconds(state.get("time")), seconds(state.get("duration"))
            self.state = status
            self.mic = state.get("mic") is True
            self.draw()
        if (self.state == "playing" and not self.mic) or self.state == "listening":
            self.wave()
        self.root.after(70, self.tick)

    def activate(self, name):
        self.hover = None
        if name == "size":
            self.small = not self.small
            self.resize()
        elif name == "place":
            self.top = not self.top
            self.position()
            self.draw()
        elif name == "close":
            self.emit("close")
            self.root.destroy()
        elif name in ("back", "forward", "toggle", "mic") and name in self.controls:
            self.emit(name)

    def hit(self, event):
        x, y = event.x/self.scale, event.y/self.scale - self.height/2
        for key, center in self.controls.items():
            if math.hypot(x-center, y) < (20 if key == "toggle" else 15):
                return key
        return None

    def press(self, event):
        self.pressed = self.hit(event)
        if not self.pressed:
            self.drag = event.x, event.y

    def move(self, event):
        if self.drag:
            self.top = False
            self.position(event.x_root-self.drag[0], event.y_root-self.drag[1])

    def release(self, event):
        self.drag = None
        name, self.pressed = self.pressed, None
        if name and name == self.hit(event):
            self.activate(name)

    def motion(self, event):
        self.highlight(self.hit(event))

    def highlight(self, name):
        if name != self.hover:
            self.hover = name
            self.canvas.configure(cursor="hand2" if name else "fleur")
            self.draw()

    def fit(self, text, face, space):
        limit = round(space*self.scale)
        if face.measure(text) <= limit:
            return text
        lo, hi = 0, len(text)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if face.measure(text[:mid] + "…") > limit:
                hi = mid-1
            else:
                lo = mid
        return text[:lo].rstrip() + "…"

    def wave(self):
        phase = time.monotonic()*6 if self.state in ("playing", "listening") else 0
        for i, height in enumerate((7, 14, 22, 14, 7)):
            factor = .9 + .4*math.sin(phase+i*1.7) if phase else .8
            half = height*factor*(.36 if self.small else .5)
            x, y = self.orb+(i-2)*(4 if self.small else 5), self.height/2
            self.canvas.coords(f"bar{i}", x*self.scale, (y-half)*self.scale,
                               x*self.scale, (y+half)*self.scale)

    def draw(self):
        c = self.canvas
        c.delete("all")
        w, h = self.width, self.height
        y = h/2
        self.orb = 32 if self.small else 45
        for inset, color in ((0, EDGE), (1, BG)):
            c.create_line(y, y, w-y, y, width=(h-2*inset)*self.scale, fill=color, capstyle="round")
        radius = 19 if self.small else 26
        for i, color in enumerate(("#26213e", "#56449a", "#7352d8", "#8868f3")):
            r = radius - i
            c.create_oval(self.orb-r, y-r, self.orb+r, y+r, fill=color, outline="")
        if not self.mic or self.state == "listening":
            for index in range(5):
                c.create_line(0, 0, 0, 1, fill="#ffffff", width=3*self.scale,
                              capstyle="round", tags=f"bar{index}")
        x = 61 if self.small else 83
        idle = self.state in ("idle", "listening", "working", "authorize", "retry")
        space = w - x - ((88 if self.small else 120) if idle else (130 if self.small else 239))
        c.create_text(x, 18 if self.small else 23, text=self.fit(self.title, self.heading, space),
                      fill="#f5f4ff", font=self.heading, anchor="w")
        status = STATUS[self.state]
        if self.state == "idle" and self.mic:
            status = "Pulsa el micrófono para pedir música"
        if self.duration:
            status += "  ·  " + clock(self.time)
            if not self.small:
                status += " / " + clock(self.duration)
        if self.hover and self.state not in ("authorize", "listening", "working", "retry"):
            tips = dict(HELP, toggle="Pausar" if self.state == "playing" else "Reproducir")
            if self.small:
                tips["size"] = "Ampliar"
            if self.top:
                tips["place"] = "Centrar en pantalla"
            status = tips[self.hover]
        c.create_text(x, 35 if self.small else 44, text=self.fit(status, self.caption, space),
                      fill="#c6bee3" if not self.hover else "#b3a1ff", font=self.caption, anchor="w")
        bottom = 48 if self.small else 62
        if not idle:
            c.create_line(x, bottom, x+space, bottom, width=3*self.scale,
                          fill="#353344", capstyle="round")
        if not idle and self.duration and self.time:
            fraction = min(self.time/self.duration, 1)
            c.create_line(x, bottom, x+space*fraction, bottom, width=3*self.scale,
                          fill="#a58aff", capstyle="round")
        if self.small:
            self.controls = {"toggle": w-102, "size": w-61, "close": w-30}
        else:
            self.controls = {"back": w-215, "toggle": w-175, "forward": w-135,
                             "size": w-90, "place": w-59, "close": w-28}
            c.create_line(w-112, y-10, w-112, y+10, fill="#343044")
        if idle:
            for key in ("back", "toggle", "forward"):
                self.controls.pop(key, None)
        if self.mic:
            self.controls["mic"] = self.orb
        for name, center in self.controls.items():
            self.button(name, center, y)
        c.scale("all", 0, 0, self.scale, self.scale)
        if not self.mic or self.state == "listening":
            self.wave()

    def button(self, name, x, y):
        c, active = self.canvas, name == self.hover
        ink = "#ffffff" if active else "#c4c1d8"

        def stroke(*points):
            c.create_line(*points, width=1.6*self.scale, fill=ink, capstyle="round", joinstyle="round")

        if name == "mic":
            if self.state != "listening":
                ink = "#ffffff"
                c.create_line(x, y-7, x, y+1, width=7*self.scale, fill=ink, capstyle="round")
                c.create_arc(x-7, y-6, x+7, y+8, start=180, extent=180, outline=ink,
                             width=1.6*self.scale, style="arc")
                stroke(x, y+8, x, y+11)
            return
        if name == "toggle":
            r = 17 if self.small else 19
            c.create_oval(x-r, y-r, x+r, y+r, fill="#f3efff" if active else "#cebfff", outline="")
            if self.state == "playing":
                for pos in (x-3, x+3):
                    c.create_line(pos, y-5, pos, y+5, fill=BG, width=3.5*self.scale, capstyle="round")
            else:
                c.create_polygon(x-4, y-7, x+7, y, x-4, y+7, fill=BG)
            return
        if active:
            c.create_oval(x-14, y-14, x+14, y+14, fill="#39263b" if name == "close" else "#302d43", outline="")
        if name in ("back", "forward"):
            sign = -1 if name == "back" else 1
            c.create_arc(x-9, y-9, x+9, y+9, start=135 if sign == 1 else 45, extent=315*sign,
                         outline=ink, width=1.5*self.scale, style="arc")
            stroke(x-3*sign, y-12, x, y-9, x-3*sign, y-6)
            c.create_text(x, y+.5, text="10", fill=ink, font=self.number)
        elif name == "size":
            sign = 1 if self.small else -1
            for direction in (-1, 1):
                dy = direction*sign
                stroke(x-5, y+4*direction-2*dy, x, y+4*direction+2*dy, x+5, y+4*direction-2*dy)
        elif name == "place":
            sign = 1 if self.top else -1
            stroke(x-6, y+7*sign, x+6, y+7*sign)
            stroke(x, y-7*sign, x, y+3*sign)
            stroke(x-4, y-sign, x, y+3*sign, x+4, y-sign)
        elif name == "close":
            stroke(x-4, y-4, x+4, y+4)
            stroke(x-4, y+4, x+4, y-4)


def main():
    try:
        root = tk.Tk()
        root.report_callback_exception = lambda *_: root.destroy()
        Island(root)
        root.mainloop()
    except (tk.TclError, OSError):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
