"""Estado 1 — "¿TENÉS DUDAS?": una conversación de chat con Forralitas. El cliente pregunta y Forralitas responde
(envíos, mayor y menor, formas de pago, horarios). La voz lee las respuestas.   python chat.py [--cuadros 1 5]"""
import math
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import MUSICA, SoloAlgunos, W, H, base  # noqa: E402

fp = base.fp
T, blit, caja, centrar, sombra, sobre = base.T, base.blit, base.caja, base.centrar, base.sombra, base.sobre
prog, clamp01, e_out, e_inout, e_back = base.prog, base.clamp01, base.e_out, base.e_inout, base.e_back
MONT, FREDOKA, LILITA = base.MONT, base.FREDOKA, base.LILITA
OLIVA = (58, 92, 46)
OLIVA2 = (40, 66, 32)
FONDO = (236, 229, 214)
DOODLE = (222, 212, 192)
BURBUJA_YO = (220, 244, 198)
BLANCO = (255, 255, 255)
TINTA = (40, 40, 40)
GRIS = (130, 130, 130)
AZUL = (60, 160, 230)

GUION = [
    ("intro", "¿Tenés dudas? Te las respondemos.", "¿Tenés *dudas?* | Te las *respondemos.*"),
    ("envios", "Sí, hacemos envíos según la zona.", "Sí, hacemos *envíos* según la *zona.*"),
    ("mayor", "Vendemos por mayor y por menor.", "Vendemos por *mayor* y por *menor.*"),
    ("pagos", "Efectivo, transferencia, débito o crédito.", "Efectivo, transferencia, débito o crédito."),
    ("horario", "De lunes a viernes de ocho a diecinueve, y los sábados de ocho y media a diecinueve.",
     "De lunes a viernes de 8 a 19, y los sábados de 8 y media a 19."),
    ("fin", "Escribinos por WhatsApp. ¡Te esperamos en Forralitas!",
     "*Escribinos* por *WhatsApp.* | *¡Te* *esperamos* | en *Forralitas!*"),
]
# (clave de la respuesta, pregunta del cliente, líneas de la respuesta, ícono)
CHARLA = [
    ("envios", "¡Hola! ¿Hacen envíos?", ["¡Sí! Hacemos envíos", "según la zona"], "camion"),
    ("mayor", "¿Venden por mayor?", ["Venta por mayor", "y por menor"], "tienda"),
    ("pagos", "¿Cómo puedo pagar?", ["Efectivo · Transferencia", "Débito · Crédito"], "efectivo"),
    ("horario", "¿Qué horario tienen?", ["Lunes a viernes 8:00 a 19:00", "Sábados 8:30 a 19:00"], "reloj"),
]
TOPE, PISO = 250, 1600       # zona visible de la charla
MARGEN = 40


def burbuja(lineas, mio, hora, icono=None, tam=52):
    sprites = [T(l, FREDOKA, tam, TINTA) for l in lineas]
    pad = int(tam * 0.35)
    tw = max(s.shape[1] - 2 * pad for s in sprites)
    ic_w = 0
    if icono is not None:
        ic = base.icono(icono, 100, OLIVA, BLANCO)
        ic_w = 100 + 22
    lh = int(tam * 1.25)
    w = max(tw + ic_w + 70, 300)
    h = len(lineas) * lh + 70
    col = BURBUJA_YO if mio else BLANCO
    b = caja(w, h, 26, col)
    # colita
    m = np.zeros((40, 40), np.uint8)
    pts = np.array([[0, 0], [40, 0], [0, 34]] if mio else [[0, 0], [40, 0], [40, 34]], np.int32)
    cv2.fillPoly(m, [pts], 255)
    cola = base.a_sprite(np.full((40, 40, 3), col, np.float32), m.astype(np.float32) / 255)
    out = np.zeros((h, w + 30, 4), np.float32)
    out = sobre(out, b, 0 if mio else 30, 0)
    out = sobre(out, cola, w - 10 if mio else 0, 0)
    x0 = (0 if mio else 30) + 30
    if icono is not None:
        out = centrar(out, ic, x0 + 50, h / 2 - 8)
        x0 += ic_w
    y = 30
    for s in sprites:
        out = sobre(out, s, x0 - pad, y - pad + 2)
        y += lh
    hs = T(hora, MONT, 24, GRIS)
    hx = (w + (0 if mio else 30)) - hs.shape[1] + 4 - (56 if mio else 6)
    out = sobre(out, hs, hx, h - 46)
    if mio:                                   # doble tilde
        tk = np.zeros((30, 50), np.uint8)
        for dx in (0, 14):
            cv2.polylines(tk, [np.array([[4 + dx, 15], [12 + dx, 24], [28 + dx, 6]], np.int32)], False, 255, 4, cv2.LINE_AA)
        tk = base.a_sprite(np.full((30, 50, 3), AZUL, np.float32), tk.astype(np.float32) / 255)
        out = sobre(out, tk, w - 66, h - 42)
    sh = sombra(out, 6, 0.12, pad=20)
    return out, sh


class Video:
    musica = os.path.join(MUSICA, "Fluffing_a_Duck.mp3")
    musica_inicio = 0.0

    def __init__(self):
        g = self.guion = base.Guion(GUION)
        g["intro"]["t0"] = 0.7
        t = g.fin("intro") + 0.6
        self.msgs = []           # (t_aparece, sprite, sombra, mio)
        self.escribiendo = []    # (desde, hasta)
        for i, (k, preg, resp, ic) in enumerate(CHARLA):
            hora = f"10:{12 + i * 2:02d}"
            s, sh = burbuja([preg], False, hora)
            self.msgs.append((t, s, sh, False))
            ta = t + 1.15
            self.escribiendo.append((t + 0.3, ta))
            s, sh = burbuja(resp, True, hora, ic)
            self.msgs.append((ta, s, sh, True))
            g[k]["t0"] = ta + 0.15
            t = g.fin(k) + 0.55
        self.t_cierre = t + 0.4
        g["fin"]["t0"] = self.t_cierre + 0.6
        self.dur = round(max(self.t_cierre + 8.5, g.fin("fin") + 4.5), 2)
        # posiciones en la "conversación" (y acumulada)
        y = 0
        self.pos = []
        for t0, s, sh, mio in self.msgs:
            self.pos.append(y)
            y += s.shape[0] + 26
        self.fondo = self._fondo()
        self.cabecera = self._cabecera()
        self.entrada = self._entrada()
        self.titulo = T("¿TENÉS DUDAS?", LILITA, 92, OLIVA2)
        self.cierre = base.Cierre(dict(titulo_f=LILITA, texto_f=FREDOKA, num_f=LILITA, col_titulo=OLIVA2, col_texto=TINTA,
                                       col_sub=OLIVA, tarjeta=BLANCO, tarjeta_alpha=0.97, ic_fondo=OLIVA, ic_tinta=BLANCO,
                                       espera="¡TE ESPERAMOS!", espera_f=LILITA, col_espera=OLIVA))
        self._subs = {}
        self.subs = SoloAlgunos(g, ["fin"])
        self.subs_intro = SoloAlgunos(g, ["intro"])
        self.estilo_sub = dict(fuente=FREDOKA, tam=58, color=BLANCO, resaltado=(255, 226, 120), y=1770, caja=OLIVA2,
                               caja_alpha=0.95)

    def _fondo(self):
        f = np.zeros((H, W, 3), np.uint8)
        f[:] = FONDO
        rng = np.random.default_rng(4)
        for _ in range(140):                      # dibujitos: hojitas, granos y huellas
            x, y = int(rng.uniform(0, W)), int(rng.uniform(0, H))
            k = rng.integers(0, 3)
            a = rng.uniform(0, 180)
            if k == 0:
                cv2.ellipse(f, (x, y), (22, 9), a, 0, 360, DOODLE, 3, cv2.LINE_AA)
                cv2.line(f, (x, y), (x + int(28 * math.cos(math.radians(a))), y + int(28 * math.sin(math.radians(a)))),
                         DOODLE, 3, cv2.LINE_AA)
            elif k == 1:
                cv2.ellipse(f, (x, y), (10, 14), a, 0, 360, DOODLE, -1, cv2.LINE_AA)
            else:
                cv2.circle(f, (x, y), 13, DOODLE, -1, cv2.LINE_AA)
                for j in range(4):
                    ang = math.radians(-60 + j * 40)
                    cv2.circle(f, (x + int(22 * math.sin(ang)), y - int(20 * math.cos(ang)) - 4), 6, DOODLE, -1, cv2.LINE_AA)
        return f

    def _cabecera(self):
        c = np.zeros((210, W, 4), np.float32)
        c[..., :3], c[..., 3] = OLIVA, 1.0
        flecha = np.zeros((60, 60), np.uint8)
        cv2.polylines(flecha, [np.array([[40, 8], [16, 30], [40, 52]], np.int32)], False, 255, 7, cv2.LINE_AA)
        c = sobre(c, base.a_sprite(np.full((60, 60, 3), BLANCO, np.float32), flecha.astype(np.float32) / 255), 30, 105)
        c = centrar(c, fp.logo_circular(120), 170, 135)
        c = sobre(c, T("Forralitas", FREDOKA, 56, BLANCO), 230, 62)
        return c

    def _entrada(self):
        e = np.zeros((150, W, 4), np.float32)
        e = sobre(e, caja(W - 200, 104, 52, BLANCO), 30, 22)
        e = sobre(e, T("Escribí un mensaje", FREDOKA, 42, (160, 160, 160)), 70, 36)
        e = centrar(e, caja(110, 110, 55, OLIVA), W - 95, 74)
        mic = np.zeros((60, 40), np.uint8)
        cv2.rectangle(mic, (12, 4), (28, 36), 255, -1)
        cv2.ellipse(mic, (20, 36), (14, 14), 0, 0, 180, 255, 4)
        cv2.line(mic, (20, 50), (20, 58), 255, 4)
        e = centrar(e, base.a_sprite(np.full((60, 40, 3), BLANCO, np.float32), mic.astype(np.float32) / 255), W - 95, 74)
        return e

    def sfx(self):
        return [(t0, "pop") for t0, *_ in self.msgs] + [(self.t_cierre - 0.25, "whoosh")]

    def escena(self, t):
        f = self.fondo.copy()
        # desplazamiento: que el último mensaje visible quede arriba de la barra de escribir
        visibles = [i for i, (t0, *_) in enumerate(self.msgs) if t >= t0 - 0.05]
        off = 0.0
        for i in visibles:
            t0, s, *_ = self.msgs[i]
            fondo_i = TOPE + 150 + self.pos[i] + s.shape[0]
            exceso = max(0.0, fondo_i - PISO)
            off = max(off, exceso * e_inout(clamp01((t - t0) / 0.35)))
        # título que se va con el scroll
        q = prog(t, 0.1, 0.5)
        sube = e_inout(prog(t, self.msgs[0][0] - 0.7, 0.6))          # el título arranca en el centro y sube
        ty = 820 + (TOPE + 60 - 820) * sube - off
        blit(f, self.titulo, W / 2, ty - (1 - e_out(q)) * 40, alpha=clamp01(q * 3), escala=1.4 - 0.4 * sube)
        for i in visibles:
            t0, s, sh, mio = self.msgs[i]
            q = prog(t, t0, 0.3)
            y = TOPE + 150 + self.pos[i] - off + s.shape[0] / 2
            if y < TOPE - 200:
                continue
            x = W - MARGEN - s.shape[1] / 2 if mio else MARGEN + s.shape[1] / 2
            esc = max(e_back(q, 1.6), 0.01)
            dx = (1 - esc) * s.shape[1] / 2 * (1 if mio else -1)
            blit(f, sh, x + dx, y + 4, alpha=clamp01(q * 3), escala=esc)
            blit(f, s, x + dx, y, alpha=clamp01(q * 3), escala=esc)
        # "escribiendo..." con tres puntitos
        for a, b in self.escribiendo:
            if a <= t < b:
                bx, by = W - MARGEN - 90, PISO - 30
                blit(f, caja(170, 76, 38, BURBUJA_YO), bx, by)
                for j in range(3):
                    s = 0.5 + 0.5 * math.sin((t - a) * 9 - j * 0.9)
                    cv2.circle(f, (int(bx - 40 + j * 40), int(by - 6 * s)), 10, (120, 140, 110), -1, cv2.LINE_AA)
        # cabecera (con "en línea" / "escribiendo...") y barra de escribir
        blit(f, self.cabecera, W / 2, 105)
        escr = any(a <= t < b for a, b in self.escribiendo)
        estado = "escribiendo..." if escr else "en línea"
        if estado not in self.__dict__.setdefault("_est", {}):
            self._est[estado] = T(estado, FREDOKA, 36, (214, 236, 200))
        e = self._est[estado]
        blit(f, e, 230 + e.shape[1] / 2 - 12, 160)
        blit(f, self.entrada, W / 2, PISO + 85 + 75)
        return f

    def esc_cierre(self, t):
        f = self.fondo.copy()
        self.cierre.dibujar(f, t - self.t_cierre, y0=200, desde="izq")
        return f

    def frame(self, t):
        t = min(t, self.dur - 1e-3)
        c = self.t_cierre
        if c - 0.3 <= t < c + 0.3:                    # la charla se desliza hacia la izquierda
            p = e_inout((t - (c - 0.3)) / 0.6)
            a, b = self.escena(min(t, c - 1e-3)), self.esc_cierre(max(t, c))
            off = int(p * W)
            f = np.empty_like(a)
            f[:, :W - off] = a[:, off:]
            f[:, W - off:] = b[:, :off]
        elif t < c:
            f = self.escena(t)
        else:
            f = self.esc_cierre(t)
        f = np.ascontiguousarray(f)
        base.subtitulos(f, self.subs, t, self.estilo_sub, self._subs)
        base.subtitulos(f, self.subs_intro, t, dict(self.estilo_sub, y=1010), self._subs)
        if t < 0.2:
            f = (f.astype(np.float32) * (t / 0.2)).astype(np.uint8)
        if t > self.dur - 0.5:
            f = (f.astype(np.float32) * ((self.dur - t) / 0.5)).astype(np.uint8)
        return f


if __name__ == "__main__":
    base.ejecutar(Video(), "forralitas_estado_chat")
