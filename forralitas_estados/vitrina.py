"""Base para los videos "vitrina" de productos (como el del tablero): la voz nombra los productos y cada uno aparece
justo cuando se lo nombra. Cada diseño hereda de Vitrina y define escena(), esc_cierre() y transicion()."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import MUSICA, SoloAlgunos, W, H, base  # noqa: E402
from tablero import LISTA_VOZ, PRODUCTOS  # noqa: E402

fp = base.fp


class Vitrina:
    musica_archivo = ""
    musica_inicio = 0.0
    intro = ("", "")            # (voz, subtítulo) — decir Forralitas sólo acá
    fin = ("", "")
    foto_wh = (960, 960)
    estilo_sub = {}

    def __init__(self):
        g = self.guion = base.Guion([("intro", *self.intro), ("lista", LISTA_VOZ, LISTA_VOZ), ("fin", *self.fin)])
        g["intro"]["t0"] = 0.8
        g["lista"]["t0"] = g.fin("intro") + 0.5
        self.cambios = [g.palabra("lista", i) - 0.12 for *_, i in PRODUCTOS]
        self.t_cierre = g.fin("lista") + 1.6
        g["fin"]["t0"] = g.fin("lista") + 0.35
        self.dur = round(self.t_cierre + 8.0, 2)
        self.nombres = [n for n, *_ in PRODUCTOS]
        fw, fh = self.foto_wh
        self.fotos = [base.cover(base.realzar(base.foto(r), 1.06, 0.08), fw, fh, 0.5, 0.5, 1.0) for _, r, _ in PRODUCTOS]
        self.musica = os.path.join(MUSICA, self.musica_archivo)
        self._subs = {}
        self.subs = SoloAlgunos(g, ["intro", "fin"])

    def idx(self, t):
        return max([i for i, c in enumerate(self.cambios) if t >= c] or [-1])

    def sfx(self):
        return [(c, "pop") for c in self.cambios] + [(self.t_cierre - 0.25, "whoosh")]

    def frame(self, t):
        t = min(t, self.dur - 1e-3)
        c = self.t_cierre
        if c - 0.3 <= t < c + 0.3:
            p = (t - (c - 0.3)) / 0.6
            f = self.transicion(self.escena(min(t, c - 1e-3)), self.esc_cierre(max(t, c)), p, t)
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
