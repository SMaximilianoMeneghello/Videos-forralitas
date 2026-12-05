"""Vitrina 3 — CARTAS: mesa de paño verde; una carta grande se da vuelta con cada producto cuando la voz lo nombra y
abajo se van descubriendo 16 cartitas (al final quedan todos los productos a la vista).   python cartas.py [--cuadros 1 5]"""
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
PANO = (22, 104, 62)
PANO_OSC = (8, 52, 30)
ORO = (255, 214, 90)
ROJO = (176, 26, 42)
VERDE_T = (18, 78, 44)
BLANCO = (255, 255, 255)

CW, CH = 680, 920                  # carta grande
CX, CY = W / 2, 300 + CH / 2
MW, MH, MG = 108, 150, 13          # cartitas
FILAS_Y = (1345, 1515)
INCL = [-2.5, 2.0, -1.5, 2.5, -2.0, 1.5, -2.5, 2.0, -1.0, 2.5, -2.0, 1.5, -2.5, 1.0, -1.5, 2.0]


class Video(Vitrina):
    musica_archivo = "Monkeys_Spinning_Monkeys.mp3"
    intro = ("Descubrí todo lo que tenemos en Forralitas.", "*Descubrí* todo | lo que *tenemos* | en *Forralitas.*")
    fin = ("¡Elegí lo que necesitás! ¡Te esperamos!", "*¡Elegí* lo que | *necesitás!* | *¡Te* *esperamos!*")
    foto_wh = (CW - 40, 670)
    estilo_sub = dict(fuente=FREDOKA, tam=56, color=VERDE_T, resaltado=ROJO, y=1775, caja=BLANCO, caja_alpha=1.0)

    def __init__(self):
        super().__init__()
        self.fondo = self._fondo()
        self.titulo = T("¡DESCUBRÍ NUESTROS PRODUCTOS!", LILITA, base.ajustar("¡DESCUBRÍ NUESTROS PRODUCTOS!", LILITA, 84, 960),
                        BLANCO, sombra=0.5)
        self.dorso = self._dorso(CW, CH, 34, fp.logo_circular(300))
        self.caras = [self._cara(i) for i in range(len(PRODUCTOS))]
        self.sh_carta = sombra(caja(CW, CH, 34, BLANCO), 22, 0.55)
        self.mini_dorso = self._dorso(MW, MH, 12, None)
        self.mini_caras = [self._mini(i) for i in range(len(PRODUCTOS))]
        self.sh_mini = sombra(caja(MW, MH, 12, BLANCO), 8, 0.45, pad=20)
        tot = 8 * MW + 7 * MG
        self.mini_pos = [((W - tot) / 2 + MW / 2 + (k % 8) * (MW + MG), FILAS_Y[k // 8]) for k in range(len(PRODUCTOS))]
        self.cierre = base.Cierre(dict(titulo_f=LILITA, texto_f=FREDOKA, num_f=LILITA, col_titulo=ORO, col_texto=(30, 30, 30),
                                       col_sub=(214, 150, 20), tarjeta=BLANCO, tarjeta_alpha=0.97, ic_fondo=ROJO,
                                       ic_tinta=BLANCO, espera="¡TE ESPERAMOS!", espera_f=LILITA, col_espera=BLANCO,
                                       sombra=0.5))

    # ------------------------------------------------------------ piezas
    def _fondo(self):
        rng = np.random.default_rng(3)
        ruido = cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 1.0) * 6
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H / 2) / H) ** 2)
        m = np.clip((d - 0.2) / 0.55, 0, 1)[..., None]
        f = np.array(PANO, np.float32) * (1 - m) + np.array(PANO_OSC, np.float32) * m + ruido[..., None]
        f = f.clip(0, 255).astype(np.uint8)
        cv2.rectangle(f, (28, 28), (W - 28, H - 28), (200, 160, 60), 3, cv2.LINE_AA)
        cv2.rectangle(f, (40, 40), (W - 40, H - 40), (200, 160, 60), 1, cv2.LINE_AA)
        return f

    def _dorso(self, w, h, r, logo):
        d = caja(w, h, r, BLANCO)
        inner = np.zeros((h - 2 * max(6, w // 30), w - 2 * max(6, w // 30), 3), np.float32)
        ih, iw = inner.shape[:2]
        inner[:] = ROJO
        paso = max(14, w // 12)
        for k in range(-ih // paso - 2, iw // paso + ih // paso + 2):          # rombos
            cv2.line(inner, (k * paso, 0), (k * paso + ih, ih), (205, 60, 72), max(1, w // 160), cv2.LINE_AA)
            cv2.line(inner, (k * paso, ih), (k * paso + ih, 0), (205, 60, 72), max(1, w // 160), cv2.LINE_AA)
        spr = base.a_sprite(inner, base.mascara_redonda(iw, ih, max(4, r - 6)))
        d = centrar(d, spr, w / 2, h / 2)
        if logo is not None:
            disco = caja(logo.shape[1] + 30, logo.shape[0] + 30, (logo.shape[0] + 30) // 2, BLANCO)
            d = centrar(d, disco, w / 2, h / 2)
            d = centrar(d, logo, w / 2, h / 2)
        else:
            rombo = np.zeros((40, 40), np.float32)
            cv2.fillPoly(rombo, [np.array([[20, 2], [38, 20], [20, 38], [2, 20]], np.int32)], 1.0, cv2.LINE_AA)
            d = centrar(d, base.a_sprite(np.full((40, 40, 3), ORO, np.float32), rombo), w / 2, h / 2)
        return d

    def _cara(self, i):
        c = caja(CW, CH, 34, BLANCO)
        c = centrar(c, caja(CW - 16, CH - 16, 28, (214, 170, 70)), CW / 2, CH / 2)
        c = centrar(c, caja(CW - 24, CH - 24, 24, BLANCO), CW / 2, CH / 2)
        fw, fh = self.foto_wh
        c = sobre(c, base.a_sprite(self.fotos[i], base.mascara_redonda(fw, fh, 22)), 20, 20)
        n = self.nombres[i]
        palabras, filas, act = n.split(), [], ""
        for w in palabras:
            if act and len(act) + 1 + len(w) > 16:
                filas.append(act)
                act = w
            else:
                act = (act + " " + w).strip()
        filas.append(act)
        tam = 80 if len(filas) == 1 else 62
        y = 20 + fh + (CH - 20 - fh - 20) / 2 - (len(filas) - 1) * tam * 0.55
        for fl in filas:
            s = T(fl, LILITA, base.ajustar(fl, LILITA, tam, CW - 70), VERDE_T)
            c = centrar(c, s, CW / 2, y)
            y += tam * 1.1
        num = T(f"{i + 1:02d}", LILITA, 40, BLANCO)
        c = centrar(c, centrar(caja(84, 60, 30, ROJO), num, 42, 31), 20 + 56, 20 + 44)
        return c

    def _mini(self, i):
        c = caja(MW, MH, 12, BLANCO)
        ph = cv2.resize(self.fotos[i], (MW - 12, MH - 12), interpolation=cv2.INTER_AREA)
        return sobre(c, base.a_sprite(ph, base.mascara_redonda(MW - 12, MH - 12, 8)), 6, 6)

    # ------------------------------------------------------------ animación
    @staticmethod
    def aplastar(spr, fx, escala=1.0):
        h, w = spr.shape[:2]
        nw, nh = max(2, int(w * fx * escala)), max(2, int(h * escala))
        return cv2.resize(spr, (nw, nh), interpolation=cv2.INTER_AREA)

    def volteo(self, t, k):
        """Estado de la carta k: (sprite anterior, sprite nuevo, p del volteo) con p<0 antes y p>=1 después."""
        c = self.cambios[k]
        return (t - (c - 0.16)) / 0.32

    def escena(self, t):
        f = self.fondo.copy()
        q = prog(t, 0.1, 0.5)
        blit(f, self.titulo, W / 2, 205 - (1 - e_out(q)) * 30, alpha=clamp01(q * 3), escala=0.9 + 0.1 * e_back(q))
        # carta grande
        ci = self.idx(t + 0.16)
        if ci < 0:
            spr, fx, k_incl = self.dorso, 1.0, 0
            lift = 0
        else:
            p = self.volteo(t, ci)
            prev = self.dorso if ci == 0 else self.caras[ci - 1]
            if p < 0.5:
                spr, fx = prev, math.cos(clamp01(p) * math.pi)
            else:
                spr, fx = self.caras[ci], -math.cos(clamp01(p) * math.pi)
            lift = math.sin(clamp01(p) * math.pi)
            k_incl = INCL[ci] if p >= 0.5 else (INCL[ci - 1] if ci > 0 else 0)
        qe = prog(t, 0.15, 0.6)
        y = CY + (1 - e_out(qe)) * 1500
        esc = 1 + 0.07 * lift
        s = self.aplastar(spr, max(abs(fx), 0.02), esc)
        sh = self.aplastar(self.sh_carta, max(abs(fx), 0.02), esc)
        blit(f, sh, CX + 10 + 30 * lift, y + 22 + 30 * lift, ang=k_incl)
        blit(f, s, CX, y - 25 * lift, ang=k_incl)
        # cartitas: se reparten y después se dan vuelta
        for k, (mx, my) in enumerate(self.mini_pos):
            qd = prog(t, 0.35 + 0.06 * k, 0.4)
            if qd <= 0:
                continue
            x = W / 2 + (mx - W / 2) * e_out(qd)
            yy = -150 + (my + 150) * e_out(qd)
            ang = (1 - e_out(qd)) * 200 + INCL[k] * 0.6
            p = self.volteo(t, k)
            if p < 0.5:
                spr, fx = self.mini_dorso, math.cos(clamp01(p) * math.pi)
            else:
                spr, fx = self.mini_caras[k], -math.cos(clamp01(p) * math.pi)
            lift = math.sin(clamp01(p) * math.pi) if 0 <= p < 1 else 0
            esc = 1 + 0.25 * lift
            blit(f, self.aplastar(self.sh_mini, max(abs(fx), 0.03), esc), x + 4, yy + 8, ang=ang)
            blit(f, self.aplastar(spr, max(abs(fx), 0.03), esc), x, yy - 14 * lift, ang=ang)
            if k == self.idx(t) and p >= 1:                  # la que se acaba de nombrar, marcada
                cv2.rectangle(f, (int(x - MW / 2 - 7), int(yy - MH / 2 - 7)), (int(x + MW / 2 + 7), int(yy + MH / 2 + 7)),
                              ORO, 5, cv2.LINE_AA)
        return f

    def esc_cierre(self, t):
        f = self.fondo.copy()
        self.cierre.dibujar(f, t - self.t_cierre, y0=200, desde="alterno")
        return f

    def transicion(self, a, b, p, t):
        """Toda la pantalla se da vuelta como una carta."""
        src = a if p < 0.5 else b
        fx = abs(math.cos(p * math.pi))
        f = self.fondo.copy()
        if fx > 0.01:
            w = max(2, int(W * fx))
            s = cv2.resize(src, (w, H), interpolation=cv2.INTER_AREA)
            x0 = (W - w) // 2
            f[:, x0:x0 + w] = s
        return f


if __name__ == "__main__":
    base.ejecutar(Video(), "forralitas_vitrina_cartas")
