"""Estado 2 — "TODO EN UN SOLO LUGAR": tablero de letras que giran (como en las estaciones) con el nombre de cada
producto; la foto cambia justo cuando la voz lo nombra.   python tablero.py [--cuadros 1 5]"""
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import MUSICA, SoloAlgunos, W, H, base  # noqa: E402

fp = base.fp
T, blit, caja, centrar, sombra, sobre = base.T, base.blit, base.caja, base.centrar, base.sombra, base.sobre
prog, clamp01, e_out, e_inout, e_back = base.prog, base.clamp01, base.e_out, base.e_inout, base.e_back
ANTON, MONT, FREDOKA = base.ANTON, base.MONT, base.FREDOKA
BEBAS = os.path.join(base.RAIZ, "forralitas_video_final", "proyecto", fp.F_BEBAS)
NEGRO = (20, 20, 22)
TABLA = (34, 34, 38)
CELDA = (46, 46, 52)
AMBAR = (255, 186, 32)
BLANCO = (245, 245, 240)

LISTA_VOZ = ("Alfa, maíz entero, maíz quebrado, pélet de trigo, pélet de alfa, afrecho de trigo, afrecho de maíz, "
             "mezcla para caballo, ponedora, iniciador parrillero, engorde terminador, engorde de cerdo, "
             "alimento para perros y gatos, viruta, avena y semillas.")
GUION = [
    ("intro", "En Forralitas tenemos de todo.", "En *Forralitas* | tenemos de *todo.*"),
    ("lista", LISTA_VOZ, LISTA_VOZ),
    ("fin", "¡Todo en un solo lugar! ¡Te esperamos!", "*¡Todo* en un *solo* *lugar!* | *¡Te* *esperamos!*"),
]
# (nombre en el tablero, foto, palabra de la lista con la que aparece)
PRODUCTOS = [
    ("ALFA", "fotos_presentacion/01_alfa.jpg", 0),
    ("MAÍZ ENTERO", "fotos_presentacion/05_maiz_entero.jpg", 1),
    ("MAÍZ QUEBRADO", "fotos_presentacion/06_maiz_quebrado.jpg", 3),
    ("PELLET DE TRIGO", "fotos_presentacion/07_pellet_trigo.jpg", 5),
    ("PELLET DE ALFA", "fotos_presentacion/04_pellet_alfa.jpg", 8),
    ("AFRECHO DE TRIGO", "fotos_presentacion/08_afrecho_trigo.jpg", 11),
    ("AFRECHO DE MAÍZ", "fotos_presentacion/09_afrecho_maiz.jpg", 14),
    ("MEZCLA PARA CABALLO", "fotos_presentacion/03_mezcla_caballo.jpg", 17),
    ("PONEDORA", "fotos_presentacion/10_ponedora.jpg", 20),
    ("INICIADOR PARRILLERO", "fotos_presentacion/11_iniciador_parrillero.jpg", 21),
    ("ENGORDE TERMINADOR", "fotos_presentacion/12_engorde_terminador.jpg", 23),
    ("ENGORDE DE CERDO", "fotos_presentacion/02_engorde_cerdo.jpg", 25),
    ("ALIMENTO PARA PERROS Y GATOS", "fotos_presentacion/13_perro_gato.jpg", 28),
    ("VIRUTA", "fotos_presentacion/14_virutas.jpg", 33),
    ("AVENA", "assets/flyer/avena.jpg", 34),
    ("SEMILLAS", "fotos/04_semillas.jpg", 36),
]
COLS, FILAS = 14, 2
CW, CH, GAP = 64, 104, 5
FX, FY, FWD, FHT = 60, 290, 960, 1010          # foto
TAB_Y = 1495                                   # centro vertical del tablero
LETRAS = "ABCDEFGHIJKLMNÑOPQRSTUVWXYZ0123456789"


def partir(nombre):
    filas, act = [], ""
    for w in nombre.split():
        if act and len(act) + 1 + len(w) > COLS:
            filas.append(act)
            act = w
        else:
            act = (act + " " + w).strip()
    filas.append(act)
    filas = filas[:FILAS] + [""] * (FILAS - len(filas))
    return [f.center(COLS) for f in filas]


class Video:
    musica = os.path.join(MUSICA, "Funky_Chunk.mp3")
    musica_inicio = 0.0

    def __init__(self):
        g = self.guion = base.Guion(GUION)
        g["intro"]["t0"] = 0.8
        g["lista"]["t0"] = g.fin("intro") + 0.5
        self.cambios = [g.palabra("lista", i) - 0.12 for *_, i in PRODUCTOS]
        self.t_cierre = g.fin("lista") + 1.6
        g["fin"]["t0"] = g.fin("lista") + 0.35
        self.dur = round(self.t_cierre + 8.0, 2)
        self.fotos = [base.cover(base.realzar(base.foto(r), 1.06, 0.08), FWD, FHT, 0.5, 0.5, 1.0) for _, r, _ in PRODUCTOS]
        self.filas = [partir(n) for n, *_ in PRODUCTOS]
        self.mask_foto = base.mascara_redonda(FWD, FHT, 30)
        self.logo = fp.logo_circular(420)
        # celdas: letra (arriba/abajo de la línea) cacheadas
        self._celdas = {}
        self.fondo = self._fondo()
        self.titulo = T("TODO EN UN SOLO LUGAR", BEBAS, 92, AMBAR)
        self.sub_tit = T("PRODUCTOS DISPONIBLES", MONT, 30, (170, 170, 170), esp=6)
        self.cierre = base.Cierre(dict(titulo_f=BEBAS, texto_f=FREDOKA, num_f=BEBAS, col_titulo=AMBAR, col_texto=BLANCO,
                                       col_sub=AMBAR, tarjeta=TABLA, tarjeta_alpha=0.96, ic_fondo=AMBAR, ic_tinta=NEGRO,
                                       espera="¡TE ESPERAMOS!", espera_f=BEBAS, col_espera=AMBAR))
        self._subs = {}
        self.subs = SoloAlgunos(g, ["intro", "fin"])
        self.estilo_sub = dict(fuente=FREDOKA, tam=56, color=NEGRO, resaltado=(200, 60, 0), y=1760, caja=AMBAR,
                               caja_alpha=1.0)

    def _fondo(self):
        f = np.zeros((H, W, 3), np.uint8)
        f[:] = NEGRO
        yy = np.arange(H)[:, None]
        f[(yy % 6 == 0).repeat(W, 1)] = (26, 26, 29)          # rayado fino
        return f

    def celda(self, ch):
        if ch not in self._celdas:
            c = caja(CW, CH, 8, CELDA)
            if ch.strip():
                s = T(ch, BEBAS, 92, AMBAR)
                c = centrar(c, s, CW / 2, CH / 2 + 3)
            c[CH // 2 - 1:CH // 2 + 2, :, :3] *= 0.25            # línea del medio
            self._celdas[ch] = c
        return self._celdas[ch]

    def tablero(self, f, t):
        idx = max([i for i, c in enumerate(self.cambios) if t >= c] or [-1])
        prev = self.filas[idx - 1] if idx > 0 else [" " * COLS] * FILAS
        act = self.filas[idx] if idx >= 0 else [" " * COLS] * FILAS
        t0 = self.cambios[idx] if idx >= 0 else 0
        ancho = COLS * (CW + GAP) - GAP
        x0 = (W - ancho) / 2 + CW / 2
        y0 = TAB_Y - (FILAS * (CH + GAP)) / 2 + CH / 2
        rng = np.random.default_rng(int(t * 30))
        for r in range(FILAS):
            for c in range(COLS):
                a, b = prev[r][c], act[r][c]
                dt = t - t0 - 0.008 * c - 0.03 * r
                if a == b or dt >= 0.18:
                    ch, fase = b, 1.0
                elif dt < 0:
                    ch, fase = a, 1.0
                else:
                    ch, fase = LETRAS[rng.integers(0, len(LETRAS))], (dt / 0.18 * 3) % 1
                spr = self.celda(ch)
                x, y = x0 + c * (CW + GAP), y0 + r * (CH + GAP)
                if fase < 1:                                  # media celda cayendo
                    sq = abs(np.cos(fase * np.pi))
                    top = spr[:CH // 2]
                    blit(f, self.celda(ch), x, y)
                    h2 = max(2, int(CH / 2 * sq))
                    blit(f, cv2.resize(top, (CW, h2)), x, y - h2 / 2)
                else:
                    blit(f, spr, x, y)

    def foto(self, f, t):
        idx = max([i for i, c in enumerate(self.cambios) if t >= c] or [-1])
        cx, cy = FX + FWD / 2, FY + FHT / 2
        marco = caja(FWD + 16, FHT + 16, 36, (60, 60, 66))
        blit(f, sombra(marco, 20, 0.5), cx, cy + 14)
        blit(f, marco, cx, cy)
        if idx < 0:
            # antes de la lista: el logo grande
            q = prog(t, 0.2, 0.5)
            blit(f, self.logo, cx, cy, alpha=clamp01(q * 3), escala=max(e_back(q, 1.6), 0.01))
            return
        def img(i, z):
            im = self.fotos[i]
            return base.cover(im, FWD, FHT, 0.5, 0.5, z) if z > 1.001 else im
        t0 = self.cambios[idx]
        z = 1.0 + 0.06 * clamp01((t - t0) / 1.5)
        p = clamp01((t - t0) / 0.22)
        if p < 1 and idx > 0:                                  # rodillo: la anterior sube y entra la nueva
            dy = int(e_inout(p) * FHT)
            im = np.concatenate([img(idx - 1, 1.06), img(idx, z)], 0)[dy:dy + FHT]
            blit(f, base.a_sprite(im, self.mask_foto), cx, cy)
        else:
            blit(f, base.a_sprite(img(idx, z), self.mask_foto), cx, cy, alpha=clamp01(p * 3) if idx == 0 else 1)
        # número de producto
        n = T(f"{idx + 1:02d}/{len(PRODUCTOS)}", BEBAS, 54, NEGRO)
        blit(f, centrar(caja(n.shape[1] - 30, 70, 10, AMBAR), n, (n.shape[1] - 30) / 2, 37), FX + 100, FY + 60)

    def sfx(self):
        return [(c, "pop") for c in self.cambios] + [(self.t_cierre - 0.25, "whoosh")]

    def escena(self, t):
        f = self.fondo.copy()
        q = prog(t, 0.1, 0.5)
        blit(f, self.titulo, W / 2, 150 - (1 - e_out(q)) * 40, alpha=clamp01(q * 3))
        blit(f, self.sub_tit, W / 2, 230, alpha=clamp01(prog(t, 0.3, 0.4) * 3))
        self.foto(f, t)
        self.tablero(f, t)
        # siguiente producto (como en el tablero de salidas)
        idx = max([i for i, c in enumerate(self.cambios) if t >= c] or [-1])
        if 0 <= idx < len(PRODUCTOS) - 1:
            k = ("sig", idx)
            if k not in self._celdas:
                self._celdas[k] = T("SIGUIENTE:  " + PRODUCTOS[idx + 1][0], MONT, 34, (150, 150, 150))
            blit(f, self._celdas[k], W / 2, TAB_Y + 165)
        return f

    def esc_cierre(self, t):
        f = self.fondo.copy()
        self.cierre.dibujar(f, t - self.t_cierre, y0=200, desde="alterno")
        return f

    def frame(self, t):
        t = min(t, self.dur - 1e-3)
        c = self.t_cierre
        if c - 0.3 <= t < c + 0.3:                       # persiana: franjas horizontales que se cierran y abren
            p = (t - (c - 0.3)) / 0.6
            a, b = self.escena(min(t, c - 1e-3)), self.esc_cierre(max(t, c))
            f = a.copy()
            franja = 96
            for y in range(0, H, franja):
                h = int(franja * e_inout(clamp01(p * 1.6 - (y / H) * 0.6)))
                f[y:y + h] = b[y:y + h]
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
    base.ejecutar(Video(), "forralitas_estado_tablero")
