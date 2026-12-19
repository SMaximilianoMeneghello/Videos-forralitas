"""Extrae los tramos elegidos de los videos de la alfa a cuadros 1080x1920 y les aplica la corrección de verde
(verde.py): la misma en las tres calidades para que se sigan diferenciando; un poco más suave en el resto.

python preparar.py <carpeta con los videos subidos>
"""
import glob
import os
import subprocess
import sys

import cv2

from verde import verde

AQUI = os.path.dirname(os.path.abspath(__file__))
DEST = os.path.join(AQUI, "material", "cuadros")

# nombre: (parte del nombre del archivo, desde, duración)
TRAMOS = {
    "pared": ("WA0044", 51.0, 4.6),       # pared de fardos verdes
    "camion": ("WA0044", 42.2, 4.6),      # camión cargado entrando al galpón
    "pila": ("WA0044", 19.8, 4.2),        # la estiba con los muchachos arriba
    "fondo": ("WA0044", 0.0, 3.2),        # fondo para la comparación
    "cal1": ("142733", 0.3, 7.6),         # primera calidad ($6.000)
    "cal2": ("142721", 0.2, 5.9),         # segunda calidad ($5.500)
    "cal3": ("142659", 0.0, 3.9),         # tercera calidad ($4.500)
}


def main(origen):
    for nombre, (clave, t0, dur) in TRAMOS.items():
        src = [f for f in glob.glob(os.path.join(origen, "*.mp4")) if clave in f][0]
        d = os.path.join(DEST, nombre)
        os.makedirs(d, exist_ok=True)
        filtro = ("fps=30,scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,"
                  "hqdn3d=1.5:1.5:3:3,unsharp=5:5:0.45")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t0), "-t", str(dur), "-i", src, "-vf", filtro,
                        "-q:v", "2", os.path.join(d, "%04d.jpg")], check=True)
        fuerza = 1.0 if nombre.startswith("cal") else 0.75
        for a in sorted(os.listdir(d)):
            p = os.path.join(d, a)
            im = cv2.cvtColor(cv2.imread(p), cv2.COLOR_BGR2RGB)
            cv2.imwrite(p, cv2.cvtColor(verde(im, fuerza), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 95])
        print(nombre, len(os.listdir(d)), "cuadros")


if __name__ == "__main__":
    main(sys.argv[1])
