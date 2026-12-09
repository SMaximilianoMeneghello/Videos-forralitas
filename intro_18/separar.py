"""Separa la voz de la música del video fuente (Demucs htdemucs) → apertura/musica_sin_voz.wav y apertura/voz_original.wav"""
import os
import subprocess
import sys

import numpy as np
import torch
from scipy.io import wavfile
from demucs.apply import apply_model
from demucs.pretrained import get_model

AQUI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "apertura")
SR = 44100
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", os.path.join(AQUI, "fuente.mp4"), "-ac", "2", "-ar", str(SR),
                      "-f", "f32le", "-"], capture_output=True, check=True).stdout
wav = torch.from_numpy(np.frombuffer(raw, np.float32).reshape(-1, 2).T.copy())
torch.set_num_threads(4)
modelo = get_model("htdemucs")
modelo.eval()
ref = wav.mean(0)
m, s = ref.mean(), ref.std()
with torch.no_grad():
    fuentes = apply_model(modelo, ((wav - m) / s)[None], shifts=1, overlap=0.25, progress=True)[0] * s + m
nombres = modelo.sources
voz = fuentes[nombres.index("vocals")]
resto = sum(fuentes[i] for i, n in enumerate(nombres) if n != "vocals")
wavfile.write(os.path.join(AQUI, "musica_sin_voz.wav"), SR, resto.numpy().T.astype(np.float32))
wavfile.write(os.path.join(AQUI, "voz_original.wav"), SR, voz.numpy().T.astype(np.float32))
print("listo", nombres)
