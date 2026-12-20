"""Edit de lavado (Luxury Foam) al estilo del video de referencia: transiciones con recortes que entran volando,
recortes flotando sobre la toma anterior, tomas con rampa de velocidad y cortes secos en cada golpe al final.
Termina en la misma toma del principio (queda en loop). Vertical 1080x1920, 30 fps, sólo música.

python lavado.py --preparar <carpeta de subidas>   → material/ (cuadros de cada toma + recortes sin fondo)
python lavado.py --cuadros 1 2.5 4                  → previas/
python lavado.py                                     → final/lavado_luxury_foam.mp4
"""
import glob
import math
import os
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image

AQUI = os.path.dirname(os.path.abspath(__file__))
MAT = os.path.join(AQUI, "material")
W, H, FPS, SR = 1080, 1920, 30, 48000
FPS_SRC = 60
MUSICA = os.path.join(AQUI, "musica", "Raving_Energy.mp3")
P = 0.49177                       # un golpe (122 BPM, medido en la canción)
MUSICA_DESDE = 20.705 + 8 * P     # arranca justo en un golpe
T_REC = 0.46                      # cuánto tarda un recorte en entrar volando

# (nombre, fuente, desde (s), golpes, entrada, velocidad, rampa)
#   fuente: "v:<clave del video>" o "f:<clave de la foto>"
#   entrada: inicio | recorte (entra volando) | flota (aparece antes y queda flotando) | barrido | golpe (corte seco)
TOMAS = [
    ("t01", "v:WA0168", 0.60, 2, "inicio", 1.0, 0.0),     # botella en el capó, espuma
    ("t02", "f:07f24d58", 0, 2, "recorte", 1.0, 0.0),      # foto: botella en la espuma
    ("t03", "v:WA0162", 1.45, 2, "recorte", 1.2, 0.0),     # auto cubierto de espuma
    ("t04", "v:WA0162", 11.55, 2, "recorte", 1.0, 0.0),    # botella en la mano
    ("t05", "v:WA0168", 3.50, 3, "barrido", 1.0, 0.6),     # patente con espuma
    ("t06", "v:WA0168", 8.80, 3, "barrido", 1.2, 0.6),     # frente con espuma
    ("t07", "f:46536f26", 0, 2, "flota", 1.0, 0.0),        # foto: auto limpio
    ("t08", "v:WA0161", 1.90, 3, "barrido", 1.4, 0.6),     # vuelta al auto limpio
    ("t09", "v:WA0163", 3.40, 3, "barrido", 1.4, 0.6),     # costado / atrás
    ("t10", "v:WA0159", 0.20, 1, "flota", 1.0, 0.0),       # frente limpio
    ("t11", "v:WA0165", 2.40, 1, "golpe", 1.0, 0.0),
    ("t12", "v:WA0167", 0.40, 1, "golpe", 1.0, 0.0),
    ("t13", "v:WA0160", 0.40, 1, "golpe", 1.0, 0.0),
    ("t14", "f:dd9add10", 0, 1, "golpe", 1.0, 0.0),        # foto: botella
    ("t15", "v:WA0165", 5.60, 1, "golpe", 1.0, 0.0),
    ("t16", "v:WA0167", 3.30, 1, "golpe", 1.0, 0.0),
    ("t17", "v:WA0163", 7.40, 1, "golpe", 1.0, 0.0),
    ("t18", "f:46536f26", 0, 1, "golpe", 1.0, 0.0),
    ("t19", "v:WA0168", 0.60, 1, "golpe", 1.0, 0.0),    # vuelve al principio: loop
]
RECORTES = {"t02", "t03", "t04", "t07", "t10"}
SOLO_DEBAJO = {"t07": 0.295}   # recorte: descartar lo que está arriba (el gazebo rojo)
SOLO_ARRIBA = {"t07": 0.785}   # ... y la mancha de agua bajo el paragolpes
ZOOM_FOTO = {"t02": (1.0, 1.10), "t07": (1.0, 1.10), "t14": (1.08, 1.16), "t18": (1.22, 1.30)}


def inicios():
    b, out = 0, []
    for t in TOMAS:
        out.append(b * P)
        b += t[3]
    return out, b * P


def rampa(x, a):
    """posición (0..1) del clip a la fracción x de la toma: rápido-lento-rápido."""
    return x + a * math.sin(2 * math.pi * x) / (2 * math.pi) * -1 if a else x


def cubrir(img, w=W, h=H):
    ih, iw = img.shape[:2]
    s = max(w / iw, h / ih)
    nw, nh = int(round(iw * s)), int(round(ih * s))
    im = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_LANCZOS4 if s > 1 else cv2.INTER_AREA)
    x0, y0 = (nw - w) // 2, (nh - h) // 2
    return im[y0:y0 + h, x0:x0 + w]


def grado(rgb):
    """Toque de contraste y color, parejo."""
    x = rgb.astype(np.float32) / 255
    g = x.mean(2, keepdims=True)
    x = np.clip(g + (x - g) * 1.10, 0, 1)
    x = 0.85 * x + 0.15 * (x * x * (3 - 2 * x))
    return (x * 255).astype(np.uint8)


# ================================================================== preparación
def preparar(origen, solo=None):
    from rembg import new_session, remove
    ses = new_session("isnet-general-use")
    for nombre, fuente, desde, golpes, entrada, vel, ram in TOMAS:
        if solo and nombre not in solo:
            continue
        d = os.path.join(MAT, nombre)
        os.makedirs(d, exist_ok=True)
        tipo, clave = fuente.split(":")
        if tipo == "f":
            src = [f for f in glob.glob(os.path.join(origen, "*.jpg")) if os.path.basename(f).startswith(clave)][0]
            img = cubrir(np.asarray(Image.open(src).convert("RGB")))
            Image.fromarray(grado(img)).save(os.path.join(d, "0001.jpg"), quality=95)
        else:
            src = [f for f in glob.glob(os.path.join(origen, "*.mp4")) if clave in f][0]
            largo = golpes * P * vel * (1 + ram) + 0.3
            filtro = (f"fps={FPS_SRC},scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,"
                      f"crop={W}:{H},unsharp=5:5:0.5")
            for v in glob.glob(os.path.join(d, "*.jpg")):
                os.remove(v)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{max(desde, 0):.3f}", "-t", f"{largo:.3f}",
                            "-i", src, "-vf", filtro, "-q:v", "2", os.path.join(d, "%04d.jpg")], check=True)
            for v in sorted(glob.glob(os.path.join(d, "*.jpg"))):
                im = cv2.imread(v)
                cv2.imwrite(v, cv2.cvtColor(grado(cv2.cvtColor(im, cv2.COLOR_BGR2RGB)), cv2.COLOR_RGB2BGR),
                            [cv2.IMWRITE_JPEG_QUALITY, 95])
        if nombre in RECORTES:
            primero = sorted(glob.glob(os.path.join(d, "*.jpg")))[0]
            im = Image.open(primero).convert("RGB")
            m = np.asarray(remove(im, session=ses, only_mask=True)).astype(np.float32) / 255
            if nombre in SOLO_DEBAJO:
                y = int(SOLO_DEBAJO[nombre] * H)
                m[:y] = 0
                m[y:y + 12] *= np.linspace(0, 1, 12)[:, None]
            if nombre in SOLO_ARRIBA:
                y = int(SOLO_ARRIBA[nombre] * H)
                m[y:] = 0
                m[y - 12:y] *= np.linspace(1, 0, 12)[:, None]
            # sólo la mancha más grande (saca restos sueltos)
            n, lab, st, _ = cv2.connectedComponentsWithStats((m > 0.5).astype(np.uint8))
            if n > 2:
                k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
                keep = cv2.dilate((lab == k).astype(np.uint8), np.ones((9, 9), np.uint8)).astype(np.float32)
                m *= keep
            m = cv2.GaussianBlur(cv2.erode(m, np.ones((3, 3), np.uint8)), (0, 0), 1.0)
            rgba = np.dstack([np.asarray(im), (m * 255).astype(np.uint8)])
            Image.fromarray(rgba, "RGBA").save(os.path.join(MAT, f"recorte_{nombre}.png"))
        print(nombre, len(os.listdir(d)), "cuadros")


# ================================================================== render
def e_inout(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def e_in(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * x


def e_out(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


class Toma:
    def __init__(self, fila, t0):
        self.nombre, self.fuente, self.desde, self.golpes, self.entrada, self.vel, self.ram = fila
        self.t0, self.dur = t0, self.golpes * P
        d = os.path.join(MAT, self.nombre)
        self.archivos = sorted(glob.glob(os.path.join(d, "*.jpg")))
        self.foto = self.fuente.startswith("f:")
        self.cache = {}

    def _leer(self, i):
        i = int(min(max(i, 0), len(self.archivos) - 1))
        if i not in self.cache:
            if len(self.cache) > 8:
                self.cache.clear()
            self.cache[i] = cv2.cvtColor(cv2.imread(self.archivos[i]), cv2.COLOR_BGR2RGB)
        return self.cache[i]

    def cuadro(self, tl):
        x = min(max(tl / self.dur, 0.0), 1.0)
        if self.foto:
            z0, z1 = ZOOM_FOTO.get(self.nombre, (1.0, 1.08))
            return zoom(self._leer(0), z0 + (z1 - z0) * e_inout(x))
        pos = rampa(x, self.ram) * self.dur * self.vel
        return self._leer(round(pos * FPS_SRC))


def zoom(img, z, cx=0.5, cy=0.5):
    if abs(z - 1) < 1e-3:
        return img
    M = np.float32([[z, 0, (1 - z) * W * cx], [0, z, (1 - z) * H * cy]])
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def zoom_blur(img, fuerza, n=6):
    """Desenfoque radial de zoom (fuerza ≈ 0.0–0.12)."""
    if fuerza < 0.004:
        return img
    peq = cv2.resize(img, (W // 2, H // 2), interpolation=cv2.INTER_AREA).astype(np.float32)
    acc = np.zeros_like(peq)
    for k in range(n):
        z = 1 + fuerza * k / (n - 1)
        M = np.float32([[z, 0, (1 - z) * W / 4], [0, z, (1 - z) * H / 4]])
        acc += cv2.warpAffine(peq, M, (W // 2, H // 2), borderMode=cv2.BORDER_REFLECT)
    acc = cv2.resize(acc / n, (W, H), interpolation=cv2.INTER_LINEAR)
    return np.clip(acc * 0.7 + img.astype(np.float32) * 0.3, 0, 255).astype(np.uint8)


def pegar_recorte(f, rgba, esc, ang, cx, cy, alfa=1.0, sombra=True):
    """rgba: recorte a cuadro completo (float, premultiplicado). Pose: escala, giro (°), centro."""
    M = cv2.getRotationMatrix2D((W / 2, H / 2), ang, esc)
    M[0, 2] += cx - W / 2
    M[1, 2] += cy - H / 2
    out = cv2.warpAffine(rgba, M, (W, H), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
    a = out[..., 3:4] * alfa
    base = f.astype(np.float32)
    if sombra:
        s = cv2.GaussianBlur(out[..., 3], (0, 0), 18)
        s = np.roll(np.roll(s, 22, 0), 10, 1)[..., None] * 0.45 * alfa
        base *= 1 - s
    return np.clip(out[..., :3] * alfa + base * (1 - a), 0, 255).astype(np.uint8)


class Edit:
    def __init__(self):
        ini, self.dur = inicios()
        self.tomas = [Toma(f, t) for f, t in zip(TOMAS, ini)]
        self.recortes = {}
        for n in RECORTES:
            im = np.asarray(Image.open(os.path.join(MAT, f"recorte_{n}.png"))).astype(np.float32)
            a = im[..., 3:4] / 255
            self.recortes[n] = np.dstack([im[..., :3] * a, a[..., 0]]).astype(np.float32)
        esquinas = [(-0.15, 0.10, -28), (1.15, 0.12, 26), (1.12, 0.92, -22), (-0.12, 0.88, 24)]
        self.desde = {}
        k = 0
        for tm in self.tomas:
            if tm.entrada in ("recorte", "flota"):
                self.desde[tm.nombre] = esquinas[k % len(esquinas)]
                k += 1

    def indice(self, t):
        for i in range(len(self.tomas) - 1, -1, -1):
            if t >= self.tomas[i].t0 - 1e-9:
                return i
        return 0

    def recorte_en_vuelo(self, f, sig, t):
        """Dibuja el recorte de la toma 'sig' entrando (antes de su comienzo)."""
        rgba = self.recortes[sig.nombre]
        ex, ey, ea = self.desde[sig.nombre]
        x0, y0 = ex * W, ey * H
        falta = sig.t0 - t
        if sig.entrada == "recorte":
            if falta > T_REC:
                return f
            sub = []
            for d in np.linspace(0.0, 0.028, 7):     # desenfoque de movimiento: 7 posiciones promediadas
                q = e_in(1 - (falta + d) / T_REC) ** 0.8
                esc = 0.16 + 0.84 * q
                sub.append(pegar_recorte(f, rgba, esc, ea * (1 - q), x0 + (W / 2 - x0) * q, y0 + (H / 2 - y0) * q,
                                         sombra=d == 0).astype(np.float32))
            return (sum(sub) / len(sub)).astype(np.uint8)
        # flota: entra 1,5 golpes antes, queda flotando y en el último tramo crece y "abre" su toma
        t_ap = 1.5 * P
        if falta > t_ap:
            return f
        hx, hy, he = 0.66 * W, 0.30 * H, 0.42
        q1 = e_out((t_ap - falta) / 0.38)
        bob = math.sin((t_ap - falta) * 7) * 10
        cx, cy = x0 + (hx - x0) * q1, y0 + (hy - y0) * q1 + bob * q1
        esc = 0.12 + (he - 0.12) * q1
        ang = ea * (1 - q1) + 4 * math.sin((t_ap - falta) * 5) * q1
        q2 = e_in(1 - falta / 0.30) if falta < 0.30 else 0.0
        if q2 > 0:
            cx, cy = cx + (W / 2 - cx) * q2, cy + (H / 2 - cy) * q2
            esc, ang = esc + (1 - esc) * q2, ang * (1 - q2)
        return pegar_recorte(f, rgba, esc, ang, cx, cy, alfa=min(1.0, (t_ap - falta) / 0.08))

    def toma_con_entrada(self, i, t):
        tm = self.tomas[i]
        tl = t - tm.t0
        f = tm.cuadro(tl)
        if tm.entrada in ("recorte", "flota") and tl < 0.16:
            f = zoom_blur(zoom(f, 1 + 0.05 * (1 - tl / 0.16)), 0.10 * (1 - tl / 0.16))
        elif tm.entrada == "golpe" and tl < 0.14:
            q = e_out(tl / 0.14)
            f = zoom_blur(zoom(f, 1.12 - 0.12 * q), 0.07 * (1 - q))
        elif tm.entrada == "barrido" and tl < 0.24 and i > 0:
            p = e_inout(tl / 0.24)
            ant = self.tomas[i - 1].cuadro(t - self.tomas[i - 1].t0)
            dx = int(W * (1 - p))
            lienzo = np.concatenate([ant, f], axis=1)[:, W - dx:2 * W - dx]
            k = int(140 * math.sin(math.pi * p)) + 1
            f = cv2.blur(lienzo, (k, 1)) if k > 2 else lienzo
        return f

    def frame(self, t):
        i = self.indice(t)
        f = self.toma_con_entrada(i, t)
        if i + 1 < len(self.tomas) and self.tomas[i + 1].nombre in self.recortes:
            f = self.recorte_en_vuelo(f, self.tomas[i + 1], t)
        # sacudida suave en cada golpe (tramo del medio)
        b = t / P
        if 8 <= b < 22:
            fase = b - math.floor(b)
            a = 9 * math.exp(-fase * 9)
            if a > 0.5:
                M = np.float32([[1.012, 0, -6 + a * math.sin(t * 77)], [0, 1.012, -11 + a * math.cos(t * 61)]])
                f = cv2.warpAffine(f, M, (W, H), borderMode=cv2.BORDER_REFLECT)
        return f


def audio(dur, ruta):
    # 1 s de pre-roll para que loudnorm/alimiter ya estén estables en el primer golpe; después se recorta por muestras
    pre = 1.0
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{MUSICA_DESDE - pre:.4f}", "-t", f"{dur + pre + 0.5:.3f}",
                          "-i", MUSICA, "-ac", "2", "-af", "loudnorm=I=-14:TP=-2:LRA=9,alimiter=limit=0.75:level=false",
                          "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.float32).reshape(-1, 2)
    a = a[int(pre * SR):int(pre * SR) + int(round(dur * SR))].copy()
    n = int(0.006 * SR)
    a[:n] *= np.linspace(0, 1, n)[:, None]
    a[-n:] *= np.linspace(1, 0, n)[:, None]
    from scipy.io import wavfile
    wavfile.write(ruta, SR, a)


def render():
    ed = Edit()
    if "--cuadros" in sys.argv:
        d = os.path.join(AQUI, "previas")
        os.makedirs(d, exist_ok=True)
        for s in [float(x) for x in sys.argv[sys.argv.index("--cuadros") + 1:]]:
            Image.fromarray(ed.frame(s)).save(os.path.join(d, f"{s:05.2f}.png"))
        return
    out = os.path.join(AQUI, "final")
    os.makedirs(out, exist_ok=True)
    wav = os.path.join(out, "_musica.wav")
    audio(ed.dur, wav)
    tmp = os.path.join(out, "_video.mp4")
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "16",
                          "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for k in range(int(round(ed.dur * FPS))):
        p.stdin.write(np.ascontiguousarray(ed.frame(k / FPS)).tobytes())
    p.stdin.close()
    p.wait()
    final = os.path.join(out, "lavado_luxury_foam.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "libx264",
                    "-preset", "slow", "-crf", "19", "-maxrate", "9M", "-bufsize", "18M", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", final], check=True)
    os.remove(tmp)
    os.remove(wav)
    print("Listo:", final, round(ed.dur, 2), "s")


if __name__ == "__main__":
    if "--preparar" in sys.argv:
        solo = sys.argv[sys.argv.index("--solo") + 1].split(",") if "--solo" in sys.argv else None
        preparar(sys.argv[sys.argv.index("--preparar") + 1], solo)
    else:
        render()
