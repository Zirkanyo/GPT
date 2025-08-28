# -*- coding: utf-8 -*-
import os, sys, json, math, random, threading, time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser

# Intentar cargar Pixelify Sans en Windows sin instalarla globalmente
FONT_NAME = "Pixelify Sans"
FALLBACK_FONT = "Segoe UI"

CONFIG_FILE = "config.json"
FONTS_DIR = os.path.join(os.path.dirname(__file__), "fonts")
FONT_FILE = os.path.join(FONTS_DIR, "PixelifySans-Regular.ttf")

def ensure_font_available():
    os.makedirs(FONTS_DIR, exist_ok=True)
    if os.path.exists(FONT_FILE):
        try:
            if sys.platform.startswith("win"):
                import ctypes
                FR_PRIVATE  = 0x10
                FR_NOT_ENUM = 0x20
                ctypes.windll.gdi32.AddFontResourceExW(FONT_FILE, FR_PRIVATE, 0)
            return True
        except Exception:
            return False

    # Descargar de Google si es posible
    try:
        import requests, zipfile, io
        url = "https://fonts.google.com/download?family=Pixelify%20Sans"
        r = requests.get(url, timeout=15)
        if r.status_code == 200:
            z = zipfile.ZipFile(io.BytesIO(r.content))
            # Buscar el Regular
            target = None
            for name in z.namelist():
                if "PixelifySans-Regular.ttf" in name:
                    target = name; break
                if name.lower().endswith("pixelifysans-regular.ttf"):
                    target = name; break
            if target:
                with z.open(target) as src, open(FONT_FILE, "wb") as dst:
                    dst.write(src.read())
                if sys.platform.startswith("win"):
                    import ctypes
                    FR_PRIVATE  = 0x10
                    FR_NOT_ENUM = 0x20
                    ctypes.windll.gdi32.AddFontResourceExW(FONT_FILE, FR_PRIVATE, 0)
                return True
    except Exception:
        pass
    return False

# ---------- Música: claves y utilidades ----------
# Notas y mapping (Do= C ...)
NOTES = ["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"]
NOTE_TO_NUM = {n:i for i,n in enumerate(NOTES)}

def rel_major_of(minor_note):
    # La relativa mayor está 3 semitonos arriba: A minor -> C major
    return NOTES[(NOTE_TO_NUM[minor_note] + 3) % 12]

def rel_minor_of(major_note):
    # La relativa menor está 9 semitonos abajo (o 3 arriba del menor)
    return NOTES[(NOTE_TO_NUM[major_note] + 9) % 12]

def closest_transpose(src, dst):
    """Devuelve par 'negativo/positivo' como -n/+m desde src a dst (0..11)."""
    a = NOTE_TO_NUM[src]; b = NOTE_TO_NUM[dst]
    up = (b - a) % 12          # subida
    down = (a - b) % 12        # bajada
    # Elegir la más corta como primera (negativa) y su complementaria positiva
    if down <= up:
        return f"-{down}/+{up}"
    else:
        return f"-{down}/+{up}"

# Detección con librosa
def detect_audio(audio_path):
    import numpy as np
    import librosa

    y, sr = librosa.load(audio_path, mono=True)
    # BPM robusto
    tempos = librosa.beat.tempo(y=y, sr=sr, aggregate=None)
    bpm = float(np.median(tempos)) if tempos is not None and len(tempos)>0 else 0.0
    # Normalizar base/doble
    base = bpm
    while base > 140: base /= 2.0
    while base < 70 and base>0: base *= 2.0
    base = round(base)
    double = base*2

    # Key detection por cromas + perfiles Krumhansl
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr)
    profile_major = np.array([6.35,2.23,3.48,2.33,4.38,4.09,2.52,5.19,2.39,3.66,2.29,2.88])
    profile_minor = np.array([6.33,2.68,3.52,5.38,2.60,3.53,2.54,4.75,3.98,2.69,3.34,3.17])
    c = chroma.mean(axis=1)
    c = c / (np.linalg.norm(c) + 1e-9)

    best_major = -1e9; major_key = 0
    best_minor = -1e9; minor_key = 0
    for k in range(12):
        corrM = np.dot(c, np.roll(profile_major, k) / np.linalg.norm(profile_major))
        corrm = np.dot(c, np.roll(profile_minor, k) / np.linalg.norm(profile_minor))
        if corrM > best_major: best_major, major_key = corrM, k
        if corrm > best_minor: best_minor, minor_key = corrm, k

    # Elegir modal por el mejor score
    if best_minor >= best_major:
        detected_minor = NOTES[minor_key]
        detected_major = rel_major_of(detected_minor)
        mode = "minor"
    else:
        detected_major = NOTES[major_key]
        detected_minor = rel_minor_of(detected_major)
        mode = "major"

    return {
        "bpm_base": base, "bpm_double": double,
        "det_minor": detected_minor, "det_major": detected_major,
        "mode": mode
    }

# ---------- UI helpers ----------
def load_config():
    d = {"win_size":"Mediana","autoscale_font":True,"accent_color":"#2E86FF","random_mode":False}
    if os.path.exists(CONFIG_FILE):
        try:
            d.update(json.load(open(CONFIG_FILE,"r",encoding="utf-8")))
        except Exception:
            pass
    return d

def save_config(cfg):
    try:
        json.dump(cfg, open(CONFIG_FILE,"w",encoding="utf-8"), indent=2)
    except Exception:
        pass

class App(ttk.Frame):
    def __init__(self, master):
        super().__init__(master)
        self.master = master
        self.cfg = load_config()
        self.random_job = None

        self.accent = self.cfg.get("accent_color","#2E86FF")
        self._setup_style()
        self._setup_font()
        self._build_ui()

        if self.cfg.get("random_mode"):
            self._toggle_random(True)

    # ---- Style / Font ----
    def _setup_style(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except:
            pass
        bg = "#f3f5f7"
        style.configure(".", background=bg)
        style.configure("Title.TLabel", font=("Pixelify Sans", 14, "bold"), foreground=self.accent, background=bg)
        style.configure("TFrame", background=bg)
        style.configure("TLabel", background=bg)
        style.configure("TNotebook", background=bg)
        style.configure("TNotebook.Tab", padding=(10,5))

    def _setup_font(self):
        ensure_font_available()
        base_size = 11
        if self.cfg.get("win_size") == "Pequeña": base_size = 10
        if self.cfg.get("win_size") == "Mediana": base_size = 11
        if self.cfg.get("win_size") == "Grande":  base_size = 12

        # Named font
        import tkinter.font as tkf
        self.app_font = tkf.Font(family=FONT_NAME if ensure_font_available() else FALLBACK_FONT, size=base_size)
        self.master.option_add("*Font", self.app_font)

        if self.cfg.get("autoscale_font", True):
            self.master.bind("<Configure>", self._on_resize)

    def _on_resize(self, ev):
        if not self.cfg.get("autoscale_font", True): return
        w = max(self.master.winfo_width(), 400)
        # scale 10..16 between widths 600..1400
        size = 10 + int(6 * (min(max(w,600),1400)-600)/800)
        try:
            self.app_font.configure(size=size)
        except:
            pass

    def _apply_accent(self, color):
        self.accent = color
        style = ttk.Style()
        style.configure("Title.TLabel", foreground=self.accent)
        self.cfg["accent_color"] = self.accent
        save_config(self.cfg)

    def _toggle_random(self, enable):
        if enable and not self.random_job:
            self.cfg["random_mode"] = True
            save_config(self.cfg)
            self._random_tick()
        else:
            self.cfg["random_mode"] = False
            save_config(self.cfg)
            if self.random_job:
                self.master.after_cancel(self.random_job)
                self.random_job = None

    def _random_tick(self):
        c = "#{:06x}".format(random.randint(0,0xFFFFFF))
        self._apply_accent(c)
        self.random_job = self.master.after(1500, self._random_tick)

    # ---- UI ----
    def _build_ui(self):
        self.pack(fill="both", expand=True, padx=10, pady=10)

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True)

        self.dex = ttk.Frame(nb)
        self.link = ttk.Frame(nb)
        nb.add(self.dex, text="PokeDex")
        nb.add(self.link, text="PokeLink")

        # Top bar
        top = ttk.Frame(self.dex); top.pack(fill="x", pady=(0,8))
        self.path_var = tk.StringVar()
        e = ttk.Entry(top, textvariable=self.path_var)
        e.pack(side="left", fill="x", expand=True)
        ttk.Button(top, text="Elegir archivo", command=self._choose_file).pack(side="left", padx=6)
        ttk.Button(top, text="Opciones", command=self._open_options).pack(side="left")

        # Trabajo objetivo selectors
        sec1 = ttk.Frame(self.dex); sec1.pack(fill="x", pady=4)
        ttk.Label(sec1, text="Trabajo (objetivo)", style="Title.TLabel").grid(row=0, column=0, sticky="w", pady=(0,4), columnspan=4)
        ttk.Label(sec1, text="Menor").grid(row=1, column=0, sticky="w"); ttk.Label(sec1, text="Mayor").grid(row=1, column=2, sticky="w")
        self.minor_var = tk.StringVar(value="A")
        self.major_var = tk.StringVar(value="C")
        self.cb_minor = ttk.Combobox(sec1, values=NOTES, width=6, textvariable=self.minor_var, state="readonly")
        self.cb_major = ttk.Combobox(sec1, values=NOTES, width=6, textvariable=self.major_var, state="readonly")
        self.cb_minor.grid(row=1, column=1, sticky="w", padx=(6,30))
        self.cb_major.grid(row=1, column=3, sticky="w")
        self.cb_minor.bind("<<ComboboxSelected>>", lambda e: self._sync_relatives(from_minor=True))
        self.cb_major.bind("<<ComboboxSelected>>", lambda e: self._sync_relatives(from_minor=False))

        # Resultados
        sec2 = ttk.Frame(self.dex); sec2.pack(fill="x", pady=8)
        ttk.Label(sec2, text="Escala detectada / relativa", style="Title.TLabel").pack(anchor="w")
        self.lbl_key = ttk.Label(sec2, text="—"); self.lbl_key.pack(anchor="w", pady=(2,6))

        ttk.Label(sec2, text="BPM (base/doble)", style="Title.TLabel").pack(anchor="w")
        self.lbl_bpm = ttk.Label(sec2, text="—"); self.lbl_bpm.pack(anchor="w", pady=(2,6))

        ttk.Label(sec2, text="Transposición (misma modalidad) ±", style="Title.TLabel").pack(anchor="w")
        self.lbl_same = ttk.Label(sec2, text="—"); self.lbl_same.pack(anchor="w", pady=(2,6))

        ttk.Label(sec2, text="Transposición relativa (mayor↔menor) ±", style="Title.TLabel").pack(anchor="w")
        self.lbl_cross = ttk.Label(sec2, text="—"); self.lbl_cross.pack(anchor="w", pady=(2,6))

        self.status = ttk.Label(self.dex, text="Listo.")
        self.status.pack(anchor="w", pady=(6,0))

        # PokeLink: comparador
        topL = ttk.Frame(self.link); topL.pack(fill="x", pady=8)
        ttk.Label(topL, text="Trabajo (objetivo)", style="Title.TLabel").grid(row=0, column=0, sticky="w", columnspan=4)
        ttk.Label(topL, text="Menor").grid(row=1, column=0, sticky="w"); ttk.Label(topL, text="Mayor").grid(row=1, column=2, sticky="w")
        self.t_minor = tk.StringVar(value="A")
        self.t_major = tk.StringVar(value=rel_major_of("A"))
        ttk.Combobox(topL, values=NOTES, textvariable=self.t_minor, state="readonly", width=6).grid(row=1, column=1, sticky="w", padx=(6,30))
        ttk.Combobox(topL, values=NOTES, textvariable=self.t_major, state="readonly", width=6).grid(row=1, column=3, sticky="w")
        # link relatives
        def sync_t_minor(*a):
            self.t_major.set(rel_major_of(self.t_minor.get())); refresh_link()
        def sync_t_major(*a):
            self.t_minor.set(rel_minor_of(self.t_major.get())); refresh_link()
        self.link.bind("<<Show>>", lambda e: refresh_link())

        self.link.nametowidget = lambda name: None  # placeholder

        self.t_minor_trace = self.t_minor.trace_add("write", sync_t_minor)
        self.t_major_trace = self.t_major.trace_add("write", sync_t_major)

        midL = ttk.Frame(self.link); midL.pack(fill="x", pady=8)
        ttk.Label(midL, text="Sample", style="Title.TLabel").grid(row=0, column=0, sticky="w", columnspan=4)
        ttk.Label(midL, text="Menor").grid(row=1, column=0, sticky="w"); ttk.Label(midL, text="Mayor").grid(row=1, column=2, sticky="w")
        self.s_minor = tk.StringVar(value="A")
        self.s_major = tk.StringVar(value=rel_major_of("A"))
        ttk.Combobox(midL, values=NOTES, textvariable=self.s_minor, state="readonly", width=6).grid(row=1, column=1, sticky="w", padx=(6,30))
        ttk.Combobox(midL, values=NOTES, textvariable=self.s_major, state="readonly", width=6).grid(row=1, column=3, sticky="w")
        def sync_s_minor(*a):
            self.s_major.set(rel_major_of(self.s_minor.get())); refresh_link()
        def sync_s_major(*a):
            self.s_minor.set(rel_minor_of(self.s_major.get())); refresh_link()
        self.s_minor.trace_add("write", sync_s_minor)
        self.s_major.trace_add("write", sync_s_major)

        outL = ttk.Frame(self.link); outL.pack(fill="x", pady=8)
        ttk.Label(outL, text="Transposición (de Sample → Trabajo)", style="Title.TLabel").pack(anchor="w")
        self.lbl_link_same = ttk.Label(outL, text="—"); self.lbl_link_same.pack(anchor="w", pady=(2,6))
        ttk.Label(outL, text="Transposición relativa (mayor↔menor)", style="Title.TLabel").pack(anchor="w")
        self.lbl_link_cross = ttk.Label(outL, text="—"); self.lbl_link_cross.pack(anchor="w", pady=(2,6))

        def refresh_link():
            tmin, tmaj = self.t_minor.get(), self.t_major.get()
            smin, smaj = self.s_minor.get(), self.s_major.get()
            self.lbl_link_same.config(text=f"{closest_transpose(smin, tmin)} / {closest_transpose(smaj, tmaj)}")
            # cruzada: menor(sample)->mayor(trabajo) y mayor(sample)->menor(trabajo)
            self.lbl_link_cross.config(text=f"{closest_transpose(smin, tmaj)} / {closest_transpose(smaj, tmin)}")

        refresh_link()

    def _sync_relatives(self, from_minor=True):
        if from_minor:
            self.major_var.set(rel_major_of(self.minor_var.get()))
        else:
            self.minor_var.set(rel_minor_of(self.major_var.get()))
        self._update_transpositions(detected=None)

    def _choose_file(self):
        path = filedialog.askopenfilename(filetypes=[("Audio", "*.mp3;*.wav;*.flac;*.ogg;*.m4a"),("Todos","*.*")])
        if not path: return
        self.path_var.set(path)
        self._analyze(path)

    def _analyze(self, path):
        self.status.config(text="Analizando...")
        self.master.update_idletasks()
        try:
            info = detect_audio(path)
            self.lbl_key.config(text=f"{info['det_minor']} minor / {info['det_major']} major")
            self.lbl_bpm.config(text=f"{info['bpm_base']}/{info['bpm_double']}")
            self._update_transpositions(info)
            self.status.config(text="Listo.")
        except Exception as e:
            messagebox.showerror("Error", str(e))
            self.status.config(text="Error.")

    def _update_transpositions(self, detected):
        # Calcula transposiciones en base a objetivo (combos) y detectado (si existe)
        if detected is None:
            # Mantener lo ya mostrado si no hay detectado
            text_same = self.lbl_same.cget("text")
            text_cross = self.lbl_cross.cget("text")
        else:
            tmin, tmaj = self.minor_var.get(), self.major_var.get()
            dmin, dmaj = detected['det_minor'], detected['det_major']
            text_same  = f"{closest_transpose(dmin, tmin)} / {closest_transpose(dmaj, tmaj)}"
            text_cross = f"{closest_transpose(dmin, tmaj)} / {closest_transpose(dmaj, tmin)}"
        self.lbl_same.config(text=text_same)
        self.lbl_cross.config(text=text_cross)

    # ---- Options dialog ----
    def _open_options(self):
        win = tk.Toplevel(self.master)
        win.title("Opciones")
        win.transient(self.master)
        win.resizable(False, False)

        ttk.Label(win, text="Tamaño de ventana", style="Title.TLabel").grid(row=0, column=0, sticky="w", padx=10, pady=(10,4))
        size_var = tk.StringVar(value=self.cfg.get("win_size","Mediana"))
        ttk.Combobox(win, values=["Pequeña","Mediana","Grande"], textvariable=size_var, state="readonly", width=12).grid(row=1, column=0, padx=10, pady=4, sticky="w")

        autoscale_var = tk.BooleanVar(value=self.cfg.get("autoscale_font", True))
        ttk.Checkbutton(win, text="Escalar fuente con tamaño de ventana", variable=autoscale_var).grid(row=2, column=0, padx=10, pady=6, sticky="w")

        ttk.Label(win, text="Color de acento", style="Title.TLabel").grid(row=3, column=0, sticky="w", padx=10, pady=(10,4))
        ttk.Button(win, text="Elegir color...", command=lambda: self._pick_color(win)).grid(row=4, column=0, padx=10, pady=4, sticky="w")

        rnd_var = tk.BooleanVar(value=self.cfg.get("random_mode", False))
        def on_rnd():
            self._toggle_random(rnd_var.get())
        ttk.Checkbutton(win, text="Modo aleatorio de color (rgn mod)", variable=rnd_var, command=on_rnd).grid(row=5, column=0, padx=10, pady=6, sticky="w")

        def apply_and_close():
            self.cfg["win_size"] = size_var.get()
            self.cfg["autoscale_font"] = bool(autoscale_var.get())
            save_config(self.cfg)
            # Reaplicar font/handlers
            self.master.unbind("<Configure>")
            self._setup_font()
            # Aplicar tamaño de ventana
            sizes = {"Pequeña":"900x520","Mediana":"1000x560","Grande":"1140x620"}
            self.master.geometry(sizes.get(self.cfg["win_size"], "1000x560"))
            win.destroy()

        ttk.Button(win, text="Guardar", command=apply_and_close).grid(row=6, column=0, padx=10, pady=12, sticky="e")

    def _pick_color(self, parent):
        rgb, hx = colorchooser.askcolor(color=self.accent, parent=parent)
        if hx:
            self._apply_accent(hx)

def main():
    ensure_font_available()
    root = tk.Tk()
    root.title("PokeScale")
    # tamaño inicial según config
    cfg = load_config()
    sizes = {"Pequeña":"900x520","Mediana":"1000x560","Grande":"1140x620"}
    root.geometry(sizes.get(cfg.get("win_size","Mediana"), "1000x560"))
    try:
        icon_path = os.path.join(os.path.dirname(__file__), "icon.ico")
        if os.path.exists(icon_path):
            root.iconbitmap(icon_path)
    except Exception:
        pass
    app = App(root)
    root.mainloop()

if __name__ == "__main__":
    main()
