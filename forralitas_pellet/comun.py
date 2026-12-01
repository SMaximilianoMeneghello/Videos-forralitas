"""Tramos de video del pellet de trigo (ampliados con IA) y acceso a la base de los videos por categoría."""
import os
import sys

import cv2
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "forralitas_categorias"))
import base  # noqa: E402

base.SALIDA = os.path.join(AQUI, "videos")
W, H, FPS = base.W, base.H, base.FPS

# (archivo, desde, hasta) en segundos; los videos vienen sin usar su sonido
TRAMOS = {
    "camion": ("fuente/v21.mp4", 0.1, 5.1),     # la pila de pellet recién bajada del camión
    "pila": ("fuente/v22.mp4", 0.3, 5.3),       # la pila entre los fardos
    "mano": ("fuente/v22.mp4", 17.9, 22.5),     # la mano agarrando pellet (se ve la calidad)
}


def fps_de(arch):
    cap = cv2.VideoCapture(os.path.join(AQUI, arch))
    return cap.get(cv2.CAP_PROP_FPS) or 30


class Tramo:
    """Cuadros 1080x1920 ampliados con IA (cache/<nombre>/NNNN.jpg); si falta alguno, Lanczos."""

    def __init__(self, nombre):
        arch, a, b = TRAMOS[nombre]
        self.fps = fps_de(arch)
        self.n = int(round((b - a) * self.fps))
        self.dur = self.n / self.fps
        self.dir = os.path.join(AQUI, "cache", nombre)
        self._arch, self._a, self._src, self._ult = os.path.join(AQUI, arch), a, None, (None, None)

    def _lanczos(self, i):
        if self._src is None:
            cap = cv2.VideoCapture(self._arch)
            cap.set(cv2.CAP_PROP_POS_MSEC, self._a * 1000)
            self._src = [cap.read()[1] for _ in range(self.n)]
            self._src = [f for f in self._src if f is not None]
        f = cv2.resize(self._src[min(i, len(self._src) - 1)], (W, H), interpolation=cv2.INTER_LANCZOS4)
        return cv2.cvtColor(f, cv2.COLOR_BGR2RGB)

    def cuadro(self, t):
        i = int(np.clip(round(t * self.fps), 0, self.n - 1))
        if self._ult[0] == i:
            return self._ult[1]
        p = os.path.join(self.dir, f"{i:04d}.jpg")
        f = cv2.imread(p) if os.path.exists(p) else None
        f = cv2.cvtColor(f, cv2.COLOR_BGR2RGB) if f is not None else self._lanczos(i)
        self._ult = (i, f)
        return f
