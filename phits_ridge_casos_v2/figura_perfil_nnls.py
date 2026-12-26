"""Perfiles de dosis de los dos diseños NNLS del ridge filter (sección 4.2.2).

Suma las curvas de las doce láminas de PLA simuladas en PHITS con los pesos de cada
diseño y divide por la dosis media en su propia ventana de optimización.

Requiere numpy, scipy y matplotlib. Guardar el script dentro del repositorio
Laboratory-VII y ejecutarlo con Run (o completar REPO). No modifica el repositorio.
Guarda perfil_sobp_nnls.pdf y .png junto al script.
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import nnls

REPO = ""  # opcional: ruta a Laboratory-VII, por ejemplo r"C:\Labo 7\Laboratory-VII"
FRENTE_GEL = 60.28  # cm, superficie de entrada del gel


def buscar_casos():
    """Busca phits_ridge_casos_v2/casos en REPO, junto al script o en sus carpetas superiores."""
    aqui = Path(__file__).resolve().parent
    bases = [Path(REPO)] if REPO else [aqui, *aqui.parents, Path.cwd()]
    for base in bases:
        for c in (base / "casos", base / "phits_ridge_casos_v2" / "casos",
                  base / "Laboratory-VII" / "phits_ridge_casos_v2" / "casos"):
            if (c / "slab_t00").is_dir():
                return c
    sys.exit("No encuentro phits_ridge_casos_v2/casos. Guardá el script dentro del "
             "repositorio o completá REPO al comienzo del archivo.")


CASOS = buscar_casos()
SALIDA = Path(__file__).resolve().parent


def leer(caso):
    """Profundidad desde el gel [mm] y dosis de bragg_pouch_z.out."""
    filas = []
    texto = (CASOS / caso / "out" / "bragg_pouch_z.out").read_text(errors="replace")
    for linea in texto.splitlines():
        campos = linea.split()
        if len(campos) == 4:
            try:
                filas.append([float(c) for c in campos])
            except ValueError:
                pass
    datos = np.array(filas)
    if len(datos) != 300:
        sys.exit(f"{caso}: se esperaban 300 bins y hay {len(datos)}")
    return (datos[:, :2].mean(axis=1) - FRENTE_GEL) * 10, datos[:, 2]


# Una columna por espesor de PLA: 0; 0,2; ...; 2,2 mm
curvas = [leer(f"slab_t{i:02d}") for i in range(0, 24, 2)]
x = curvas[0][0]
B = np.array([d for _, d in curvas]).T


def en(desde, hasta):
    return (x >= desde) & (x <= hasta)


# Diseño del informe: anchos discretizados en 25 um [mm], del espesor 0 al de 2,2 mm (cuaderno, 4-12)
anchos = np.array([3.425, 0.05, 0.1, 0.35, 0.325, 0.3, 0.3, 0.3, 0.275, 0.275, 0.3, 0.3])
w_fijo = anchos / anchos.sum()
# Mismo método con la ventana de 0 a 2,9 mm
w_libre = nnls(B[en(0, 2.9)], np.ones(en(0, 2.9).sum()))[0]
w_libre /= w_libre.sum()

disenos = [  # pesos, ventana, color, trazo, leyenda, altura de la franja
    (w_fijo, (0.25, 2.5), "#eda100", "-", "NNLS, ventana de 0,25 a 2,5 mm", 0.075),
    (w_libre, (0, 2.9), "#6a4ce2", "-", "NNLS, ventana de 0 a 2,9 mm", 0.0),
]

plt.rcParams.update({"font.family": "serif",
                     "font.serif": ["TeX Gyre Pagella", "Palatino", "DejaVu Serif"],
                     "mathtext.fontset": "dejavuserif", "font.size": 7.5,
                     "axes.linewidth": 0.6, "pdf.fonttype": 42})
fig, ax = plt.subplots(figsize=(3.35, 2.45))
for nivel in (0.95, 1.05):
    ax.axhline(nivel, color="#52514e", lw=0.6, ls=":", zorder=1)
m = (x > 0) & (x < 3.2)
for w, (desde, hasta), color, trazo, leyenda, y0 in disenos:
    dosis = B @ w
    s = en(desde, hasta)
    rel = dosis / dosis[s].mean()
    ax.plot(x[m], rel[m], color=color, ls=trazo, lw=1.4, label=leyenda, zorder=3)
    ax.axvspan(desde, hasta, ymin=y0 / 2.4, ymax=(y0 + 0.055) / 2.4, color=color, lw=0, zorder=2)
    print(f"{leyenda}: espesor nulo {100 * w[0]:.1f} %, CV {100 * rel[s].std():.2f} %, "
          f"máximo {rel[m].max():.2f} a {x[m][rel[m].argmax()]:.2f} mm")
ax.set(xlim=(0, 3.2), ylim=(0, 2.4), xlabel="Profundidad desde la superficie del gel [mm]",
       ylabel="Dosis / dosis media")
ax.legend(frameon=False, fontsize=6.5, loc="upper left")
ax.spines[["top", "right"]].set_visible(False)
ax.tick_params(width=0.6, length=2.5)
fig.tight_layout()
fig.savefig(SALIDA / "perfil_sobp_nnls.pdf")
fig.savefig(SALIDA / "perfil_sobp_nnls.png", dpi=300)
print("Figura guardada en", SALIDA)
