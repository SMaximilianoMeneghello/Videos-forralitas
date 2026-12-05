"""Común a los videos para estados de WhatsApp: acceso a la base de los videos por categoría."""
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "forralitas_categorias"))
import base  # noqa: E402

base.SALIDA = os.path.join(AQUI, "videos")
W, H, FPS = base.W, base.H, base.FPS
MUSICA = os.path.join(AQUI, "musica")


class SoloAlgunos:
    """Guion 'filtrado' para mostrar subtítulos sólo de algunas frases."""

    def __init__(self, guion, claves):
        self.v = {k: guion.v[k] for k in claves}
