"""Vitrina 1 — TRAGAMONEDAS: el rodillo gira y cae en cada producto justo cuando la voz lo nombra; cartel con luces
que corren, monedas al acertar y rayos dorados de fondo.   python tragamonedas.py [--cuadros 1 5]"""
import math
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vitrina import PRODUCTOS, Vitrina, W, H, base, fp  # noqa: E402

T, blit, caja, centrar, sombra, sobre = base.T, base.blit, base.caja, base.centrar, base.sombra, base.sobre
prog, clamp01, e_out, e_inout, e_back = base.prog, base.clamp01, base.e_out, base.e_inout, base.e_back
LILITA, FREDOKA = base.LILITA, base.FREDOKA
BORDO = (110, 16, 42)
BORDO_OSC = (38, 4, 16)
ORO = (255, 198, 58)
ORO_OSC = (176, 112, 18)
CREMA = (255, 240, 200)
FOCO = (255, 236, 150)

WX, WW, WH = 110, 860, 920                   # ventana del rodillo
MY = 335                                     # borde superior de la máquina
MH = WH + 380                                # alto de la máquina
PLACA_Y, PLACA_H = MY + 105 + WH + 40, 210   # placa con el nombre
DY = 30                                      # corrimiento del cartel
N_GIRO = 3                                   # fotos que pasan en cada giro


def focos_rect(x0, y0, x1, y1, paso):
    pts = []
    for x in np.arange(x0, x1, paso):
        pts.append((x, y0))
    for y in np.arange(y0, y1, paso):
        pts.append((x1, y))
    for x in np.arange(x1, x0, -paso):
        pts.append((x, y1))
    for y in np.arange(y1, y0, -paso):
        pts.append((x0, y))
    return pts


class Video(Vitrina):
    musica_archivo = "Hep_Cats.mp3"
    intro = ("¡Girá y mirá todo lo que tenemos en Forralitas!", "*¡Girá* y *mirá* | todo lo que *tenemos* | en *Forralitas!*")
    fin = ("¡Vení a buscar lo tuyo! ¡Te esperamos!", "*¡Vení* a buscar | lo *tuyo!* | *¡Te* *esperamos!*")
    foto_wh = (WW, WH)
    estilo_sub = dict(fuente=FREDOKA, tam=56, color=BORDO_OSC, resaltado=(200, 20, 60), y=1770, caja=ORO, caja_alpha=1.0)

    def __init__(self):
        super().__init__()
        self.fondo = self._fondo()
        self.rayos = self._rayos()
        self.maquina = self._maquina()
        self.sombra_ventana = self._sombra_ventana()
        self.cartel = self._cartel()
        logo = np.zeros((WH, WW, 3), np.uint8)
        logo[:] = CREMA
        lg = fp.logo_circular(470)
        self.panel_logo = self._plano(sobre(base.a_sprite(logo.astype(np.float32), np.ones((WH, WW), np.float32)),
                                            lg, (WW - 470) // 2, (WH - 470) // 2))
        self.tiras = {}
        self.nombres_spr = [self._nombre(n) for n in self.nombres]
        self.espera_spr = self._nombre("¡A GIRAR!")
        on = np.zeros((60, 60, 4), np.float32)
        g = np.zeros((60, 60), np.float32)
        cv2.circle(g, (30, 30), 13, 1, -1, cv2.LINE_AA)
        halo = cv2.GaussianBlur(g, (0, 0), 7) * 0.9
        a = np.clip(g + halo, 0, 1)
        on[..., :3] = np.array(FOCO, np.float32) * a[..., None]
        on[..., 3] = a
        self.foco_on = on
        off = np.zeros((60, 60, 4), np.float32)
        ao = np.zeros((60, 60), np.float32)
        cv2.circle(ao, (30, 30), 11, 1, -1, cv2.LINE_AA)
        off[..., 3] = ao
        off[..., :3] = np.array((120, 70, 30), np.float32) * off[..., 3:4]
        self.foco_off = off
        self.focos_cartel = focos_rect(70, 70 + DY, 1010, 300 + DY, 46)
        self.focos_placa = focos_rect(80, PLACA_Y - 10, 1000, PLACA_Y + PLACA_H + 10, 46)
        self.moneda = self._moneda()
        self.cierre = base.Cierre(dict(titulo_f=LILITA, texto_f=FREDOKA, num_f=LILITA, col_titulo=ORO, col_texto=CREMA,
                                       col_sub=ORO, tarjeta=(70, 8, 28), tarjeta_alpha=0.95, ic_fondo=ORO, ic_tinta=BORDO_OSC,
                                       espera="¡TE ESPERAMOS!", espera_f=LILITA, col_espera=ORO))

    # ------------------------------------------------------------ piezas fijas
    def _fondo(self):
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H * 0.42) / H) ** 2)
        m = np.clip(d / 0.75, 0, 1)[..., None]
        return (np.array(BORDO, np.float32) * (1 - m) + np.array(BORDO_OSC, np.float32) * m).astype(np.uint8)

    def _rayos(self):
        L = 2400
        r = np.zeros((L, L), np.float32)
        for k in range(24):
            a0 = 2 * math.pi * k / 24
            pts = [(L / 2, L / 2), (L / 2 + L * math.cos(a0), L / 2 + L * math.sin(a0)),
                   (L / 2 + L * math.cos(a0 + 0.13), L / 2 + L * math.sin(a0 + 0.13))]
            cv2.fillPoly(r, [np.array(pts, np.int32)], 1.0, cv2.LINE_AA)
        return r

    def _maquina(self):
        m = caja(1000, MH, 60, ORO_OSC)
        m = centrar(m, caja(980, MH - 20, 52, ORO), 500, MH / 2)
        cuerpo = caja(944, MH - 56, 40, (150, 22, 52))
        m = centrar(m, cuerpo, 500, MH / 2)
        # brillo arriba del cuerpo
        brillo = caja(900, 60, 30, (255, 255, 255), 0.10)
        m = centrar(m, brillo, 500, 70)
        # marco de la ventana
        m = centrar(m, caja(WW + 40, WH + 40, 30, ORO), 500, 70 + 20 + WH / 2 + 15)
        m = centrar(m, caja(WW + 20, WH + 20, 24, (30, 10, 10)), 500, 70 + 20 + WH / 2 + 15)
        return m

    def _sombra_ventana(self):
        y = np.linspace(-1, 1, WH)
        s = 0.45 + 0.55 * np.cos(y * math.pi / 2) ** 0.7       # rodillo: más oscuro arriba y abajo
        return s[:, None, None].astype(np.float32)

    def _cartel(self):
        c = caja(940, 230, 36, ORO)
        c = centrar(c, caja(910, 200, 28, BORDO_OSC), 470, 115)
        t1 = T("¿QUÉ TE LLEVÁS HOY?", LILITA, base.ajustar("¿QUÉ TE LLEVÁS HOY?", LILITA, 96, 820), ORO, sombra=0.4)
        return centrar(c, t1, 470, 112)

    def _nombre(self, n):
        palabras, filas, act = n.split(), [], ""
        for w in palabras:
            if act and len(act) + 1 + len(w) > 16:
                filas.append(act)
                act = w
            else:
                act = (act + " " + w).strip()
        filas.append(act)
        tam = 96 if len(filas) == 1 else 74

        def recortar(s):                                 # saca el margen transparente de arriba y abajo
            filas_a = np.where(s[..., 3].max(1) > 0.03)[0]
            return s[filas_a[0]:filas_a[-1] + 1]
        sprs = [recortar(T(f, LILITA, base.ajustar(f, LILITA, tam, 820), CREMA, trazo=4, trazo_col=(120, 40, 0)))
                for f in filas]
        h = sum(s.shape[0] for s in sprs) + 10 * (len(sprs) - 1)
        out = np.zeros((h, max(s.shape[1] for s in sprs), 4), np.float32)
        y = 0
        for s in sprs:
            out = sobre(out, s, (out.shape[1] - s.shape[1]) // 2, y)
            y += s.shape[0] + 10
        if out.shape[0] > 176:                           # que entre en la placa
            k = 176 / out.shape[0]
            out = cv2.resize(out, (int(out.shape[1] * k), 176), interpolation=cv2.INTER_AREA)
        return out

    def _moneda(self):
        m = np.zeros((64, 64, 4), np.float32)
        a = np.zeros((64, 64), np.float32)
        cv2.circle(a, (32, 32), 28, 1, -1, cv2.LINE_AA)
        col = np.zeros((64, 64, 3), np.float32)
        col[:] = ORO
        cv2.circle(col, (32, 32), 20, ORO_OSC, 4, cv2.LINE_AA)
        cv2.circle(col, (25, 24), 6, (255, 250, 210), -1, cv2.LINE_AA)
        m[..., :3] = col * a[..., None]
        m[..., 3] = a
        return m

    def _plano(self, spr):
        return (spr[..., :3] + 0).clip(0, 255).astype(np.uint8)

    # ------------------------------------------------------------ rodillo
    def img(self, k):
        return self.panel_logo if k < 0 else self.fotos[k]

    def tira(self, i):
        """[extra, nueva, r2, r1, anterior] de arriba hacia abajo (el rodillo gira hacia abajo)."""
        if i not in self.tiras:
            rng = np.random.default_rng(100 + i)
            otras = [k for k in range(len(PRODUCTOS)) if k not in (i, i - 1)]
            r = rng.choice(otras, 3, replace=False)
            self.tiras = {i: np.concatenate([self.img(r[2]), self.img(i), self.img(r[1]), self.img(r[0]),
                                             self.img(i - 1)], 0)}
        return self.tiras[i]

    def giro(self, t):
        """→ (índice que se muestra/aterriza, imagen de la ventana, aterrizó, velocidad)"""
        i = self.idx(t + 0.45)                      # el giro empieza un poco antes del cambio
        if i < 0:
            return -1, self.panel_logo, True, 0
        c = self.cambios[i]
        ini = max(self.cambios[i - 1] + 0.35 if i > 0 else c - 0.45, c - 0.42)
        if t < ini:
            return i - 1, self.img(i - 1), True, 0
        tira = self.tira(i)
        u = clamp01((t - ini) / (c - ini))
        pos = N_GIRO * (1 - (1 - u) ** 2.2)
        vel = N_GIRO * 2.2 * (1 - u) ** 1.2 / (c - ini)
        if t >= c:                                    # rebote al frenar
            d = t - c
            pos = N_GIRO + 0.09 * math.sin(d * 22) * math.exp(-d * 9)
            vel = 0
        y0 = int(round((N_GIRO + 1 - pos) * WH))
        y0 = min(max(y0, 0), tira.shape[0] - WH)
        v = tira[y0:y0 + WH]
        if vel > 0.5:
            k = int(min(vel * WH / 30 * 0.5, 140))
            if k > 2:
                v = cv2.blur(v, (1, k))
        return i, v, t >= c, vel

    # ------------------------------------------------------------ escena
    def focos(self, f, pts, t, todos=False):
        paso = int(t * 9)
        for j, (x, y) in enumerate(pts):
            on = todos or (j + paso) % 3 != 0
            blit(f, self.foco_on if on else self.foco_off, x, y)

    def escena(self, t):
        f = self.fondo.copy()
        # rayos dorados girando
        M = cv2.getRotationMatrix2D((1200, 1200), t * 8, 1.0)
        M[0, 2] += W / 2 - 1200
        M[1, 2] += 820 - 1200
        r = cv2.warpAffine(self.rayos, M, (W, H))
        f = (f.astype(np.float32) + r[..., None] * np.array((60, 30, 8), np.float32)).clip(0, 255).astype(np.uint8)
        # cartel de arriba
        q = prog(t, 0.1, 0.5)
        blit(f, sombra(self.cartel, 16, 0.4), W / 2 + 6, 185 + DY - (1 - e_out(q)) * 320 + 12)
        blit(f, self.cartel, W / 2, 185 + DY - (1 - e_out(q)) * 320)
        # máquina
        my = MY
        blit(f, sombra(self.maquina, 26, 0.55), W / 2 + 8, my + MH / 2 + 20)
        blit(f, self.maquina, W / 2, my + MH / 2)
        i, ventana, aterrizo, vel = self.giro(t)
        v = (ventana.astype(np.float32) * self.sombra_ventana).clip(0, 255).astype(np.uint8)
        y0 = my + 105
        x0 = WX
        f[y0:y0 + WH, x0:x0 + WW] = v
        cv2.line(f, (x0 - 10, y0 + WH // 2), (x0 + 24, y0 + WH // 2), ORO, 8, cv2.LINE_AA)        # marcas de "línea"
        cv2.line(f, (x0 + WW - 24, y0 + WH // 2), (x0 + WW + 10, y0 + WH // 2), ORO, 8, cv2.LINE_AA)
        # destello al aterrizar
        ci = self.idx(t)
        tc = self.cambios[ci] if ci >= 0 else -9
        dt = t - tc
        if 0 <= dt < 0.25:
            fl = (1 - dt / 0.25) * 0.35
            zona = f[y0:y0 + WH, x0:x0 + WW].astype(np.float32)
            f[y0:y0 + WH, x0:x0 + WW] = (zona + (255 - zona) * fl).astype(np.uint8)
        # contador
        if ci >= 0:
            n = T(f"{ci + 1:02d}/{len(PRODUCTOS)}", LILITA, 50, BORDO_OSC)
            b = centrar(caja(n.shape[1] + 10, 72, 36, ORO), n, (n.shape[1] + 10) / 2, 38)
            blit(f, b, x0 + 30 + b.shape[1] / 2, y0 + 30 + 36)
        # placa del nombre
        cv2.rectangle(f, (80, PLACA_Y), (1000, PLACA_Y + PLACA_H), BORDO_OSC, -1, cv2.LINE_AA)
        self.focos(f, self.focos_placa, t, todos=(0 <= dt < 0.5))
        self.focos(f, self.focos_cartel, t + 0.5, todos=(0 <= dt < 0.5))
        cy = PLACA_Y + PLACA_H / 2
        if ci < 0:
            q = prog(t, 0.6, 0.5)
            blit(f, self.espera_spr, W / 2, cy, alpha=clamp01(q * 3) * (0.55 + 0.45 * (int(t * 3) % 2)))
        elif aterrizo and i == ci:
            q = prog(t, tc, 0.3)
            blit(f, self.nombres_spr[ci], W / 2, cy, escala=max(e_back(q, 2.2), 0.01))
        else:
            for k in range(3):                         # puntos de espera mientras gira
                on = (int(t * 12) + k) % 3 == 0
                cv2.circle(f, (int(W / 2 + (k - 1) * 60), int(cy)), 14, ORO if on else ORO_OSC, -1, cv2.LINE_AA)
        # monedas al acertar
        if 0 <= dt < 0.7 and ci >= 0:
            rng = np.random.default_rng(7 + ci)
            for _ in range(12):
                vx, vy = rng.uniform(-900, 900), rng.uniform(-1500, -800)
                x = W / 2 + vx * dt
                y = PLACA_Y + 40 + vy * dt + 2600 * dt * dt
                blit(f, self.moneda, x, y, alpha=clamp01((0.7 - dt) * 4),
                     escala=0.7 + 0.5 * abs(math.cos(dt * 14 + vx)))
        return f

    def esc_cierre(self, t):
        f = self.fondo.copy()
        M = cv2.getRotationMatrix2D((1200, 1200), t * 8, 1.0)
        M[0, 2] += W / 2 - 1200
        M[1, 2] += 700 - 1200
        r = cv2.warpAffine(self.rayos, M, (W, H))
        f = (f.astype(np.float32) + r[..., None] * np.array((40, 20, 6), np.float32)).clip(0, 255).astype(np.uint8)
        self.cierre.dibujar(f, t - self.t_cierre, y0=200, desde="alterno")
        return f

    def transicion(self, a, b, p, t):
        """El cierre 'cae' como un rodillo, con desenfoque de movimiento."""
        e = e_inout(p)
        off = int(e * H)
        tira = np.concatenate([b, a], 0)
        f = tira[H - off:2 * H - off]
        vel = math.sin(p * math.pi)
        k = int(vel * 90)
        if k > 2:
            f = cv2.blur(f, (1, k))
        return f


if __name__ == "__main__":
    base.ejecutar(Video(), "forralitas_vitrina_tragamonedas")
