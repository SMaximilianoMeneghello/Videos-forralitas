"""Corrección de color para la alfa: corre los tonos de los fardos un poco hacia el verde y les da algo más de
vida. El corrimiento es PAREJO (el mismo para todos los tonos), así cada calidad conserva su diferencia con las
otras: la más verde sigue siendo la más verde y la más amarilla sigue siendo la más amarilla.
No toca el ladrillo, las bolsas blancas, la piel ni el cielo."""
import cv2
import numpy as np

# tonos de OpenCV (0-180 = 0-360°)
CORRIMIENTO = 7.5      # ≈ 15° hacia el verde
TOPE = 46.0            # no pasar de un verde natural (≈ 92°)
SAT_EXTRA = 0.30
LUZ_EXTRA = 0.04


def _rampa(x, a, b):
    return np.clip((x - a) / (b - a), 0, 1)


def verde(rgb, fuerza=1.0):
    # la luz del galpón es cálida: un toque más fría (balance de blancos), parejo para todos los clips
    x = rgb.astype(np.float32) * np.array([0.965, 1.0, 1.05], np.float32)
    rgb = np.clip(x, 0, 255).astype(np.uint8)
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV).astype(np.float32)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    m = _rampa(h, 13, 18) * (1 - _rampa(h, 44, 52))          # paja … verde (deja afuera el ladrillo)
    m *= _rampa(s, 16, 40) * _rampa(v, 22, 55)                # ni grises/blancos ni negros
    m = cv2.GaussianBlur(m, (0, 0), 2.0) * fuerza
    h2 = np.minimum(h + m * CORRIMIENTO, np.maximum(h, TOPE))
    s2 = np.clip(s * (1 + SAT_EXTRA * m), 0, 255)
    v2 = np.clip(v * (1 + LUZ_EXTRA * m), 0, 255)
    return cv2.cvtColor(np.stack([h2, s2, v2], -1).astype(np.uint8), cv2.COLOR_HSV2RGB)
