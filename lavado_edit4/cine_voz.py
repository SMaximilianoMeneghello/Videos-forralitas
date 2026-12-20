"""Lavadero del 10 · Toxic Shine — edit "car cinematic" (2da referencia) CON LOCUCIÓN publicitaria.
La voz dice "Tócsic Schain" (así el TTS pronuncia "Toxic Shine" con la sh); música "Hitman" con el drop en la placa.
Base: lavado_edit2/cine_voz.py, con los tiempos armados alrededor de la voz.
 - portal: la toma abierta del auto con espuma queda "adentro" del emblema VW y la cámara se aleja
 - recortes que entran deslizando (botella, auto limpio) y después aparece su toma
 - build con rampa de velocidad hasta el drop de la música → placa del producto
 - transiciones con giro y desenfoque de movimiento en cada golpe, color de cine, rótulos dorados.
Vertical 1080x1920, 30 fps, sólo música.

python cine_voz.py --preparar <carpeta de subidas>   → material/
python cine_voz.py --cuadros 1 2.5 4                  → previas/
python cine_voz.py                                     → final/lavadero_del_10_cine_voz.mp4
"""
import glob
import json
import math
import os
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "forralitas_categorias"))
import base  # noqa: E402  (voz con tiempos por palabra, subtítulos, mezcla con ducking; cambia el cwd)
import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

MAT = os.path.join(AQUI, "material")
FUENTES = os.path.join(os.path.dirname(AQUI), "lavado_edit2", "fuentes")
W, H, FPS, SR = 1080, 1920, 30, 48000
FPS_SRC = 60
MUSICA = os.path.join(AQUI, "musica", "Hitman.mp3")
P = 0.39997                         # medio golpe de la canción (75 BPM → golpe 0,80 s); unidad de las tomas
DROP_GOLPE = 22                     # el beat entra (51,96 s de la canción) a los 22 medios golpes = 8,8 s
MUSICA_DESDE = 51.962 - DROP_GOLPE * P
T_DESLIZA = 0.42                    # cuánto tarda un recorte en entrar deslizando
T_PORTAL = 1.0                      # duración del alejamiento desde el emblema

# (nombre, fuente, desde (s), golpes, entrada, velocidad, rampa)
#   fuente: "v:<video>" | "f:<foto>" | "promo" (placa del producto, sacada del video WA0156)
#   entrada: inicio | portal | desliza | acelera | drop | giro
TOMAS = [   # golpes = medios golpes (0,4 s)
    ("a1", "v:WA0162", 1.20, 9, "inicio", 0.55, 0.0),     # auto entero con espuma (cámara lenta) + voz
    ("a2", "v:WA0168", 5.30, 4, "portal", 0.55, 0.0),     # emblema con espuma → portal
    ("a3", "f:07f24d58", 0, 5, "desliza", 1.0, 0.0),      # botella en la espuma: "Lo lavamos con Toxic Shine"
    ("a4", "v:WA0162", 11.55, 4, "acelera", 0.75, 0.0),   # botella en la mano, acelera hacia el drop
    ("b1", "promo", 7.76, 4, "drop", 1.0, 0.0),           # placa del producto
    ("b2", "f:46536f26", 0, 6, "desliza", 1.0, 0.0),      # auto limpio: "Mirá cómo queda..."
    ("b3", "v:WA0165", 2.40, 2, "giro", 1.2, 0.4),
    ("b4", "v:WA0167", 0.40, 2, "giro", 1.0, 0.0),
    ("b5", "v:WA0163", 7.40, 2, "giro", 1.0, 0.0),
    ("b6", "v:WA0159", 0.20, 2, "giro", 1.0, 0.0),
    ("b7", "v:WA0167", 3.30, 2, "giro", 1.0, 0.0),
    ("b8", "v:WA0161", 2.60, 12, "giro", 0.6, 0.0),       # cierre con los nombres
]
GUION = [   # (clave, voz, subtítulo: *resaltado*, | bloque, _ oculto)
    ("gancho", "¿Tu auto pide a gritos un lavado?", "¿Tu *auto* pide | a *gritos* un *lavado?*"),
    ("marca", "Traelo a Lavadero del Diez.", "_ _ _ _ _"),
    ("producto", "Lo lavamos con Tócsic Schain.", "_ _ _ _ _"),
    ("resultado", "Mirá cómo queda: ¡limpio, brillante y de diez!", "*Mirá* cómo queda: | *¡limpio,* *brillante* | y de *diez!*"),
    ("cierre", "Lavadero del Diez. ¡Te esperamos!", "_ _ _ _ _"),
]
RECORTES = {"a3", "b2"}
SOLO_DEBAJO = {"b2": 0.295}     # recorte del auto: sin el gazebo rojo
SOLO_ARRIBA = {"b2": 0.785}     # ... ni la mancha de agua
ZOOM_FOTO = {"a3": (1.0, 1.07), "b2": (1.0, 1.06)}
PROMO_Y0, PROMO_Y1 = 218, 665   # la placa dentro del video de CapCut (480x832)
PROMO_W, PROMO_H = 1080, 1006


def inicios():
    b, out = 0, []
    for t in TOMAS:
        out.append(b * P)
        b += t[3]
    return out, b * P


def rampa(x, a):
    return x - a * math.sin(2 * math.pi * x) / (2 * math.pi) if a else x


def cubrir(img, w=W, h=H):
    ih, iw = img.shape[:2]
    s = max(w / iw, h / ih)
    nw, nh = int(round(iw * s)), int(round(ih * s))
    im = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_LANCZOS4 if s > 1 else cv2.INTER_AREA)
    x0, y0 = (nw - w) // 2, (nh - h) // 2
    return im[y0:y0 + h, x0:x0 + w]


def grado(rgb):
    """Color de cine: contraste en S, sombras frías, luces cálidas, negros apenas levantados."""
    x = rgb.astype(np.float32) / 255
    l = x.mean(2, keepdims=True)
    x = np.clip(l + (x - l) * 1.08, 0, 1)
    x = 0.72 * x + 0.28 * (x * x * (3 - 2 * x))
    x += (1 - l) ** 2 * np.float32([-0.020, 0.004, 0.026])
    x += l ** 2 * np.float32([0.040, 0.014, -0.030])
    x = 0.025 + x * 0.965
    return (np.clip(x, 0, 1) * 255).astype(np.uint8)


# ================================================================== preparación
def preparar(origen, solo=None):
    from rembg import new_session, remove
    ses = None
    for nombre, fuente, desde, golpes, entrada, vel, ram in TOMAS:
        if solo and nombre not in solo:
            continue
        d = os.path.join(MAT, nombre)
        os.makedirs(d, exist_ok=True)
        for v in glob.glob(os.path.join(d, "*.jpg")):
            os.remove(v)
        if fuente.startswith("f:"):
            clave = fuente[2:]
            src = [f for f in glob.glob(os.path.join(origen, "*.jpg")) if os.path.basename(f).startswith(clave)][0]
            img = cubrir(np.asarray(Image.open(src).convert("RGB")))
            Image.fromarray(grado(img)).save(os.path.join(d, "0001.jpg"), quality=95)
        elif fuente == "promo":
            src = [f for f in glob.glob(os.path.join(origen, "*.mp4")) if "WA0156" in f][0]
            filtro = (f"fps={FPS_SRC},crop=480:{PROMO_Y1 - PROMO_Y0}:0:{PROMO_Y0},"
                      f"scale={PROMO_W}:{PROMO_H}:flags=lanczos,unsharp=5:5:0.6")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{desde:.3f}", "-t", f"{golpes * P + 0.2:.3f}",
                            "-i", src, "-vf", filtro, "-q:v", "2", os.path.join(d, "%04d.jpg")], check=True)
        else:
            clave = fuente[2:]
            src = [f for f in glob.glob(os.path.join(origen, "*.mp4")) if clave in f][0]
            largo = golpes * P * vel * (1 + ram) + 0.4
            if nombre == "a1":
                largo += (T_PORTAL + 0.4) * vel          # sigue viéndose adentro del emblema
            filtro = (f"fps={FPS_SRC},scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,"
                      f"crop={W}:{H},hqdn3d=1.2:1.2:2:2,unsharp=5:5:0.55")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{desde:.3f}", "-t", f"{largo:.3f}",
                            "-i", src, "-vf", filtro, "-q:v", "2", os.path.join(d, "%04d.jpg")], check=True)
            for v in sorted(glob.glob(os.path.join(d, "*.jpg"))):
                im = cv2.cvtColor(cv2.imread(v), cv2.COLOR_BGR2RGB)
                cv2.imwrite(v, cv2.cvtColor(grado(im), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 95])
        if nombre in RECORTES:
            ses = ses or new_session("isnet-general-use")
            im = Image.open(sorted(glob.glob(os.path.join(d, "*.jpg")))[0]).convert("RGB")
            m = np.asarray(remove(im, session=ses, only_mask=True)).astype(np.float32) / 255
            if nombre in SOLO_DEBAJO:
                y = int(SOLO_DEBAJO[nombre] * H)
                m[:y] = 0
                m[y:y + 12] *= np.linspace(0, 1, 12)[:, None]
            if nombre in SOLO_ARRIBA:
                y = int(SOLO_ARRIBA[nombre] * H)
                m[y:] = 0
                m[y - 12:y] *= np.linspace(1, 0, 12)[:, None]
            n, lab, st, _ = cv2.connectedComponentsWithStats((m > 0.5).astype(np.uint8))
            if n > 2:
                k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
                m *= cv2.dilate((lab == k).astype(np.uint8), np.ones((9, 9), np.uint8)).astype(np.float32)
            m = cv2.GaussianBlur(cv2.erode(m, np.ones((3, 3), np.uint8)), (0, 0), 1.0)
            rgba = np.dstack([np.asarray(im), (m * 255).astype(np.uint8)])
            Image.fromarray(rgba, "RGBA").save(os.path.join(MAT, f"recorte_{nombre}.png"))
        if nombre == "a2":
            seguir_emblema(d)
        print(nombre, len(os.listdir(d)), "cuadros")


EMBLEMA_REF = (30, 648, 1180, 125, 160)   # cuadro, centro x, y, radios x, y (marcado a mano)


def seguir_emblema(d):
    """Sigue el emblema VW (elipse) con template matching multi-escala desde un cuadro marcado a mano
    → material/emblema.json con (cx, cy, rx, ry) por cuadro."""
    fs = sorted(glob.glob(os.path.join(d, "*.jpg")))
    gris = [cv2.cvtColor(cv2.imread(f), cv2.COLOR_BGR2GRAY) for f in fs]
    k0, cx, cy, rx, ry = EMBLEMA_REF
    mx, my = int(rx * 1.15), int(ry * 1.15)
    tpl = gris[k0][cy - my:cy + my, cx - mx:cx + mx]
    pos = [None] * len(fs)
    pos[k0] = (cx, cy, 1.0)
    for rango in (range(k0 + 1, len(fs)), range(k0 - 1, -1, -1)):
        px, py, ps = cx, cy, 1.0
        for i in rango:
            mejor = None
            for e in np.arange(ps - 0.04, ps + 0.041, 0.02):
                t = cv2.resize(tpl, None, fx=e, fy=e)
                th, tw = t.shape
                x0, y0 = int(px - tw / 2 - 90), int(py - th / 2 - 90)
                x0, y0 = max(x0, 0), max(y0, 0)
                zona = gris[i][y0:y0 + th + 180, x0:x0 + tw + 180]
                if zona.shape[0] < th or zona.shape[1] < tw:
                    continue
                r = cv2.matchTemplate(zona, t, cv2.TM_CCOEFF_NORMED)
                _, v, _, loc = cv2.minMaxLoc(r)
                if mejor is None or v > mejor[0]:
                    mejor = (v, x0 + loc[0] + tw / 2, y0 + loc[1] + th / 2, e)
            v, px, py, ps = mejor
            pos[i] = (px, py, ps)
    arr = np.array([[x, y, rx * e, ry * e] for x, y, e in pos], np.float64)
    k = 3
    pad = np.pad(arr, ((k, k), (0, 0)), mode="edge")
    sm = np.stack([np.convolve(pad[:, j], np.ones(2 * k + 1) / (2 * k + 1), mode="valid") for j in range(4)], 1)
    json.dump({"pos": sm.tolist()}, open(os.path.join(MAT, "emblema.json"), "w"))
    print("emblema seguido en", len(fs), "cuadros")


# ================================================================== utilidades de render
def e_inout(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def e_in(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * x


def e_out(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def afin(img, M, borde=cv2.BORDER_REFLECT):
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=borde)


def zoom(img, z, cx=0.5, cy=0.5):
    if abs(z - 1) < 1e-3:
        return img
    return afin(img, np.float32([[z, 0, (1 - z) * W * cx], [0, z, (1 - z) * H * cy]]))


def zoom_blur(img, fuerza, cx=0.5, cy=0.5, n=7):
    if fuerza < 0.004:
        return img
    w2, h2 = W // 2, H // 2
    peq = cv2.resize(img, (w2, h2), interpolation=cv2.INTER_AREA).astype(np.float32)
    acc = np.zeros_like(peq)
    for k in range(n):
        z = 1 + fuerza * k / (n - 1)
        acc += cv2.warpAffine(peq, np.float32([[z, 0, (1 - z) * w2 * cx], [0, z, (1 - z) * h2 * cy]]), (w2, h2),
                              borderMode=cv2.BORDER_REFLECT)
    acc = cv2.resize(acc / n, (W, H), interpolation=cv2.INTER_LINEAR)
    return np.clip(acc * 0.75 + img.astype(np.float32) * 0.25, 0, 255).astype(np.uint8)


def giro_blur(img, ang, z, abanico):
    """Imagen girada 'ang'° y con zoom z, con desenfoque rotacional de 'abanico'° (para los látigos)."""
    w2, h2 = W // 2, H // 2
    if abs(abanico) < 0.5:
        M = cv2.getRotationMatrix2D((W / 2, H / 2), ang, z)
        return afin(img, M)
    peq = cv2.resize(img, (w2, h2), interpolation=cv2.INTER_AREA).astype(np.float32)
    acc = np.zeros_like(peq)
    n = 9
    for k in range(n):
        a = ang + abanico * (k / (n - 1) - 0.5)
        acc += cv2.warpAffine(peq, cv2.getRotationMatrix2D((w2 / 2, h2 / 2), a, z), (w2, h2),
                              borderMode=cv2.BORDER_REFLECT)
    return cv2.resize(acc / n, (W, H), interpolation=cv2.INTER_LINEAR).astype(np.uint8)


def pegar(base, rgba, M, alfa=1.0, blur_x=0):
    """rgba float premultiplicado a cuadro completo, transformado con M (2x3)."""
    out = cv2.warpAffine(rgba, M, (W, H), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
    if blur_x > 2:
        out = cv2.blur(out, (int(blur_x), 1))
    a = out[..., 3:4] * alfa
    return np.clip(out[..., :3] * alfa + base.astype(np.float32) * (1 - a), 0, 255).astype(np.uint8)


def blit(base, spr, x, y, alfa=1.0):
    """spr: float32 premultiplicado (h,w,4). Pega con esquina sup-izq en (x,y) (se recorta en bordes)."""
    if alfa <= 0.002:
        return base
    h, w = spr.shape[:2]
    x, y = int(round(x)), int(round(y))
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x1 <= x0 or y1 <= y0:
        return base
    s = spr[y0 - y:y1 - y, x0 - x:x1 - x]
    reg = base[y0:y1, x0:x1].astype(np.float32)
    a = s[..., 3:4] * alfa
    base[y0:y1, x0:x1] = np.clip(s[..., :3] * alfa + reg * (1 - a), 0, 255).astype(np.uint8)
    return base


# ================================================================== rótulos
def fuente(nombre, tam, peso=None):
    f = ImageFont.truetype(os.path.join(FUENTES, nombre), tam)
    if peso:
        f.set_variation_by_axes([peso])
    return f


_ORO_PARADAS = [(0.00, (252, 240, 200)), (0.36, (230, 188, 96)), (0.54, (170, 120, 44)),
                (0.70, (236, 200, 116)), (1.00, (156, 108, 38))]


def degradado_oro(h, w):
    ys = np.linspace(0, 1, h)
    col = np.zeros((h, 3), np.float32)
    for c in range(3):
        col[:, c] = np.interp(ys, [p for p, _ in _ORO_PARADAS], [v[c] for _, v in _ORO_PARADAS])
    return np.repeat(col[:, None, :], w, 1)


def sprite_texto(txt, fnt, color="blanco", tracking=0, sombra=0.55, pad=40):
    """Devuelve sprite float32 premultiplicado (h,w,4) y el ancho de cada letra para revelarlas por separado."""
    # ancho total con tracking (letra por letra), para poder animar cada una
    adv = [fnt.getlength(ch) for ch in txt]
    total = sum(adv) + tracking * (len(txt) - 1)
    asc, desc = fnt.getmetrics()
    w, h = int(total + 2 * pad), int(asc + desc + 2 * pad)
    m = Image.new("L", (w, h), 0)
    dr = ImageDraw.Draw(m)
    xs = []
    x = pad
    for ch, a in zip(txt, adv):
        xs.append(x)
        dr.text((x, pad), ch, font=fnt, fill=255)
        x += a + tracking
    al = np.asarray(m).astype(np.float32) / 255
    if color == "oro":
        rgb = degradado_oro(h, w)
    else:
        rgb = np.full((h, w, 3), 255, np.float32)
    spr = np.zeros((h, w, 4), np.float32)
    if sombra:
        s = cv2.GaussianBlur(al, (0, 0), 7) * sombra
        s = np.roll(np.roll(s, 4, 0), 2, 1)
        spr[..., 3] = s
    a = al
    spr[..., :3] = rgb * a[..., None]
    spr[..., 3] = a + spr[..., 3] * (1 - a)
    return spr, xs + [x], al


class Rotulo:
    """Texto animado. modo 'letras': cada letra sube y aparece escalonada; modo 'trazo': se revela de izq. a der.
    oro=True agrega un brillo que cruza el texto."""

    def __init__(self, txt, fnt, cx, cy, t_in, t_out, modo="letras", color="blanco", tracking=0,
                 escalon=0.035, brillo_t=None):
        self.spr, self.xs, self.al = sprite_texto(txt, fnt, color, tracking)
        self.h, self.w = self.spr.shape[:2]
        self.x, self.y = cx - self.w / 2, cy - self.h / 2
        self.t_in, self.t_out, self.modo, self.escalon = t_in, t_out, modo, escalon
        self.n = len(txt)
        self.brillo_t = brillo_t

    def dibujar(self, f, t):
        if t < self.t_in or t > self.t_out + 0.3:
            return f
        sal = 1 - e_inout((t - self.t_out) / 0.25) if t > self.t_out else 1.0
        if self.modo == "letras":
            for i in range(self.n):
                q = e_out((t - self.t_in - i * self.escalon) / 0.32)
                if q <= 0:
                    continue
                x0, x1 = int(self.xs[i]) - 6, int(self.xs[i + 1]) + 6
                if i == 0:
                    x0 = 0
                if i == self.n - 1:
                    x1 = self.w
                sub = self.spr[:, max(x0, 0):min(x1, self.w)]
                blit(f, self._brillo(sub, max(x0, 0), t), self.x + max(x0, 0), self.y + 28 * (1 - q), q * sal)
        else:
            q = (t - self.t_in) / 0.7
            if q <= 0:
                return f
            borde = -0.1 + 1.2 * e_inout(q)
            xs = np.linspace(0, 1, self.w)
            mask = np.clip((borde - xs) / 0.08, 0, 1).astype(np.float32)
            sub = self._brillo(self.spr, 0, t) * mask[None, :, None]
            blit(f, sub, self.x, self.y, sal)
        return f

    def _brillo(self, sub, x_off, t):
        if self.brillo_t is None or not (self.brillo_t <= t <= self.brillo_t + 0.8):
            return sub
        q = (t - self.brillo_t) / 0.8
        h, w = sub.shape[:2]
        xs = np.arange(w)[None, :] + x_off
        ys = np.arange(h)[:, None]
        centro = -0.3 * self.w + 1.6 * self.w * q
        banda = np.exp(-(((xs + ys * 0.45) - centro) / (0.07 * self.w)) ** 2).astype(np.float32)
        out = sub.copy()
        out[..., :3] = np.minimum(out[..., :3] + banda[..., None] * out[..., 3:4] * 150, 255 * out[..., 3:4])
        return out


def linea_oro(f, cx, cy, largo, t, t_in, t_out, grosor=3):
    if t < t_in or t > t_out + 0.3:
        return f
    q = e_out((t - t_in) / 0.45) * (1 - e_inout((t - t_out) / 0.25) if t > t_out else 1)
    l = int(largo * q)
    if l < 2:
        return f
    reg = f[int(cy - grosor / 2):int(cy + grosor / 2) + 1, int(cx - l / 2):int(cx + l / 2)].astype(np.float32)
    xs = np.linspace(-1, 1, reg.shape[1])
    a = (1 - xs ** 2)[None, :, None] * 0.95
    f[int(cy - grosor / 2):int(cy + grosor / 2) + 1, int(cx - l / 2):int(cx + l / 2)] = \
        (reg * (1 - a) + np.float32([236, 196, 110]) * a).astype(np.uint8)
    return f


# ================================================================== tomas
class Toma:
    def __init__(self, fila, t0):
        self.nombre, self.fuente, self.desde, self.golpes, self.entrada, self.vel, self.ram = fila
        self.t0, self.dur = t0, self.golpes * P
        self.archivos = sorted(glob.glob(os.path.join(MAT, self.nombre, "*.jpg")))
        self.foto = self.fuente.startswith("f:")
        self.cache = {}

    def leer(self, i):
        i = int(min(max(i, 0), len(self.archivos) - 1))
        if i not in self.cache:
            if len(self.cache) > 10:
                self.cache.clear()
            self.cache[i] = cv2.cvtColor(cv2.imread(self.archivos[i]), cv2.COLOR_BGR2RGB)
        return self.cache[i]

    def indice(self, tl):
        x = min(max(tl / self.dur, 0.0), 1.2)
        if self.entrada == "acelera":
            pos = (0.25 * x + 0.75 * x ** 3) * self.dur * self.vel
        else:
            pos = rampa(min(x, 1.0), self.ram) * self.dur * self.vel + max(x - 1, 0) * self.dur * self.vel
        return round(pos * FPS_SRC)

    def cuadro(self, tl):
        if self.foto:
            z0, z1 = ZOOM_FOTO.get(self.nombre, (1.0, 1.06))
            return zoom(self.leer(0), z0 + (z1 - z0) * e_inout(tl / self.dur))
        return self.leer(self.indice(tl))


class Edit:
    def __init__(self):
        ini, self.dur = inicios()
        self.tomas = [Toma(f, t) for f, t in zip(TOMAS, ini)]
        self.por_nombre = {t.nombre: t for t in self.tomas}
        self.recortes = {}
        for n in RECORTES:
            im = np.asarray(Image.open(os.path.join(MAT, f"recorte_{n}.png"))).astype(np.float32)
            a = im[..., 3:4] / 255
            self.recortes[n] = np.dstack([im[..., :3] * a, a[..., 0]]).astype(np.float32)
        self.emblema = np.array(json.load(open(os.path.join(MAT, "emblema.json")))["pos"])
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r2 = ((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2
        self.viñeta = (1 - 0.42 * np.clip(r2, 0, 1.6) ** 1.4)[..., None].astype(np.float32)
        self.yy, self.xx = yy, xx
        self.fondo_promo = {}
        self.guion = armar_guion(self.por_nombre)
        self.sub_cache = {}
        self.sub_estilo = dict(fuente=base.MONT, tam=80, color=(255, 255, 255), resaltado=(240, 200, 112),
                               y=int(H * 0.835), caja=None, trazo=0, sombra=0.85)
        self.rotulos = self._rotulos()

    # ---------------------------------------------------------------- textos
    def _rotulos(self):
        t = {n: tm.t0 for n, tm in zip([x[0] for x in TOMAS], self.tomas)}
        cin_b = lambda s: fuente("Cinzel.ttf", s, 800)
        cin = lambda s: fuente("Cinzel.ttf", s, 600)
        gv = lambda s: fuente("GreatVibes.ttf", s)
        R = []
        g = self.guion
        # apertura: el nombre aparece cuando la voz lo dice
        a1_fin = t["a2"] + 0.25
        R.append(Rotulo("LAVADERO", cin_b(118), W / 2, H * 0.40, g.palabra("marca", 2) - 0.08, a1_fin, tracking=14))
        R.append(Rotulo("DEL 10", cin_b(150), W / 2, H * 0.40 + 150, g.palabra("marca", 3) - 0.05, a1_fin, color="oro",
                        tracking=18, brillo_t=g.palabra("marca", 4) + 0.2))
        self.lineas = [(W / 2, H * 0.40 + 228, 420, g.palabra("marca", 4), a1_fin)]
        # producto (botella en la espuma)
        a3_fin = t["a4"] - 0.05
        tp = g.palabra("producto", 3) - 0.08
        R.append(Rotulo("Toxic Shine", gv(210), W / 2, H * 0.665, tp, a3_fin, modo="trazo",
                        color="oro", brillo_t=tp + 0.85))
        R.append(Rotulo("LUXURY FOAM", cin_b(74), W / 2, H * 0.665 + 175, tp + 0.45, a3_fin, tracking=20))
        self.lineas.append((W / 2, H * 0.665 + 240, 360, tp + 0.7, a3_fin))
        # resultado
        b2_fin = t["b3"] - 0.06
        R.append(Rotulo("ASÍ QUEDA", cin_b(112), W / 2, H * 0.13, t["b2"] + 0.12, b2_fin, tracking=16))
        self.lineas.append((W / 2, H * 0.13 + 88, 380, t["b2"] + 0.35, b2_fin))
        # cierre
        fin = self.dur + 1
        b8 = g.palabra("cierre", 0) - 0.10
        R.append(Rotulo("LAVADERO", cin_b(124), W / 2, H * 0.115, b8, fin, tracking=14))
        R.append(Rotulo("DEL 10", cin_b(160), W / 2, H * 0.115 + 158, g.palabra("cierre", 1) - 0.05, fin, color="oro",
                        tracking=18, brillo_t=b8 + 0.9))
        self.lineas.append((W / 2, H * 0.115 + 252, 460, b8 + 0.6, fin))
        R.append(Rotulo("¡TE ESPERAMOS!", cin_b(66), W / 2, H * 0.115 + 318, g.palabra("cierre", 3) - 0.08, fin,
                        tracking=10))
        R.append(Rotulo("LAVAMOS CON", cin(46), W / 2, H * 0.80, b8 + 1.2, fin, tracking=16))
        R.append(Rotulo("Toxic Shine", gv(176), W / 2, H * 0.80 + 112, b8 + 1.4, fin, modo="trazo", color="oro",
                        brillo_t=b8 + 2.3))
        R.append(Rotulo("LUXURY FOAM", cin_b(58), W / 2, H * 0.80 + 250, b8 + 1.75, fin, tracking=18))
        return R

    def oscurecer(self, f, t):
        """Degradés oscuros detrás de los textos (arriba / abajo), según el tramo."""
        def tramo(t_in, t_out):
            if t < t_in or t > t_out + 0.3:
                return 0.0
            return e_inout((t - t_in) / 0.4) * (1 - e_inout((t - t_out) / 0.3) if t > t_out else 1)
        T = {x[0]: tm.t0 for x, tm in zip(TOMAS, self.tomas)}
        g = np.zeros((H, 1), np.float32)
        ys = np.linspace(0, 1, H)[:, None].astype(np.float32)
        k = tramo(T["a1"] + 0.1, T["a2"] + 0.25)
        if k:
            g += k * 0.55 * np.exp(-((ys - 0.45) / 0.16) ** 2)
        k = tramo(T["a3"] + 0.2, T["a4"] - 0.05)
        if k:
            g += k * 0.62 * np.clip((ys - 0.50) / 0.25, 0, 1)
        k = tramo(T["b2"] + 0.05, T["b3"] - 0.06)
        if k:
            g += k * 0.55 * np.clip((0.30 - ys) / 0.22, 0, 1)
        k = tramo(T["b8"] + 0.1, self.dur + 1)
        if k:
            g += k * (0.70 * np.clip((0.37 - ys) / 0.27, 0, 1) + 0.70 * np.clip((ys - 0.70) / 0.18, 0, 1))
        if not g.any():
            return f
        return (f.astype(np.float32) * (1 - np.clip(g, 0, 0.85))[:, :, None]).astype(np.uint8)

    # ---------------------------------------------------------------- efectos
    def portal(self, t):
        """a2 con a1 adentro del emblema; la cámara se aleja desde el emblema."""
        a1, a2 = self.por_nombre["a1"], self.por_nombre["a2"]
        tl = t - a2.t0
        i2 = a2.indice(tl)
        f2 = a2.leer(i2)
        ex, ey, erx, ery = self.emblema[min(i2, len(self.emblema) - 1)]
        erx, ery = erx * 0.90, ery * 0.90             # sólo la cara del emblema (sin el aro)
        # al empezar, la elipse toca los bordes izq./der. de la pantalla y la toma 1 la llena a escala 1
        S0 = (W / 2) / erx
        q = e_inout(tl / T_PORTAL)
        s = math.exp(math.log(S0) * (1 - q))
        ax, ay = W / 2 + (ex - W / 2) * q, H / 2 + (ey - H / 2) * q
        M = np.float32([[s, 0, ax - ex * s], [0, s, ay - ey * s]])
        fondo = afin(f2, M)
        vel = abs(math.log(S0)) * (6 * q * (1 - q)) / T_PORTAL      # rapidez del zoom (para el desenfoque)
        if vel > 0.4:
            fondo = zoom_blur(fondo, min(0.05 * vel, 0.16), ax / W, ay / H)
        rad = erx * s
        fade = 1 - e_inout((tl - T_PORTAL) / 0.30)
        if fade <= 0:
            return fondo
        k = erx * s / (W / 2)                         # la toma 1 siempre cubre toda la elipse
        f1 = a1.cuadro(t - a1.t0)
        M1 = np.float32([[k, 0, ax - W / 2 * k], [0, k, ay - H / 2 * k]])
        dentro = afin(f1, M1)
        # distancia "elíptica" escalada a píxeles del radio menor
        d = np.sqrt((self.xx - ax) ** 2 + ((self.yy - ay) * erx / ery) ** 2)
        m = np.clip((rad - d) / 2.5 + 0.5, 0, 1)[..., None]
        # aro: borde oscuro + brillo, como un lente
        aro = np.exp(-((d - rad) / max(2.5, rad * 0.03)) ** 2)[..., None]
        lente = 1 - 0.30 * np.clip(d / max(rad, 1), 0, 1)[..., None] ** 3
        out = fondo.astype(np.float32) * (1 - m * fade) + dentro.astype(np.float32) * lente * m * fade
        out = out * (1 - 0.55 * aro * fade) + 255 * 0.12 * aro * fade
        return np.clip(out, 0, 255).astype(np.uint8)

    def promo(self, t):
        tm = self.por_nombre["b1"]
        tl = t - tm.t0
        i = tm.indice(tl)
        panel = tm.leer(i)
        clave = i // 6
        if clave not in self.fondo_promo:
            self.fondo_promo = {}
            fondo = cubrir(cv2.resize(panel, (PROMO_W // 4, PROMO_H // 4)))
            fondo = cv2.GaussianBlur(fondo, (0, 0), 28).astype(np.float32) * 0.42
            self.fondo_promo[clave] = fondo.astype(np.uint8)
        f = self.fondo_promo[clave].copy()
        # el panel entra con un golpe de escala y se acerca suave
        q = e_out(tl / 0.35)
        esc = (1.16 - 0.16 * q) * (1 + 0.035 * tl / tm.dur)
        pw, ph = int(PROMO_W * esc * 0.94), int(PROMO_H * esc * 0.94)
        p = cv2.resize(panel, (pw, ph), interpolation=cv2.INTER_LINEAR)
        x0, y0 = (W - pw) // 2, int(H * 0.47 - ph / 2)
        # sombra
        sh = np.zeros((H, W), np.float32)
        sh[max(y0 + 20, 0):min(y0 + ph + 20, H), max(x0, 0):min(x0 + pw, W)] = 1
        sh = cv2.GaussianBlur(sh, (0, 0), 30)
        f = (f.astype(np.float32) * (1 - 0.7 * sh[..., None])).astype(np.uint8)
        xa, xb = max(x0, 0), min(x0 + pw, W)
        f[y0:y0 + ph, xa:xb] = p[:, xa - x0:xb - x0]
        # marco dorado fino
        oro = (226, 188, 100)
        cv2.rectangle(f, (xa + 2, y0 - 6), (xb - 3, y0 + ph + 5), oro, 3, cv2.LINE_AA)
        return f

    def desliza(self, f, sig, t):
        """El recorte de 'sig' entra deslizando de costado sobre la toma actual."""
        falta = sig.t0 - t
        if falta > T_DESLIZA:
            return f
        q = e_out(1 - falta / T_DESLIZA)
        lado = 1 if sig.nombre == "a3" else -1
        dx = lado * W * 1.15 * (1 - q)
        vel = 3 * (1 - q) ** 2                       # derivada de e_out
        return pegar(f, self.recortes[sig.nombre], np.float32([[1, 0, dx], [0, 1, 0]]),
                     blur_x=min(160, 70 * vel))

    def frame(self, t):
        i = max(k for k, tm in enumerate(self.tomas) if t >= tm.t0 - 1e-9)
        tm = self.tomas[i]
        tl = t - tm.t0
        # ---- base
        if tm.entrada == "portal" and tl < T_PORTAL + 0.35:
            f = self.portal(t)
        elif tm.fuente == "promo":
            f = self.promo(t)
        else:
            f = tm.cuadro(tl)
        if tm.nombre == "a1":
            f = zoom(f, 1.0 + 0.05 * tl / tm.dur)
        if tm.nombre == "a3":                        # parallax: la botella se acerca más rápido que el fondo
            q = e_inout(tl / tm.dur)
            f = pegar(zoom(tm.leer(0), 1 + 0.035 * q, 0.5, 0.30), self.recortes["a3"],
                      np.float32([[1 + 0.08 * q, 0, -0.08 * q * W * 0.5], [0, 1 + 0.08 * q, -0.08 * q * H * 0.30]]))
        if tm.entrada == "acelera":                  # build: se cierra y se desenfoca hacia el drop
            q = e_in(tl / tm.dur)
            f = zoom_blur(zoom(f, 1 + 0.30 * q), 0.13 * q ** 1.5)
        # ---- entradas / transiciones
        if tm.entrada == "giro" and tl < 0.13:
            q = e_out(tl / 0.13)
            sg = 1 if i % 2 else -1
            f = giro_blur(f, sg * 22 * (1 - q), 1.18 - 0.18 * q, sg * 26 * (1 - q))
        if i + 1 < len(self.tomas):
            sig = self.tomas[i + 1]
            falta = sig.t0 - t
            if sig.entrada == "giro" and falta < 0.11:
                q = e_in(1 - falta / 0.11)
                sg = -1 if (i + 1) % 2 else 1
                f = giro_blur(f, sg * 22 * q, 1 + 0.18 * q, sg * 26 * q)
            if sig.entrada == "desliza":
                f = self.desliza(f, sig, t)
        if tm.entrada == "desliza" and tl < 0.10:
            f = cv2.blur(f, (int(40 * (1 - tl / 0.10)) + 1, 1))
        # ---- golpes: sacudida en cada golpe después del drop
        drop_t = DROP_GOLPE * P
        if drop_t <= t < self.por_nombre["b8"].t0:
            fase = ((t - drop_t) / (2 * P)) % 1.0
            a = 10 * math.exp(-fase * 8)
            if a > 0.6:
                f = afin(f, np.float32([[1.014, 0, -7.5 + a * math.sin(t * 77)], [0, 1.014, -13 + a * math.cos(t * 61)]]))
        # ---- color final, textos, viñeta, destellos
        f = self.oscurecer(f, t)
        f = np.ascontiguousarray(f)
        for r in self.rotulos:
            f = r.dibujar(f, t)
        for (cx, cy, l, ti, to) in self.lineas:
            f = linea_oro(f, cx, cy, l, t, ti, to)
        base.subtitulos(f, self.guion, t, self.sub_estilo, self.sub_cache)
        f = (f.astype(np.float32) * self.viñeta)
        drop_t = DROP_GOLPE * P
        flash = 0.0
        if drop_t - 0.10 <= t < drop_t:
            flash = e_in((t - (drop_t - 0.10)) / 0.10) * 0.9
        elif drop_t <= t < drop_t + 0.22:
            flash = 0.9 * (1 - e_out((t - drop_t) / 0.22))
        if flash:
            f = f * (1 - flash) + 255 * flash
        # fundido a negro al final
        if t < 0.25:
            f *= e_inout(t / 0.25)
        fin = self.dur - t
        if fin < 0.35:
            f *= max(fin / 0.35, 0)
        return np.clip(f, 0, 255).astype(np.uint8)


def armar_guion(tomas):
    g = base.Guion(GUION)
    g["gancho"]["t0"] = 0.35
    g["marca"]["t0"] = g.fin("gancho") + 0.15
    g["producto"]["t0"] = tomas["a3"].t0 + 0.15
    g["resultado"]["t0"] = tomas["b2"].t0 + 0.10
    g["cierre"]["t0"] = tomas["b8"].t0 + 0.30
    assert g.fin("marca") < tomas["a2"].t0 + 0.3 and g.fin("producto") < tomas["a4"].t0 + 0.1
    return g


def sfx(ed):
    T = ed.por_nombre
    return [(T["a2"].t0, "whoosh"), (T["a3"].t0 - T_DESLIZA, "whoosh"), (T["b1"].t0, "golpe"),
            (T["b2"].t0 - T_DESLIZA, "whoosh")] + [(T[n].t0 - 0.11, "whoosh") for n in ("b3", "b4", "b5", "b6", "b7", "b8")]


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
    wav = base.mezclar_audio(ed.dur, ed.guion, MUSICA, MUSICA_DESDE, sfx(ed), os.path.join(out, "_mezcla.wav"),
                             nivel_musica=-18)
    tmp = os.path.join(out, "_video.mp4")
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "16",
                          "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for k in range(int(round(ed.dur * FPS))):
        p.stdin.write(np.ascontiguousarray(ed.frame(k / FPS)).tobytes())
    p.stdin.close()
    p.wait()
    final = os.path.join(out, "lavadero_del_10_cine_voz.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "libx264",
                    "-preset", "slow", "-crf", "19", "-maxrate", "10M", "-bufsize", "20M", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", final], check=True)
    os.remove(tmp)
    os.remove(wav)
    print("Listo:", final, round(ed.dur, 2), "s")


if __name__ == "__main__":
    if "--preparar" in sys.argv:
        solo = sys.argv[sys.argv.index("--solo") + 1].split(",") if "--solo" in sys.argv else None
        preparar(sys.argv[sys.argv.index("--preparar") + 1], solo)
    else:
        render()
