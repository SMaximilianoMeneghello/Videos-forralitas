"""Lavadero del 10 · Toxic Shine Luxury Foam — PUBLICIDAD con locución.
Estilo publicitario alegre (nada de cine): colores vivos, fondo de rayos azules, burbujas de jabón, stickers
amarillos que rebotan, subtítulos karaoke, packshot del producto, transición "secador" de la espuma al auto
limpio, destellos y cierre con los nombres. Voz es-AR-TomasNeural, música "Funky Chunk" con ducking.

python promo.py --preparar <carpeta de subidas>   → material/
python promo.py --cuadros 1 2.5 4                  → previas/
python promo.py                                     → final/lavadero_del_10_publicidad.mp4
"""
import glob
import math
import os
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, os.path.join(RAIZ, "forralitas_categorias"))
import base  # noqa: E402  (voz, subtítulos, mezcla; cambia el cwd)
import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

W, H, FPS = base.W, base.H, base.FPS
FPS_SRC = 60
MAT = os.path.join(AQUI, "material")
MUSICA = os.path.join(AQUI, "musica", "Funky_Chunk.mp3")
P = 0.52170                    # un golpe de la música (115 BPM)
MUSICA_DESDE = 0.5785 + 16 * P  # arranca en un golpe
e_out, e_inout, e_back, prog, clamp01 = base.e_out, base.e_inout, base.e_back, base.prog, base.clamp01
blit, caja, T, centrar = base.blit, base.caja, base.T, base.centrar
ANTON, LILITA, BALOO = base.ANTON, base.LILITA, base.BALOO

AMARILLO = (255, 212, 0)
AZUL = (10, 54, 150)
AZUL_OSC = (6, 30, 92)
CELESTE = (0, 178, 255)
BLANCO = (255, 255, 255)

GUION = [
    ("gancho", "¿Tu auto pide a gritos un lavado?", "¿Tu *auto* pide | a *gritos* un *lavado?*"),
    ("marca", "¡Traelo a Lavadero del Diez!", "_ _ _ _ _"),
    ("espuma", "Lo lavamos con Tócsic Sháin Lácshuri Fóam, una espuma que cubre todo el auto.",
     "_ _ _ _ _ _ _ | una *espuma* que *cubre* | todo el *auto.*"),
    ("resultado", "Y mirá cómo queda: ¡limpio, brillante y de diez!", "Y *mirá* cómo queda: | *¡limpio,* *brillante* _ _ _"),
    ("cierre", "Lavadero del Diez. ¡Te esperamos!", "_ _ _ _ _"),
]

# tomas de video: nombre → (video, desde, segundos de fuente a extraer)
VIDEOS = {
    "spray": ("WA0168", 0.62, 3.2),     # espuma cayendo sobre el parabrisas, botella en el capó
    "auto_espuma": ("WA0162", 1.30, 2.4),
    "emblema": ("WA0168", 5.30, 1.6),
    "capot": ("WA0168", 8.80, 2.0),
    "limpio1": ("WA0161", 2.60, 3.2),   # frente limpio
    "limpio2": ("WA0165", 2.40, 2.0),
    "limpio3": ("WA0167", 0.40, 2.0),
    "limpio4": ("WA0159", 0.20, 2.0),
}
FOTOS = {"botella": "07f24d58", "auto": "46536f26"}


def realzar(rgb):
    return base.realzar(rgb, sat=1.28, cont=0.10, brillo=1.06)


def cubrir(img):
    ih, iw = img.shape[:2]
    s = max(W / iw, H / ih)
    nw, nh = int(round(iw * s)), int(round(ih * s))
    im = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_LANCZOS4 if s > 1 else cv2.INTER_AREA)
    x0, y0 = (nw - W) // 2, (nh - H) // 2
    return im[y0:y0 + H, x0:x0 + W]


# ================================================================== preparación
def preparar(origen):
    from rembg import new_session, remove
    for nombre, (clave, desde, largo) in VIDEOS.items():
        d = os.path.join(MAT, nombre)
        os.makedirs(d, exist_ok=True)
        for v in glob.glob(os.path.join(d, "*.jpg")):
            os.remove(v)
        src = [f for f in glob.glob(os.path.join(origen, "*.mp4")) if clave in f][0]
        filtro = (f"fps={FPS_SRC},scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,"
                  f"crop={W}:{H},hqdn3d=1.2:1.2:2:2,unsharp=5:5:0.55")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{desde:.3f}", "-t", f"{largo:.3f}", "-i", src,
                        "-vf", filtro, "-q:v", "2", os.path.join(d, "%04d.jpg")], check=True)
        for v in sorted(glob.glob(os.path.join(d, "*.jpg"))):
            im = cv2.cvtColor(cv2.imread(v), cv2.COLOR_BGR2RGB)
            cv2.imwrite(v, cv2.cvtColor(realzar(im), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 95])
        print(nombre, len(os.listdir(d)))
    ses = new_session("isnet-general-use")
    for nombre, clave in FOTOS.items():
        src = [f for f in glob.glob(os.path.join(origen, "*.jpg")) if os.path.basename(f).startswith(clave)][0]
        img = realzar(cubrir(np.asarray(Image.open(src).convert("RGB"))))
        Image.fromarray(img).save(os.path.join(MAT, f"foto_{nombre}.jpg"), quality=95)
        m = np.asarray(remove(Image.fromarray(img), session=ses, only_mask=True)).astype(np.float32) / 255
        if nombre == "auto":                      # sin el gazebo rojo ni la mancha de agua
            m[:int(0.295 * H)] = 0
            m[int(0.785 * H):] = 0
        n, lab, st, _ = cv2.connectedComponentsWithStats((m > 0.5).astype(np.uint8))
        if n > 2:
            k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
            m *= cv2.dilate((lab == k).astype(np.uint8), np.ones((9, 9), np.uint8)).astype(np.float32)
        m = cv2.GaussianBlur(cv2.erode(m, np.ones((3, 3), np.uint8)), (0, 0), 1.0)
        ys, xs = np.where(m > 0.05)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        rgba = np.dstack([img, (m * 255).astype(np.uint8)])[y0:y1, x0:x1]
        Image.fromarray(rgba, "RGBA").save(os.path.join(MAT, f"recorte_{nombre}.png"))
        print("recorte", nombre, rgba.shape)


# ================================================================== piezas gráficas
def sprite_png(ruta, alto):
    im = Image.open(ruta).convert("RGBA")
    im = im.resize((int(im.width * alto / im.height), alto), Image.LANCZOS)
    a = np.asarray(im, np.float32)
    a[..., :3] *= a[..., 3:4] / 255
    a[..., 3] /= 255
    return a


def burbuja(d):
    """Burbuja de jabón (sprite premultiplicado d x d): borde iridiscente, brillo arriba a la izquierda."""
    s = 4
    D = d * s
    yy, xx = np.mgrid[0:D, 0:D].astype(np.float32)
    c = D / 2
    r = np.sqrt((xx - c) ** 2 + (yy - c) ** 2) / (D / 2 - 2)
    ang = np.arctan2(yy - c, xx - c)
    aro = np.clip(1 - np.abs(r - 0.93) / 0.10, 0, 1) ** 1.5
    cuerpo = np.clip((1 - r) * 12, 0, 1) * 0.06
    a = np.clip(aro * 0.75 + cuerpo + np.clip(r - 0.6, 0, 0.4) * 0.35 * (r < 1), 0, 1) * (r < 1.02)
    tono = np.stack([0.75 + 0.25 * np.sin(ang * 1 + 0.0), 0.85 + 0.15 * np.sin(ang * 1 + 2.1),
                     0.95 + 0.05 * np.sin(ang * 1 + 4.2)], -1) * 255
    brillo = np.exp(-(((xx - c * 0.62) / (D * 0.10)) ** 2 + ((yy - c * 0.58) / (D * 0.07)) ** 2))
    rgb = tono * (1 - brillo[..., None]) + 255 * brillo[..., None]
    a = np.clip(a + brillo * 0.9, 0, 1)
    spr = np.dstack([rgb * a[..., None], a]).astype(np.float32)
    return cv2.resize(spr, (d, d), interpolation=cv2.INTER_AREA)


def estrella(d, col=(255, 255, 255)):
    """Destello de 4 puntas."""
    s = 4
    D = d * s
    yy, xx = np.mgrid[0:D, 0:D].astype(np.float32)
    c = D / 2
    x, y = np.abs(xx - c) / c, np.abs(yy - c) / c
    v = np.clip(1 - (x ** 0.5 + y ** 0.5) / 1.0, 0, 1) ** 1.6
    glow = np.exp(-((x ** 2 + y ** 2) / 0.05)) * 0.8
    a = np.clip(v * 1.4 + glow, 0, 1)
    spr = np.dstack([np.full((D, D, 3), col, np.float32) * a[..., None], a])
    return cv2.resize(spr, (d, d), interpolation=cv2.INTER_AREA)


def sticker(txt, tam, col_txt, col_caja, fuente=LILITA, pad_x=0.55, ang=0.0):
    s = T(txt, fuente, tam, col_txt)
    pw = int(tam * pad_x)
    w, h = s.shape[1] - int(tam * 0.7) + 2 * pw, int(tam * 1.45)
    b = caja(w, h, int(h * 0.28), col_caja)
    b = centrar(b, s, w / 2, h / 2 + tam * 0.03)
    sh = base.sombra(b, 12, 0.35)
    return b, sh, ang


def insignia_10(d, arriba="DEL", abajo="10"):
    """Insignia redonda amarilla con aro blanco: DEL / 10."""
    im = np.zeros((d, d, 4), np.float32)
    m_ext = base.mascara_circulo(d)
    im[..., :3] = np.float32(BLANCO) * m_ext[..., None]
    im[..., 3] = m_ext
    di = int(d * 0.88)
    m_int = base.mascara_circulo(di)
    o = (d - di) // 2
    reg = im[o:o + di, o:o + di]
    reg[..., :3] = reg[..., :3] * (1 - m_int[..., None]) + np.float32(AMARILLO) * m_int[..., None]
    im = base.centrar(im, T(arriba, ANTON, int(d * 0.17), AZUL, sombra=0.0), d / 2, d * 0.25)
    im = base.centrar(im, T(abajo, ANTON, int(d * 0.52), AZUL, sombra=0.0), d / 2, d * 0.58)
    return im


class Rayos:
    """Fondo de rayos que giran (azules), calculado a media resolución."""

    def __init__(self, c1, c2, n=14, cy=0.45):
        w, h = W // 2, H // 2
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        self.th = np.arctan2(yy - h * cy, xx - w / 2)
        r = np.sqrt((xx - w / 2) ** 2 + (yy - h * cy) ** 2) / math.hypot(w / 2, h / 2)
        self.osc = (1 - 0.55 * np.clip(r, 0, 1) ** 1.3)[..., None]
        self.glow = np.exp(-(r / 0.35) ** 2)[..., None]
        self.c1, self.c2, self.n = np.float32(c1), np.float32(c2), n

    def __call__(self, t, vel=0.25):
        v = 0.5 + 0.5 * np.tanh(4 * np.sin(self.n * self.th + t * vel * 2))
        col = self.c1 * (1 - v[..., None]) + self.c2 * v[..., None]
        col = col * self.osc + 90 * self.glow
        return cv2.resize(np.clip(col, 0, 255).astype(np.uint8), (W, H), interpolation=cv2.INTER_LINEAR)


# ================================================================== el video
class Publicidad:
    def __init__(self):
        g = self.guion = base.Guion(GUION)
        t = 0.35
        for k in g.orden:
            pausa = {"gancho": 0.0, "marca": 0.12, "espuma": 0.30, "resultado": 0.35, "cierre": 0.85}[k]
            t += pausa
            g[k]["t0"] = t
            t += g[k]["dur"]
        self.dur = g.fin("cierre") + 2.6
        self.musica, self.musica_inicio = MUSICA, MUSICA_DESDE
        golpe = lambda x: round(x / P) * P if abs(round(x / P) * P - x) < 0.16 else x
        # cortes
        self.c_marca = golpe(g["marca"]["t0"] - 0.12)                   # burbuja → tarjeta de la marca
        self.c_pack = golpe(g["espuma"]["t0"] - 0.10)                    # packshot del producto
        self.c_esp = golpe(g.palabra("espuma", 7) - 0.10)                 # "una espuma..." → tomas con espuma
        self.c_limpio = g["resultado"]["t0"] - 0.05                       # secador → auto limpio
        self.c_cierre = golpe(g["cierre"]["t0"] - 0.25)
        fin_esp = self.c_limpio
        paso = (fin_esp - self.c_esp) / 3
        self.espumas = [("auto_espuma", self.c_esp), ("emblema", self.c_esp + paso), ("capot", self.c_esp + 2 * paso)]
        paso = (self.c_cierre - self.c_limpio) / 4
        self.limpios = [(f"limpio{i + 1}", self.c_limpio + i * paso) for i in range(4)]
        # material
        self.frames = {n: sorted(glob.glob(os.path.join(MAT, n, "*.jpg"))) for n in VIDEOS}
        self.cache = {}
        self.botella = sprite_png(os.path.join(MAT, "recorte_botella.png"), int(H * 0.50))
        self.botella_ch = sprite_png(os.path.join(MAT, "recorte_botella.png"), int(H * 0.27))
        self.auto = sprite_png(os.path.join(MAT, "recorte_auto.png"), int(H * 0.30))
        self.auto = cv2.resize(self.auto, (960, int(self.auto.shape[0] * 960 / self.auto.shape[1])))
        self.rayos = Rayos(AZUL_OSC, AZUL)
        self.rayos_cel = Rayos((0, 120, 220), CELESTE, n=16, cy=0.42)
        rng = np.random.default_rng(7)
        self.burbujas = [dict(x=rng.uniform(-40, W + 40), vel=rng.uniform(140, 420), d=int(rng.choice([28, 40, 56, 72, 96, 120])),
                              fase=rng.uniform(0, 10), bam=rng.uniform(10, 40), off=rng.uniform(0, H + 300))
                         for _ in range(60)]
        self.spr_burbuja = {d: burbuja(d) for d in {b["d"] for b in self.burbujas}}
        self.spr_estrella = {d: estrella(d) for d in (60, 90, 130)}
        # textos
        self.t_lavadero = T("LAVADERO", ANTON, 170, BLANCO, trazo=0, sombra=0.6, esp=6)
        self.t_lavadero_ch = T("LAVADERO", ANTON, 118, BLANCO, sombra=0.6, esp=5)
        self.insignia = insignia_10(560)
        self.insignia_ch = cv2.resize(self.insignia, (310, 310), interpolation=cv2.INTER_AREA)
        self.st_lo = sticker("LO LAVAMOS CON", 64, AZUL_OSC, BLANCO, ang=3)
        self.st_toxic = sticker("TOXIC SHINE", 112, BLANCO, AZUL, fuente=ANTON, ang=-4)
        self.st_luxury = sticker("LUXURY FOAM", 96, AZUL_OSC, AMARILLO, fuente=ANTON, ang=3)
        self.st_mira = sticker("¡MIRÁ CÓMO QUEDA!", 84, AZUL_OSC, AMARILLO, ang=-3)
        self.st_de10 = self._de10()
        self.st_lavamos = sticker("LAVAMOS CON TOXIC SHINE · LUXURY FOAM", 50, AZUL_OSC, BLANCO)
        self.st_espera = sticker("¡TE ESPERAMOS!", 104, AZUL_OSC, AMARILLO, fuente=ANTON, ang=-3)
        self.sub_cache = {}
        self.sub_estilo = dict(fuente=LILITA, tam=112, color=BLANCO, resaltado=AMARILLO, y=int(H * 0.80),
                               caja=None, trazo=9, trazo_col=AZUL_OSC, sombra=0.5)

    def _de10(self):
        return cv2.resize(insignia_10(560, "¡DE", "10!"), (340, 340), interpolation=cv2.INTER_AREA)

    # ---------------------------------------------------------------- tomas
    def video(self, nombre, tl, vel=1.0):
        fs = self.frames[nombre]
        i = int(min(max(tl * vel * FPS_SRC, 0), len(fs) - 1))
        k = (nombre, i)
        if k not in self.cache:
            if len(self.cache) > 12:
                self.cache.clear()
            self.cache[k] = cv2.cvtColor(cv2.imread(fs[i]), cv2.COLOR_BGR2RGB)
        return self.cache[k].copy()

    def escena(self, t):
        """Devuelve (cuadro base, nombre de escena, tiempo local)."""
        if t < self.c_marca:
            return self.video("spray", t, 0.9), "spray", t
        if t < self.c_pack:
            return self.rayos(t), "marca", t - self.c_marca
        if t < self.c_esp:
            return self.rayos_cel(t), "pack", t - self.c_pack
        if t < self.c_limpio:
            for n, t0 in reversed(self.espumas):
                if t >= t0:
                    return self.video(n, t - t0, 0.85), n, t - t0
        if t < self.c_cierre:
            for n, t0 in reversed(self.limpios):
                if t >= t0:
                    return self.video(n, t - t0, 0.8 if n == "limpio1" else 1.0), n, t - t0
        return self.rayos(t), "cierre", t - self.c_cierre

    # ---------------------------------------------------------------- dibujo
    def burbujas_capa(self, f, t, cuantas, alfa=0.85):
        for b in self.burbujas[:cuantas]:
            y = H + 150 - ((t * b["vel"] + b["off"]) % (H + 300))
            x = b["x"] + math.sin(t * 2 + b["fase"]) * b["bam"]
            blit(f, self.spr_burbuja[b["d"]], x, y, alpha=alfa)

    def destellos(self, f, t, t0, semilla):
        rng = np.random.default_rng(semilla)
        for k in range(4):
            x, y = rng.uniform(0.15, 0.85) * W, rng.uniform(0.35, 0.62) * H
            ti = t0 + 0.15 + k * 0.22
            q = (t - ti) / 0.55
            if 0 <= q <= 1:
                esc = math.sin(math.pi * q)
                d = int(rng.choice([60, 90, 130]))
                blit(f, self.spr_estrella[d], x, y, alpha=esc, escala=max(esc, 0.05), ang=q * 90)

    def pegar_sticker(self, f, st, cx, cy, ti, t, sal=None):
        if t < ti or (sal is not None and t > sal + 0.25):
            return
        spr, sh, ang = st
        q = prog(t, ti, 0.30)
        a = clamp01(q * 4)
        if sal is not None and t > sal:
            a *= 1 - (t - sal) / 0.25
        esc = max(e_back(q, 2.4), 0.02)
        blit(f, sh, cx + 6, cy + 12, alpha=a, escala=esc, ang=ang)
        blit(f, spr, cx, cy, alpha=a, escala=esc, ang=ang)

    def frame(self, t):
        g = self.guion
        f, esc, tl = self.escena(t)
        f = np.ascontiguousarray(f)
        # --- golpe de zoom al entrar en cada toma de video (salvo la primera)
        if esc in dict(self.espumas) or (esc in dict(self.limpios) and esc != "limpio1"):
            if tl < 0.15:
                q = e_out(tl / 0.15)
                z = 1.12 - 0.12 * q
                f = cv2.warpAffine(f, np.float32([[z, 0, (1 - z) * W / 2], [0, z, (1 - z) * H / 2]]), (W, H),
                                   borderMode=cv2.BORDER_REFLECT)
        # --- escenas gráficas
        if esc == "spray":
            self.burbujas_capa(f, t, 14, 0.7)
        elif esc == "marca":
            self.burbujas_capa(f, t, 45)
            ti = g.palabra("marca", 2) - 0.05
            q = prog(t, ti, 0.32)
            blit(f, self.t_lavadero, W / 2, H * 0.27 + (1 - e_out(q)) * -120, alpha=clamp01(q * 3))
            ti2 = g.palabra("marca", 3) - 0.05
            q2 = prog(t, ti2, 0.42)
            if q2 > 0:
                esc_i = max(e_back(q2, 2.2), 0.02) * (1 + 0.03 * math.sin((t - ti2) * 6))
                blit(f, base.sombra(self.insignia, 20, 0.45), W / 2 + 10, H * 0.53 + 22, alpha=clamp01(q2 * 3),
                     escala=esc_i)
                blit(f, self.insignia, W / 2, H * 0.53, alpha=clamp01(q2 * 3), escala=esc_i, ang=(1 - e_out(q2)) * -25)
        elif esc == "pack":
            self.burbujas_capa(f, t, 50)
            q = prog(tl, 0.0, 0.45)
            bob = math.sin(tl * 3) * 12
            blit(f, base.sombra(self.botella, 26, 0.5), W / 2 + 16, H * 0.53 + 30 + bob, alpha=clamp01(q * 3))
            blit(f, self.botella, W / 2, H * 0.53 + (1 - e_back(q, 1.6)) * 900 + bob, ang=(1 - e_out(q)) * 12)
            self.pegar_sticker(f, self.st_lo, W / 2, H * 0.085, self.c_pack + 0.05, t)
            self.pegar_sticker(f, self.st_toxic, W * 0.5, H * 0.175, g.palabra("espuma", 3) - 0.04, t)
            self.pegar_sticker(f, self.st_luxury, W * 0.5, H * 0.875, g.palabra("espuma", 5) - 0.04, t)
            self.destellos(f, t, self.c_pack + 0.5, 3)
        elif esc in dict(self.espumas):
            self.burbujas_capa(f, t, 22, 0.8)
        elif esc in dict(self.limpios):
            self.destellos(f, t, dict(self.limpios)[esc], hash(esc) % 100)
            if esc == "limpio1":
                self.pegar_sticker(f, self.st_mira, W / 2, H * 0.14, g["resultado"]["t0"] + 0.05, t,
                                   sal=g.palabra("resultado", 4) - 0.1)
            td = g.palabra("resultado", 8) - 0.05             # "diez"
            if t >= td:
                q = prog(t, td, 0.30)
                b = self.st_de10
                esc_i = max(e_back(q, 2.6), 0.02)
                X, Y = W * 0.64, H * 0.20
                blit(f, base.sombra(b, 16, 0.45), X + 8, Y + 16, alpha=clamp01(q * 3), escala=esc_i)
                blit(f, b, X, Y, alpha=clamp01(q * 3), escala=esc_i, ang=(1 - q) * 40 + 8)
        elif esc == "cierre":
            self.burbujas_capa(f, t, 45)
            ti = self.c_cierre
            q = prog(t, ti + 0.05, 0.35)
            blit(f, self.t_lavadero_ch, W / 2, H * 0.072 + (1 - e_out(q)) * -100, alpha=clamp01(q * 3))
            q = prog(t, g.palabra("cierre", 1) - 0.05, 0.40)
            blit(f, self.insignia_ch, W / 2, H * 0.192, alpha=clamp01(q * 3), escala=max(e_back(q, 2.2), 0.02),
                 ang=(1 - e_out(q)) * -25)
            q = prog(t, ti + 0.25, 0.55)
            dx = (1 - e_out(q)) * -W * 1.2
            blit(f, base.sombra(self.auto, 24, 0.5), W / 2 + dx + 10, H * 0.525 + 40, alpha=clamp01(q * 3))
            blit(f, self.auto, W / 2 + dx, H * 0.525)
            q = prog(t, ti + 0.55, 0.45)
            blit(f, base.sombra(self.botella_ch, 16, 0.5), W * 0.84 + 8, H * 0.60 + 18, alpha=clamp01(q * 3))
            blit(f, self.botella_ch, W * 0.84, H * 0.60 + (1 - e_back(q, 1.8)) * 600, ang=-6)
            self.pegar_sticker(f, self.st_lavamos, W / 2, H * 0.765, ti + 0.75, t)
            self.pegar_sticker(f, self.st_espera, W / 2, H * 0.875, g.palabra("cierre", 3) - 0.05, t)
            self.destellos(f, t, ti + 0.9, 11)
        # --- subtítulos karaoke
        base.subtitulos(f, g, t, self.sub_estilo, self.sub_cache)
        # --- transiciones
        f = self.transiciones(f, t)
        if t < 0.2:
            f = (f.astype(np.float32) * e_inout(t / 0.2)).astype(np.uint8)
        if self.dur - t < 0.3:
            f = (f.astype(np.float32) * max((self.dur - t) / 0.3, 0)).astype(np.uint8)
        return f

    def transiciones(self, f, t):
        # burbuja que se agranda (iris) hacia la tarjeta de la marca y hacia el cierre
        for c in (self.c_marca, self.c_cierre):
            if c - 0.32 <= t < c:
                q = e_inout((t - (c - 0.32)) / 0.32)
                sig = self._render_sin_trans(c + 0.001 + (t - c))
                f = self._iris(f, sig, q)
        # secador: barra que barre de arriba hacia abajo, arriba queda el auto limpio
        c = self.c_limpio
        if c - 0.05 <= t < c + 0.40:
            q = e_inout((t - (c - 0.05)) / 0.45)
            if t < c:
                limpio = self.video("limpio1", 0.0, 0.8)
                espuma = f
            else:
                limpio = f
                espuma = self.video("capot", t - self.espumas[2][1], 0.85)
            f = self._secador(espuma, limpio, q)
        return f

    def _render_sin_trans(self, t):
        """El cuadro de la escena siguiente (sin transiciones ni subtítulos), para las transiciones."""
        f, esc, tl = self.escena(t)
        f = np.ascontiguousarray(f)
        if esc in ("marca", "cierre"):
            self.burbujas_capa(f, t, 45)
        return f

    def _iris(self, a, b, q):
        R = math.hypot(W, H) / 2 * 1.05 * q
        if R < 2:
            return a
        yy, xx = np.ogrid[0:H, 0:W]
        d = np.sqrt((xx - W / 2) ** 2 + (yy - H * 0.5) ** 2).astype(np.float32)
        m = np.clip((R - d) / 3 + 0.5, 0, 1)[..., None]
        aro = np.exp(-((d - R) / 9) ** 2)[..., None]
        out = a.astype(np.float32) * (1 - m) + b.astype(np.float32) * m
        out = out * (1 - aro * 0.9) + np.float32([235, 250, 255]) * aro * 0.9
        return np.clip(out, 0, 255).astype(np.uint8)

    def _secador(self, espuma, limpio, q):
        pos = -0.15 * H + q * 1.35 * H
        yy, xx = np.ogrid[0:H, 0:W]
        linea = pos + (xx - W / 2) * math.tan(math.radians(-7))
        d = (yy - linea).astype(np.float32)
        m = np.clip(-d / 3 + 0.5, 0, 1)[..., None]           # arriba de la barra: limpio
        out = espuma.astype(np.float32) * (1 - m) + limpio.astype(np.float32) * m
        barra = np.clip(1 - np.abs(d - 8) / 18, 0, 1)[..., None]
        brillo = np.exp(-((d + 4) / 5) ** 2)[..., None]
        out = out * (1 - barra) + np.float32(AZUL_OSC) * barra
        out = out * (1 - brillo * 0.8) + np.float32([200, 240, 255]) * brillo * 0.8
        sombra = np.clip(1 - (d - 26) / 50, 0, 1) * (d > 26)
        out *= 1 - 0.25 * sombra[..., None]
        return np.clip(out, 0, 255).astype(np.uint8)

    def sfx(self):
        g = self.guion
        s = [(self.c_marca - 0.32, "whoosh"), (g.palabra("marca", 3) - 0.02, "golpe"),
             (self.c_pack, "pop"), (g.palabra("espuma", 3) - 0.04, "pop"), (g.palabra("espuma", 5) - 0.04, "pop"),
             (self.c_limpio - 0.05, "whoosh"), (g.palabra("resultado", 8) - 0.04, "golpe"),
             (self.c_cierre - 0.32, "whoosh"), (g.palabra("cierre", 3) - 0.04, "pop")]
        s += [(t0, "pop") for _, t0 in self.espumas[1:]] + [(t0, "pop") for _, t0 in self.limpios[1:]]
        return s


def render():
    v = Publicidad()
    print("duración", round(v.dur, 2), {k: (round(x["t0"], 2), round(x["dur"], 2)) for k, x in v.guion.v.items()})
    if "--cuadros" in sys.argv:
        d = os.path.join(AQUI, "previas")
        os.makedirs(d, exist_ok=True)
        for s in [float(x) for x in sys.argv[sys.argv.index("--cuadros") + 1:]]:
            Image.fromarray(v.frame(s)).save(os.path.join(d, f"{s:05.2f}.png"))
        return
    out = os.path.join(AQUI, "final")
    os.makedirs(out, exist_ok=True)
    wav = base.mezclar_audio(v.dur, v.guion, MUSICA, MUSICA_DESDE, v.sfx(), os.path.join(out, "_mezcla.wav"),
                             nivel_musica=-21)
    tmp = os.path.join(out, "_video.mp4")
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "16",
                          "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for k in range(int(round(v.dur * FPS))):
        p.stdin.write(np.ascontiguousarray(v.frame(k / FPS)).tobytes())
    p.stdin.close()
    p.wait()
    final = os.path.join(out, "lavadero_del_10_publicidad.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "libx264",
                    "-preset", "slow", "-crf", "19", "-maxrate", "10M", "-bufsize", "20M", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", final],
                   check=True)
    os.remove(tmp)
    os.remove(wav)
    print("Listo:", final)


if __name__ == "__main__":
    if "--preparar" in sys.argv:
        preparar(sys.argv[sys.argv.index("--preparar") + 1])
    else:
        render()
