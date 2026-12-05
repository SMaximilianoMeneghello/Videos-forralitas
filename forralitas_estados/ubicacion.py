"""Estado 3 — "¿DÓNDE ESTAMOS?": estilo navegador. Un mapa dibujado (ilustrativo) con el recorrido que se traza hasta
el pin, cartel "LLEGASTE A DESTINO" y una ficha que sube con las fotos del dron, la dirección y los horarios.
python ubicacion.py [--cuadros 1 5]"""
import math
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import MUSICA, SoloAlgunos, W, H, base  # noqa: E402

fp = base.fp
T, blit, caja, centrar, sombra, sobre = base.T, base.blit, base.caja, base.centrar, base.sombra, base.sobre
prog, clamp01, e_out, e_inout, e_back = base.prog, base.clamp01, base.e_out, base.e_inout, base.e_back
MONT, FREDOKA, LILITA, ANTON = base.MONT, base.FREDOKA, base.LILITA, base.ANTON
SUELO = (236, 232, 222)
PARCELA = (226, 221, 207)
VERDE = (205, 225, 190)
CALLE = (255, 255, 255)
BORDE = (200, 196, 186)
RUTA = (255, 214, 120)
RUTA_B = (226, 170, 60)
AZUL = (30, 110, 220)
NAV = (14, 56, 84)
ROJO = (214, 48, 48)
TINTA = (34, 34, 38)
GRIS = (110, 110, 116)
BLANCO = (255, 255, 255)
VERDE_OK = (30, 150, 80)

GUION = [
    ("intro", "¿Sabés dónde estamos?", "¿Sabés *dónde* *estamos?*"),
    ("dir", "En Ruta trescientos cinco, kilómetro siete y medio, Las Talitas.",
     "En *Ruta* *305,* _ | *kilómetro* *7* *y* *medio,* | *Las* *Talitas.*"),
    ("hor", "Atendemos de lunes a viernes de ocho a diecinueve, y los sábados de ocho y media a diecinueve.",
     "Atendemos de *lunes* a *viernes* | de *8* a *19,* | y los *sábados* | de *8* y *media* a *19.*"),
    ("fin", "¡Vení a visitarnos a Forralitas!", "*¡Vení* a *visitarnos* | a *Forralitas!*"),
]
# recorrido (en coordenadas de pantalla) por calles hasta la ruta y el local
CAMINO = [(140, 1880), (140, 1500), (430, 1500), (430, 1180), (330, 1035), (560, 700)]
DESTINO = (560, 700)
SHEET_Y = 1000          # borde superior de la ficha (1.ª parada)
SHEET_Y2 = 600          # 2.ª parada: sube más para mostrar los horarios
FOTO_W, FOTO_H = 1000, 530


def largo_acumulado(pts):
    d = [0.0]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        d.append(d[-1] + math.hypot(x1 - x0, y1 - y0))
    return d


def punto_en(pts, acum, s):
    s = min(max(s, 0), acum[-1])
    for i in range(len(pts) - 1):
        if s <= acum[i + 1]:
            u = (s - acum[i]) / max(acum[i + 1] - acum[i], 1e-6)
            (x0, y0), (x1, y1) = pts[i], pts[i + 1]
            return x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, math.degrees(math.atan2(y1 - y0, x1 - x0)), i
    return pts[-1][0], pts[-1][1], 0.0, len(pts) - 2


class Video:
    musica = os.path.join(MUSICA, "Bossa_Antigua.mp3")
    musica_inicio = 0.0

    def __init__(self):
        g = self.guion = base.Guion(GUION)
        g["intro"]["t0"] = 0.8
        self.t_ruta = (1.0, 5.2)                       # el recorrido se dibuja en este lapso
        g["dir"]["t0"] = self.t_ruta[1] - 1.6
        self.t_llega = self.t_ruta[1]
        self.t_ficha = g.fin("dir") + 0.4
        g["hor"]["t0"] = self.t_ficha + 1.9
        self.t_foto2 = g["hor"]["t0"]
        self.t_cierre = g.fin("hor") + 1.0
        g["fin"]["t0"] = self.t_cierre + 0.6
        self.dur = round(max(self.t_cierre + 8.0, g.fin("fin") + 4.5), 2)
        self.acum = largo_acumulado(CAMINO)
        self.mapa = self._mapa()
        self.pin = fp.icono_pin(150, ROJO)
        self.sh_pin = sombra(self.pin, 10, 0.35)
        et = T("Forralitas", LILITA, 46, TINTA)
        self.etiqueta = sobre(caja(et.shape[1] + 44, 76, 38, BLANCO), et, 22, (76 - et.shape[0]) // 2)
        self.sh_et = sombra(self.etiqueta, 10, 0.3)
        # banner de navegación
        self.banner_ir = self._banner("Seguí hasta Ruta 305", "Destino: Forralitas")
        self.banner_ok = self._banner("¡Llegaste a destino!", "Ruta 305 km 7,5 · Las Talitas", ok=True)
        # ficha
        d1 = base.foto("assets/dron/dron1.jpg")
        d2 = base.foto("assets/dron/dron2.jpg")
        m = base.mascara_redonda(FOTO_W, FOTO_H, 28)
        self.fotos = [base.a_sprite(base.cover(d, FOTO_W, FOTO_H, 0.5, 0.5, 1.0), m) for d in (d1, d2)]
        self.ficha = self._ficha()
        self.filas_hor = self._horarios()
        self.cierre = base.Cierre(dict(titulo_f=LILITA, texto_f=FREDOKA, num_f=LILITA, col_titulo=NAV, col_texto=TINTA,
                                       col_sub=AZUL, tarjeta=BLANCO, tarjeta_alpha=0.96, ic_fondo=AZUL, ic_tinta=BLANCO,
                                       espera="¡TE ESPERAMOS!", espera_f=LILITA, col_espera=ROJO))
        self._subs = {}
        self.subs = g
        self.estilo_sub = dict(fuente=FREDOKA, tam=56, color=BLANCO, resaltado=(255, 214, 120), y=1770, caja=NAV,
                               caja_alpha=0.95)

    # ---------------------------------------------------------------- mapa ilustrativo
    def _mapa(self):
        f = np.zeros((H, W, 3), np.uint8)
        f[:] = SUELO
        rng = np.random.default_rng(11)
        for _ in range(60):                                   # parcelas y verdes
            x, y = rng.uniform(-100, W), rng.uniform(-100, H)
            w, h = rng.uniform(120, 340), rng.uniform(100, 300)
            col = VERDE if rng.random() < 0.35 else PARCELA
            box = cv2.boxPoints(((x, y), (w, h), rng.uniform(-8, 8))).astype(np.int32)
            cv2.fillPoly(f, [box], col, cv2.LINE_AA)
        calles = [[(140, 1980), (140, -50)], [(-50, 1500), (1130, 1500)], [(430, 1980), (430, 1180)],
                  [(-50, 1180), (1130, 1180)], [(800, 1980), (800, 1180)], [(-50, 380), (320, 600)]]
        for c in calles:
            cv2.polylines(f, [np.array(c, np.int32)], False, BORDE, 34, cv2.LINE_AA)
        for c in calles:
            cv2.polylines(f, [np.array(c, np.int32)], False, CALLE, 26, cv2.LINE_AA)
        ruta = np.array([(-80, 1520), (330, 1035), (700, 520), (1160, -40)], np.int32)   # la ruta 305 (diagonal)
        cv2.polylines(f, [ruta], False, RUTA_B, 62, cv2.LINE_AA)
        cv2.polylines(f, [ruta], False, RUTA, 50, cv2.LINE_AA)
        # nombre de la ruta sobre el trazo
        s = T("RUTA 305", MONT, 34, (150, 100, 20))
        lado = s.shape[1] + 20                               # lienzo cuadrado para que no se recorte al rotar
        s = sobre(np.zeros((lado, lado, 4), np.float32), s, 10, (lado - s.shape[0]) // 2)
        for x, y in ((775, 430), (170, 1255)):
            blit(f, s, x, y, ang=50)
        # el local: un rectángulo rojo al costado de la ruta
        cv2.rectangle(f, (600, 640), (690, 720), (200, 70, 60), -1, cv2.LINE_AA)
        return f

    def _banner(self, l1, l2, ok=False):
        b = caja(1000, 210, 34, VERDE_OK if ok else NAV)
        ic = np.zeros((110, 110), np.uint8)
        if ok:
            cv2.polylines(ic, [np.array([[20, 58], [46, 84], [92, 28]], np.int32)], False, 255, 14, cv2.LINE_AA)
        else:
            cv2.fillPoly(ic, [np.array([[55, 6], [98, 52], [70, 52], [70, 104], [40, 104], [40, 52], [12, 52]], np.int32)],
                         255, cv2.LINE_AA)
        b = centrar(b, base.a_sprite(np.full((110, 110, 3), BLANCO, np.float32), ic.astype(np.float32) / 255), 100, 105)
        b = sobre(b, T(l1, LILITA, base.ajustar(l1, LILITA, 64, 780), BLANCO), 170, 30)
        b = sobre(b, T(l2, FREDOKA, base.ajustar(l2, FREDOKA, 40, 780), (210, 230, 240)), 172, 118)
        return b

    def _ficha(self):
        h = H - SHEET_Y2 + 80
        s = caja(W, h, 50, BLANCO)
        s = centrar(s, caja(120, 12, 6, (210, 210, 214)), W / 2, 26)
        y = 50 + FOTO_H + 30
        s = sobre(s, T("Forrajería Forralitas", LILITA, 62, TINTA), 40, y)
        s = sobre(s, T("Forrajería y Semillería", FREDOKA, 38, GRIS), 44, y + 86)
        ic = base.icono("ubicacion", 70, ROJO, BLANCO)
        s = centrar(s, ic, 80, y + 200)
        s = sobre(s, T("Ruta 305 km 7,5 · Las Talitas", FREDOKA, 44, TINTA), 130, y + 168)
        return s

    def _horarios(self):
        filas = []
        for dia, hs in base.DATOS["horarios"]:
            f = caja(1000, 96, 24, (238, 246, 240))
            f = centrar(f, base.icono("reloj", 64, VERDE_OK, BLANCO), 60, 48)
            f = sobre(f, T(dia, FREDOKA, 44, TINTA), 110, 14)
            hs_s = T(hs, LILITA, 50, VERDE_OK)
            f = sobre(f, hs_s, 1000 - hs_s.shape[1] - 10, 10)
            filas.append(f)
        return filas

    def sfx(self):
        return [(self.t_llega, "pop"), (self.t_ficha, "whoosh"), (self.t_foto2, "whoosh"),
                (self.t_cierre - 0.25, "whoosh")]

    # ---------------------------------------------------------------- escena
    def escena(self, t):
        # mapa con zoom lento hacia el destino
        z = 1.0 + 0.10 * e_inout(clamp01(t / (self.t_ficha + 1)))
        f = self.mapa
        if z > 1.001:
            f = base.cover(f, W, H, DESTINO[0] / W, DESTINO[1] / H, z)
        f = f.copy()

        # misma cuenta que fp.recorte: origen de la vista en el mapa
        ox = float(np.clip(DESTINO[0] - W / (2 * z), 0, W - W / z)) if z > 1.001 else 0.0
        oy = float(np.clip(DESTINO[1] - H / (2 * z), 0, H - H / z)) if z > 1.001 else 0.0

        def pantalla(x, y):
            return (x - ox) * z, (y - oy) * z
        # recorrido dibujado hasta el avance actual
        a, b = self.t_ruta
        avance = e_inout(clamp01((t - a) / (b - a))) * self.acum[-1]
        x, y, ang, seg = punto_en(CAMINO, self.acum, avance)
        pts = [pantalla(*p) for p in CAMINO[:seg + 1]] + [pantalla(x, y)]
        pts = np.array(pts, np.int32)
        if avance > 0:
            cv2.polylines(f, [pts], False, (16, 74, 170), 30, cv2.LINE_AA)
            cv2.polylines(f, [pts], False, AZUL, 22, cv2.LINE_AA)
        # el resto del recorrido, punteado
        resto = [pantalla(x, y)] + [pantalla(*p) for p in CAMINO[seg + 1:]]
        for (x0, y0), (x1, y1) in zip(resto, resto[1:]):
            n = int(math.hypot(x1 - x0, y1 - y0) / 34)
            for k in range(n):
                u = k / max(n, 1)
                cv2.circle(f, (int(x0 + (x1 - x0) * u), int(y0 + (y1 - y0) * u)), 7, (120, 160, 230), -1, cv2.LINE_AA)
        # pin del destino (rebota al llegar)
        px, py = pantalla(*DESTINO)
        q = prog(t, self.t_llega - 0.1, 0.5)
        salto = abs(math.sin(min(q, 1) * math.pi * 2)) * 50 * (1 - q) if q > 0 else 0
        blit(f, self.sh_pin, px + 6, py - 60, alpha=0.8)
        blit(f, self.pin, px, py - 75 - salto, escala=1 + 0.25 * (1 - e_out(q)) * (q > 0))
        qe = prog(t, self.t_llega + 0.2, 0.4)
        if qe > 0:
            ex = px - 70 - self.etiqueta.shape[1] / 2
            blit(f, self.sh_et, ex + 4, py - 120, alpha=clamp01(qe * 3))
            blit(f, self.etiqueta, ex, py - 125, alpha=clamp01(qe * 3), escala=max(e_back(qe, 1.6), 0.01))
        # "auto" (flecha azul) mientras viaja
        cx, cy = pantalla(x, y)
        if t < self.t_llega + 0.3:
            cv2.circle(f, (int(cx), int(cy)), 34, BLANCO, -1, cv2.LINE_AA)
            cv2.circle(f, (int(cx), int(cy)), 26, AZUL, -1, cv2.LINE_AA)
            r = math.radians(ang)
            tri = [(cx + 18 * math.cos(r), cy + 18 * math.sin(r)),
                   (cx + 12 * math.cos(r + 2.4), cy + 12 * math.sin(r + 2.4)),
                   (cx + 12 * math.cos(r - 2.4), cy + 12 * math.sin(r - 2.4))]
            cv2.fillPoly(f, [np.array(tri, np.int32)], BLANCO, cv2.LINE_AA)
        # banner de arriba
        q = prog(t, 0.2, 0.5)
        ok = t >= self.t_llega
        ban = self.banner_ok if ok else self.banner_ir
        qb = prog(t, self.t_llega, 0.35) if ok else 1
        blit(f, sombra(ban, 14, 0.3), W / 2 + 4, 175 - (1 - e_out(q)) * 300 + 10)
        blit(f, ban, W / 2, 175 - (1 - e_out(q)) * 300, escala=1 + 0.06 * math.sin(qb * math.pi))
        # ficha que sube
        qf = prog(t, self.t_ficha, 0.6)
        if qf > 0:
            y0 = H + 40 - (H + 40 - SHEET_Y) * e_out(qf) - (SHEET_Y - SHEET_Y2) * e_inout(prog(t, self.t_foto2 - 0.2, 0.7))
            fic = self.ficha.copy()
            # foto (cambia de toma con un fundido)
            p2 = clamp01((t - self.t_foto2) / 0.5)
            foto = self.fotos[0] if p2 <= 0 else (self.fotos[1] if p2 >= 1 else
                                                  self.fotos[0] * (1 - p2) + self.fotos[1] * p2)
            fic = sobre(fic, foto, 40, 50)
            blit(f, sombra(fic, 20, 0.35), W / 2, y0 + fic.shape[0] / 2 - 8)
            blit(f, fic, W / 2, y0 + fic.shape[0] / 2)
            # horarios
            for i, fila in enumerate(self.filas_hor):
                qh = prog(t, self.t_foto2 + 0.3 + 0.25 * i, 0.4)
                if qh > 0:
                    yy = y0 + 50 + FOTO_H + 30 + 290 + i * 112
                    blit(f, fila, W / 2 + (1 - e_out(qh)) * W, yy + 48, alpha=clamp01(qh * 3))
        return f

    def esc_cierre(self, t):
        f = self.mapa.copy()
        f = cv2.GaussianBlur(f, (0, 0), 8)
        f = (f.astype(np.float32) * 0.92 + 20).clip(0, 255).astype(np.uint8)
        self.cierre.dibujar(f, t - self.t_cierre, y0=200, desde="alterno")
        return f

    def frame(self, t):
        t = min(t, self.dur - 1e-3)
        c = self.t_cierre
        if c - 0.3 <= t < c + 0.3:                       # el pin "abre" el cierre: círculo desde el destino
            p = e_inout((t - (c - 0.3)) / 0.6)
            a, b = self.escena(min(t, c - 1e-3)), self.esc_cierre(max(t, c))
            m = np.zeros((H, W), np.uint8)
            cv2.circle(m, DESTINO, int(p * 2100), 255, -1, cv2.LINE_AA)
            m = (m.astype(np.float32) / 255)[..., None]
            f = (a * (1 - m) + b * m).astype(np.uint8)
        elif t < c:
            f = self.escena(t)
        else:
            f = self.esc_cierre(t)
        f = np.ascontiguousarray(f)
        base.subtitulos(f, self.subs, t, self.estilo_sub, self._subs)
        if t < 0.2:
            f = (f.astype(np.float32) * (t / 0.2)).astype(np.uint8)
        if t > self.dur - 0.5:
            f = (f.astype(np.float32) * ((self.dur - t) / 0.5)).astype(np.uint8)
        return f


if __name__ == "__main__":
    base.ejecutar(Video(), "forralitas_estado_ubicacion")
