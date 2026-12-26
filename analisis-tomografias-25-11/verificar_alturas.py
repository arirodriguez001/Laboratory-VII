"""Verificación independiente de las alturas de la tomografía con gel (596).

Alinea el posicionador de la 595 con el de la 596 (registro rígido sobre la parte
inferior, j >= 86, que el gel no modifica), traslada el plano del soporte medido en
la 595 y recalcula el espesor total. Compara además el espesor del pouch de la 595
con el total de la 596 a lo largo del soporte.

Uso: ejecutar sin argumentos (busca los .img en su carpeta) o indicar las rutas:
    python verificar_alturas.py "New Study 595_CT_01.img" "New Study 596_CT_01.img"
"""
import sys
from pathlib import Path
import numpy as np
from scipy.ndimage import map_coordinates
from scipy.optimize import least_squares


def buscar_archivos(*patrones):
    """Sin rutas en la línea de comandos, busca los archivos en la carpeta del script."""
    carpeta = Path(__file__).resolve().parent
    rutas = []
    for patron in patrones:
        hallados = sorted(carpeta.rglob(patron)) or sorted(carpeta.parent.rglob(patron))
        if not hallados:
            sys.exit(f"No encontré ningún archivo {patron} en {carpeta}. Copialo ahí y volvé a ejecutar.")
        rutas.append(str(hallados[0]))
    return rutas


if len(sys.argv) == 1:
    sys.argv += buscar_archivos("*595*.img", "*596*.img")

A, B = (np.clip(np.fromfile(f, "<f4").reshape(365, 144, 144).astype(float), -1000, 0)
        for f in sys.argv[1:3])
x = np.arange(46, 96)
c = np.arange(65, 80)                 # zona central
refs = np.r_[48:53, 90:95]            # soporte descubierto en la 595


def superficie(V, k, ii, umbral=-500):
    out = []
    for i in ii:
        col = V[k][65:90, i]
        n = (col > umbral).argmax()
        out.append(65 + n - 1 + (umbral - col[n - 1]) / (col[n] - col[n - 1]))
    return np.array(out)


def plano_soporte(umbral=-500):
    pts = [(1, i - 71, k - 112, j) for k in range(65, 119)
           for i, j in zip(refs, superficie(A, k, refs, umbral))]
    pts = np.array(pts, float)
    return np.linalg.lstsq(pts[:, :3], pts[:, 3], rcond=None)[0]


def a_595(p, k, j, i):
    """Coordenadas de la 596 llevadas a la 595 (ángulos pequeños)."""
    dk, dj, di, rot, tk, ti = p
    y, X, z = j - 85, i - 71, k - 95
    return z + 95 + dk + 0 * y, 85 + dj + y + rot * X + tk * z, 71 + di + X - rot * y + ti * z


g = np.meshgrid(np.arange(60, 118, 2), np.arange(86, 99), np.arange(26, 118), indexing="ij")
ref = B[60:118:2, 86:99, 26:118]
costo = lambda p: ((map_coordinates(A, np.array(a_595(p, *g)), order=1, mode="nearest") - ref) / 1000).ravel()
p = min((least_squares(costo, [d, 0, 0, 0, 0, 0], loss="soft_l1", f_scale=.15, diff_step=1e-2,
                       x_scale=[1, 1, 1, .02, .01, .01]) for d in (0., 3., 6.)), key=lambda r: r.cost).x


def total_596(k, umbral=-500):
    pl, j = plano_soporte(umbral), np.full(len(c), 78.)
    for _ in range(20):
        K, J, I = a_595(p, np.full(len(c), float(k)), j, c.astype(float))
        j = j + pl[0] + pl[1] * (I - 71) + pl[2] * (K - 112) - J
    return np.median(j - superficie(B, k, c, umbral)) * .5


def pouch_595(k):
    s, m = superficie(A, k, x), np.isin(x, refs)
    return np.median((np.polyval(np.polyfit(x[m], s[m], 1), x) - s)[(x >= 65) & (x <= 79)]) * .5


if __name__ == "__main__":
    print("Rotación entre estudios: %.1f grados" % np.degrees(p[3]))
    for u in (-650, -500, -350):
        t = [total_596(k, u) for k in (109, 112, 115)]
        print(f"umbral {u}: total por corte {np.round(t, 2)}  promedio {np.mean(t):.2f} mm")
    print("\n  S(mm)  pouch sin gel  total con gel")
    for k in (68, 81, 94, 109, 112, 115):
        print(f"  {k/2:5.1f}  {pouch_595(k):10.2f}  {total_596(k):12.2f}")
    zona = range(68, 95)
    a, b = np.mean([pouch_595(k) for k in zona]), np.mean([total_596(k) for k in zona])
    print(f"\nS = 34 a 47 mm: pouch {a:.2f}, total {b:.2f}, diferencia {b-a:.2f} mm")
