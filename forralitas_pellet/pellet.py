"""¡Llegó pellet de trigo! — diseño "POLAROID": los videos aparecen como fotos instantáneas que caen y se apilan
sobre un fondo cálido de trigo, con sello rojo "¡LLEGÓ!", cinta "DE 1ERA CALIDAD" y cierre con flash de cámara.
(Los videos se usan sin su sonido: sólo música y voz.)   python pellet.py  |  python pellet.py --cuadros 1 5"""
import math
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import AQUI, Tramo, W, H, base  # noqa: E402

fp = base.fp
T, blit, caja, centrar, sombra, sobre = base.T, base.blit, base.caja, base.centrar, base.sombra, base.sobre
prog, clamp01, e_out, e_inout, e_back = base.prog, base.clamp01, base.e_out, base.e_inout, base.e_back
ANTON, LILITA, BALOO, FREDOKA = base.ANTON, base.LILITA, base.BALOO, base.FREDOKA
CREMA = (255, 246, 226)
ORO = (246, 192, 72)
ROJO = (204, 38, 38)
MARRON = (88, 50, 22)
PAPEL = (252, 249, 242)

GUION = [
    ("llego", "¡Llegó pellet de trigo!", "*¡Llegó* *pellet* | de *trigo!*"),
    ("calidad", "De primera calidad.", "De *primera* *calidad.*"),
    ("visita", "¿Qué esperás para venir a visitarnos?", "¿Qué *esperás* | para venir a *visitarnos?*"),
    ("precio", "Y aprovechá los mejores productos al mejor precio.",
     "Y *aprovechá* | los *mejores* *productos* | al *mejor* *precio.*"),
    ("fin", "¡Te esperamos en Forralitas!", "*¡Te* *esperamos* | en *Forralitas!*"),
]
FW, FH = 760, 900                 # ventana de la foto dentro de la polaroid
BORDE, PIE = 34, 150
PX, PY = 540, 1120                # centro de la polaroid


def papel_polaroid(texto):
    w, h = FW + 2 * BORDE, FH + BORDE + PIE
    base_ = caja(w, h, 10, PAPEL)
    s = T(texto, BALOO, base.ajustar(texto, BALOO, 70, w - 80), MARRON)
    return centrar(base_, s, w / 2, BORDE + FH + PIE / 2 + 4)


def cinta_adhesiva(w=230, h=64):
    c = caja(w, h, 4, (250, 236, 180), 0.62)
    rng = np.random.default_rng(1)
    for x in (0, w - 1):                       # bordes dentados
        for y in range(0, h, 8):
            d = int(rng.integers(3, 9))
            xs = slice(0, d) if x == 0 else slice(w - d, w)
            c[y:y + 4, xs] = 0
    return c


class Video:
    musica = os.path.join(AQUI, "musica", "Cheery_Monday.mp3")
    musica_inicio = 2.0

    def __init__(self):
        g = self.guion = base.Guion(GUION)
        self.tramos = {k: Tramo(k) for k in ("camion", "pila", "mano")}
        # ---- tiempos anclados a la voz
        g["llego"]["t0"] = 1.2
        g["calidad"]["t0"] = max(4.4, g.fin("llego") + 1.2)
        g["visita"]["t0"] = g.fin("calidad") + 2.0
        g["precio"]["t0"] = g.fin("visita") + 1.0
        self.fotos = [  # (clave, tipo, aterriza, texto del pie, ángulo final, desplazamiento)
            ("camion", "video", 0.45, "¡Llegó!", -3.5, (-8, 0)),
            ("mano", "video", g["calidad"]["t0"] - 0.25, "1era calidad", 4.0, (10, -6)),
            ("pila", "video", g["visita"]["t0"] - 0.25, "Pellet de trigo", -2.5, (-6, 4)),
            ("foto1", "foto", g["precio"]["t0"] - 0.2, "Vení a verlo", 5.0, (14, -4)),
            ("foto2", "foto", g.palabra("precio", 6) - 0.3, "Pellet de trigo", -4.0, (-12, 6)),
        ]
        self.chips_t = (g.palabra("precio", 3) - 0.1, g.palabra("precio", 6) + 0.1)
        self.t_cierre = g.fin("precio") + 1.3
        g["fin"]["t0"] = self.t_cierre + 0.7
        self.dur = round(max(self.t_cierre + 8.5, g.fin("fin") + 5.0), 2)
        # ---- piezas
        f1 = base.foto("forralitas_pellet/fuente/foto1.jpg")
        f2 = base.foto("forralitas_pellet/fuente/foto2.jpg")
        self.img_fotos = {"foto1": base.cover(f1, FW, FH, 0.45, 0.55, 1.0),
                          "foto2": base.cover(f2, FW, FH, 0.50, 0.55, 1.0)}
        self.papeles = {k: papel_polaroid(txt) for k, _, _, txt, *_ in self.fotos}
        self.sh_papel = sombra(self.papeles["camion"], 22, 0.45)
        self.cinta = cinta_adhesiva()
        self.fondo = self._fondo(f1)
        self.flash_cierre = None
        # cabecera
        self.pellet = T("PELLET", ANTON, 200, CREMA, trazo=6, trazo_col=MARRON, sombra=0.5)
        self.trigo = T("DE TRIGO", ANTON, 128, (255, 214, 96), trazo=6, trazo_col=MARRON, sombra=0.5)
        s = T("DE 1ERA CALIDAD", LILITA, 64, CREMA)
        w = s.shape[1] - 44 + 70
        self.calidad = centrar(caja(w, 100, 50, MARRON), s, w / 2, 52)
        self.sello = self._sello(250)
        # carteles de precio
        mk = lambda txt: (lambda s: centrar(caja(s.shape[1] - 40 + 60, 104, 12, ORO), s,
                                            (s.shape[1] - 40 + 60) / 2, 54))(T(txt, LILITA, 66, MARRON))
        self.chips = [mk("LOS MEJORES PRODUCTOS"), mk("AL MEJOR PRECIO")]
        self.sh_chips = [sombra(c, 12, 0.4) for c in self.chips]
        # partículas doradas
        rng = np.random.default_rng(5)
        self.part = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(6, 16), rng.uniform(0.3, 1.0),
                      rng.uniform(0, 6.28)) for _ in range(34)]
        self.cierre = base.Cierre(dict(titulo_f=ANTON, texto_f=FREDOKA, num_f=LILITA, col_titulo=CREMA,
                                       col_texto=MARRON, col_sub=(170, 96, 30), tarjeta=PAPEL, tarjeta_alpha=0.96,
                                       ic_fondo=ROJO, ic_tinta=CREMA, espera="¡TE ESPERAMOS!", espera_f=ANTON,
                                       col_espera=(255, 214, 96), sombra=0.6))
        self.cierre.rubro = T(base.DATOS["rubro"], FREDOKA, 36, (255, 226, 160))
        self._subs = {}
        self.estilo_sub = dict(fuente=FREDOKA, tam=58, color=CREMA, resaltado=ORO, y=1770, caja=MARRON, caja_alpha=0.95)

    def _fondo(self, img):
        f = base.cover(img, W, H, 0.5, 0.5, 1.0).astype(np.float32)
        f = cv2.GaussianBlur(f, (0, 0), 26)
        tinte = np.array((222, 158, 64), np.float32)
        f = (f * 0.45 + tinte * 0.55) * 0.86
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.hypot((xx - W / 2) / W, (yy - 1050) / H)
        luz = np.clip(1 - r * 2.2, 0, 1) ** 2 * 70                     # resplandor detrás de las fotos
        v = 1 - 0.45 * np.clip(r * 1.6 - 0.3, 0, 1)
        f = (f + luz[..., None] * np.array((1.0, 0.85, 0.55), np.float32)) * v[..., None]
        return np.clip(f, 0, 255).astype(np.uint8)

    def _sello(self, d):
        L = d * 3
        im = np.zeros((L, L, 4), np.float32)
        m = np.zeros((L, L), np.uint8)
        cv2.circle(m, (L // 2, L // 2), L // 2 - 4, 255, -1, cv2.LINE_AA)
        anillo = np.zeros((L, L), np.uint8)
        cv2.circle(anillo, (L // 2, L // 2), int(L * 0.43), 255, int(L * 0.018), cv2.LINE_AA)
        m = m.astype(np.float32) / 255
        a = anillo.astype(np.float32) / 255
        im[..., :3] = np.array(ROJO, np.float32) * m[..., None] * (1 - a[..., None]) + np.array(CREMA, np.float32) * a[..., None] * m[..., None]
        im[..., 3] = m
        im = cv2.resize(im, (d, d), interpolation=cv2.INTER_AREA)
        t = T("¡LLEGÓ!", LILITA, 72, CREMA)
        return centrar(im, t, d / 2, d / 2 + 4)

    def sfx(self):
        s = [(t - 0.12, "whoosh") for _, _, t, *_ in self.fotos] + [(t + 0.02, "golpe") for _, _, t, *_ in self.fotos[:3]]
        return s + [(0.55, "golpe"), (self.t_cierre - 0.05, "pop")] + [(t, "pop") for t in self.chips_t]

    # ---------------------------------------------------------------- polaroids
    def polaroid(self, k, tipo, t_local):
        papel = self.papeles[k].copy()
        if tipo == "video":
            tr = self.tramos[k]
            z = 1.0 + 0.06 * clamp01(t_local / 5)
            img = base.cover(tr.cuadro(max(0.0, t_local)), FW, FH, 0.5, 0.5, z)
        else:
            img = self.img_fotos[k]
            z = 1.0 + 0.05 * clamp01(t_local / 5)
            if z > 1.001:
                img = base.cover(img, FW, FH, 0.5, 0.5, z)
        return sobre(papel, base.a_sprite(img, np.ones((FH, FW), np.float32)), BORDE, BORDE)

    def pila_fotos(self, f, t):
        visibles = [x for x in self.fotos if t >= x[2] - 0.6]
        for idx, (k, tipo, t0, _, ang, (dx, dy)) in enumerate(visibles):
            orden_desde_arriba = len(visibles) - 1 - idx
            if orden_desde_arriba > 2:
                continue
            q = clamp01((t - (t0 - 0.6)) / 0.6)
            caida = e_out(q)
            cae_y = (1 - caida) * -1500
            a_ang = ang + (1 - caida) * (-22 if idx % 2 else 22)
            esc = 1.0 + 0.10 * (1 - caida) + (0.025 * math.sin(clamp01((t - t0) / 0.25) * math.pi) if t > t0 else 0)
            # las de abajo se oscurecen un poco y se corren
            fade = 1.0 - 0.25 * min(orden_desde_arriba, 2)
            x, y = PX + dx * (1 + orden_desde_arriba), PY + dy + cae_y
            spr = self.polaroid(k, tipo, t - t0 + 0.3)
            if fade < 1:
                spr = spr.copy()
                spr[..., :3] *= fade
            blit(f, self.sh_papel, x + 14, y + 26, alpha=0.9, escala=esc, ang=a_ang)
            blit(f, spr, x, y, escala=esc, ang=a_ang)
            if orden_desde_arriba == 0:
                ca = math.radians(a_ang)
                ox, oy = 0, -(FH + BORDE + PIE) / 2 * esc + 6
                cx = x + ox * math.cos(ca) + oy * math.sin(ca)
                cy = y - ox * math.sin(ca) + oy * math.cos(ca)
                blit(f, self.cinta, cx, cy, alpha=clamp01((t - t0) / 0.2), ang=a_ang + 6)

    def particulas(self, f, t):
        capa = f.copy()
        for i, (x, y, r, v, ph) in enumerate(self.part):
            yy = (y - t * 40 * v) % (H + 40) - 20
            xx = x + 20 * math.sin(t * 0.8 + ph)
            cv2.ellipse(capa, (int(xx), int(yy)), (int(r * 0.45), int(r)), (i * 37 + t * 30) % 180, 0, 360,
                        (244, 206, 130), -1, cv2.LINE_AA)
        cv2.addWeighted(capa, 0.45, f, 0.55, 0, dst=f)

    def cabecera(self, f, t):
        q = prog(t, 0.15, 0.45)
        blit(f, self.pellet, 640, 200 - (1 - e_out(q)) * 80, alpha=clamp01(q * 3))
        q2 = prog(t, 0.3, 0.45)
        blit(f, self.trigo, 640, 345 + (1 - e_out(q2)) * 60, alpha=clamp01(q2 * 3))
        q3 = prog(t, 0.55, 0.4)
        blit(f, self.calidad, 640, 470, alpha=clamp01(q3 * 3), escala=max(e_back(q3, 2.0), 0.01), ang=-2)
        qs = prog(t, 0.45, 0.3)
        lat = 1 + 0.04 * math.sin(t * 4) if t > 1.2 else 1
        blit(f, self.sello, 190, 290, alpha=clamp01(qs * 4), escala=max((1 + 1.2 * (1 - e_out(qs))) * lat, 0.01), ang=-14)

    def escena(self, t):
        f = self.fondo.copy()
        self.particulas(f, t)
        self.pila_fotos(f, t)
        self.cabecera(f, t)
        for i, (c, sh, t0) in enumerate(zip(self.chips, self.sh_chips, self.chips_t)):
            q = prog(t, t0, 0.35)
            if q > 0:
                x = W / 2 + (1 - e_out(q)) * W * (1 if i else -1)
                y = 1440 + i * 125
                blit(f, sh, x + 6, y + 10, alpha=clamp01(q * 3), ang=-4 + 2 * i)
                blit(f, c, x, y, alpha=clamp01(q * 3), ang=-4 + 2 * i)
        return f

    def esc_cierre(self, t):
        f = self.fondo.copy()
        self.particulas(f, t)
        self.cierre.dibujar(f, t - self.t_cierre, y0=200, desde="alterno")
        return f

    def frame(self, t):
        t = min(t, self.dur - 1e-3)
        c = self.t_cierre
        f = self.escena(t) if t < c else self.esc_cierre(t)
        if c - 0.12 <= t < c + 0.45:                      # flash de cámara
            k = 1 - clamp01((t - c) / 0.45) if t >= c else clamp01((t - (c - 0.12)) / 0.12)
            f = np.clip(f.astype(np.float32) + 255 * k, 0, 255).astype(np.uint8)
        f = np.ascontiguousarray(f)
        base.subtitulos(f, self.guion, t, self.estilo_sub, self._subs)
        if t < 0.2:
            f = (f.astype(np.float32) * (t / 0.2)).astype(np.uint8)
        if t > self.dur - 0.5:
            f = (f.astype(np.float32) * ((self.dur - t) / 0.5)).astype(np.uint8)
        return f


if __name__ == "__main__":
    base.ejecutar(Video(), "forralitas_pellet_trigo")
