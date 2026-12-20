"""Verde natural para los fardos de alfa al aire libre (fotos/video de entrega a los caballos).
Más selectivo que forralitas_alfa3/verde.py: sólo tonos paja claros y medianamente saturados, así no
pinta de verde a los caballos (alazanes, palominos), la tierra, la piel ni la camioneta."""
import cv2
import numpy as np

CORRIMIENTO = 8.0      # ≈ 16° hacia el verde (tonos de OpenCV 0-180)
TOPE = 44.0            # techo: verde natural (≈ 88°)
SAT_EXTRA = 0.22


def _rampa(x, a, b):
    return np.clip((x - a) / (b - a), 0, 1)


def mascara(rgb):
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV).astype(np.float32)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    m = _rampa(h, 14, 18) * (1 - _rampa(h, 38, 46))        # paja (el marrón de caballos y tierra queda debajo de 14)
    m *= _rampa(s, 35, 60) * (1 - _rampa(s, 200, 235))     # ni grises ni colores muy puros
    m *= _rampa(v, 70, 110)                                # claro: la paja al sol, no sombras ni pelaje oscuro
    # la paja forma manchas grandes: abrir/cerrar saca pixeles sueltos de caballos o tierra
    k = np.ones((5, 5), np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, k)
    return cv2.GaussianBlur(m, (0, 0), 2.5), (h, s, v)


def verde(rgb, fuerza=1.0):
    m, (h, s, v) = mascara(rgb)
    m *= fuerza
    h2 = np.minimum(h + m * CORRIMIENTO, np.maximum(h, TOPE))
    s2 = np.clip(s * (1 + SAT_EXTRA * m), 0, 255)
    out = cv2.cvtColor(np.stack([h2, s2, v], -1).astype(np.uint8), cv2.COLOR_HSV2RGB)
    return out
