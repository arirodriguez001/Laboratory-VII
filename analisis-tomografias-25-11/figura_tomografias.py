"""Figura comparativa de las tomografías sin gel (595) y con gel (596).

(a) Corte sin gel y perfil de espesor del pouch.
(b) Corte con gel y perfiles de espesor total (pouch + gel) y del pouch.

Uso, sin argumentos (busca los archivos en su carpeta) o con las rutas:
    python figura_tomografias.py "New Study 595_CT_01.img" "New Study 596_CT_01.img" "ajuste_596.py"

Opcionales, al final: el corte con gel (109, 112 o 115) y el nombre de salida.

El tercer archivo es el que está en analisis-tomografias-25-11/con gel: de ahí se
toman, sin modificarlos, la base del soporte y el trazado manual del estudio 596.
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import numpy as np
from scipy.interpolate import BSpline
from scipy.optimize import LinearConstraint, minimize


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
    sys.argv += buscar_archivos("*595*.img", "*596*.img", "ajuste_596.py")


K_SIN_GEL = 94    # S = 47,0 mm
K_CON_GEL = int(sys.argv[4]) if len(sys.argv) > 4 else 109   # S = 54,5 mm (también 112 o 115)
VOXEL = 0.5       # mm
UMBRAL = -500     # HU
x = np.arange(46, 96)
centro = (x >= 65) & (x <= 79)


def leer(ruta):
    return np.fromfile(ruta, dtype="<f4").reshape(365, 144, 144)


def superficie(corte):
    """Primer cruce aire-material (UMBRAL) desde arriba, con interpolación lineal."""
    v = corte[65:85, 46:96].T.astype(float)
    n = (v > UMBRAL).argmax(1)
    i = np.arange(len(x))
    u = v[i, n - 1]
    return 64 + n + (UMBRAL - u) / (v[i, n] - u)


def base_sin_gel(sup):
    """Recta ajustada a las dos franjas de soporte descubierto."""
    refs = (abs(x - 50) <= 2) | (abs(x - 92) <= 2)
    return np.polyval(np.polyfit(x[refs], sup[refs], 1), x)


def minimos_de_aire(corte):
    """Mínimos locales de intensidad: aire atrapado bajo la cinta (como en ajuste_596.py)."""
    w = corte[65:85, 46:96].T.astype(float)[:, 8:16]
    n = w[:, 2:6].argmin(1) + 2
    i = np.arange(len(x))
    l, u, r = w[i, n - 1], w[i, n], w[i, n + 1]
    ok = ((u < -250) & (l > u) & (r > u)
          & (w[:, :2].max(1) > u + 100) & (w[:, 6:].max(1) > u + 100))
    return np.where(ok, 73 + n + .5 * (l - r) / np.maximum(l + r - 2 * u, 1e-8), np.nan)


def ajustar_pouch(trazo, aire, sup, base):
    """Spline cúbico guiado por el trazado manual y los mínimos (como en ajuste_596.py)."""
    xi, yi = np.array(trazo).T
    val = (x >= xi.min()) & (x <= xi.max())
    usados = val & np.isfinite(aire) & (abs(aire - np.interp(x, xi, yi)) < 1.6)
    t = np.r_[[xi.min()] * 4, np.arange(xi.min() + 2, xi.max() - .5, 2), [xi.max()] * 4]
    mat = lambda xx: BSpline.design_matrix(xx, t, 3).toarray()
    A = np.vstack([mat(xi), mat(x[usados]) * 2, np.diff(np.eye(len(t) - 4), n=2, axis=0) * .6])
    y = np.r_[yi, 2 * aire[usados], np.zeros(len(t) - 6)]
    xx = np.unique(np.r_[np.linspace(xi.min(), xi.max(), 200), x[val]])
    restr = LinearConstraint(mat(xx), np.interp(xx, x, sup), np.interp(xx, x, base))
    sol = minimize(lambda q: np.sum((A @ q - y) ** 2), np.linalg.lstsq(A, y, rcond=None)[0],
                   jac=lambda q: 2 * A.T @ (A @ q - y), method="SLSQP", constraints=restr,
                   options={"ftol": 1e-9, "maxiter": 500})
    if not sol.success:
        raise RuntimeError(sol.message)
    return BSpline(t, sol.x, 3, extrapolate=False), usados


ruta595, ruta596, ruta_ajuste = sys.argv[1:4]
sin_gel, con_gel = leer(ruta595)[K_SIN_GEL], leer(ruta596)[K_CON_GEL]

datos = {}
exec(Path(ruta_ajuste).read_text(encoding="utf-8").split("import numpy")[0], datos)
n = [109, 112, 115].index(K_CON_GEL)

sup_a = superficie(sin_gel)
base_a = base_sin_gel(sup_a)
pouch_a = (base_a - sup_a) * VOXEL

sup_b = superficie(con_gel)
base_b = np.array(datos["bases"][n])
aire = minimos_de_aire(con_gel)
curva, usados = ajustar_pouch(datos["trazos"][n], aire, sup_b, base_b)
total_b = (base_b - sup_b) * VOXEL
xc = np.linspace(datos["trazos"][n][0][0], datos["trazos"][n][-1][0], 600)
xc = xc[(xc >= x[0]) & (xc <= x[-1])]
pouch_b = (np.interp(xc, x, base_b) - curva(xc)) * VOXEL

med_a = np.median(pouch_a[centro])
med_tot = np.median(total_b[centro])
med_b = np.median(((base_b - curva(x)) * VOXEL)[centro])
print(f"(a) pouch {med_a:.2f} mm   (b) total {med_tot:.2f}, pouch {med_b:.2f}, "
      f"gel {med_tot - med_b:.2f} mm")

# Figura, con el mismo estilo que comparacion_sin_gel (tipografía, tamaños y colores)
NARANJA, CELESTE, ROJO = "#ffbd51", "#50e1e6", "#ff4d55"
VERDE, ROJO_O, MARRON = "#066c7c", "#c8202b", "#9a430c"
plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Computer Modern Roman", "CMU Serif", "DejaVu Serif"],
    "mathtext.fontset": "cm",
    "font.size": 12, "axes.labelsize": 12, "axes.titlesize": 13,
    "xtick.labelsize": 11, "ytick.labelsize": 11,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.spines.left": False, "axes.spines.bottom": False,
    "pdf.fonttype": 42})
mm = lambda v: f"{v:.2f}".replace(".", ",") + r" $\mathrm{mm}$"

fig, axs = plt.subplots(2, 2, figsize=(11, 4.7), gridspec_kw={"width_ratios": [1, 1.1]})
for fila, (corte, sup, base) in enumerate([(sin_gel, sup_a, base_a), (con_gel, sup_b, base_b)]):
    ax = axs[fila, 0]
    ax.imshow(corte, cmap="gray", vmin=-1000, vmax=300, interpolation="nearest")
    ax.set(xlim=(30, 112), ylim=(95, 65), ylabel=r"Índice $j$ (píxeles)")
    ax.plot(x, sup, color=NARANJA, lw=1.8)
    ax.plot(x, base, color=CELESTE, lw=1.6, ls="--")
    t = dict(transform=ax.transAxes, va="center", fontsize=10)
    ax.text(.04, .88, "Superficie", color=NARANJA, **t)
    ax.text(.77, .88, "Soporte", color=CELESTE, **t)
    ax.text(-.2, 1.1, "(a)" if fila == 0 else "(b)", transform=ax.transAxes, fontsize=13)
    p = axs[fila, 1]
    p.axvspan(64.5, 79.5, color="#78b9cb", alpha=.24)
    p.plot(x, (base - sup) * VOXEL, ".-", color=VERDE, ms=4, lw=1.5)
    p.set(xlim=(30, 112), ylim=(-.3, 3.9), ylabel="Altura (mm)", yticks=range(4))
    p.grid(axis="y", alpha=.18)

for l in (48, 90):
    axs[0, 0].axvspan(l - .5, l + 4.5, color="#51eee9", alpha=.22)
b, q = axs[1]
b.plot(xc, curva(xc), color=ROJO, lw=1.8)
b.plot(x[usados], aire[usados], "o", ms=3, mfc="white", mec="#222", mew=.5)
b.text(.5, .88, "Pouch", color=ROJO, transform=b.transAxes, ha="center", va="center", fontsize=10)
q.plot(xc, pouch_b, color=ROJO_O, lw=1.8)

lineas = dict(color=MARRON, ls="--", lw=1.5)
axs[0, 1].hlines(med_a, 64.5, 79.5, **lineas)
q.hlines([med_tot, med_b], 64.5, 79.5, **lineas)
t = dict(ha="right", fontsize=12)
axs[0, 1].text(.98, .85, "Pouch: " + mm(med_a), color=VERDE, transform=axs[0, 1].transAxes, **t)
q.text(.98, .89, "Total: " + mm(med_tot), color=VERDE, transform=q.transAxes, **t)
q.text(72, 1.1, "Pouch:\n" + mm(med_b), color=ROJO_O, ha="center", va="center", fontsize=12)

axs[0, 0].set_title("Cortes transversales")
axs[0, 1].set_title("Perfiles transversales y medianas centrales")
for ax in axs[1]:
    ax.set_xlabel(r"Índice $i$ (píxeles)")
fig.subplots_adjust(left=.09, right=.97, bottom=.13, top=.92, wspace=.28, hspace=.34)
sal = Path(sys.argv[5] if len(sys.argv) > 5 else Path(__file__).resolve().parent / "tomografias_sin_y_con_gel")
fig.savefig(sal.with_suffix(".pdf"), bbox_inches="tight", facecolor="white")
fig.savefig(sal.with_suffix(".png"), dpi=300, bbox_inches="tight", facecolor="white")
