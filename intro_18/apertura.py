"""Apertura de los 18 de Ignacio: rehace la locución de la azafata sobre el video que mandó el usuario.

El video (apertura/fuente.mp4) traía la voz de una plantilla de 15 ("el vuelo de 15 años de Suri", "la capitana Suri").
1) separar.py separa la voz de la música (apertura/voz_original.wav y apertura/musica_sin_voz.wav).
2) Acá se saca la voz vieja SOLO mientras habla la azafata (4,5 s a 75,8 s; la cuenta 3-2-1 y la canción del final
   quedan como estaban), se genera la voz nueva (es-AR-ElenaNeural con efecto de altavoz suave) y cada frase arranca
   donde arrancaba la original, que ya coincidía con los textos de la pantalla.
3) El video no se toca (se copia tal cual); sólo cambia el audio.

python apertura.py   → final/Apertura_Ignacio_18_azafata.mp4
"""
import json
import os
import subprocess
import sys

import numpy as np
from scipy.io import wavfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
import voz_tts  # noqa: E402

AP = os.path.join(AQUI, "apertura")
SR = 44100
VOZ, VEL = "es-AR-ElenaNeural", "+0%"
TRAMO_VOZ = (4.50, 75.80)          # donde se reemplaza la voz

# (texto que dice la azafata, segundo en que arranca, segundo máximo en que tiene que haber terminado)
FRASES = [
    ("¡Un aplauso pa' mami y papi,", 4.56, 6.30),
    ("porque en verdad rompieron!", 6.32, 7.85),
    ("¡Así como lo escucharon!", 8.90, 10.70),
    ("Atención, por favor.", 12.22, 13.75),
    ("Damas y caballeros.", 13.80, 15.15),
    ("El vuelo de dieciocho años de Ignacio,", 15.58, 18.05),
    ("con destino a una noche inolvidable, está a punto de despegar.", 18.34, 22.45),
    ("Las puertas ya están cerradas para iniciar el despegue.", 23.30, 26.85),
    ("Abróchate el cinturón, porque esta noche,", 27.22, 30.20),
    ("el salón se convierte en pista de baile.", 30.48, 32.95),
    ("Las luces se encienden,", 33.18, 34.85),
    ("y la magia ya se siente.", 35.12, 37.60),
    ("Hoy no venimos a mirar, ni a sentarnos.", 38.10, 40.95),
    ("Está permitido el uso de sus celulares, para tomar fotos y hacer historias,", 41.55, 46.55),
    ("no para llamar y mandar mensajes.", 46.95, 49.35),
    ("Porque aquí se viene a bailar,", 49.80, 51.55),
    ("a gritar, hasta que el cuerpo no aguante.", 51.80, 54.50),
    ("El capitán Ignacio les desea un lindo viaje.", 55.35, 58.85),
    ("¿Están listos para el descontrol?", 59.50, 61.50),
    ("Prepárate, porque vas a vivir algo diferente,", 61.74, 64.70),
    ("y no podrás controlar tus emociones.", 65.20, 68.60),
    ("A partir de este momento...", 70.50, 73.10),
    ("¡Damos inicio a la hora loca!", 73.40, 75.80),
]


def leer(ruta, mono=False):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", ruta, "-ac", "1" if mono else "2", "-ar", str(SR), "-f", "f32le",
                          "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32)
    return x.copy() if mono else x.reshape(-1, 2).copy()


def ffmpeg_filtro(x, cadena):
    tmp_in, tmp_out = os.path.join(AP, "_in.wav"), os.path.join(AP, "_out.wav")
    wavfile.write(tmp_in, SR, x.astype(np.float32))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp_in, "-af", cadena, "-ar", str(SR), "-ac", "1",
                    "-c:a", "pcm_f32le", tmp_out], check=True)
    y = wavfile.read(tmp_out)[1].astype(np.float32)
    os.remove(tmp_in)
    os.remove(tmp_out)
    return y


def altavoz(x):
    """Altavoz de cabina, suave para que se entienda bien en el salón."""
    pad = np.concatenate([x, np.zeros(int(0.5 * SR), np.float32)])
    return ffmpeg_filtro(pad, "highpass=f=170:poles=2,lowpass=f=7000:poles=2,equalizer=f=2500:t=q:w=1.0:g=4,"
                              "equalizer=f=350:t=q:w=1.0:g=-3,"
                              "acompressor=threshold=-22dB:ratio=3.5:attack=5:release=110:makeup=2,"
                              "aecho=0.9:0.6:24|41:0.18|0.10")


def frase(texto, t0, t_max):
    x, tiempos = voz_tts.clip_palabras(texto, voz=VOZ, rate=VEL)
    disp = t_max - t0
    dur = len(x) / SR
    vel = 1.0
    if dur > disp:                       # si no entra, se acelera un poco (sin cambiar el tono)
        vel = dur / disp
        x = ffmpeg_filtro(x, f"atempo={vel:.4f}")
    return x, [t / vel for t in tiempos], vel


def lufs(ruta):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", ruta, "-af", "loudnorm=print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    return json.loads(r[r.rfind("{"):r.rfind("}") + 1])


def main():
    os.chdir(AQUI)                       # voz_tts guarda su caché en ./voz
    orig = leer(os.path.join(AP, "fuente.mp4"))
    voz_vieja = wavfile.read(os.path.join(AP, "voz_original.wav"))[1].astype(np.float32)
    n = min(len(orig), len(voz_vieja))
    orig, voz_vieja = orig[:n], voz_vieja[:n]
    t = np.arange(n) / SR
    a, b = TRAMO_VOZ
    mascara = np.clip(np.minimum((t - a) / 0.12, (b - t) / 0.25), 0, 1).astype(np.float32)[:, None]
    base = orig - voz_vieja * mascara                         # música y efectos sin la voz vieja

    # nivel de la voz vieja mientras habla (para que la nueva quede igual de presente)
    vv = voz_vieja[int(a * SR):int(b * SR)].mean(1)
    ventanas = vv[:len(vv) // 2205 * 2205].reshape(-1, 2205)
    rms_v = np.sqrt((ventanas ** 2).mean(1))
    nivel_viejo = np.sqrt((rms_v[rms_v > 0.1 * rms_v.max()] ** 2).mean())

    voz = np.zeros(n, np.float32)
    informe = []
    for texto, t0, t_max in FRASES:
        x, tiempos, vel = frase(texto, t0, t_max)
        i = int(t0 * SR)
        voz[i:i + len(x)] += x[:n - i]
        informe.append((texto, t0, t0 + len(x) / SR, vel, [round(t0 + k, 2) for k in tiempos]))
    voz = altavoz(voz)[:n]
    w = voz[:len(voz) // 2205 * 2205].reshape(-1, 2205)
    r = np.sqrt((w ** 2).mean(1))
    voz *= nivel_viejo / np.sqrt((r[r > 0.1 * r.max()] ** 2).mean())
    mezcla = base + voz[:, None]

    crudo = os.path.join(AP, "mezcla_cruda.wav")
    wavfile.write(crudo, SR, mezcla.astype(np.float32))
    ref = lufs(os.path.join(AP, "fuente.mp4"))                # mismo volumen general que el original
    m = lufs(crudo)
    ln = (f"loudnorm=I={ref['input_i']}:TP=-1.0:LRA=20:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
          f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    final_wav = os.path.join(AP, "mezcla.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", crudo, "-af", ln + ",alimiter=limit=0.95:level=false",
                    "-ar", "44100", final_wav], check=True)
    os.makedirs(os.path.join(AQUI, "final"), exist_ok=True)
    salida = os.path.join(AQUI, "final", "Apertura_Ignacio_18_azafata.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(AP, "fuente.mp4"), "-i", final_wav,
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-movflags", "+faststart", salida], check=True)
    for texto, i, f, vel, tt in informe:
        print(f"{i:6.2f}-{f:6.2f}  x{vel:.2f}  {texto}")
        print("        ", " ".join(f"{w}@{x}" for w, x in zip(texto.split(), tt)))
    print("Listo:", salida)


if __name__ == "__main__":
    main()
