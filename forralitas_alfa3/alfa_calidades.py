"""Video "¡Llegó alfa verde y de otras calidades!" — Forrajería Forralitas (vertical 1080x1920).

Diseño nuevo: "etiquetas de carga". Sobre los videos propios de la alfa (sin filtro, verde natural) bajan
etiquetas de cartón kraft colgadas de hilo de enfardar, con textos de sello de goma. Cada calidad tiene su
etiqueta con el precio; después las tres cuelgan juntas de un hilo y se sellan "por mayor y menor" y el envío.
Cierre sobre papel kraft con todos los datos.

python preparar.py <carpeta de videos>          → material/cuadros/
python alfa_calidades.py --cuadros 1 5 9        → forralitas_categorias/previas/alfa_calidades/
python alfa_calidades.py                        → final/alfa_calidades_9x16.mp4 (+ solo música)
"""
import math
import os
import sys

import cv2
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "forralitas_categorias"))
import base  # noqa: E402

base.SALIDA = os.path.join(AQUI, "final")
fp = base.fp
W, H, FPS = base.W, base.H, base.FPS
T, blit, caja, centrar, sombra, sobre = base.T, base.blit, base.caja, base.centrar, base.sombra, base.sobre
prog, clamp01, e_out, e_inout, e_back = base.prog, base.clamp01, base.e_out, base.e_inout, base.e_back
ANTON, MONT, SLAB = base.ANTON, base.MONT, base.SLAB
CUADROS = os.path.join(AQUI, "material", "cuadros")
MUSICA = os.path.join(AQUI, "musica", "Cattails.mp3")

TINTA_VERDE = (24, 74, 38)
TINTA_ROJA = (178, 36, 30)
TINTA_MARRON = (74, 48, 26)
KRAFT = (196, 158, 108)
CREMA = (244, 234, 212)

PRECIOS = ["$4.500", "$5.500", "$6.000"]
PALABRA_PRECIO = (6, 9, 13)     # "cuatro", "cinco", "seis" dentro de la frase de los precios
DUR_ALFA = (3.9, 3.9, 4.3)      # cuánto se ve cada alfa (la etiqueta se va al terminar la frase)
GUION = [
    ("intro", "¡Llegó alfa verde, y de otras calidades, a Forrajería Forralitas!", "_ _ _ _ _ _ _ _ _ _"),
    ("fardos", "Fardos recién llegados, para que elijas la que más te convenga.",
     "*Fardos* recién *llegados,* | para que *elijas* | la que más te *convenga.*"),
    ("precios", "Llegaron de diferentes calidades: tenemos desde cuatro mil quinientos, cinco mil quinientos y seis "
                "mil pesos.", " ".join(["_"] * 16)),
    ("venta", "Vendemos por mayor y por menor, con envío a domicilio según la zona.", "_ _ _ _ _ _ _ _ _ _ _ _ _"),
    ("fin", "Estamos en Ruta trescientos cinco, kilómetro siete y medio, Las Talitas. ¡Te esperamos!",
     "Estamos en *Ruta* *305,* | *km* *7,5,* _ _ _ | *Las* *Talitas.* | *¡Te* *esperamos!*"),
]
SUBS = dict(fuente=SLAB, tam=62, color=TINTA_VERDE, resaltado=TINTA_ROJA, y=1665, caja=CREMA, caja_alpha=0.94,
            radio=18)


# ================================================================== texturas y piezas
def ruido(h, w, escala, rng):
    n = rng.random((max(2, h // escala), max(2, w // escala))).astype(np.float32)
    return cv2.resize(cv2.GaussianBlur(n, (0, 0), 1.0), (w, h), interpolation=cv2.INTER_CUBIC)


def kraft(w, h, seed=1, color=KRAFT):
    rng = np.random.default_rng(seed)
    x = np.ones((h, w, 3), np.float32) * np.array(color, np.float32)
    x += (ruido(h, w, 60, rng) - 0.5)[..., None] * 26
    x += (ruido(h, w, 6, rng) - 0.5)[..., None] * 14
    x += rng.normal(0, 4, (h, w, 1))
    fibras = np.zeros((h, w), np.float32)
    for _ in range(int(w * h / 900)):
        x0, y0 = rng.uniform(0, w), rng.uniform(0, h)
        a, l = rng.uniform(0, np.pi), rng.uniform(6, 22)
        cv2.line(fibras, (int(x0), int(y0)), (int(x0 + l * math.cos(a)), int(y0 + l * math.sin(a))),
                 float(rng.choice([-1, 1]) * rng.uniform(0.4, 1)), 1, cv2.LINE_AA)
    x += fibras[..., None] * 16
    return np.clip(x, 0, 255)


def tinta(spr, seed, fuerza=0.55):
    """Textura de sello de goma: la tinta no carga parejo."""
    rng = np.random.default_rng(seed)
    h, w = spr.shape[:2]
    m = np.clip(0.55 + 0.9 * (ruido(h, w, 5, rng) - 0.5) + 0.35 * (ruido(h, w, 40, rng) - 0.5) + 0.55, 0, 1)
    m = 1 - fuerza * (1 - m)
    poros = (rng.random((h, w)) < 0.015).astype(np.float32)
    m *= 1 - cv2.GaussianBlur(poros, (0, 0), 1.2) * 2.5
    m = np.clip(m, 0, 1)[..., None]
    return spr * m


def borde_sello(w, h, color, grosor=9, r=18, doble=True):
    spr = caja(w, h, r, color)
    hueco = caja(w - 2 * grosor, h - 2 * grosor, max(r - grosor, 4), (0, 0, 0))
    a = spr[..., 3].copy()
    a[grosor:h - grosor, grosor:w - grosor] *= 1 - hueco[..., 3]
    if doble:
        g2 = grosor + 7
        c2 = caja(w - 2 * g2, h - 2 * g2, max(r - g2, 3), (0, 0, 0))
        g3 = g2 + 4
        c3 = caja(w - 2 * g3, h - 2 * g3, max(r - g3, 3), (0, 0, 0))
        anillo = np.zeros_like(a)
        anillo[g2:h - g2, g2:w - g2] = c2[..., 3]
        anillo[g3:h - g3, g3:w - g3] -= c3[..., 3]
        a = np.clip(a + np.clip(anillo, 0, 1), 0, 1)
    out = np.zeros((h, w, 4), np.float32)
    out[..., :3] = np.array(color, np.float32) * a[..., None]
    out[..., 3] = a
    return out


def recortar(spr):
    ys, xs = np.nonzero(spr[..., 3] > 0.01)
    return spr[ys.min():ys.max() + 1, xs.min():xs.max() + 1].copy()


def sello(lineas, color, seed, pad=(46, 30), ang=0.0, inter=0.32, papel=False):
    """lineas: [(texto, fuente, tam)] → sello rectangular con borde doble (papel: sobre un cartoncito crema)."""
    sprs = [recortar(T(t, f, tm, color)) for t, f, tm in lineas]
    w = max(s.shape[1] for s in sprs) + 2 * pad[0]
    alto = [s.shape[0] + (inter * lineas[0][2] if k < len(sprs) - 1 else 0) for k, s in enumerate(sprs)]
    h = int(sum(alto) + 2 * pad[1])
    base_ = borde_sello(w, h, color, grosor=8, r=14)
    y = pad[1]
    for s, a in zip(sprs, alto):
        base_ = centrar(base_, s, w / 2, y + s.shape[0] / 2)
        y += a
    base_ = tinta(base_, seed)
    if papel:
        m = 34
        rgb = kraft(w + 2 * m, h + 2 * m, seed=seed, color=(236, 222, 190))
        car = caja(w + 2 * m, h + 2 * m, 10, (255, 255, 255))
        car[..., :3] = rgb * car[..., 3:4]
        base_ = centrar(car, base_, (w + 2 * m) / 2, (h + 2 * m) / 2)
    if ang:
        base_ = rotar(base_, ang)
    return base_


def rotar(spr, ang):
    h, w = spr.shape[:2]
    d = int(math.hypot(w, h)) + 4
    M = cv2.getRotationMatrix2D((w / 2, h / 2), ang, 1.0)
    M[0, 2] += d / 2 - w / 2
    M[1, 2] += d / 2 - h / 2
    out = cv2.warpAffine(spr, M, (d, d), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
    ys, xs = np.nonzero(out[..., 3] > 0.003)
    return out[ys.min():ys.max() + 1, xs.min():xs.max() + 1].copy()


def forma_etiqueta(w, h, ojales):
    """Cartón con las esquinas de arriba cortadas y ojales metálicos. → (rgb kraft, alfa, ojales)"""
    c = int(w * 0.17) if len(ojales) == 1 else int(w * 0.05)
    ss = 3
    m = np.zeros((h * ss, w * ss), np.uint8)
    pts = np.array([(c, 0), (w - c, 0), (w, c), (w, h - 14), (w - 14, h), (14, h), (0, h - 14), (0, c)]) * ss
    cv2.fillPoly(m, [pts.astype(np.int32)], 255, cv2.LINE_AA)
    a = cv2.resize(m, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    rgb = kraft(w, h, seed=w + h)
    yy, xx = np.mgrid[0:h, 0:w]
    borde = np.minimum.reduce([xx, yy, w - 1 - xx, h - 1 - yy]).astype(np.float32)
    rgb *= (0.86 + 0.14 * np.clip(borde / 16, 0, 1))[..., None]          # canto más oscuro
    for ox, oy in ojales:
        r = int(w * 0.034) if len(ojales) == 1 else int(w * 0.018) + 6
        d = np.hypot(xx - ox, yy - oy)
        anillo = np.clip((r * 1.85 - d) / 1.5, 0, 1) * np.clip((d - r) / 1.2, 0, 1)
        brillo = 150 + 80 * np.clip(((xx - ox) * -0.6 + (yy - oy) * -0.8) / (r * 1.8), -1, 1)
        rgb = rgb * (1 - anillo[..., None]) + np.stack([brillo, brillo, brillo * 1.04], -1) * anillo[..., None]
        a *= np.clip((d - r) / 1.2, 0, 1)
    return rgb, a


def etiqueta(w, h, contenido, ojales):
    """contenido: lista de (sprite, cx, cy) en coordenadas de la etiqueta. Devuelve sprite premultiplicado."""
    rgb, a = forma_etiqueta(w, h, ojales)
    spr = np.dstack([rgb * a[..., None], a]).astype(np.float32)
    # línea punteada impresa
    lin = np.zeros((h, w), np.float32)
    m = 26
    y0 = int(h * 0.20) if len(ojales) == 1 else m
    for x in range(m, w - m, 22):
        cv2.line(lin, (x, y0), (min(x + 12, w - m), y0), 1.0, 3, cv2.LINE_AA)
        cv2.line(lin, (x, h - m), (min(x + 12, w - m), h - m), 1.0, 3, cv2.LINE_AA)
    for y in range(y0, h - m, 22):
        cv2.line(lin, (m, y), (m, min(y + 12, h - m)), 1.0, 3, cv2.LINE_AA)
        cv2.line(lin, (w - m, y), (w - m, min(y + 12, h - m)), 1.0, 3, cv2.LINE_AA)
    lin *= 0.55 * a
    spr[..., :3] = spr[..., :3] * (1 - lin[..., None]) + np.array(TINTA_MARRON, np.float32) * lin[..., None]
    for s, cx, cy in contenido:
        spr = centrar(spr, s, cx, cy)
    fac = np.where(spr[..., 3] > 1e-4, np.minimum(a / np.maximum(spr[..., 3], 1e-4), 1.0), 0.0)
    return spr * fac[..., None]


def etiqueta_precio(i, escala=1.0, seed=0):
    """Etiqueta chica: ALFA + precio."""
    w, h = int(600 * escala), int(640 * escala)
    k = escala
    c = [(tinta(T("ALFA", SLAB, int(96 * k), TINTA_VERDE), seed + 1), w / 2, h * 0.36)]
    p = sello([(PRECIOS[i], ANTON, int(150 * k))], TINTA_ROJA, seed + 4, pad=(int(34 * k), int(26 * k)), ang=-5)
    c.append((p, w / 2, h * 0.68))
    return etiqueta(w, h, c, [(w / 2, h * 0.11)]), (w / 2, h * 0.11)


def etiquetas_lista(seed=0):
    """Etiqueta grande "DIFERENTES CALIDADES" con 0, 1, 2 y 3 precios sellados."""
    w, h = 600, 1000
    fijo = [
        (tinta(T("ALFA", ANTON, 58, TINTA_MARRON, esp=10), seed + 1), w / 2, h * 0.17),
        (tinta(T("DIFERENTES", SLAB, base.ajustar("DIFERENTES", SLAB, 78, 500), TINTA_VERDE), seed + 2), w / 2, h * 0.255),
        (tinta(T("CALIDADES", SLAB, base.ajustar("CALIDADES", SLAB, 78, 500), TINTA_VERDE), seed + 3), w / 2, h * 0.335),
        (tinta(T("TENEMOS DESDE", MONT, 38, TINTA_MARRON, esp=3), seed + 4), w / 2, h * 0.42),
    ]
    sellos_ = [(sello([(p, ANTON, 118)], TINTA_ROJA, seed + 10 + j, pad=(30, 18), ang=a), w / 2, h * y)
               for j, (p, a, y) in enumerate(zip(PRECIOS, (-4, 3, -3), (0.54, 0.69, 0.84)))]
    ojal = (w / 2, h * 0.07)
    return [etiqueta(w, h, fijo + sellos_[:n], [ojal]) for n in range(4)], ojal


# ================================================================== dibujo sobre el cuadro
def pegar_girado(f, spr, ancla, destino, ang, escala=1.0, alpha=1.0, sombra_op=0.0):
    """Dibuja spr con el punto 'ancla' (coords del sprite) en 'destino' (coords del cuadro), girado 'ang' grados."""
    M = cv2.getRotationMatrix2D(ancla, ang, escala)
    M[:, 2] += np.array(destino) - np.array(ancla)
    h, w = spr.shape[:2]
    esq = np.array([[0, 0, 1], [w, 0, 1], [0, h, 1], [w, h, 1]], np.float32) @ M.T
    pasos = [(sombra_op, 16, 26), (1.0, 0, 0)] if sombra_op else [(1.0, 0, 0)]
    for op, dx, dy in pasos:
        x0, y0 = int(max(esq[:, 0].min() + dx - 30, 0)), int(max(esq[:, 1].min() + dy - 30, 0))
        x1, y1 = int(min(esq[:, 0].max() + dx + 30, W)), int(min(esq[:, 1].max() + dy + 30, H))
        if x1 <= x0 or y1 <= y0:
            return
        M2 = M.copy()
        M2[:, 2] += (dx - x0, dy - y0)
        out = cv2.warpAffine(spr, M2, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
        reg = f[y0:y1, x0:x1].astype(np.float32)
        if op < 1.0:      # sombra
            a = cv2.GaussianBlur(out[..., 3], (0, 0), 12) * op * alpha
            f[y0:y1, x0:x1] = np.clip(reg * (1 - a[..., None]), 0, 255).astype(np.uint8)
        else:
            f[y0:y1, x0:x1] = np.clip(out[..., :3] * alpha + reg * (1 - out[..., 3:4] * alpha), 0, 255).astype(np.uint8)


def hilo(f, a, b, grosor=7):
    """Hilo de enfardar retorcido entre a y b."""
    a, b = np.array(a, float), np.array(b, float)
    L = np.linalg.norm(b - a)
    if L < 2:
        return
    d = (b - a) / L
    n = np.array([-d[1], d[0]])
    pa, pb = tuple(int(v) for v in a), tuple(int(v) for v in b)
    cv2.line(f, (pa[0] + 3, pa[1] + 5), (pb[0] + 3, pb[1] + 5), (30, 26, 20), grosor, cv2.LINE_AA)   # sombrita
    cv2.line(f, pa, pb, (206, 178, 112), grosor, cv2.LINE_AA)
    for s in np.arange(0, L, 8.0):
        p = a + d * s
        q0 = p - n * grosor * 0.45 - d * 2.5
        q1 = p + n * grosor * 0.45 + d * 2.5
        cv2.line(f, tuple(int(v) for v in q0), tuple(int(v) for v in q1), (148, 120, 66), 2, cv2.LINE_AA)
    cv2.line(f, (pa[0] - 1, pa[1]), (pb[0] - 1, pb[1]), (236, 214, 156), 1, cv2.LINE_AA)


def colgar(f, spr, ojal, pivote, largo, ang, alpha=1.0, escala=1.0):
    """Etiqueta colgando de un hilo que baja desde 'pivote': péndulo con ángulo ang (grados)."""
    th = math.radians(ang)
    p = (pivote[0] + largo * math.sin(th), pivote[1] + largo * math.cos(th))
    pegar_girado(f, spr, ojal, p, ang, escala=escala, alpha=alpha, sombra_op=0.45)
    hilo(f, pivote, p)
    return p


def pendulo(tl, amp=15.0, tau=1.2, per=1.45, fase=0.0):
    return amp * math.exp(-tl / tau) * math.cos(2 * math.pi * tl / per + fase)


class Clip:
    def __init__(self, nombre):
        d = os.path.join(CUADROS, nombre)
        self.archivos = sorted(os.path.join(d, x) for x in os.listdir(d))
        self.cache = {}

    def cuadro(self, tl, dur, zoom=(1.0, 1.07), cy=0.5):
        n = len(self.archivos)
        vel = min(1.0, n / max(dur * FPS, 1))
        i = int(min(max(tl, 0) * FPS * vel, n - 1))
        if i not in self.cache:
            if len(self.cache) > 6:
                self.cache.clear()
            self.cache[i] = cv2.cvtColor(cv2.imread(self.archivos[i]), cv2.COLOR_BGR2RGB)
        img = self.cache[i]
        z = zoom[0] + (zoom[1] - zoom[0]) * clamp01(tl / max(dur, 0.1))
        if z <= 1.0001:
            return img.copy()
        w, h = int(W / z), int(H / z)
        x0, y0 = (W - w) // 2, int((H - h) * cy)
        return cv2.resize(img[y0:y0 + h, x0:x0 + w], (W, H), interpolation=cv2.INTER_LINEAR)


# ================================================================== video
class Video:
    def __init__(self):
        g = self.guion = base.Guion(GUION)
        t = 0.45
        for k, pausa in (("intro", 0.35), ("fardos", 0.55), ("precios", None), ("venta", 0.6), ("fin", 0)):
            g[k]["t0"] = t
            if pausa is None:      # después de los precios: las alfas se ven solas un rato
                t = g[k]["t0"] - 0.35 + sum(DUR_ALFA) + 0.4
                assert t > g.fin(k) + 1.0
            else:
                t = g.fin(k) + pausa
        self.dur = g.fin("fin") + 4.6
        self.subs = SoloAlgunos(g, ["fardos"])
        self.cache_subs = {}
        self.musica, self.musica_inicio = MUSICA, 0.0
        # planos: (inicio, nombre del clip o pantalla)
        self.planos = [
            (0.0, "pared"),
            (g["fardos"]["t0"] - 0.30, "camion"),
            (g.palabra("fardos", 3) - 0.10, "pila"),
            (g["precios"]["t0"] - 0.35, "cal3"),                                   # la de $4.500
            (g["precios"]["t0"] - 0.35 + DUR_ALFA[0], "cal2"),                     # la de $5.500
            (g["precios"]["t0"] - 0.35 + DUR_ALFA[0] + DUR_ALFA[1], "cal1"),       # la de $6.000
            (g["venta"]["t0"] - 0.40, "tres"),
            (g["fin"]["t0"] - 0.40, "cierre"),
        ]
        self.clips = {n: Clip(n) for n in ("pared", "camion", "pila", "fondo", "cal1", "cal2", "cal3")}
        # piezas
        sn = sello([("RECIÉN LLEGADA", ANTON, 78)], TINTA_ROJA, 21, pad=(34, 18))
        self.sello_nueva = rotar(sn, -6)
        self.cartel = etiqueta(900, 700, [
            (tinta(T("¡LLEGÓ", SLAB, 118, TINTA_VERDE), 11), 450, 175),
            (tinta(T("ALFA VERDE!", ANTON, 180, TINTA_VERDE), 12), 450, 318),
            (tinta(T("Y DE OTRAS CALIDADES", MONT, 46, TINTA_MARRON, esp=3), 13), 450, 452),
        ], [(108, 66), (792, 66)])
        self.lista, self.ojal_lista = etiquetas_lista(40)
        self.mini = [etiqueta_precio(i, 0.52, 80 + 10 * i) for i in range(3)]
        self.sellos_venta = [
            rotar(sello([("POR MAYOR", ANTON, 110), ("Y MENOR", ANTON, 110)], TINTA_VERDE, 31, papel=True), -4),
            rotar(sello([("ENVÍO A DOMICILIO", ANTON, 84), ("SEGÚN LA ZONA", ANTON, 64)], TINTA_ROJA, 32,
                        papel=True), 3),
        ]
        self.papel = kraft(W, H, seed=7).astype(np.uint8)
        yy, xx = np.mgrid[0:H, 0:W]
        vig = 1 - 0.28 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
        self.papel = np.clip(self.papel * vig[..., None], 0, 255).astype(np.uint8)
        self.cierre = base.Cierre(dict(
            titulo_f=SLAB, texto_f=MONT, num_f=ANTON, col_titulo=TINTA_VERDE, col_texto=(44, 34, 22),
            col_sub=TINTA_MARRON, tarjeta=CREMA, tarjeta_alpha=0.93, ic_fondo=TINTA_VERDE, ic_tinta=(255, 255, 255),
            espera="¡TE ESPERAMOS!", col_espera=TINTA_ROJA, espera_f=SLAB))
        self.fondo_tres = None

    def plano(self, t):
        for i in range(len(self.planos) - 1, -1, -1):
            if t >= self.planos[i][0]:
                ini = self.planos[i][0]
                fin = self.planos[i + 1][0] if i + 1 < len(self.planos) else self.dur
                return i, ini, fin
        return 0, 0.0, self.planos[1][0]

    # ---------------------------------------------------------- pantallas
    def pantalla(self, i, t):
        nombre = self.planos[i][1]
        ini = self.planos[i][0]
        fin = self.planos[i + 1][0] if i + 1 < len(self.planos) else self.dur
        tl, dur = t - ini, fin - ini
        g = self.guion
        if nombre in ("pared", "camion", "pila", "cal1", "cal2", "cal3"):
            f = self.clips[nombre].cuadro(tl, dur + 0.4)
        elif nombre == "tres":
            f = self.fondo_borroso(tl)
        else:
            f = self.papel.copy()
        if nombre == "pared":
            q = prog(t, 0.25, 0.55)
            yb = -1100 + 1180 * e_back(q, 1.3)
            sal = e_inout(prog(t, fin - 0.45, 0.4))
            yb -= sal * 900
            ang = pendulo(max(t - 0.6, 0), 4.0, 1.0, 1.2) if t > 0.6 else 0.0
            self.cartel_colgado(f, yb, ang)
            ts = g.palabra("intro", 6) - 0.05                      # "a Forrajería..."
            if t >= ts:
                q = prog(t, ts, 0.16)
                esc = 1.9 - 0.9 * e_out(q)
                th = math.radians(ang)
                top = yb + 380
                cx, cy = 540 + 520 * math.sin(th), top + 520 * math.cos(th)
                blit(f, self.sello_nueva, cx, cy, alpha=clamp01(q * 4), escala=esc)
        elif nombre == "tres":
            self.pantalla_tres(f, tl, dur)
        elif nombre == "cierre":
            f = self.pantalla_cierre(f, tl)
        return f

    def etiqueta_precios(self, f, t):
        """Mientras se dicen los precios: etiqueta "DIFERENTES CALIDADES" que se va sellando; después se va."""
        g = self.guion
        t0 = self.planos[3][0]
        t_sale = g.fin("precios") + 0.35
        if not (t0 <= t < t_sale + 0.4):
            return
        tl = t - t0
        q = prog(tl, 0.1, 0.5)
        piv_y = -1150 + 1110 * e_back(q, 1.2) - 1150 * e_inout(prog(t, t_sale, 0.38))
        ang = pendulo(tl, 13.0, 1.3, 1.5)
        n = 0
        for j, w in enumerate(PALABRA_PRECIO):
            ts = g.palabra("precios", w) - 0.04
            if t >= ts:
                n = j + 1
                ang += 3.5 * math.exp(-(t - ts) * 3.5) * math.sin((t - ts) * 9) * (1 if j % 2 else -1)
        spr, ojal = self.lista[n], self.ojal_lista
        colgar(f, spr, ojal, (540, piv_y), 200, ang, escala=0.8)

    def cartel_colgado(self, f, yb, ang):
        spr = self.cartel
        h, w = spr.shape[:2]
        cx, top = 540, yb + 380
        pegar_girado(f, spr, (w / 2, 66), (cx, top), ang, sombra_op=0.45)
        th = math.radians(ang)
        for ox in (108 - w / 2, 792 - w / 2):
            px = cx + ox * math.cos(th)
            py = top - ox * math.sin(th)
            hilo(f, (cx + ox * 0.55, -10), (px, py))

    def fondo_borroso(self, tl):
        f = self.clips["fondo"].cuadro(tl, 5.5, zoom=(1.05, 1.12))
        f = cv2.GaussianBlur(cv2.resize(f, (W // 3, H // 3), interpolation=cv2.INTER_AREA), (0, 0), 2)
        f = cv2.resize(f, (W, H), interpolation=cv2.INTER_LINEAR).astype(np.float32) * 0.72
        return np.clip(f, 0, 255).astype(np.uint8)

    def soga(self, f, y0, combado, alpha=1.0):
        xs = np.linspace(-20, W + 20, 40)
        ys = y0 + combado * (1 - ((xs - W / 2) / (W / 2 + 20)) ** 2)
        pts = list(zip(xs, ys))
        for a, b in zip(pts[:-1], pts[1:]):
            hilo(f, a, b, 8)
        return lambda x: y0 + combado * (1 - ((x - W / 2) / (W / 2 + 20)) ** 2)

    def pantalla_tres(self, f, tl, dur, y0=260, base_t=0.0, sellos=True):
        yq = self.soga(f, y0, 70)
        g = self.guion
        for k, x in enumerate((205, 540, 875)):
            spr, ojal = self.mini[k]
            t0 = base_t + 0.12 + 0.22 * k
            if tl < t0:
                continue
            q = prog(tl, t0, 0.45)
            largo = 40 + 50 * e_back(q, 1.5)
            ang = pendulo(tl - t0, 12.0, 1.6, 1.3, fase=k)
            pivote = (x, yq(x) - 4)
            colgar(f, spr, ojal, pivote, largo, ang, alpha=clamp01(q * 4))
        if not sellos:
            return
        for j, (spr, palabra, cy) in enumerate(zip(self.sellos_venta, (2, 7), (1150, 1480))):
            ts = g.palabra("venta", palabra) - self.planos[6][0] - 0.05
            if tl < ts:
                continue
            q = prog(tl, ts, 0.17)
            blit(f, spr, 540, cy, alpha=clamp01(q * 4), escala=1.9 - 0.9 * e_out(q))

    def pantalla_cierre(self, f, tl):
        f = f.copy()
        self.cierre.dibujar(f, tl, y0=200, desde="alterno")
        # recordatorio: las tres etiquetas colgadas abajo
        if tl > 1.6:
            sub = np.zeros((H, W, 3), np.uint8)
            sub[:] = f
            self.pantalla_tres(sub, tl - 1.6, 5.0, y0=1440, sellos=False)
            f = sub
        return f

    # ---------------------------------------------------------- composición
    def frame(self, t):
        i, ini, fin = self.plano(t)
        f = self.pantalla(i, t)
        # empuje con desenfoque de movimiento al entrar cada plano
        tr = 0.30
        if i > 0 and t - ini < tr:
            p = e_inout((t - ini) / tr)
            ant = self.pantalla(i - 1, t)
            dx = int(W * (1 - p))
            lienzo = np.concatenate([ant, f], axis=1)[:, W - dx:2 * W - dx]
            k = int(90 * math.sin(math.pi * p)) + 1
            f = cv2.blur(lienzo, (k, 1)) if k > 2 else lienzo
        g = self.guion
        self.etiqueta_precios(f, t)
        # golpe del sello: sacudida
        for ts in (g.palabra("intro", 6) + 0.11, g.palabra("venta", 2) + 0.12, g.palabra("venta", 7) + 0.12):
            if 0 <= t - ts < 0.22:
                a = (1 - (t - ts) / 0.22) * 10
                M = np.float32([[1, 0, a * math.sin(t * 90)], [0, 1, a * math.cos(t * 70)]])
                f = cv2.warpAffine(f, M, (W, H), borderMode=cv2.BORDER_REFLECT)
        base.subtitulos(f, self.subs, t, SUBS, self.cache_subs)
        if t > self.dur - 0.5:
            f = (f.astype(np.float32) * ((self.dur - t) / 0.5)).astype(np.uint8)
        return f

    def sfx(self):
        g = self.guion
        s = [(p[0] - 0.12, "whoosh") for p in self.planos[1:]]
        s += [(g.palabra("intro", 6) + 0.09, "golpe"), (g.palabra("venta", 2) + 0.1, "golpe"),
              (g.palabra("venta", 7) + 0.1, "golpe"), (0.45, "whoosh")]
        s += [(self.planos[6][0] + 0.15 + 0.22 * k, "pop") for k in range(3)]
        s += [(g.palabra("precios", w) - 0.04, "pop") for w in PALABRA_PRECIO]
        return s


class SoloAlgunos:
    def __init__(self, guion, claves):
        self.v = {k: guion.v[k] for k in claves}


def render(video, nombre):
    """Una sola versión, con voz, ya comprimida (≤ 30 MB)."""
    import subprocess
    if "--cuadros" in sys.argv:
        base.ejecutar(video, nombre)
        return
    os.makedirs(base.SALIDA, exist_ok=True)
    b = os.path.join(base.SALIDA, nombre)
    wav = base.mezclar_audio(video.dur, video.guion, video.musica, video.musica_inicio, video.sfx(), b + "_voz.wav")
    tmp = b + "_video.mp4"
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "16",
                          "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for i in range(int(video.dur * FPS)):
        p.stdin.write(np.ascontiguousarray(video.frame(i / FPS)).tobytes())
    p.stdin.close()
    p.wait()
    log = b + "_pase"
    comun = ["ffmpeg", "-v", "error", "-y", "-i", tmp, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "libx264",
             "-preset", "slow", "-b:v", "5400k", "-pix_fmt", "yuv420p", "-passlogfile", log]
    subprocess.run(comun + ["-pass", "1", "-an", "-f", "mp4", os.devnull], check=True)
    subprocess.run(comun + ["-pass", "2", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest",
                            "-movflags", "+faststart", b + "_9x16.mp4"], check=True)
    for x in [tmp, wav] + [f for f in os.listdir(base.SALIDA) if f.startswith(nombre + "_pase")]:
        os.remove(x if os.path.isabs(x) else os.path.join(base.SALIDA, x))
    print("Listo:", b + "_9x16.mp4")


if __name__ == "__main__":
    render(Video(), "alfa_calidades")
