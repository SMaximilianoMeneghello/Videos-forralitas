"""Final nuevo de la apertura de Ignacio: despegue de un avión en 3D con cuenta regresiva 5-4-3-2-1, destello y
entrada de la música.

Se renderiza con OpenGL (moderngl, por software) un avión modelado acá mismo (fuselaje, alas, motores, deriva con
"18", tren de aterrizaje, luces de navegación y de aterrizaje), una pista de noche con sus luces, la ciudad de fondo,
y después del destello el avión subiendo sobre la ciudad con fuegos artificiales.

python despegue.py --cuadros 2 5 9 11.3 13 16   → despegue/previas/
python despegue.py                              → despegue/tramo.mp4 + despegue/tramo.wav (sólo el final nuevo)
python despegue.py --armar                      → final/Apertura_Ignacio_18_despegue.mp4 (video completo)
"""
import math
import os
import subprocess
import sys

import cv2
import moderngl
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
DIR = os.path.join(AQUI, "despegue")
AP = os.path.join(AQUI, "apertura")
FUENTES = os.path.join(RAIZ, "forralitas_categorias", "fuentes")
ANTON = os.path.join(RAIZ, "forralitas_video_final", "proyecto", "fuentes", "Anton.ttf")
W, H, FPS, SR = 1280, 720, 30, 44100

# ------------------------------------------------------------------ tiempos (segundos desde que empieza el tramo nuevo)
CORTE = 76.40            # segundo del video original donde entra el despegue (después de "¡A LA HORA LOCA!")
CUENTA = [3.0, 4.0, 5.0, 6.0, 7.0]   # 5, 4, 3, 2, 1
T_ROLL = 8.0             # "¡Despegamos!": empieza la carrera
T_FLASH = 11.65          # destello (el avión pasa por encima de la cámara)
MUSICA_DESDE = 77.58     # segundo del original desde el que entra la música en el destello
T_FIN = 22.15            # fin del tramo renderizado (incluye 1 s de fundido hacia el logo original)
ZC = 4.4                 # altura del centro del fuselaje con el avión en tierra
R = 2.0                  # radio del fuselaje


# ================================================================== geometría
def normales(V, F):
    """Normales suaves; vértices en la misma posición comparten normal (sin costuras)."""
    key = np.round(V, 4)
    _, grupo = np.unique(key, axis=0, return_inverse=True)
    grupo = grupo.ravel()
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    fn = np.cross(b - a, c - a)
    acc = np.zeros((grupo.max() + 1, 3))
    for k in range(3):
        np.add.at(acc, grupo[F[:, k]], fn)
    n = acc[grupo]
    return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)


def orientar(V, F):
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    vol = np.einsum("ij,ij->i", a, np.cross(b, c)).sum()
    return F[:, ::-1].copy() if vol < 0 else F


def loft(anillos, uvs, tapas=True):
    """anillos: lista de (N,3); uvs: lista de (N,2). Malla cerrada con tapas (abanico al centro)."""
    Rn, N = len(anillos), len(anillos[0])
    V = np.concatenate(anillos).astype(np.float64)
    UV = np.concatenate(uvs).astype(np.float64)
    F = []
    for i in range(Rn - 1):
        for j in range(N - 1):
            a, b, c, d = i * N + j, i * N + j + 1, (i + 1) * N + j + 1, (i + 1) * N + j
            F += [(a, b, c), (a, c, d)]
    if tapas:
        for k, ring in ((0, anillos[0]), (Rn - 1, anillos[-1])):
            ci = len(V)
            V = np.vstack([V, ring.mean(0)])
            UV = np.vstack([UV, uvs[k].mean(0)])
            for j in range(N - 1):
                F.append((ci, k * N + j, k * N + j + 1))
    F = np.array(F, np.int64)
    F = orientar(V, F)
    return V, F, UV


def perfil_ala(n=28, espesor=0.12):
    """Perfil NACA 00xx: puntos (x de 0=borde de ataque a 1=fuga, z) recorriendo extradós y luego intradós."""
    b = (1 - np.cos(np.linspace(0, np.pi, n))) / 2
    yt = 5 * espesor * (0.2969 * np.sqrt(b) - 0.1260 * b - 0.3516 * b ** 2 + 0.2843 * b ** 3 - 0.1036 * b ** 4)
    x = np.concatenate([b[::-1], b[1:]])
    z = np.concatenate([yt[::-1], -yt[1:]])
    return x, z


def superficie(secciones, vertical=False, espesores=None, uv_lado=False):
    """secciones: [(punto borde de ataque (3,), cuerda, espesor)]. Horizontal: perfil en (x,z); vertical: en (x,y)."""
    anillos, uvs = [], []
    for k, (le, cuerda, esp) in enumerate(secciones):
        px, pz = perfil_ala(espesor=esp)
        p = np.zeros((len(px), 3))
        p[:, 0] = le[0] - px * cuerda
        if vertical:
            p[:, 1] = le[1] + pz * cuerda
            p[:, 2] = le[2]
        else:
            p[:, 1] = le[1]
            p[:, 2] = le[2] + pz * cuerda
        v = k / (len(secciones) - 1)
        if uv_lado:      # mitad izquierda de la textura para y>0, derecha (espejada) para y<0
            u = np.where(pz >= 0, 0.5 * px, 1.0 - 0.5 * px)
        else:
            u = px
        anillos.append(p)
        uvs.append(np.stack([u, np.full_like(u, v)], 1))
    # cerrar el anillo duplicando el primer punto
    anillos = [np.vstack([a, a[:1]]) for a in anillos]
    uvs = [np.vstack([u, u[:1]]) for u in uvs]
    return loft(anillos, uvs)


def cilindro(c0, c1, r0, r1, n=24, perfil=None):
    """Sólido de revolución a lo largo del eje c0→c1 (perfil: lista de (t, radio))."""
    c0, c1 = np.array(c0, float), np.array(c1, float)
    eje = c1 - c0
    L = np.linalg.norm(eje)
    e = eje / L
    a = np.cross(e, [0, 0, 1.0])
    if np.linalg.norm(a) < 1e-6:
        a = np.cross(e, [0, 1.0, 0])
    a /= np.linalg.norm(a)
    b = np.cross(e, a)
    perfil = perfil or [(0, r0), (1, r1)]
    th = np.linspace(0, 2 * np.pi, n + 1)
    anillos, uvs = [], []
    for t, r in perfil:
        anillos.append(c0 + eje * t + r * (np.cos(th)[:, None] * a + np.sin(th)[:, None] * b))
        uvs.append(np.stack([th / (2 * np.pi), np.full_like(th, t)], 1))
    return loft(anillos, uvs)


def fuselaje():
    """Nariz en +x (x=+19), cola en -19. u = 0 nariz … 1 cola; v = (θ+90°)/360 (costura abajo)."""
    s = np.concatenate([np.linspace(0, 0.13, 26) ** 1.0, np.linspace(0.135, 0.72, 20), np.linspace(0.73, 1.0, 26)])
    s = np.unique(np.round(s, 5))
    th = np.linspace(-np.pi / 2, 1.5 * np.pi, 65)
    anillos, uvs = [], []
    for si in s:
        if si < 0.13:
            q = si / 0.13
            r = R * np.sqrt(max(1 - (1 - q) ** 2, 0)) ** 0.9
            cz = -0.28 * R * (1 - q) ** 2
        elif si <= 0.72:
            r, cz = R, 0.0
        else:
            q = (si - 0.72) / 0.28
            r = R * (1 - 0.88 * q ** 1.5)
            cz = R * 0.62 * q ** 1.4
        r = max(r, 0.004)
        x = 19 - 38 * si
        ring = np.stack([np.full_like(th, x), r * np.cos(th), cz + 1.04 * r * np.sin(th)], 1)
        anillos.append(ring)
        uvs.append(np.stack([np.full_like(th, si), (th + np.pi / 2) / (2 * np.pi)], 1))
    return loft(anillos, uvs)


def espejo_y(m):
    V, F, UV = m
    V2 = V.copy()
    V2[:, 1] *= -1
    return V2, F[:, ::-1].copy(), UV


class Parte:
    def __init__(self, malla, color=(0.8, 0.8, 0.8), tex=None, spec=0.4, refl=0.2, emis=0.0, tren=False, logo=0.0):
        V, F, UV = malla
        self.V, self.F, self.UV = V, F, UV
        self.N = normales(V, F)
        self.color, self.tex, self.spec, self.refl, self.emis, self.tren, self.logo = color, tex, spec, refl, emis, tren, logo


def modelo_avion():
    partes = []
    partes.append(Parte(fuselaje(), tex="fuselaje", spec=0.7, refl=0.35))
    gris = (0.74, 0.76, 0.80)
    # alas (ala baja, flecha 27°, diedro 6°)
    def ala():
        secs = []
        for y in (1.6, 6.5, 17.5):
            k = (y - 1.6) / 15.9
            le = (4.0 - (y - 1.6) * math.tan(math.radians(27)), y, -1.1 + (y - 1.6) * math.tan(math.radians(6)))
            cuerda = 7.6 * (1 - k) + 2.0 * k if y > 6.5 else 7.6 - (y - 1.6) / 4.9 * 1.4
            secs.append((le, cuerda, 0.13 - 0.03 * k))
        return superficie(secs)
    a = ala()
    partes += [Parte(a, gris, spec=0.6, refl=0.25), Parte(espejo_y(a), gris, spec=0.6, refl=0.25)]
    # estabilizadores horizontales
    def estab():
        secs = [((-12.3, 0.6, 0.35), 4.3, 0.11), ((-16.2, 6.8, 0.75), 1.7, 0.09)]
        return superficie(secs)
    e = estab()
    partes += [Parte(e, gris, spec=0.6, refl=0.25), Parte(espejo_y(e), gris, spec=0.6, refl=0.25)]
    # deriva (con textura "18")
    secs = []
    for k in np.linspace(0, 1, 6):
        h = 1.4 + 7.2 * k
        le = (-10.4 - 7.2 * k * math.tan(math.radians(38)), 0.0, h)
        secs.append((le, 6.6 * (1 - k) + 2.7 * k, 0.11))
    partes.append(Parte(superficie(secs, vertical=True, uv_lado=True), tex="deriva", spec=0.6, refl=0.25, logo=1.0))
    # motores
    for sy in (1, -1):
        y = 6.6 * sy
        nac = cilindro((5.6, y, -2.25), (0.6, y, -2.25), 1, 1, n=40,
                       perfil=[(0.0, 0.92), (0.03, 1.12), (0.12, 1.2), (0.55, 1.16), (0.85, 0.95), (1.0, 0.78)])
        partes.append(Parte(nac, (0.86, 0.87, 0.9), spec=0.8, refl=0.4))
        partes.append(Parte(cilindro((5.45, y, -2.25), (5.0, y, -2.25), 0.9, 0.9, n=40), (0.03, 0.03, 0.035), spec=0.3))
        partes.append(Parte(cilindro((0.7, y, -2.25), (-0.5, y, -2.25), 0.6, 0.05, n=24), (0.35, 0.33, 0.32), spec=0.5,
                            emis=0.0))
        pil = superficie([((4.6, y, -1.05), 3.8, 0.12), ((4.0, y, -0.45), 3.4, 0.12)], vertical=True)
        partes.append(Parte(pil, gris, spec=0.5))
    # tren de aterrizaje
    negro, metal = (0.03, 0.03, 0.03), (0.55, 0.56, 0.58)
    partes.append(Parte(cilindro((14.0, 0, -1.6), (14.0, 0, -3.85), 0.16, 0.16, n=12), metal, tren=True))
    for yy in (0.36, -0.36):
        partes.append(Parte(cilindro((14.0, yy - 0.17, -3.85), (14.0, yy + 0.17, -3.85), 0.55, 0.55, n=24), negro,
                            spec=0.2, tren=True))
    for sy in (1, -1):
        partes.append(Parte(cilindro((-1.0, 3.0 * sy, -1.2), (-1.0, 3.0 * sy, -3.85), 0.22, 0.22, n=12), metal, tren=True))
        for dx in (0.7, -0.7):
            for yy in (2.62, 3.38):
                yv = yy * sy
                partes.append(Parte(cilindro((-1.0 + dx, yv - 0.2, -3.85), (-1.0 + dx, yv + 0.2, -3.85), 0.55, 0.55, n=24),
                                    negro, spec=0.2, tren=True))
    return partes


# luces del avión (coordenadas locales)
LUCES_AVION = dict(
    roja=(-6.2, 17.6, 0.55), verde=(-6.2, -17.6, 0.55), cola=(-19.0, 0, 1.25),
    baliza_arriba=(-2.0, 0, R * 1.05 + 0.1), baliza_abajo=(2.0, 0, -R * 1.05 - 0.1),
    aterrizaje=[(1.6, 4.6, -1.35), (1.6, -4.6, -1.35)], taxi=(14.2, 0, -2.2),
)


# ================================================================== texturas
def fuente(ruta, tam):
    return ImageFont.truetype(ruta, tam)


def texto_img(txt, ruta, tam, color):
    f = fuente(ruta, tam)
    bb = f.getbbox(txt)
    im = Image.new("RGBA", (bb[2] - bb[0] + 8, bb[3] - bb[1] + 8), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((4 - bb[0], 4 - bb[1]), txt, font=f, fill=color)
    return np.asarray(im).astype(np.float32) / 255


def pegar(dst, img, u0, v0, flip_u=False, flip_v=False):
    """Pega img (RGBA float) en dst (filas = v) con la esquina en (u0, v0) normalizados."""
    if flip_u:
        img = img[:, ::-1]
    if flip_v:
        img = img[::-1]
    Ht, Wt = dst.shape[:2]
    x0, y0 = int(u0 * Wt), int(v0 * Ht)
    h, w = img.shape[:2]
    a = img[..., 3:4]
    dst[y0:y0 + h, x0:x0 + w, :3] = dst[y0:y0 + h, x0:x0 + w, :3] * (1 - a) + img[..., :3] * a
    return dst


def tex_fuselaje():
    Wt, Ht = 4096, 1536
    t = np.zeros((Ht, Wt, 4), np.float32)
    u = (np.arange(Wt) + 0.5) / Wt
    v = (np.arange(Ht) + 0.5) / Ht
    th = v * 2 * np.pi - np.pi / 2                      # ángulo de cada fila
    z = np.sin(th)                                      # altura relativa (−1 abajo … 1 arriba)
    blanco = np.array([0.93, 0.93, 0.95])
    violeta = np.array([0.20, 0.04, 0.36])
    t[..., :3] = blanco
    panza = (z < -0.42)[:, None]
    t[..., :3] = np.where(panza[..., None], violeta, t[..., :3])
    # línea de color (magenta → cian) debajo de las ventanas
    for zc, ancho in ((0.06, 0.05), (-0.05, 0.022)):
        banda = (np.abs(z - zc) < ancho)[:, None]
        grad = np.stack([0.95 - 0.85 * u, 0.15 + 0.6 * u, 0.75 + 0.2 * u], 1)
        t[..., :3] = np.where(banda[..., None], grad[None], t[..., :3])
    # ventanas (encendidas, emisivas) a ambos lados
    for lado in (1, -1):
        thw = math.asin(0.28)
        vc = ((thw if lado > 0 else math.pi - thw) + math.pi / 2) / (2 * math.pi)
        dv = 0.42 / R / (2 * math.pi)
        for x in np.arange(0.16, 0.74, 0.53 / 38):
            if abs(x - 0.30) < 0.012 or abs(x - 0.62) < 0.012:        # puertas de emergencia sin ventana
                continue
            x0, x1 = int(x * Wt), int((x + 0.26 / 38) * Wt)
            y0, y1 = int((vc - dv / 2) * Ht), int((vc + dv / 2) * Ht)
            t[y0:y1, x0:x1, :3] = (1.0, 0.82, 0.55)
            t[y0:y1, x0:x1, 3] = 1.0
        # puertas (contorno gris)
        for x in (0.115, 0.85):
            x0, x1 = int(x * Wt), int((x + 1.0 / 38) * Wt)
            y0, y1 = int((vc - 2.2 * dv) * Ht), int((vc + 3.2 * dv) * Ht)
            t[y0:y1, x0:x0 + 4, :3] = 0.55
            t[y0:y1, x1:x1 + 4, :3] = 0.55
            t[y0:y0 + 4, x0:x1, :3] = 0.55
            t[y1:y1 + 4, x0:x1, :3] = 0.55
        # nombre arriba de las ventanas
        nombre = texto_img("LOS 18 DE IGNACIO", ANTON, 150, (60, 10, 105, 255))
        nombre = cv2.resize(nombre, (int(nombre.shape[1] * 1.15), int(Ht * 0.085)), interpolation=cv2.INTER_AREA)
        vt = ((math.asin(0.55) if lado > 0 else math.pi - math.asin(0.55)) + math.pi / 2) / (2 * math.pi)
        hv = nombre.shape[0] / Ht
        if lado > 0:
            t = pegar(t, nombre, 0.2, vt - hv / 2, flip_v=True)
        else:
            t = pegar(t, nombre, 0.2, vt - hv / 2, flip_u=True)
        vuelo = texto_img("VUELO IG-18", ANTON, 90, (60, 10, 105, 255))
        vuelo = cv2.resize(vuelo, (int(vuelo.shape[1] * 1.1), int(Ht * 0.045)), interpolation=cv2.INTER_AREA)
        if lado > 0:
            t = pegar(t, vuelo, 0.78, vt - 0.02, flip_v=True)
        else:
            t = pegar(t, vuelo, 0.78, vt - 0.02, flip_u=True)
    # parabrisas de la cabina (frente arriba)
    uu, vv = np.meshgrid(u, v)
    thg = vv * 2 * np.pi - np.pi / 2
    zg = np.sin(thg)
    cab = ((uu > 0.050) & (zg > 0.30 + (uu - 0.05) * 1.5) & (zg < 0.47 + (uu - 0.05) * 2.2)
           & (uu < 0.086 - (zg - 0.3) * 0.035))
    t[..., :3][cab] = (0.025, 0.035, 0.06)
    marcos = cab & ((np.abs(uu - 0.064) < 0.0012) | (np.abs(uu - 0.076) < 0.0012) | (np.abs(np.cos(thg)) < 0.025))
    t[..., :3][marcos] = (0.80, 0.80, 0.83)
    return t


def tex_deriva():
    Wt, Ht = 1024, 512
    t = np.zeros((Ht, Wt, 4), np.float32)
    v = (np.arange(Ht) + 0.5) / Ht
    t[..., :3] = (np.array([0.42, 0.06, 0.55])[None] * (1 - v[:, None]) + np.array([0.10, 0.02, 0.28])[None] * v[:, None])[:, None]
    for lado in (0, 1):
        n18 = texto_img("18", ANTON, 330, (255, 205, 70, 255))
        n18 = cv2.resize(n18, (int(Wt * 0.22), int(Ht * 0.55)), interpolation=cv2.INTER_AREA)
        ig = texto_img("IGNACIO", ANTON, 90, (255, 255, 255, 255))
        ig = cv2.resize(ig, (int(Wt * 0.3), int(Ht * 0.12)), interpolation=cv2.INTER_AREA)
        if lado == 0:      # y>0: u crece hacia la fuga (hacia −x), arriba = v creciente
            t = pegar(t, n18, 0.16, 0.30, flip_v=True)
            t = pegar(t, ig, 0.10, 0.12, flip_v=True)
        else:              # y<0: u espejado en la mitad derecha
            t = pegar(t, n18, 1 - 0.16 - 0.22, 0.30, flip_v=True)
            t = pegar(t, ig, 1 - 0.10 - 0.3, 0.12, flip_v=True)
    return t


def tex_numeros_pista():
    im = texto_img("18", ANTON, 400, (255, 255, 255, 255))
    a = cv2.resize(im[..., 3], (256, 512), interpolation=cv2.INTER_AREA)
    t = np.zeros((512, 256, 4), np.float32)
    t[..., 0] = a
    return t[::-1].copy()


# ================================================================== shaders
COMUN = """
uniform vec3 moonDir;
float hash(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float noise(vec2 p){ vec2 i=floor(p), f=fract(p); f=f*f*(3.0-2.0*f);
  return mix(mix(hash(i),hash(i+vec2(1,0)),f.x), mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x), f.y); }
vec3 cielo(vec3 d){
  float e = d.z;
  vec3 top = vec3(0.008, 0.010, 0.040);
  vec3 hor = vec3(0.10, 0.045, 0.16);
  vec3 col = mix(hor, top, smoothstep(0.0, 0.5, e));
  col += vec3(0.34, 0.14, 0.07) * exp(-max(e, 0.0) * 22.0) * 0.55;
  float m = max(dot(d, moonDir), 0.0);
  col += vec3(0.9, 0.95, 1.0) * smoothstep(0.99955, 0.99975, m) * 5.0 + vec3(0.18, 0.22, 0.38) * pow(m, 60.0) * 0.5;
  if (e < 0.0) col = mix(vec3(0.02, 0.018, 0.025), col, exp(e * 40.0));
  return col;
}
"""

VS_MALLA = """
#version 330
uniform mat4 M; uniform mat4 VP;
in vec3 in_pos; in vec3 in_nrm; in vec2 in_uv;
out vec3 vW; out vec3 vN; out vec2 vUV;
void main(){ vec4 w = M * vec4(in_pos, 1.0); vW = w.xyz; vN = mat3(M) * in_nrm; vUV = in_uv; gl_Position = VP * w; }
"""

FS_MALLA = """
#version 330
""" + COMUN + """
uniform vec3 camPos; uniform vec3 base; uniform int useTex; uniform sampler2D tex;
uniform float spec; uniform float refl; uniform float emis; uniform float fogDen; uniform float logo;
uniform vec3 floodPos[3]; uniform vec3 floodCol[3]; uniform vec3 moonCol; uniform float uplight;
uniform vec3 logoPos;
in vec3 vW; in vec3 vN; in vec2 vUV; out vec4 frag;
void main(){
  vec3 n = normalize(vN); vec3 V = normalize(camPos - vW);
  if (dot(n, V) < 0.0) n = -n;
  vec4 tx = useTex == 1 ? texture(tex, vUV) : vec4(base, 0.0);
  vec3 alb = tx.rgb;
  vec3 col = alb * mix(vec3(0.020, 0.018, 0.022), vec3(0.055, 0.065, 0.12), n.z * 0.5 + 0.5);
  float nl = max(dot(n, moonDir), 0.0);
  col += (alb * nl + spec * pow(max(dot(n, normalize(moonDir + V)), 0.0), 90.0)) * moonCol;
  for (int i = 0; i < 3; i++){
    vec3 L = floodPos[i] - vW; float d = length(L); vec3 l = L / d;
    vec3 att = floodCol[i] / (1.0 + d * d * 0.0006);
    col += (alb * max(dot(n, l), 0.0) + spec * pow(max(dot(n, normalize(l + V)), 0.0), 70.0)) * att;
  }
  col += alb * vec3(0.16, 0.10, 0.06) * uplight * max(-n.z, 0.0);
  vec3 Rv = reflect(-V, n);
  float fr = refl * (0.04 + 0.96 * pow(1.0 - max(dot(n, V), 0.0), 5.0));
  col = mix(col, cielo(Rv) * 1.3, clamp(fr, 0.0, 1.0));
  if (logo > 0.0){ float d = length(vW - logoPos); col += alb * 0.9 * logo / (1.0 + d * d * 0.02); }
  col += vec3(1.0, 0.80, 0.52) * tx.a * 2.4 + alb * emis;
  float dist = length(camPos - vW);
  col = mix(col, cielo(normalize(vW - camPos)) * 0.9, 1.0 - exp(-dist * fogDen));
  frag = vec4(col, 1.0);
}
"""

FS_SUELO = """
#version 330
""" + COMUN + """
uniform vec3 camPos; uniform float fogDen; uniform vec3 floodPos[3]; uniform vec3 floodCol[3]; uniform vec3 moonCol;
uniform vec3 llPos; uniform vec3 llDir; uniform float llInt; uniform sampler2D numeros;
in vec3 vW; in vec3 vN; in vec2 vUV; out vec4 frag;
void main(){
  vec3 p = vW; float ay = abs(p.y);
  vec3 alb; float brillo = 0.0;
  float rug = 0.85 + 0.3 * noise(p.xy * 0.9) + 0.1 * noise(p.xy * 7.0);
  if (p.x > -10.0 && p.x < 2600.0 && ay < 30.0){
    alb = vec3(0.050, 0.050, 0.056) * rug;
    if (ay > 22.5) alb *= 0.75;
    float pint = 0.0;
    if (p.x > 0.0 && p.x < 2500.0){
      if (ay < 0.45 && mod(p.x - 70.0, 50.0) < 30.0 && p.x > 70.0) pint = 1.0;
      if (ay > 21.0 && ay < 21.9) pint = 1.0;
      if (p.x > 6.0 && p.x < 36.0 && ay > 1.6 && ay < 19.0 && mod(ay - 1.6, 3.5) < 1.8) pint = 1.0;
      if (p.x > 40.0 && p.x < 60.0 && ay < 6.0){
        vec2 uv = vec2((6.0 - p.y) / 12.0, (p.x - 40.0) / 20.0);
        pint = max(pint, texture(numeros, uv).r);
      }
      if (p.x > 150.0 && p.x < 172.0 && ay > 5.0 && ay < 11.0) pint = 1.0;   // zona de toque
    }
    alb = mix(alb, vec3(0.62, 0.62, 0.60) * (0.8 + 0.2 * rug), pint * 0.9);
  } else {
    alb = vec3(0.022, 0.034, 0.022) * (0.7 + 0.6 * noise(p.xy * 0.05)) * rug;
  }
  vec3 n = vec3(0.0, 0.0, 1.0); vec3 V = normalize(camPos - p);
  vec3 col = alb * vec3(0.05, 0.06, 0.10);
  col += alb * moonCol * max(moonDir.z, 0.0);
  for (int i = 0; i < 3; i++){
    vec3 L = floodPos[i] - p; float d = length(L); vec3 l = L / d;
    col += (alb * max(l.z, 0.0) + 0.05 * pow(max(dot(n, normalize(l + V)), 0.0), 40.0)) * floodCol[i] / (1.0 + d * d * 0.0006);
  }
  // luces de borde de pista: charquitos de luz
  if (p.x > 0.0 && p.x < 2500.0){
    float dx = mod(p.x, 60.0) - 30.0;
    col += vec3(1.0, 0.85, 0.6) * 0.20 * exp(-(dx * dx + (ay - 24.0) * (ay - 24.0)) / 6.0);
  }
  // luces de aterrizaje del avión (cono)
  if (llInt > 0.0){
    vec3 L = llPos - p; float d = length(L); vec3 l = L / d;
    float cone = smoothstep(0.93, 0.985, dot(-l, llDir));
    col += alb * vec3(1.0, 0.95, 0.88) * cone * llInt * max(l.z, 0.0) / (1.0 + d * d * 0.004);
    col += vec3(0.9) * 0.04 * cone * llInt * pow(max(dot(n, normalize(l + V)), 0.0), 30.0) / (1.0 + d * d * 0.004);
  }
  float dist = length(camPos - p);
  col = mix(col, cielo(normalize(p - camPos)) * 0.9, 1.0 - exp(-dist * fogDen));
  frag = vec4(col, 1.0);
}
"""

VS_SOMBRA = """
#version 330
uniform mat4 M; uniform mat4 VP; uniform vec3 sdir;
in vec3 in_pos;
void main(){ vec4 w = M * vec4(in_pos, 1.0); w.xy -= sdir.xy / sdir.z * w.z; w.z = 0.04; gl_Position = VP * w; }
"""
FS_SOMBRA = """
#version 330
uniform float alfa; out vec4 frag;
void main(){ frag = vec4(0.0, 0.0, 0.0, alfa); }
"""

VS_CIELO = """
#version 330
in vec2 in_xy; out vec2 vXY;
void main(){ vXY = in_xy; gl_Position = vec4(in_xy, 0.9999, 1.0); }
"""
FS_CIELO = """
#version 330
""" + COMUN + """
uniform mat4 invVP; uniform vec3 camPos; uniform float tiempo; uniform float ciudad;
in vec2 vXY; out vec4 frag;
void main(){
  vec4 p = invVP * vec4(vXY, 1.0, 1.0); vec3 d = normalize(p.xyz / p.w - camPos);
  vec3 col = cielo(d);
  float az = atan(d.y, d.x); float e = asin(clamp(d.z, -1.0, 1.0));
  vec2 g = vec2(az, e) * 420.0; vec2 id = floor(g); float h = hash(id);
  if (h > 0.993){ vec2 f = fract(g) - 0.5; col += vec3(0.9, 0.95, 1.0) * exp(-dot(f, f) * 50.0) * (h - 0.993) * 260.0
      * smoothstep(0.03, 0.25, e) * (0.75 + 0.25 * sin(tiempo * 3.0 + h * 90.0)); }
  // silueta de la ciudad en el horizonte
  if (ciudad > 0.5){
    float bin = floor(az * 140.0);
    float grupo = noise(vec2(az * 6.0, 1.3));
    float bh = (0.004 + 0.030 * hash(vec2(bin, 7.0)) * hash(vec2(bin, 3.0))) * smoothstep(0.25, 0.75, grupo);
    if (e < bh && e > -0.02){
      vec3 b = vec3(0.012, 0.010, 0.020);
      vec2 cel = floor(vec2(az * 2600.0, e * 2000.0));
      float lit = step(0.72, hash(cel + bin));
      float ventana = step(0.25, fract(az * 2600.0)) * step(0.35, fract(e * 2000.0));
      b += vec3(1.0, 0.72, 0.40) * lit * ventana * 0.9;
      col = mix(b, col, 0.25);
      if (e > bh - 0.0012 && hash(vec2(bin, 11.0)) > 0.8) col += vec3(1.0, 0.1, 0.05) * 3.0 * step(0.5, fract(tiempo * 0.7 + hash(vec2(bin, 2.0))));
    }
  }
  frag = vec4(col, 1.0);
}
"""

VS_PUNTOS = """
#version 330
uniform mat4 VP; uniform vec3 camPos; uniform float pxScale; uniform float fogDen;
in vec3 in_pos; in vec3 in_col; in float in_size;
out vec3 vC;
void main(){
  gl_Position = VP * vec4(in_pos, 1.0);
  float d = length(in_pos - camPos);
  float s = in_size * pxScale / d;
  gl_PointSize = clamp(s, 2.0, 220.0);
  float k = s < 2.0 ? (s / 2.0) * (s / 2.0) : 1.0;
  vC = in_col * k * exp(-d * fogDen * 0.6);
}
"""
FS_PUNTOS = """
#version 330
in vec3 vC; out vec4 frag;
void main(){ vec2 c = gl_PointCoord * 2.0 - 1.0; float r2 = dot(c, c); if (r2 > 1.0) discard;
  frag = vec4(vC * (exp(-r2 * 6.0) + 0.15 * exp(-r2 * 1.5)), 1.0); }
"""


# ================================================================== matemática de cámara
def perspectiva(fov, asp, n, f):
    t = 1 / math.tan(math.radians(fov) / 2)
    return np.array([[t / asp, 0, 0, 0], [0, t, 0, 0], [0, 0, (f + n) / (n - f), 2 * f * n / (n - f)], [0, 0, -1, 0]])


def mirar(ojo, obj, arriba=(0, 0, 1)):
    ojo, obj = np.array(ojo, float), np.array(obj, float)
    f = obj - ojo
    f /= np.linalg.norm(f)
    s = np.cross(f, arriba)
    s /= np.linalg.norm(s)
    u = np.cross(s, f)
    m = np.eye(4)
    m[0, :3], m[1, :3], m[2, :3] = s, u, -f
    m[:3, 3] = -m[:3, :3] @ ojo
    return m


def rot(yaw=0.0, pitch=0.0, roll=0.0):
    """yaw sobre z, pitch (nariz arriba positivo) sobre y, roll sobre x."""
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cr, sr = math.cos(roll), math.sin(roll)
    Rz = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]])
    Ry = np.array([[cp, 0, -sp], [0, 1, 0], [sp, 0, cp]])
    Rx = np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]])
    return Rz @ Ry @ Rx


def matriz(pos, Rm):
    m = np.eye(4)
    m[:3, :3] = Rm
    m[:3, 3] = pos
    return m


def gl(m):
    return np.ascontiguousarray(m.T, dtype="f4").tobytes()


def smooth(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


# ================================================================== animación
X0 = 60.0
ACEL = 20.0              # x = X0 + ACEL·τ²  (τ desde T_ROLL)
CAM_B = np.array([345.0, -62.0, 2.4])
_xs = np.linspace(0, 3000, 30001)
_gam = np.radians(9.0) * np.array([smooth(235, 275, x) for x in _xs])
_alt = np.concatenate([[0], np.cumsum(np.tan(_gam[1:]) * np.diff(_xs))])


def avion_en_pista(t):
    """Posición, rotación, tren (0..1) del avión en el plano 1 (cuenta + carrera)."""
    tau = max(t - T_ROLL, 0.0)
    x = X0 + ACEL * tau * tau
    pitch = math.radians(9.0) * smooth(205, 242, x)
    z = ZC + float(np.interp(x, _xs, _alt))
    return np.array([x, 0.0, z]), rot(0, pitch, 0), 1.0, 2 * ACEL * tau


def avion_en_vuelo(t2):
    """Plano 2 (después del destello): el avión sube sobre la ciudad, se inclina un poco."""
    v = 82.0
    gam = math.radians(11.0)
    yaw = math.radians(-6.0) * math.sin(t2 * 0.22)
    roll = math.radians(16.0) * math.sin(t2 * 0.35 + 0.4)
    p = np.array([3600.0 + v * math.cos(gam) * t2, -40.0 * math.sin(t2 * 0.2), 260.0 + v * math.sin(gam) * t2])
    return p, rot(yaw, gam + math.radians(2.0), roll), 0.0


def camara(t):
    """→ (ojo, objetivo, fov)"""
    if t < T_ROLL:                                     # plano A: delante y al costado, acercándose despacio
        k = smooth(0, T_ROLL, t)
        ojo = np.array([118.0 - 20 * k, -30.0 + 8 * k, 1.9 - 0.4 * k])
        obj = np.array([66.0, 0.0, 5.2 + 0.6 * k])
        return ojo, obj, 34.0 - 4 * k
    if t < T_FLASH:                                    # plano B: al costado de la pista, el avión viene hacia acá
        p, Rm, _, _ = avion_en_pista(t)
        obj = p + Rm @ np.array([8.0, 0, 1.5])
        d = np.linalg.norm(obj - CAM_B)
        fov = float(np.clip(2 * math.degrees(math.atan(30.0 / d)), 9, 70))
        sacudida = np.array([0, 0.02 * math.sin(t * 61), 0.03 * math.sin(t * 47)]) * smooth(T_ROLL + 2, T_FLASH, t)
        return CAM_B + sacudida, obj, fov
    t2 = t - T_FLASH                                   # plano C: persecución desde atrás y abajo
    p, Rm, _ = avion_en_vuelo(t2)
    rel = np.array([-42.0 - 2.5 * t2, -30.0 - 0.8 * t2, -3.0])
    ojo = p + rot(math.radians(-6.0) * math.sin(t2 * 0.22)) @ rel
    obj = p + np.array([14.0, 0, 9.5])
    return ojo, obj, 40.0


# ================================================================== render
class Escena:
    def __init__(self):
        self.ctx = moderngl.create_standalone_context(require=330)
        ctx = self.ctx
        self.fbo_ms = ctx.framebuffer([ctx.renderbuffer((W, H), 4, samples=4, dtype="f2")],
                                      ctx.depth_renderbuffer((W, H), samples=4))
        self.tex_res = ctx.texture((W, H), 4, dtype="f2")
        self.fbo = ctx.framebuffer([self.tex_res])
        self.p_malla = ctx.program(vertex_shader=VS_MALLA, fragment_shader=FS_MALLA)
        self.p_suelo = ctx.program(vertex_shader=VS_MALLA, fragment_shader=FS_SUELO)
        self.p_sombra = ctx.program(vertex_shader=VS_SOMBRA, fragment_shader=FS_SOMBRA)
        self.p_cielo = ctx.program(vertex_shader=VS_CIELO, fragment_shader=FS_CIELO)
        self.p_puntos = ctx.program(vertex_shader=VS_PUNTOS, fragment_shader=FS_PUNTOS)
        self.texs = {}
        for nombre, arr in (("fuselaje", tex_fuselaje()), ("deriva", tex_deriva()), ("numeros", tex_numeros_pista())):
            tx = ctx.texture((arr.shape[1], arr.shape[0]), 4, data=np.ascontiguousarray(arr, "f4").tobytes(), dtype="f4")
            tx.build_mipmaps()
            tx.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
            tx.anisotropy = 8.0
            tx.repeat_x = tx.repeat_y = False
            self.texs[nombre] = tx
        self.partes = []
        for pt in modelo_avion():
            data = np.hstack([pt.V, pt.N, pt.UV]).astype("f4")
            vbo = ctx.buffer(data.tobytes())
            ibo = ctx.buffer(pt.F.astype("i4").tobytes())
            vao = ctx.vertex_array(self.p_malla, [(vbo, "3f 3f 2f", "in_pos", "in_nrm", "in_uv")], index_buffer=ibo)
            vao_s = ctx.vertex_array(self.p_sombra, [(vbo, "3f 12x 8x", "in_pos")], index_buffer=ibo)
            self.partes.append((pt, vao, vao_s))
        # suelo
        g = np.array([[-6000, -9000, 0], [20000, -9000, 0], [20000, 9000, 0], [-6000, 9000, 0]], "f4")
        d = np.hstack([g, np.tile([0, 0, 1], (4, 1)), np.zeros((4, 2))]).astype("f4")
        self.vao_suelo = ctx.vertex_array(self.p_suelo, [(ctx.buffer(d.tobytes()), "3f 3f 2f", "in_pos", "in_nrm", "in_uv")],
                                          index_buffer=ctx.buffer(np.array([0, 1, 2, 0, 2, 3], "i4").tobytes()))
        tri = np.array([[-1, -1], [3, -1], [-1, 3]], "f4")
        self.vao_cielo = ctx.vertex_array(self.p_cielo, [(ctx.buffer(tri.tobytes()), "2f", "in_xy")])
        self.luces_fijas = self._luces_pista()
        self.luces_ciudad = self._luces_ciudad()
        self.moon = np.array([-0.55, 0.62, 0.56])
        self.moon /= np.linalg.norm(self.moon)
        self.floods = [((30.0, 70.0, 26.0), (2.2, 1.55, 0.95)), ((95.0, -75.0, 24.0), (1.3, 1.4, 1.6)),
                       ((300.0, -95.0, 26.0), (2.4, 2.3, 2.6))]

    def _luces_pista(self):
        P, C, S = [], [], []
        for x in np.arange(0, 2501, 60):                              # bordes
            for y in (-24, 24):
                P.append((x, y, 0.4)); C.append((3.0, 2.5, 1.7) if x < 1900 else (3.2, 2.0, 0.5)); S.append(0.9)
        for x in np.arange(15, 2500, 15):                             # eje
            rojo = x > 2100 and int(x / 15) % 2 == 0
            P.append((x, 0, 0.1)); C.append((3.0, 0.3, 0.2) if rojo else (2.6, 2.6, 2.4)); S.append(0.5)
        for y in np.arange(-22, 23, 3):                               # umbral verde / final rojo
            P.append((-1, y, 0.4)); C.append((0.3, 3.0, 0.8)); S.append(1.0)
            P.append((2501, y, 0.4)); C.append((3.0, 0.2, 0.15)); S.append(1.0)
        for x in np.arange(-60, -901, -60):                           # luces de aproximación
            for y in np.arange(-8, 9, 2):
                P.append((x, y, 1.0)); C.append((2.2, 2.2, 2.0)); S.append(0.8)
        for x in np.arange(80, 2400, 45):                             # calle de rodaje (azul)
            P.append((x, 160, 0.4)); C.append((0.3, 0.5, 3.0)); S.append(0.8)
        rng = np.random.default_rng(4)                                # plataforma y edificios del aeropuerto
        for _ in range(260):
            P.append((rng.uniform(-200, 900), rng.uniform(230, 520), rng.uniform(1, 18)))
            C.append((2.6, 1.8, 1.0) if rng.random() < 0.7 else (2.0, 2.2, 2.6)); S.append(rng.uniform(0.6, 1.6))
        for fp_, fc in (((30.0, 70.0, 26.0), (4.0, 2.8, 1.6)), ((95.0, -75.0, 24.0), (3.0, 3.2, 3.6)),
                        ((300.0, -95.0, 26.0), (3.2, 3.2, 3.6))):
            P.append(fp_); C.append(fc); S.append(5.0)
        return np.array(P, "f4"), np.array(C, "f4"), np.array(S, "f4")

    def _luces_ciudad(self):
        rng = np.random.default_rng(9)
        P, C, S = [], [], []
        for _ in range(26):                                           # avenidas con luz naranja
            x0, y0 = rng.uniform(1500, 14000), rng.uniform(-7000, 7000)
            ang = rng.uniform(0, np.pi)
            for k in np.linspace(-3500, 3500, 240):
                P.append((x0 + k * math.cos(ang), y0 + k * math.sin(ang), 2)); C.append((1.8, 0.95, 0.35)); S.append(4.0)
        n = 42000
        bx = rng.uniform(1500, 15000, n)
        by = rng.uniform(-8000, 8000, n)
        bx = np.round(bx / 70) * 70 + rng.normal(0, 6, n) * (rng.random(n) < 0.5)   # cuadrícula de calles
        dens = np.exp(-((bx - 7000) ** 2 + by ** 2) / (2 * 4500 ** 2)) + 0.25
        keep = rng.random(n) < dens / dens.max()
        for x, y in zip(bx[keep], by[keep]):
            P.append((x, y, rng.uniform(2, 30)))
            r = rng.random()
            C.append((2.8, 2.0, 1.1) if r < 0.6 else ((2.4, 2.5, 2.8) if r < 0.9 else (3.0, 0.8, 1.6)))
            S.append(rng.uniform(4, 9))
        return np.array(P, "f4"), np.array(C, "f4"), np.array(S, "f4")

    def _floods(self, prog, floods):
        pos = np.array([f[0] for f in floods], "f4")
        col = np.array([f[1] for f in floods], "f4")
        for nombre, arr in (("floodPos", pos), ("floodCol", col)):
            clave = nombre if nombre in prog else nombre + "[0]"
            prog[clave].write(arr.tobytes())

    def puntos(self, P, C, S, VP, ojo, px, fog):
        if len(P) == 0:
            return
        data = np.hstack([P, C, S[:, None]]).astype("f4")
        vbo = self.ctx.buffer(data.tobytes())
        vao = self.ctx.vertex_array(self.p_puntos, [(vbo, "3f 3f 1f", "in_pos", "in_col", "in_size")])
        self.p_puntos["VP"].write(gl(VP))
        self.p_puntos["camPos"].value = tuple(ojo)
        self.p_puntos["pxScale"].value = px
        self.p_puntos["fogDen"].value = fog
        vao.render(moderngl.POINTS)
        vao.release()
        vbo.release()

    def luces_avion(self, t, pos, Rm, ojo, tren):
        P, C, S = [], [], []
        L = LUCES_AVION

        def w(p):
            return pos + Rm @ np.array(p)
        P.append(w(L["roja"])); C.append((4.0, 0.15, 0.1)); S.append(1.0)
        P.append(w(L["verde"])); C.append((0.1, 4.0, 0.6)); S.append(1.0)
        P.append(w(L["cola"])); C.append((3.0, 3.0, 3.0)); S.append(0.8)
        beacon = 1.0 if (t % 1.1) < 0.12 else 0.0
        for k in ("baliza_arriba", "baliza_abajo"):
            P.append(w(L[k])); C.append((9.0 * beacon + 0.05, 0.4 * beacon, 0.2 * beacon)); S.append(1.4)
        estrobo = 1.0 if (t % 1.3) < 0.05 or 0.12 < (t % 1.3) < 0.17 else 0.0
        for k in ("roja", "verde"):
            p = np.array(L[k]) + np.array([-0.3, 0, 0])
            P.append(w(p)); C.append((14.0 * estrobo, 14.0 * estrobo, 15.0 * estrobo)); S.append(2.5)
        adelante = Rm @ np.array([1.0, 0, -0.12])
        adelante /= np.linalg.norm(adelante)
        for p in L["aterrizaje"] + ([L["taxi"]] if tren > 0.5 else []):
            pw = w(p)
            hacia = ojo - pw
            hacia /= np.linalg.norm(hacia)
            k = max(float(adelante @ hacia), 0.0)
            inten = 2.0 + 70.0 * k ** 12
            P.append(pw); C.append((inten, inten * 0.96, inten * 0.88)); S.append(1.2 + 4.0 * k ** 12)
        return np.array(P, "f4"), np.array(C, "f4"), np.array(S, "f4")

    def fuegos(self, t2):
        """Fuegos artificiales en el plano C, cada dos tiempos de la música (~99 bpm)."""
        P, C, S = [], [], []
        paleta = [(4.0, 0.6, 2.6), (0.5, 2.6, 4.0), (4.0, 3.0, 0.8), (3.0, 1.0, 4.0), (0.8, 4.0, 1.6)]
        for k in range(14):
            t0 = 0.9 + k * 1.212
            if not (t0 <= t2 < t0 + 2.6):
                continue
            rng = np.random.default_rng(50 + k)
            ojo_p, _, _ = avion_en_vuelo(t0)
            centro = ojo_p + np.array([rng.uniform(250, 600), rng.uniform(-420, 420), rng.uniform(-60, 160)])
            n = 220
            d = rng.normal(size=(n, 3))
            d /= np.linalg.norm(d, axis=1, keepdims=True)
            vel = d * rng.uniform(55, 75)
            col = np.array(paleta[k % len(paleta)])
            for cola in range(5):
                a = t2 - t0 - cola * 0.035
                if a < 0:
                    continue
                arr = 1 - math.exp(-a * 2.2)
                pos = centro + vel * arr / 2.2 * 2.2 + np.array([0, 0, -9.0 * a * a])
                f = max(0.0, 1 - a / 2.4) ** 1.5 * (1.0 - cola * 0.18)
                chisp = 0.6 + 0.4 * np.sin(a * 40 + np.arange(n))
                P.append(pos)
                C.append(np.outer(chisp, col * f * (3.0 if a < 0.08 else 1.0)))
                S.append(np.full(n, 3.2 - cola * 0.4))
        if not P:
            return np.zeros((0, 3), "f4"), np.zeros((0, 3), "f4"), np.zeros(0, "f4")
        return np.vstack(P).astype("f4"), np.vstack(C).astype("f4"), np.concatenate(S).astype("f4")

    def render(self, t):
        ctx = self.ctx
        ojo, obj, fov = camara(t)
        proj = perspectiva(fov, W / H, 0.5, 30000.0)
        view = mirar(ojo, obj)
        VP = proj @ view
        px = H / (2 * math.tan(math.radians(fov) / 2))
        en_tierra = t < T_FLASH
        if en_tierra:
            pos, Rm, tren, vel = avion_en_pista(t)
        else:
            pos, Rm, tren = avion_en_vuelo(t - T_FLASH)
            vel = 82.0
        fog = 0.00028 if en_tierra else 0.00009
        if en_tierra:
            floods = self.floods
        else:                                          # luz que acompaña al avión en vuelo (clave, ciudad, contra)
            floods = [(tuple(pos + np.array([-15.0, -70.0, 30.0])), (4.2, 3.7, 4.6)),
                      (tuple(pos + np.array([30.0, 25.0, -55.0])), (3.0, 0.9, 2.6)),
                      (tuple(pos + np.array([-70.0, 20.0, 15.0])), (1.0, 1.2, 2.2))]
        self.fbo_ms.use()
        ctx.clear(0, 0, 0, 1)
        # cielo
        ctx.disable(moderngl.DEPTH_TEST)
        self.p_cielo["invVP"].write(gl(np.linalg.inv(VP)))
        self.p_cielo["camPos"].value = tuple(ojo)
        self.p_cielo["moonDir"].value = tuple(self.moon)
        self.p_cielo["tiempo"].value = t
        self.p_cielo["ciudad"].value = 1.0 if en_tierra else 0.0
        self.vao_cielo.render()
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.disable(moderngl.CULL_FACE)
        # suelo
        ps = self.p_suelo
        ps["M"].write(gl(np.eye(4)))
        ps["VP"].write(gl(VP))
        ps["camPos"].value = tuple(ojo)
        ps["fogDen"].value = fog
        ps["moonDir"].value = tuple(self.moon)
        ps["moonCol"].value = (0.10, 0.12, 0.18)
        self._floods(ps, floods)
        ll = pos + Rm @ np.array([1.6, 0, -1.35])
        lld = Rm @ np.array([1.0, 0, -0.12])
        ps["llPos"].value = tuple(ll)
        ps["llDir"].value = tuple(lld / np.linalg.norm(lld))
        ps["llInt"].value = 170.0 if en_tierra else 0.0
        self.texs["numeros"].use(1)
        ps["numeros"].value = 1
        self.vao_suelo.render()
        # sombra del avión
        M = matriz(pos, Rm)
        if en_tierra and pos[2] < 60:
            alfa = 0.55 * max(0.0, 1 - (pos[2] - ZC) / 40.0)
            self.p_sombra["VP"].write(gl(VP))
            self.p_sombra["sdir"].value = (0.08, -0.05, -1.0)
            self.p_sombra["alfa"].value = alfa
            ctx.enable(moderngl.BLEND)
            ctx.blend_func = moderngl.ZERO, moderngl.ONE_MINUS_SRC_ALPHA
            for pt, _, vao_s in self.partes:
                if pt.tren and tren < 0.5:
                    continue
                self.p_sombra["M"].write(gl(M))
                vao_s.render()
            ctx.disable(moderngl.BLEND)
        # avión
        pm = self.p_malla
        pm["VP"].write(gl(VP))
        pm["camPos"].value = tuple(ojo)
        pm["moonDir"].value = tuple(self.moon)
        pm["moonCol"].value = (0.42, 0.48, 0.66)
        pm["fogDen"].value = fog
        pm["uplight"].value = 1.0 if en_tierra else 0.25
        pm["logoPos"].value = tuple(pos + Rm @ np.array([-13.0, 0, 1.6]))
        self._floods(pm, floods)
        for pt, vao, _ in self.partes:
            if pt.tren and tren < 0.5:
                continue
            pm["M"].write(gl(M))
            pm["base"].value = pt.color
            pm["spec"].value = pt.spec
            pm["refl"].value = pt.refl
            pm["emis"].value = pt.emis
            pm["logo"].value = pt.logo
            if pt.tex:
                self.texs[pt.tex].use(0)
                pm["tex"].value = 0
                pm["useTex"].value = 1
            else:
                pm["useTex"].value = 0
            vao.render()
        # luces (aditivas, sin escribir profundidad)
        ctx.enable(moderngl.BLEND)
        ctx.blend_func = moderngl.ONE, moderngl.ONE
        self.fbo_ms.depth_mask = False
        ctx.enable(moderngl.PROGRAM_POINT_SIZE)
        if en_tierra:
            self.puntos(*self.luces_fijas, VP, ojo, px, fog)
        else:
            self.puntos(*self.luces_ciudad, VP, ojo, px, fog)
            self.puntos(*self.fuegos(t - T_FLASH), VP, ojo, px, fog)
        self.puntos(*self.luces_avion(t, pos, Rm, ojo, tren), VP, ojo, px, fog)
        self.fbo_ms.depth_mask = True
        ctx.disable(moderngl.BLEND)
        ctx.copy_framebuffer(self.fbo, self.fbo_ms)
        img = np.frombuffer(self.fbo.read(components=4, dtype="f2"), np.float16).reshape(H, W, 4)[::-1, :, :3]
        return img.astype(np.float32), dict(VP=VP, pos=pos, Rm=Rm, ojo=ojo, vel=vel)


# ================================================================== post-proceso y gráficos
def post(img, t, info):
    x = img.copy()
    br = np.maximum(x - 0.9, 0)
    peq = cv2.resize(br, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    bloom = cv2.GaussianBlur(br, (0, 0), 2.5) * 0.55
    bloom += cv2.resize(cv2.GaussianBlur(peq, (0, 0), 3), (W, H)) * 0.65
    bloom += cv2.resize(cv2.GaussianBlur(peq, (0, 0), 10), (W, H)) * 0.6
    racha = cv2.resize(cv2.GaussianBlur(peq, (0, 0), sigmaX=60, sigmaY=0.8), (W, H)) * np.array([0.55, 0.75, 1.3]) * 0.9
    x = x + bloom + racha
    x *= 1.15
    a, b, c, d, e = 2.51, 0.03, 2.43, 0.59, 0.14
    x = np.clip((x * (a * x + b)) / (x * (c * x + d) + e), 0, 1)
    yy, xx = np.mgrid[0:H, 0:W]
    vig = 1 - 0.35 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) ** 1.4
    x *= vig[..., None]
    x = x ** (1 / 1.15)
    rng = np.random.default_rng(int(t * 1000))
    x += rng.normal(0, 0.008, (H, W, 1))
    return np.clip(x, 0, 1)


class Graficos:
    def __init__(self):
        self.digitos = {n: self._digito(str(n)) for n in range(1, 6)}
        self.bailar = self._texto_neon("¡A BAILAR!", os.path.join(FUENTES, "LilitaOne.ttf"), 170, (1.0, 0.25, 0.85))
        self.ignacio = self._texto_neon("LOS 18 DE IGNACIO", ANTON, 70, (1.0, 0.78, 0.25))

    def _digito(self, s):
        f = fuente(ANTON, 360)
        bb = f.getbbox(s)
        w, h = bb[2] - bb[0] + 200, bb[3] - bb[1] + 200
        im = Image.new("L", (w, h), 0)
        ImageDraw.Draw(im).text((100 - bb[0], 100 - bb[1]), s, font=f, fill=255)
        a = np.asarray(im).astype(np.float32) / 255
        yy = np.linspace(0, 1, h)[:, None]
        cromo = np.clip(1.0 - 0.55 * np.abs(np.sin((yy - 0.38) * 6.0)) * (yy > 0.38), 0.35, 1)
        rgb = np.stack([cromo * 0.95 + 0.05, cromo * 0.97, cromo + 0.02], -1) * np.ones((1, w, 1))
        borde = cv2.dilate(a, np.ones((7, 7), np.uint8)) - a
        glow1 = cv2.GaussianBlur(a, (0, 0), 10)
        glow2 = cv2.GaussianBlur(a, (0, 0), 30)
        return dict(a=a, rgb=rgb, borde=np.clip(borde, 0, 1), g1=glow1, g2=glow2)

    def _texto_neon(self, s, ruta, tam, col):
        f = fuente(ruta, tam)
        bb = f.getbbox(s)
        w, h = bb[2] - bb[0] + 160, bb[3] - bb[1] + 160
        im = Image.new("L", (w, h), 0)
        ImageDraw.Draw(im).text((80 - bb[0], 80 - bb[1]), s, font=f, fill=255)
        a = np.asarray(im).astype(np.float32) / 255
        return dict(a=a, col=np.array(col, np.float32), g1=cv2.GaussianBlur(a, (0, 0), 8), g2=cv2.GaussianBlur(a, (0, 0), 24))

    @staticmethod
    def _componer(f, capa_rgb, alfa, cx, cy, aditivo=None):
        h, w = alfa.shape
        x0, y0 = int(cx - w / 2), int(cy - h / 2)
        xa, ya, xb, yb = max(x0, 0), max(y0, 0), min(x0 + w, W), min(y0 + h, H)
        if xb <= xa or yb <= ya:
            return
        sl = (slice(ya, yb), slice(xa, xb))
        ss = (slice(ya - y0, yb - y0), slice(xa - x0, xb - x0))
        if aditivo is not None:
            f[sl] += aditivo[ss]
        if capa_rgb is not None:
            a = alfa[ss][..., None]
            f[sl] = f[sl] * (1 - a) + capa_rgb[ss] * a

    def _escalar(self, arr, k):
        if abs(k - 1) < 1e-3:
            return arr
        return cv2.resize(arr, None, fx=k, fy=k, interpolation=cv2.INTER_LINEAR)

    def cuenta(self, f, t):
        for i, t0 in enumerate(CUENTA):
            n = 5 - i
            dt = t - t0
            if not (0 <= dt < 1.0):
                continue
            q = min(dt / 0.22, 1.0)
            esc = 1.45 - 0.45 * (1 - (1 - q) ** 3) + 0.04 * math.sin(min(q, 1) * math.pi)
            sale = max(0.0, (dt - 0.78) / 0.22)
            esc *= 1 + 0.25 * sale
            alfa = min(dt / 0.08, 1.0) * (1 - sale)
            d = self.digitos[n]
            k = 0.62 * esc
            a = self._escalar(d["a"], k) * alfa
            rgb = self._escalar(d["rgb"], k)
            g = (self._escalar(d["g1"], k)[..., None] * np.array([1.0, 0.2, 0.85]) * 1.2
                 + self._escalar(d["g2"], k)[..., None] * np.array([0.2, 0.6, 1.0]) * 0.9) * alfa
            bo = self._escalar(d["borde"], k)[..., None] * np.array([1.0, 0.45, 0.95]) * alfa
            cx, cy = W / 2, H * 0.34
            self._componer(f, rgb, a, cx, cy, aditivo=g + bo)
            # aro que se vacía durante el segundo
            r = int(150 * k / 0.62)
            aro = np.zeros((H, W), np.float32)
            ang = 360 * (1 - dt)
            cv2.ellipse(aro, (int(cx), int(cy)), (r, r), -90, 0, ang, 1.0, 5, cv2.LINE_AA)
            aro_g = cv2.GaussianBlur(aro, (0, 0), 6)
            f += (aro[..., None] * np.array([0.6, 0.95, 1.0]) + aro_g[..., None] * np.array([0.2, 0.6, 1.0]) * 1.5) * alfa
            # onda al entrar
            if dt < 0.5:
                onda = np.zeros((H, W), np.float32)
                cv2.circle(onda, (int(cx), int(cy)), int(r + dt * 700), 1.0, 3, cv2.LINE_AA)
                f += cv2.GaussianBlur(onda, (0, 0), 3)[..., None] * np.array([1.0, 0.5, 0.95]) * (1 - dt / 0.5) * 0.8

    def titulos(self, f, t2, pulso):
        if t2 < 1.1:
            return
        q = min((t2 - 1.1) / 0.35, 1.0)
        esc = (0.6 + 0.4 * (1 - (1 - q) ** 3) + 0.08 * math.sin(q * math.pi)) * (1 + 0.035 * pulso)
        alfa = min((t2 - 1.1) / 0.12, 1.0)
        for d, cy, k in ((self.bailar, H * 0.20, esc), (self.ignacio, H * 0.20 + 112, 1.0)):
            if d is self.ignacio:
                qi = min(max((t2 - 1.6) / 0.4, 0), 1)
                if qi <= 0:
                    continue
                al = qi
            else:
                al = alfa
            a = self._escalar(d["a"], k)
            glow = (self._escalar(d["g1"], k)[..., None] * d["col"] * 1.4 + self._escalar(d["g2"], k)[..., None] * d["col"] * 0.9)
            blanco = np.ones(a.shape + (3,), np.float32) * (0.85 + 0.15 * d["col"])
            self._componer(f, blanco, a * al, W / 2, cy, aditivo=glow * al)


def pulso_musica(t2):
    """Pulso de 99 bpm a partir del destello (para que el título lata con la música)."""
    fase = (t2 / (60 / 99.0)) % 1.0
    return math.exp(-fase * 6)


# ================================================================== audio del tramo nuevo
def ruido(n, semilla):
    return np.random.default_rng(semilla).normal(0, 1, n).astype(np.float32)


def filtrar(x, tipo, f, orden=4):
    sos = butter(orden, f, btype=tipo, fs=SR, output="sos")
    return sosfilt(sos, x).astype(np.float32)


def env(t, puntos):
    ts, vs = zip(*puntos)
    return np.interp(t, ts, vs).astype(np.float32)


def audio_tramo():
    sys.path.insert(0, AQUI)
    import apertura                                   # misma voz y efecto de altavoz que la locución
    import voz_tts
    n = int(T_FLASH * SR) + int(3.0 * SR)
    t = np.arange(n) / SR
    mez = np.zeros(n, np.float32)
    # ambiente de pista
    amb = filtrar(ruido(n, 1), "lowpass", 300) * 0.05 * env(t, [(0, 0), (0.6, 1), (T_FLASH, 1), (T_FLASH + 0.05, 0)])
    mez += amb
    # motores: silbido de turbina que sube + rugido
    dist = np.array([np.linalg.norm(avion_en_pista(tt)[0] - (camara(tt)[0])) for tt in t[::441]])
    dist = np.interp(t, t[::441], dist)
    vel_x = np.array([avion_en_pista(tt)[3] for tt in t[::441]])
    vel_x = np.interp(t, t[::441], vel_x)
    tb = t
    # velocidad radial respecto a la cámara (doppler) en el plano B
    xa = np.array([avion_en_pista(tt)[0][0] for tt in t[::441]])
    xa = np.interp(t, t[::441], xa)
    dop = np.where(tb >= T_ROLL, 340.0 / (340.0 - vel_x * np.sign(CAM_B[0] - xa) * 0.6), 1.0)
    f0 = env(t, [(0, 380), (3.0, 390), (7.5, 560), (8.3, 820), (T_FLASH, 900)]) * dop
    fase = 2 * np.pi * np.cumsum(f0) / SR
    silbido = (np.sin(fase) + 0.5 * np.sin(2.01 * fase) + 0.25 * np.sin(3.02 * fase)) * 0.04
    silbido *= env(t, [(0, 0.25), (3.0, 0.35), (7.5, 0.7), (8.3, 1.0), (T_FLASH, 1.0), (T_FLASH + 0.1, 0)])
    rug_oscuro = filtrar(ruido(n, 2), "lowpass", 450) * 0.55
    rug_claro = filtrar(ruido(n, 3), "bandpass", (700, 4200)) * 0.22
    a_rug = env(t, [(0, 0.10), (3, 0.14), (7.5, 0.35), (8.2, 0.75), (T_FLASH - 0.4, 1.0), (T_FLASH, 1.0), (T_FLASH + 0.08, 0)])
    cerca = np.clip(60.0 / np.maximum(dist, 8.0), 0, 2.5) ** 0.8
    mez += (silbido + rug_oscuro * a_rug + rug_claro * a_rug ** 1.5) * cerca
    # golpes de la cuenta (graves) y riser hasta el destello
    for t0 in CUENTA:
        i = int(t0 * SR)
        k = np.arange(int(1.4 * SR)) / SR
        golpe = (np.sin(2 * np.pi * (52 * k - 9 * k * k)) * np.exp(-k * 3.2) * 0.9
                 + filtrar(ruido(len(k), int(t0 * 10)), "lowpass", 2500) * np.exp(-k * 40) * 0.25)
        mez[i:i + len(k)] += golpe[:n - i].astype(np.float32)
    k0, k1 = int(T_ROLL * SR - 0.4 * SR), int(T_FLASH * SR)
    tt = np.arange(k1 - k0) / SR
    L = tt[-1]
    barrido = np.sin(2 * np.pi * np.cumsum(180 + 1100 * (tt / L) ** 2) / SR) * 0.10
    riser = filtrar(ruido(len(tt), 7), "highpass", 1500) * 0.10
    mez[k0:k1] += ((barrido + riser) * (tt / L) ** 2.2).astype(np.float32)
    # impacto en el destello
    i = int(T_FLASH * SR)
    k = np.arange(int(2.8 * SR)) / SR
    imp = (np.sin(2 * np.pi * (48 * k - 6 * k * k)) * np.exp(-k * 2.2) * 1.2
           + filtrar(ruido(len(k), 99), "lowpass", 6000) * np.exp(-k * 5.0) * 0.6)
    mez[i:i + len(k)] += imp[:n - i].astype(np.float32)
    # voz de la azafata
    os.chdir(AQUI)
    voz = np.zeros(n, np.float32)
    for texto, t0 in (("Iniciamos la cuenta regresiva.", 0.55), ("¡Cinco!", 3.02), ("¡Cuatro!", 4.02), ("¡Tres!", 5.02),
                      ("¡Dos!", 6.02), ("¡Uno!", 7.02), ("¡Despegamos!", 8.0)):
        x, _ = voz_tts.clip_palabras(texto, voz=apertura.VOZ, rate=apertura.VEL)
        j = int(t0 * SR)
        voz[j:j + len(x)] += x[:n - j]
    voz = apertura.altavoz(voz)[:n]
    voz *= 0.20 / (np.sqrt((voz[np.abs(voz) > 0.02] ** 2).mean()) + 1e-9)
    mez = mez * 0.30 + voz
    return mez


# ================================================================== programa
def render_tramo(cuadros=None):
    os.makedirs(DIR, exist_ok=True)
    esc = Escena()
    gr = Graficos()

    def cuadro(t):
        n_sub = 4 if T_ROLL + 1.2 < t < T_FLASH else (2 if t >= T_FLASH else 1)
        acc = None
        for s in range(n_sub):
            ts = t + (s / n_sub - 0.5) * (0.5 / FPS) if n_sub > 1 else t
            img, info = esc.render(ts)
            acc = img if acc is None else acc + img
        img = acc / n_sub
        f = post(img, t, info)
        if t < T_FLASH:
            gr.cuenta(f, t)
        else:
            gr.titulos(f, t - T_FLASH, pulso_musica(t - T_FLASH))
        # entrada desde negro, destello y salida
        if t < 0.35:
            f *= t / 0.35
        if T_FLASH - 0.35 <= t < T_FLASH:
            k = ((t - (T_FLASH - 0.35)) / 0.35) ** 2
            f = f + (1 - f) * k
        if T_FLASH <= t < T_FLASH + 0.9:
            k = (1 - (t - T_FLASH) / 0.9) ** 2
            f = f + (np.array([1.0, 0.97, 1.0]) - f) * k
        return (np.clip(f, 0, 1) * 255).astype(np.uint8)

    if cuadros:
        d = os.path.join(DIR, "previas")
        os.makedirs(d, exist_ok=True)
        for t in cuadros:
            Image.fromarray(cuadro(t)).save(os.path.join(d, f"{t:05.2f}.png"))
        return
    salida = os.path.join(DIR, "tramo.mp4")
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r",
                          str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "14", "-pix_fmt", "yuv420p",
                          salida], stdin=subprocess.PIPE)
    nf = int(round(T_FIN * FPS))
    for i in range(nf):
        p.stdin.write(cuadro(i / FPS).tobytes())
        if i % 60 == 0:
            print(f"cuadro {i}/{nf}", flush=True)
    p.stdin.close()
    p.wait()
    wavfile.write(os.path.join(DIR, "tramo.wav"), SR, audio_tramo())
    print("tramo listo")


def armar():
    """Une: original (con la locución nueva) hasta CORTE + tramo nuevo + música y logo del original desde el destello."""
    fuente_v = os.path.join(AP, "fuente.mp4")
    tramo = os.path.join(DIR, "tramo.mp4")
    # ---- audio
    def leer(r):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", r, "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
                             capture_output=True, check=True).stdout
        return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()
    a = leer(os.path.join(AP, "mezcla.wav"))
    b = wavfile.read(os.path.join(DIR, "tramo.wav"))[1].astype(np.float32)
    t_flash = CORTE + T_FLASH
    musica = a[int(MUSICA_DESDE * SR):]
    total = t_flash + len(musica) / SR
    n = int(total * SR) + 1
    out = np.zeros((n, 2), np.float32)
    ia = int(75.95 * SR)                             # la locución termina en 75.2; antes de que asome la canción
    fade = np.ones(ia, np.float32)
    nf = int(0.5 * SR)
    fade[-nf:] = np.linspace(1, 0, nf)
    out[:ia] += a[:ia] * fade[:, None]
    # nivel del tramo nuevo parecido al del original
    ref = np.sqrt((a[int(60 * SR):int(75 * SR)] ** 2).mean())
    bb = b / (np.sqrt((b[: int(T_FLASH * SR)] ** 2).mean()) + 1e-9) * ref * 0.95
    ib = int(CORTE * SR)
    m = min(len(bb), n - ib)
    out[ib:ib + m] += bb[:m, None]
    im_ = int(t_flash * SR)
    m = min(len(musica), n - im_)
    entrada = np.ones(m, np.float32)
    entrada[:int(0.03 * SR)] = np.linspace(0, 1, int(0.03 * SR))
    out[im_:im_ + m] += musica[:m] * entrada[:, None]
    crudo = os.path.join(DIR, "audio_crudo.wav")
    wavfile.write(crudo, SR, out)
    wav = os.path.join(DIR, "audio_completo.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", crudo, "-af", "alimiter=limit=0.93:attack=3:release=60:level=false",
                    "-c:a", "pcm_f32le", wav], check=True)
    # ---- video
    t_logo = CORTE + T_FIN - 1.0                     # donde empieza el fundido hacia el logo original
    orig_logo = MUSICA_DESDE + (t_logo - t_flash)    # mismo instante del original (queda en sincronía con la música)
    norm = f"fps={FPS},scale={W}:{H},setsar=1,format=yuv420p,settb=AVTB"
    fc = (f"[0:v]{norm},split[o1][o2];"
          f"[o1]trim=0:{CORTE},setpts=PTS-STARTPTS,fade=t=out:st={CORTE - 0.3}:d=0.3[a];"
          f"[1:v]{norm},setpts=PTS-STARTPTS[b];"
          f"[o2]trim=start={orig_logo},setpts=PTS-STARTPTS[c];"
          f"[a][b]concat=n=2:v=1:a=0[ab];"
          f"[ab][c]xfade=transition=fade:duration=1.0:offset={t_logo},format=yuv420p[v]")
    os.makedirs(os.path.join(AQUI, "final"), exist_ok=True)
    salida = os.path.join(AQUI, "final", "Apertura_Ignacio_18_despegue.mp4")
    base_cmd = ["ffmpeg", "-v", "error", "-y", "-i", fuente_v, "-i", tramo, "-i", wav, "-filter_complex", fc,
                "-map", "[v]", "-map", "2:a", "-c:v", "libx264", "-preset", "slow", "-b:v", "1450k", "-r", str(FPS)]
    log = os.path.join(DIR, "x264pass")
    subprocess.run(base_cmd + ["-pass", "1", "-passlogfile", log, "-an", "-f", "mp4", "/dev/null"], check=True)
    subprocess.run(base_cmd + ["-pass", "2", "-passlogfile", log, "-c:a", "aac", "-b:a", "160k", "-shortest",
                               "-movflags", "+faststart", salida], check=True)
    print("Listo:", salida, round(total, 2), "s")


if __name__ == "__main__":
    if "--cuadros" in sys.argv:
        render_tramo([float(x) for x in sys.argv[sys.argv.index("--cuadros") + 1:]])
    elif "--armar" in sys.argv:
        armar()
    else:
        render_tramo()
