"""Video "¡Muchas gracias a nuestros clientes!" — Forrajería Forralitas (vertical 1080x1920).

Diseño nuevo: "carteles de ruta". Como los carteles ALFA / MAÍZ que el local tiene sobre la Ruta 305, el
agradecimiento aparece en carteles viales verdes (borde blanco reflectivo, letra de ruta) sobre pórticos, con
una ruta en perspectiva que avanza abajo, el escudo RUTA 305 y el mojón KM 7,5 arriba, y un cartel amarillo
de prevención "PRODUCTOS DE 1ERA CALIDAD". Las fotos y el video de la entrega van en un panel con borde blanco;
los fardos de alfa se llevan a un verde natural (verde_fardos.py).

python gracias.py --cuadros 1 5 9    → previas/gracias/
python gracias.py                    → final/gracias_clientes_9x16.mp4 (una sola versión, con voz)
"""
import math
import os
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "forralitas_categorias"))
sys.path.insert(0, AQUI)
import base  # noqa: E402  (cambia el cwd: usar rutas absolutas)
import verde_fardos  # noqa: E402

base.SALIDA = os.path.join(AQUI, "final")
fp = base.fp
W, H, FPS = base.W, base.H, base.FPS
T, blit, caja, centrar, sombra, sobre = base.T, base.blit, base.caja, base.centrar, base.sombra, base.sobre
prog, clamp01, e_out, e_inout, e_back = base.prog, base.clamp01, base.e_out, base.e_inout, base.e_back
MONT, ANTON = base.MONT, base.ANTON

MATERIAL = "/root/.claude/uploads/27a3b752-7d28-5208-b7b7-ec0a8889f8fe"
F_RUTA = os.path.join(MATERIAL, "bcd99209-image.jpg")        # ruta con los carteles MAÍZ / ALFA
F_CARTEL = os.path.join(MATERIAL, "26959053-image.jpg")      # cartel ALFA
F_ENTREGA = os.path.join(MATERIAL, "f8b81c8b-image.jpg")     # descarga de fardos en el corral
F_PILA = os.path.join(MATERIAL, "83aae224-image.jpg")        # fardos apilados y el caballo palomino
V_ENTREGA = os.path.join(MATERIAL, "ba0ba56c-251071.mp4")
MUSICA = os.path.join(AQUI, "musica", "Wholesome.mp3")
FUENTES = os.path.join(AQUI, "fuentes")
NEGRA = os.path.join(FUENTES, "OverpassBlack.ttf")
BOLD = os.path.join(FUENTES, "OverpassBold.ttf")
SEMI = os.path.join(FUENTES, "OverpassSemi.ttf")

VERDE_VIAL = (0, 102, 58)
BLANCO = (250, 250, 246)
AMARILLO = (252, 196, 0)
NEGRO = (18, 18, 18)

GUION = [
    ("gracias", "¡Muchas gracias a todos nuestros clientes!", "_ _ _ _ _ _"),
    ("confiar", "Gracias por confiar en nosotros, y en nuestros productos de primera calidad.",
     " ".join(["_"] * 12)),
    ("entrega", "Cada entrega, y cada fardo de alfa, es para ustedes.", " ".join(["_"] * 10)),
    ("marca", "Forrajería Forralitas, siempre a tu lado.", " ".join(["_"] * 6)),
    ("fin", "Estamos en Ruta trescientos cinco, kilómetro siete y medio, Las Talitas. ¡Te esperamos!",
     " ".join(["_"] * 13)),
]

# panel de fotos/video, cartel, ruta
PX, PY, PW, PH = 540, 525, 1000, 640
CY_CARTEL, CW, CH = 1095, 980, 400
HORIZONTE = 1395


# ================================================================== piezas
def texto(txt, fuente, tam, col=BLANCO, esp=0):
    s = T(txt, fuente, tam, col, esp=esp)
    ys, xs = np.nonzero(s[..., 3] > 0.01)
    return s[ys.min():ys.max() + 1, xs.min():xs.max() + 1].copy()


def ajustar(txt, fuente, tam, max_w):
    return base.ajustar(txt, fuente, tam, max_w)


def chapa(w, h, fondo, borde, r=30, inset=13, grosor=8, brillo=True):
    """Chapa de cartel vial: fondo, filete reflectivo interior y un brillo suave de arriba hacia abajo."""
    spr = caja(w, h, r, fondo)
    if brillo:
        g = np.linspace(1.10, 0.90, h, dtype=np.float32)[:, None, None]
        spr[..., :3] = np.clip(spr[..., :3] * g, 0, 255)
    ext = caja(w - 2 * inset, h - 2 * inset, r - inset // 2, borde)
    hueco = caja(w - 2 * (inset + grosor), h - 2 * (inset + grosor), r - inset // 2 - grosor // 2, (0, 0, 0))
    a = ext[..., 3].copy()
    a[grosor:a.shape[0] - grosor, grosor:a.shape[1] - grosor] *= 1 - hueco[..., 3]
    anillo = np.zeros((h, w), np.float32)
    anillo[inset:h - inset, inset:w - inset] = a
    spr[..., :3] = spr[..., :3] * (1 - anillo[..., None]) + np.array(borde, np.float32) * anillo[..., None] * spr[..., 3:4]
    return spr


def cartel_verde(lineas, w=CW, h=CH, extra=None):
    """lineas: [(texto, fuente, tam, cy relativo 0..1)] → (cartel completo, lista de sprites de cada línea)."""
    c = chapa(w, h, VERDE_VIAL, BLANCO)
    sprs = []
    for txt, f, tam, cy in lineas:
        s = texto(txt, f, ajustar(txt, f, tam, w - 120), BLANCO)
        sprs.append((s, w / 2, h * cy))
    if extra:
        sprs += extra
    return c, sprs


def rombo(lado=300):
    """Cartel amarillo de prevención (cuadrado girado 45°) con PRODUCTOS / DE 1ERA / CALIDAD."""
    d = int(lado * math.sqrt(2)) + 20
    ss = 3
    m = np.zeros((d * ss, d * ss), np.uint8)
    c = d * ss / 2

    def poly(r):
        return np.array([(c, c - r), (c + r, c), (c, c + r), (c - r, c)], np.int32)
    R = (d / 2 - 6) * ss
    cv2.fillPoly(m, [poly(R)], 255, cv2.LINE_AA)
    a = cv2.resize(m, (d, d), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    m2 = np.zeros_like(m)
    cv2.fillPoly(m2, [poly(R - 16 * ss)], 255, cv2.LINE_AA)
    cv2.fillPoly(m2, [poly(R - 26 * ss)], 0, cv2.LINE_AA)
    an = cv2.resize(m2, (d, d), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    rgb = np.ones((d, d, 3), np.float32) * np.array(AMARILLO, np.float32)
    g = np.linspace(1.08, 0.92, d, dtype=np.float32)[:, None, None]
    rgb = np.clip(rgb * g, 0, 255)
    rgb = rgb * (1 - an[..., None]) + np.array(NEGRO, np.float32) * an[..., None]
    spr = np.dstack([rgb * a[..., None], a])
    for txt, tam, dy in (("PRODUCTOS", 36, -56), ("DE 1ERA", 56, 2), ("CALIDAD", 42, 58)):
        s = texto(txt, NEGRA, tam, NEGRO)
        spr = centrar(spr, s, d / 2, d / 2 + dy)
    return spr


def escudo(alto=170):
    """Escudo de ruta: blanco con borde negro, RUTA arriba y 305 grande."""
    w = int(alto * 0.86)
    ss = 3
    m = np.zeros((alto * ss, w * ss), np.uint8)
    pts = []
    for k in range(41):
        th = math.pi * k / 40
        pts.append((w * ss / 2 + (w * ss / 2 - 4) * math.cos(th), alto * ss * 0.55 + alto * ss * 0.43 * math.sin(th)))
    pts = [(4, alto * ss * 0.55), (4, alto * ss * 0.10), (w * ss * 0.25, 4), (w * ss * 0.75, 4),
           (w * ss - 4, alto * ss * 0.10), (w * ss - 4, alto * ss * 0.55)] + pts[1:]
    pts = np.array(pts, np.int32)
    cv2.fillPoly(m, [pts], 255, cv2.LINE_AA)
    a = cv2.resize(m, (w, alto), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    er = cv2.erode(a, np.ones((9, 9), np.uint8))
    rgb = np.ones((alto, w, 3), np.float32) * np.array(NEGRO, np.float32)
    rgb = rgb * (1 - er[..., None]) + np.array(BLANCO, np.float32) * er[..., None]
    spr = np.dstack([rgb * a[..., None], a])
    spr = centrar(spr, texto("RUTA", NEGRA, int(alto * 0.17), NEGRO, esp=2), w / 2, alto * 0.24)
    spr = centrar(spr, texto("305", NEGRA, int(alto * 0.31), NEGRO), w / 2, alto * 0.58)
    return spr


def mojon(w=190, h=150):
    """Mojón kilométrico: chapa blanca con KM 7,5."""
    c = chapa(w, h, BLANCO, NEGRO, r=16, inset=8, grosor=5)
    c = centrar(c, texto("KM", NEGRA, 40, NEGRO, esp=2), w / 2, h * 0.30)
    c = centrar(c, texto("7,5", NEGRA, 70, NEGRO), w / 2, h * 0.66)
    return c


def poste(alto, w=26):
    x = np.linspace(-1, 1, w, dtype=np.float32)
    perfil = 120 + 90 * np.clip(1 - (x + 0.35) ** 2, 0, 1)
    rgb = np.repeat(np.repeat(perfil[None, :, None], alto, 0), 3, 2) * np.array([0.96, 0.98, 1.0], np.float32)
    return np.dstack([rgb, np.ones((alto, w), np.float32)])


def con_marco(img, w=PW, h=PH, borde=12, r=26):
    """Foto/cuadro → sprite con borde blanco redondeado."""
    out = caja(w + 2 * borde, h + 2 * borde, r + borde, BLANCO)
    m = base.mascara_redonda(w, h, r)
    out[borde:borde + h, borde:borde + w, :3] = (out[borde:borde + h, borde:borde + w, :3] * (1 - m[..., None])
                                                 + img.astype(np.float32) * m[..., None])
    return out


# ================================================================== ruta en perspectiva
class Ruta:
    def __init__(self):
        rng = np.random.default_rng(3)
        hh = H - HORIZONTE
        yy, xx = np.mgrid[0:hh, 0:W].astype(np.float32)
        prof = (yy + 1) / hh                                   # 0 en el horizonte, 1 abajo
        semi = 40 + 920 * prof
        dx = np.abs(xx - W / 2)
        asfalto = (dx < semi).astype(np.float32)
        asfalto = cv2.GaussianBlur(asfalto, (0, 0), 1.0)
        ruido = rng.normal(0, 7, (hh, W, 1)).astype(np.float32)
        piso = np.array([46, 47, 50], np.float32) + ruido
        banq = np.array([62, 84, 44], np.float32) * (0.55 + 0.45 * prof[..., None]) + ruido * 1.4
        img = banq * (1 - asfalto[..., None]) + piso * asfalto[..., None]
        borde = np.clip(1 - np.abs(dx - semi * 0.93) / (2 + 10 * prof), 0, 1)
        img = img * (1 - borde[..., None]) + np.array([232, 232, 226], np.float32) * borde[..., None]
        niebla = np.clip(1 - prof * 3.2, 0, 1)[..., None] * 0.55
        img = img * (1 - niebla) + np.array([150, 170, 180], np.float32) * niebla
        self.img = np.clip(img, 0, 255).astype(np.float32)
        a = np.clip(yy / 26, 0, 1)
        self.alfa = a[..., None]

    def dibujar(self, f, t, vel=1.4):
        reg = f[HORIZONTE:].astype(np.float32)
        capa = self.img.copy()
        # líneas amarillas discontinuas: profundidad z → y = h * z0 / z
        hh = H - HORIZONTE
        z0 = 1.0
        fase = (t * vel) % 1.0
        for k in range(-1, 14):
            za = (k + fase * -1 + 1.0) * 1.0 + 0.3
            zb = za + 0.45
            if za <= 0.05:
                continue
            ya, yb = hh * z0 / za, hh * z0 / zb
            if ya < 2:
                continue
            ya = min(ya, hh + 200)

            def ancho(y):
                return (2 + 10 * (y / hh))
            pts = np.array([(W / 2 - ancho(ya), ya), (W / 2 + ancho(ya), ya),
                            (W / 2 + ancho(yb), yb), (W / 2 - ancho(yb), yb)], np.float32)
            cv2.fillPoly(capa, [np.round(pts * 4).astype(np.int32)], (236, 186, 20), cv2.LINE_AA, shift=2)
        f[HORIZONTE:] = np.clip(capa * self.alfa + reg * (1 - self.alfa), 0, 255).astype(np.uint8)


# ================================================================== medios
def cargar(ruta_, verde=False):
    im = cv2.cvtColor(cv2.imread(ruta_), cv2.COLOR_BGR2RGB)
    if verde:
        im = verde_fardos.verde(im)
    return base.realzar(im, sat=1.06, cont=0.10, brillo=1.02)


class VideoEntrega:
    def __init__(self, desde, hasta):
        cap = cv2.VideoCapture(V_ENTREGA)
        cap.set(cv2.CAP_PROP_POS_MSEC, desde * 1000)
        self.cuadros = []
        while len(self.cuadros) < int((hasta - desde) * 30):
            ok, fr = cap.read()
            if not ok:
                break
            self.cuadros.append(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB))
        self.cache = {}

    def __call__(self, tl):
        i = int(clamp01(tl * 30 / max(len(self.cuadros) - 1, 1)) * (len(self.cuadros) - 1))
        if i not in self.cache:
            if len(self.cache) > 8:
                self.cache.clear()
            self.cache[i] = cargar_arr(self.cuadros[i])
        return self.cache[i]


def cargar_arr(im):
    return base.realzar(verde_fardos.verde(im), sat=1.06, cont=0.10, brillo=1.02)


def encuadre(img, tl, dur, cx=0.5, cy=0.5, z=(1.0, 1.08), dx=0.0):
    p = e_inout(clamp01(tl / max(dur, 0.1)))
    return fp.recorte(img, PW, PH, cx + dx * (p - 0.5), cy, z[0] + (z[1] - z[0]) * p)


def fondo_de(img):
    f = fp.recorte(img, W // 4, H // 4, 0.5, 0.5, 1.0)
    f = cv2.GaussianBlur(f, (0, 0), 9).astype(np.float32)
    f = f * 0.42 + np.array([4, 26, 16], np.float32) * 0.25
    return cv2.resize(np.clip(f, 0, 255).astype(np.uint8), (W, H), interpolation=cv2.INTER_CUBIC)


# ================================================================== video
class Video:
    def __init__(self):
        g = self.guion = base.Guion(GUION)
        t = 0.5
        for k, pausa in (("gracias", 0.55), ("confiar", 0.55), ("entrega", 0.55), ("marca", 0.6), ("fin", 0)):
            g[k]["t0"] = t
            t = g.fin(k) + pausa
        self.dur = g.fin("fin") + 3.4
        self.musica, self.musica_inicio = MUSICA, 0.209
        self.cache_subs = {}
        c_ini = lambda k: g[k]["t0"] - 0.32
        self.escenas = [   # (inicio, nombre)
            (0.0, "gracias"),
            (c_ini("confiar"), "confiar"),
            (c_ini("entrega"), "entrega"),
            (c_ini("marca"), "marca"),
            (g["fin"]["t0"] - 0.35, "cierre"),
        ]
        self.t_pila = g.palabra("entrega", 2) - 0.12           # "y cada fardo..." → foto de la pila
        self.t_rombo = g.palabra("confiar", 7) - 0.10          # "productos"
        # medios
        self.img = {
            "ruta": cargar(F_RUTA), "cartel": cargar(F_CARTEL),
            "entrega": cargar(F_ENTREGA, verde=True), "pila": cargar(F_PILA, verde=True),
        }
        d_conf = self.escenas[2][0] - self.escenas[1][0] + 0.4
        self.vid = VideoEntrega(0.3, 0.3 + min(d_conf, 12.5))
        self.fondos = {k: fondo_de(v) for k, v in self.img.items()}
        self.fondos["video"] = fondo_de(cargar_arr(self.vid.cuadros[len(self.vid.cuadros) // 2]))
        # carteles
        self.carteles = {
            "gracias": cartel_verde([("¡MUCHAS GRACIAS!", NEGRA, 128, 0.40), ("A TODOS NUESTROS CLIENTES", BOLD, 58, 0.73)]),
            "confiar": cartel_verde([("GRACIAS POR", BOLD, 70, 0.27), ("CONFIAR", NEGRA, 150, 0.55),
                                     ("EN NOSOTROS", BOLD, 70, 0.82)]),
            "entrega": cartel_verde([("CADA ENTREGA", NEGRA, 96, 0.25), ("Y CADA FARDO DE ALFA", NEGRA, 78, 0.52),
                                     ("ES PARA USTEDES", NEGRA, 96, 0.79)]),
        }
        logo = fp.logo_circular(230)
        self.carteles["marca"] = cartel_verde(
            [], extra=[(logo, 175, CH * 0.5),
                       (texto("FORRAJERÍA", NEGRA, 76), 640, CH * 0.28),
                       (texto("FORRALITAS", NEGRA, 92), 640, CH * 0.52),
                       (texto("SIEMPRE A TU LADO", BOLD, 48, AMARILLO), 640, CH * 0.77)])
        # momentos en que aparece cada línea del cartel (sincronizado con la voz)
        self.t_lineas = {
            "gracias": [g.palabra("gracias", 0), g.palabra("gracias", 2)],
            "confiar": [g.palabra("confiar", 0), g.palabra("confiar", 2), g.palabra("confiar", 3)],
            "entrega": [g.palabra("entrega", 0), g.palabra("entrega", 2), g.palabra("entrega", 7)],
            "marca": [g["marca"]["t0"]] * 3 + [g.palabra("marca", 2)],
        }
        self.sombra_cartel = sombra(self.carteles["gracias"][0], 16, 0.45)
        self.rombo = rombo(300)
        self.rombo_sh = sombra(self.rombo, 12, 0.4)
        self.escudo, self.mojon = escudo(170), mojon()
        self.poste = poste(760)
        self.ruta = Ruta()
        self.cierre = base.Cierre(dict(
            titulo_f=NEGRA, texto_f=BOLD, num_f=NEGRA, col_titulo=BLANCO, col_texto=BLANCO, col_sub=(214, 232, 220),
            tarjeta=VERDE_VIAL, tarjeta_alpha=0.95, ic_fondo=BLANCO, ic_tinta=VERDE_VIAL,
            espera="¡TE ESPERAMOS!", col_espera=AMARILLO, espera_f=NEGRA, sombra=0.4))

    # ---------------------------------------------------------- tiempos
    def escena(self, t):
        for i in range(len(self.escenas) - 1, -1, -1):
            if t >= self.escenas[i][0]:
                fin = self.escenas[i + 1][0] if i + 1 < len(self.escenas) else self.dur
                return i, self.escenas[i][0], fin
        return 0, 0.0, self.escenas[1][0]

    def medio(self, nombre, t, ini, fin):
        """→ (cuadro del panel, fondo) para la escena 'nombre'."""
        tl, dur = t - ini, fin - ini
        if nombre == "gracias":
            return encuadre(self.img["ruta"], tl, dur, cx=0.42, z=(1.0, 1.10)), self.fondos["ruta"]
        if nombre == "confiar":
            return encuadre(self.vid(tl), tl, dur, cx=0.45, z=(1.0, 1.04)), self.fondos["video"]
        if nombre == "entrega":
            if t < self.t_pila:
                return encuadre(self.img["entrega"], tl, self.t_pila - ini, cx=0.36, z=(1.0, 1.08)), self.fondos["entrega"]
            return encuadre(self.img["pila"], t - self.t_pila, fin - self.t_pila, cx=0.62, z=(1.02, 1.10)), self.fondos["pila"]
        return encuadre(self.img["cartel"], tl, dur, cx=0.56, z=(1.0, 1.10)), self.fondos["cartel"]

    # ---------------------------------------------------------- cuadro
    def frame(self, t):
        i, ini, fin = self.escena(t)
        nombre = self.escenas[i][1]
        # fondo y panel, con barrido entre escenas (y entre las dos fotos de la entrega)
        cortes = [e[0] for e in self.escenas[1:4]] + [self.t_pila]
        if nombre == "cierre":
            _, fondo = self.medio("marca", ini, self.escenas[3][0], ini)
            panel = None
        else:
            panel, fondo = self.medio(nombre, t, ini, fin)
        f = fondo.copy()
        for c in cortes:
            if 0 <= t - c < 0.35 and nombre != "cierre":
                j, a0, a1 = self.escena(c - 0.01)
                ant, fondo_ant = self.medio(self.escenas[j][1], c - 0.01, a0, a1)
                p = e_inout((t - c) / 0.35)
                f = cv2.addWeighted(fondo_ant, 1 - p, fondo, p, 0)
                dx = int(PW * (1 - p))
                lienzo = np.concatenate([ant, panel], axis=1)[:, PW - dx:2 * PW - dx]
                k = int(70 * math.sin(math.pi * p)) + 1
                panel = cv2.blur(lienzo, (k, 1)) if k > 2 else lienzo
        if nombre == "cierre":
            tl = t - ini
            if tl < 0.4:
                _, fprev = self.medio("marca", ini - 0.01, self.escenas[3][0], ini)
                f = fprev.copy()
            f = (f.astype(np.float32) * 0.85).astype(np.uint8)
        self.ruta.dibujar(f, t)
        # entrada del panel al principio, salida al cierre
        if panel is not None:
            q = prog(t, 0.0, 0.55)
            esc = 0.6 + 0.4 * e_back(q, 1.4)
            spr = con_marco(panel)
            blit(f, sombra(spr, 14, 0.5), PX + 6, PY + 14, alpha=clamp01(q * 3), escala=esc)
            blit(f, spr, PX, PY, alpha=clamp01(q * 3), escala=esc)
        elif t - ini < 0.45:
            _, a0, a1 = self.escena(ini - 0.01)
            ant, _ = self.medio("marca", ini - 0.01, a0, a1)
            q = e_inout(prog(t - ini, 0, 0.45))
            spr = con_marco(ant)
            blit(f, spr, PX, PY - q * 1100, alpha=1 - q * 0.3)
        # cartel amarillo
        if nombre == "confiar" and t >= self.t_rombo:
            q = prog(t, self.t_rombo, 0.45)
            ang = 18 * (1 - e_out(q)) * math.cos(10 * (t - self.t_rombo))
            blit(f, self.rombo_sh, 223, 340, alpha=clamp01(q * 3), escala=max(e_back(q, 2.2), 0.01))
            blit(f, self.rombo, 215, 328, alpha=clamp01(q * 3), escala=max(e_back(q, 2.2), 0.01), ang=ang)
        self.dibujar_cartel(f, t, i, ini)
        self.dibujar_hud(f, t, nombre, ini)
        if nombre == "cierre":
            self.cierre.dibujar(f, t - ini - 0.25, y0=190, desde="alterno")
        if t > self.dur - 0.5:
            f = (f.astype(np.float32) * ((self.dur - t) / 0.5)).astype(np.uint8)
        return f

    def dibujar_cartel(self, f, t, i, ini):
        """Cartel en pórtico: el nuevo entra desde la derecha cuando el anterior se va por la izquierda."""
        nombre = self.escenas[i][1]
        piezas = []
        if nombre != "cierre":
            q = prog(t, ini + (0.15 if i == 0 else 0.0), 0.55)
            piezas.append((nombre, (1 - e_back(q, 1.25)) * (W + 100), q))
        if i > 0 and t - ini < 0.45:
            ant = self.escenas[i - 1][1]
            q = e_inout(prog(t - ini, 0, 0.42))
            piezas.append((ant, -q * (W + 100), 1.0))
        for nom, dx, q in piezas:
            chap, lineas = self.carteles[nom]
            cx = W / 2 + dx
            top = CY_CARTEL - CH / 2
            for px in (cx - 330, cx + 330):
                blit(f, self.poste, px, top + self.poste.shape[0] / 2 + 40)
            blit(f, self.sombra_cartel, cx + 6, CY_CARTEL + 16)
            # brillo reflectivo que cruza el cartel al llegar
            cartel = chap.copy()
            tiempos = self.t_lineas[nom]
            for k, (s, lx, ly) in enumerate(lineas):
                tk = tiempos[min(k, len(tiempos) - 1)] - 0.06
                if t < tk:
                    continue
                qq = prog(t, tk, 0.28)
                sc = 0.85 + 0.15 * e_back(qq, 2.0)
                ss = cv2.resize(s, None, fx=sc, fy=sc, interpolation=cv2.INTER_LINEAR) if sc < 0.999 else s
                cartel = centrar(cartel, ss * clamp01(qq * 3), lx, ly)
            fase = prog(t, ini + 0.45, 0.7)
            if 0 < fase < 1:
                cartel = self.brillo(cartel, fase)
            blit(f, cartel, cx, CY_CARTEL)

    @staticmethod
    def brillo(spr, fase):
        h, w = spr.shape[:2]
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        pos = -0.3 * w + fase * 1.6 * w
        banda = np.exp(-(((xx + yy * 0.5) - pos) / 70) ** 2) * 0.35
        out = spr.copy()
        out[..., :3] = np.clip(out[..., :3] + 255 * banda[..., None] * out[..., 3:4], 0, 255)
        return out

    def dibujar_hud(self, f, t, nombre, ini):
        q = prog(t, 0.2, 0.5)
        if nombre == "cierre":
            q *= 1 - e_inout(prog(t - ini, 0, 0.35))
        if q <= 0:
            return
        y = 112 - (1 - e_out(q)) * 260
        blit(f, sombra(self.escudo, 8, 0.4), 104, y + 6)
        blit(f, self.escudo, 100, y)
        blit(f, sombra(self.mojon, 8, 0.4), W - 112, y + 6)
        blit(f, self.mojon, W - 116, y)
        if not hasattr(self, "rotulo"):
            self.rotulo = texto("LAS TALITAS · TUCUMÁN", BOLD, 40, BLANCO, esp=3)
        blit(f, self.rotulo, W / 2, y, alpha=clamp01(q * 2))

    def sfx(self):
        s = [(e[0] - 0.1, "whoosh") for e in self.escenas[1:]] + [(self.t_pila - 0.08, "whoosh"), (0.12, "whoosh")]
        s += [(self.t_rombo + 0.05, "golpe")]
        for nom, ts in self.t_lineas.items():
            if nom != "marca":
                s += [(x - 0.06, "pop") for x in ts]
        return s


def render(video, nombre):
    if "--cuadros" in sys.argv:
        d = os.path.join(AQUI, "previas", nombre)
        os.makedirs(d, exist_ok=True)
        print("duración", round(video.dur, 2), {k: (round(v["t0"], 2), round(v["dur"], 2)) for k, v in video.guion.v.items()})
        for s in [float(x) for x in sys.argv[sys.argv.index("--cuadros") + 1:]]:
            Image.fromarray(video.frame(s)).save(os.path.join(d, f"{s:05.2f}.png"))
        return
    os.makedirs(base.SALIDA, exist_ok=True)
    b = os.path.join(base.SALIDA, nombre)
    wav = base.mezclar_audio(video.dur, video.guion, video.musica, video.musica_inicio, video.sfx(), b + "_voz.wav",
                             nivel_musica=-19)
    tmp = b + "_video.mp4"
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "16",
                          "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for i in range(int(video.dur * FPS)):
        p.stdin.write(np.ascontiguousarray(video.frame(i / FPS)).tobytes())
    p.stdin.close()
    p.wait()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-i", wav, "-map", "0:v", "-map", "1:a",
                    "-c:v", "libx264", "-preset", "slow", "-crf", "19", "-maxrate", "10M", "-bufsize", "20M",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest",
                    "-movflags", "+faststart", b + "_9x16.mp4"], check=True)
    os.remove(tmp)
    os.remove(wav)
    print("Listo:", b + "_9x16.mp4")


if __name__ == "__main__":
    render(Video(), "gracias_clientes")
