"""Vitrina 2 — CARTEL LED: letrero de puntos de luz con el nombre de cada producto (se escribe de izquierda a derecha
cuando la voz lo nombra), marquesina que corre arriba y foto que cambia con un pixelado.   python led.py [--cuadros 1 5]"""
import os
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vitrina import PRODUCTOS, Vitrina, W, H, base, fp  # noqa: E402

T, blit, caja, centrar, sombra, sobre = base.T, base.blit, base.caja, base.centrar, base.sombra, base.sobre
prog, clamp01, e_out, e_inout, e_back = base.prog, base.clamp01, base.e_out, base.e_inout, base.e_back
FREDOKA = base.FREDOKA
BEBAS = os.path.join(base.RAIZ, "forralitas_video_final", "proyecto", fp.F_BEBAS)
FONDO = (10, 10, 13)
BISEL = (34, 34, 40)
ROJO = (255, 72, 40)
VERDE = (70, 255, 120)
AMBAR = (255, 186, 40)
BLANCO = (240, 240, 240)

FX, FY, FW, FH = 60, 300, 960, 1000             # foto
MQ_Y, MQ_P, MQ_R = 100, 6, 22                   # marquesina: y, paso de los puntos, filas
NP_Y, NP_P, NP_R = 1360, 7, 44                  # panel del nombre
MARQUESINA = "   FORRAJERÍA FORRALITAS   •   FORRAJERÍA Y SEMILLERÍA   •   RUTA 305 KM 7,5   •   LAS TALITAS   •"


def texto_mascara(lineas, cols, filas, tam, fuente=BEBAS, ancho_libre=False):
    """Máscara booleana (filas, cols) con el texto centrado; ancho_libre → el ancho se ajusta al texto."""
    f = fp.fuente(fuente, tam)
    anchos = [int(f.getlength(l)) + 2 for l in lineas]
    if ancho_libre:
        cols = max(anchos)
    im = Image.new("L", (cols, filas), 0)
    d = ImageDraw.Draw(im)
    alto_l = filas / len(lineas)
    for k, l in enumerate(lineas):
        bb = d.textbbox((0, 0), l, font=f)
        x = (cols - (bb[2] - bb[0])) / 2 - bb[0]
        y = alto_l * k + (alto_l - (bb[3] - bb[1])) / 2 - bb[1]
        d.text((x, y), l, font=f, fill=255)
    return np.asarray(im) > 110


def puntos(mascara, paso, color, apagado=0.10, radio=None):
    """Dibuja la matriz de LED: encendidos con halo y apagados tenues."""
    r = radio or paso * 0.40
    tile = np.zeros((paso, paso), np.float32)
    cv2.circle(tile, (paso * 8 // 2, paso * 8 // 2), int(r * 8), 1.0, -1, cv2.LINE_AA, 3)
    R, C = mascara.shape
    big = np.tile(tile, (R, C))
    on = mascara.repeat(paso, 0).repeat(paso, 1).astype(np.float32)
    col = np.array(color, np.float32)
    luz = big * on
    img = (luz[..., None] * col + (big * (1 - on))[..., None] * col * apagado)
    halo = cv2.GaussianBlur(luz, (0, 0), paso * 0.9)
    img += halo[..., None] * col * 0.55
    return img


class Video(Vitrina):
    musica_archivo = "Pixel_Peeker_Polka_faster.mp3"
    intro = ("Mirá todo lo que vas a encontrar en Forralitas.", "*Mirá* todo lo que | vas a *encontrar* | en *Forralitas.*")
    fin = ("¡Pasá a visitarnos, te esperamos!", "*¡Pasá* a *visitarnos,* | *te* *esperamos!*")
    foto_wh = (FW, FH)
    estilo_sub = dict(fuente=FREDOKA, tam=56, color=(14, 14, 18), resaltado=(215, 40, 20), y=1770, caja=(245, 245, 245), caja_alpha=1.0)

    def __init__(self):
        super().__init__()
        self.fondo = self._fondo()
        self.mq_cols = 960 // MQ_P
        m = texto_mascara([MARQUESINA], 0, MQ_R, 25, ancho_libre=True)
        self.mq = np.concatenate([m, m, m[:, :self.mq_cols]], 1)
        self.mq_len = m.shape[1]
        self.np_cols = 960 // NP_P
        self.paneles = [self._panel(n) for n in self.nombres]
        self.panel_bien = self._panel("BIENVENIDOS", VERDE)
        self.panel_vacio = puntos(np.zeros((NP_R, self.np_cols), bool), NP_P, ROJO)
        logo = np.zeros((FH, FW, 3), np.float32)
        logo[:] = (18, 18, 22)
        self.foto_logo = sobre(np.dstack([logo, np.ones((FH, FW), np.float32)]), fp.logo_circular(520),
                               (FW - 520) // 2, (FH - 520) // 2)[..., :3].clip(0, 255).astype(np.uint8)
        self.cont = {}
        self.cierre = base.Cierre(dict(titulo_f=BEBAS, texto_f=FREDOKA, num_f=BEBAS, col_titulo=ROJO, col_texto=BLANCO,
                                       col_sub=AMBAR, tarjeta=(26, 26, 31), tarjeta_alpha=0.96, ic_fondo=ROJO,
                                       ic_tinta=(255, 255, 255), espera="¡TE ESPERAMOS!", espera_f=BEBAS, col_espera=VERDE))

    def _fondo(self):
        f = np.zeros((H, W, 3), np.float32)
        f[:] = FONDO
        g = np.zeros((H, W), np.float32)
        for y in range(12, H, 24):
            for x in range(12, W, 24):
                g[y - 3:y + 4, x - 3:x + 4] = 1
        g = cv2.GaussianBlur(g, (0, 0), 1.2)
        f += g[..., None] * 14
        # biseles de la marquesina, la foto y el panel
        f = f.clip(0, 255).astype(np.uint8)
        for (x0, y0, x1, y1) in ((48, MQ_Y - 18, 1032, MQ_Y + MQ_R * MQ_P + 18), (FX - 14, FY - 14, FX + FW + 14, FY + FH + 14),
                                 (48, NP_Y - 20, 1032, NP_Y + NP_R * NP_P + 20)):
            b = caja(x1 - x0, y1 - y0, 22, BISEL)
            b = centrar(b, caja(x1 - x0 - 12, y1 - y0 - 12, 18, (6, 6, 8)), (x1 - x0) / 2, (y1 - y0) / 2)
            blit(f, sombra(b, 14, 0.6), (x0 + x1) / 2, (y0 + y1) / 2 + 10)
            blit(f, b, (x0 + x1) / 2, (y0 + y1) / 2)
            for cx, cy in ((x0 + 14, y0 + 14), (x1 - 14, y0 + 14), (x0 + 14, y1 - 14), (x1 - 14, y1 - 14)):   # tornillos
                cv2.circle(f, (int(cx), int(cy)), 6, (70, 70, 78), -1, cv2.LINE_AA)
        return f

    def _panel(self, nombre, color=ROJO):
        """Elige una o dos líneas y el tamaño de letra para que entre en el panel."""
        for tam in (58, 52, 46):
            m = texto_mascara([nombre], self.np_cols, NP_R, tam)
            if not m[:, :2].any() and not m[:, -2:].any() and texto_ancho(nombre, tam) < self.np_cols - 6:
                return puntos(m, NP_P, color)
        pal = nombre.split()
        if len(pal) == 1:
            tam = 48
            while texto_ancho(nombre, tam) > self.np_cols - 6:
                tam -= 1
            return puntos(texto_mascara([nombre], self.np_cols, NP_R, tam), NP_P, color)
        mejor = None
        for k in range(1, len(pal)):
            a, b = " ".join(pal[:k]), " ".join(pal[k:])
            w = max(texto_ancho(a, 27), texto_ancho(b, 27))
            if mejor is None or w < mejor[0]:
                mejor = (w, [a, b])
        tam = 27
        while max(texto_ancho(x, tam) for x in mejor[1]) > self.np_cols - 6:
            tam -= 1
        return puntos(texto_mascara(mejor[1], self.np_cols, NP_R, tam), NP_P, color)

    def contador(self, i):
        if i not in self.cont:
            m = texto_mascara([f"{i + 1:02d}/{len(PRODUCTOS)}"], 0, 12, 15, ancho_libre=True)
            p = puntos(np.pad(m, 1), 5, AMBAR, apagado=0.18)
            b = np.zeros((p.shape[0] + 16, p.shape[1] + 16, 3), np.float32)
            b[:] = (8, 8, 10)
            b[8:-8, 8:-8] = p
            self.cont[i] = b.clip(0, 255).astype(np.uint8)
        return self.cont[i]

    # ------------------------------------------------------------ escena
    @staticmethod
    def pixelar(img, bloque):
        if bloque <= 1.5:
            return img
        h, w = img.shape[:2]
        s = cv2.resize(img, (max(1, int(w / bloque)), max(1, int(h / bloque))), interpolation=cv2.INTER_AREA)
        return cv2.resize(s, (w, h), interpolation=cv2.INTER_NEAREST)

    def img(self, k, t):
        if k < 0:
            return self.foto_logo
        tc = self.cambios[k]
        z = 1.0 + 0.05 * clamp01((t - tc) / 1.2)
        return base.cover(self.fotos[k], FW, FH, 0.5, 0.5, z) if z > 1.001 else self.fotos[k]

    def escena(self, t):
        f = self.fondo.copy()
        # marquesina que corre
        off = int(t * 34) % self.mq_len
        f[MQ_Y:MQ_Y + MQ_R * MQ_P, 60:60 + self.mq_cols * MQ_P] = \
            puntos(self.mq[:, off:off + self.mq_cols], MQ_P, VERDE).clip(0, 255).astype(np.uint8)
        # foto con cambio pixelado (centrado en el momento en que se nombra)
        i = self.idx(t + 0.14)
        c = self.cambios[i] if i >= 0 else -9
        p = (t - (c - 0.14)) / 0.28
        if 0 <= p < 0.5:
            im = self.pixelar(self.img(i - 1, t), 2 + p / 0.5 * 70)
        elif 0.5 <= p < 1:
            im = self.pixelar(self.img(i, t), 2 + (1 - p) / 0.5 * 70)
        else:
            im = self.img(i, t)
        q = prog(t, 0.2, 0.4)
        if q < 1:
            im = self.pixelar(im, 2 + (1 - q) * 90)
            im = (im.astype(np.float32) * clamp01(q * 2)).astype(np.uint8)
        f[FY:FY + FH, FX:FX + FW] = im
        ci = self.idx(t)
        if ci >= 0:
            b = self.contador(ci)
            f[FY + 24:FY + 24 + b.shape[0], FX + 24:FX + 24 + b.shape[1]] = b
        # panel del nombre: se "escribe" de izquierda a derecha
        y1, x1 = NP_Y, 60
        panel = self.paneles[ci] if ci >= 0 else self.panel_bien
        t0 = self.cambios[ci] if ci >= 0 else 0.9
        k = int(clamp01((t - t0) / 0.24) * self.np_cols)
        out = self.panel_vacio.copy()
        if k > 0:
            out[:, :k * NP_P] = panel[:, :k * NP_P]
            if k < self.np_cols:                                   # columna que se enciende, más brillante
                out[:, (k - 1) * NP_P:k * NP_P] = np.minimum(out[:, (k - 1) * NP_P:k * NP_P] * 1.8 + 40, 255)
        if ci < 0 and t > 1.2:                                     # bienvenida titilante
            out = out * (0.65 + 0.35 * (int(t * 3) % 2))
        f[y1:y1 + NP_R * NP_P, x1:x1 + self.np_cols * NP_P] = out.clip(0, 255).astype(np.uint8)
        return f

    def esc_cierre(self, t):
        f = self.fondo.copy()
        f[:] = (f.astype(np.float32) * 0.0 + np.array(FONDO)).astype(np.uint8)
        g = self._grilla()
        f = cv2.add(f, g)
        self.cierre.dibujar(f, t - self.t_cierre, y0=200, desde="alterno")
        return f

    def _grilla(self):
        if not hasattr(self, "_g"):
            g = np.zeros((H, W), np.float32)
            for y in range(12, H, 24):
                for x in range(12, W, 24):
                    g[y - 3:y + 4, x - 3:x + 4] = 1
            self._g = (cv2.GaussianBlur(g, (0, 0), 1.2)[..., None] * np.array((14, 14, 14))).astype(np.uint8)
        return self._g

    def transicion(self, a, b, p, t):
        if p < 0.5:
            return self.pixelar(a, 2 + p / 0.5 * 90)
        return self.pixelar(b, 2 + (1 - p) / 0.5 * 90)


def texto_ancho(txt, tam):
    return fp.fuente(BEBAS, tam).getlength(txt)


if __name__ == "__main__":
    base.ejecutar(Video(), "forralitas_vitrina_led")
