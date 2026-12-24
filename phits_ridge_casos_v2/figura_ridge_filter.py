import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import lsq_linear

FRENTE_GEL = 60.28      # cm, superficie de entrada del gel
PERIODO = 6.3           # mm
PASO = 0.02             # mm, resolución del tally
VENTANA = (0.25, 2.50)  # mm, ventana de optimización
DISTAL = 2.50           # mm, extremo distal fijo al variar la ventana

repo = Path(__file__).resolve().parent
CASOS = repo / "casos"

if not CASOS.is_dir():
    sys.exit(f"No encuentro {CASOS}")

# ---------------------------------------------------------------- lectura
def leer(caso):
    """Profundidad desde el gel [mm] y dosis de bragg_pouch_z.out (r < 0,5 cm)."""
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


# Láminas uniformes de PLA de 0; 0,2; ...; 2,2 mm: una columna por espesor
laminas = [f"slab_t{i:02d}" for i in range(0, 24, 2)]
x = leer(laminas[0])[0]
B = np.array([leer(c)[1] for c in laminas]).T
grilla = np.arange(0, 3.1, PASO)


# ---------------------------------------------------------------- métricas
def en_ventana(y, desde, hasta):
    s = (grilla >= desde - 1e-9) & (grilla <= hasta + 1e-9)
    return np.interp(grilla, x, y)[s]


def cv(y, desde=VENTANA[0], hasta=VENTANA[1]):
    d = en_ventana(y, desde, hasta)
    return 100 * d.std() / d.mean()


def media(y, desde=VENTANA[0], hasta=VENTANA[1]):
    return en_ventana(y, desde, hasta).mean()


def extension(y, cv_max=5):
    """Mayor ventana con CV <= cv_max y extremo distal fijo en DISTAL."""
    ok = [T for T in np.arange(0.5, DISTAL + 1e-4, PASO) if cv(y, DISTAL - T, DISTAL) <= cv_max]
    return max(ok) if ok else 0.0


def borde_90(y):
    """Primera profundidad con dosis >= 90 % de la media entre 1 y 2,5 mm."""
    return x[(x >= 0) & (y >= 0.9 * media(y, 1, 2.5))][0]


# ---------------------------------------------------------------- pesos
def analitico(n, p=1.827):
    """Pesos analíticos de n escalones (misma fórmula que nnls_weights.py)."""
    a = 1 - 1 / p
    w = np.array([((i + 0.5) ** a - max(i - 0.5, 0) ** a) / a for i in range(n)])
    return np.pad(w / w.sum(), (0, 12 - n))


def cuadrados_minimos(desde, hasta, ancho_min=0.025):
    """Ajuste a dosis uniforme con ancho mínimo por escalón (como nnls_weights.py)."""
    A = np.array([en_ventana(B[:, i], desde, hasta) for i in range(12)]).T
    u = lsq_linear(A, np.ones(len(A)), bounds=(np.full(12, ancho_min / PERIODO), np.inf)).x
    return u / u.sum()


# Anchos completos en mm, del espesor 0 al de 2,2 mm
original = np.array([1.8, 0.9, 0.7, 0.6, 0.5, 0.5, 0.5, 0.4, 0.4, 0, 0, 0])
nnls_25um = np.array([3.425, 0.05, 0.1, 0.35, 0.325, 0.3, 0.3, 0.3, 0.275, 0.275, 0.3, 0.3])  # cuaderno, 4-12
n12_25um = np.array([1.525, 0.975, 0.65, 0.525, 0.45, 0.4, 0.35, 0.325, 0.3, 0.275, 0.275, 0.25])  # ridge_N12r25.txt

# Superposición de láminas: D(x) = sum_i w_i B_i(x)
suma = {
    "Original": B @ (original / original.sum()),
    **{f"Analítico N{n}": B @ analitico(n) for n in (9, 10, 11, 12)},
    "Analítico N12, 25 um": B @ (n12_25um / n12_25um.sum()),
    "NNLS continuo": B @ cuadrados_minimos(*VENTANA),
    "NNLS, 25 um": B @ (nnls_25um / nnls_25um.sum()),
    "NNLS ajustado en 0-2,9 mm": B @ cuadrados_minimos(0, 2.9),
}
# Simulaciones con la geometría completa del filtro.
# ref_N9 es una corrida parcial: 8,66 de los 50 millones de historias previstos.
completa = {
    "Original": leer("ref_N9")[1],
    "Analítico N12, 25 um": leer("N12_res025um")[1],
}

# ---------------------------------------------------------------- números
print(f"{'':39s}" + "".join(f"{f'CV {T}':>9s}" for T in (1, 1.25, 1.5, 2, 2.25))
      + "   T(CV<=5)  borde 90 %  máx/media")
for tipo, curvas in (("suma", suma), ("completa", completa)):
    for nombre, y in curvas.items():
        print(f"{tipo:9s}{nombre:30s}"
              + "".join(f"{cv(y, DISTAL - T, DISTAL):9.2f}" for T in (1, 1.25, 1.5, 2, 2.25))
              + f"{extension(y):11.2f}{borde_90(y):12.2f}{y[(x > 0) & (x < 3.2)].max() / media(y):11.2f}")
y29 = suma["NNLS ajustado en 0-2,9 mm"]
print(f"\nNNLS ajustado en 0-2,9 mm: CV en esa ventana = {cv(y29, 0, 2.9):.2f} %")
print(f"Dosis media NNLS / original = {media(suma['NNLS, 25 um']) / media(suma['Original']):.3f}")
picos = [x[(x > 0) & (x < 3)][np.argmax(B[(x > 0) & (x < 3), i])] for i in range(12)]
print("Posición de los picos [mm]:", ", ".join(f"{p:.2f}" for p in picos))

# ---------------------------------------------------------------- figura
plt.rcParams.update({"font.family": "serif",
                     "font.serif": ["TeX Gyre Pagella", "Palatino", "DejaVu Serif"],
                     "mathtext.fontset": "dejavuserif", "font.size": 7.5,
                     "axes.linewidth": 0.6, "pdf.fonttype": 42})
GRIS, TINTA = "#a9a8a2", "#52514e"
estilo = {  # curva: (color, trazo, leyenda)
    "Original": ("#2a78d6", "-", "Original (9 escalones)"),
    "Analítico N12": ("#1baf7a", (0, (5, 1.5)), "Analítico N12"),
    "NNLS, 25 um": ("#eda100", "-", "NNLS, 25 µm"),
}
fig, (a, b) = plt.subplots(2, 1, figsize=(3.35, 4.5), gridspec_kw={"height_ratios": [1.15, 1]})

# (a) dosis en profundidad relativa a la media en la ventana
m = (x > 0) & (x < 3.12)
a.axvspan(*VENTANA, color="#f0efec", lw=0)
for i, n in enumerate((9, 10, 11)):
    y = suma[f"Analítico N{n}"]
    a.plot(x[m], (y / media(y))[m], color=GRIS, lw=0.7, label="Analíticos N9–N11" if i == 0 else None)
for nombre, (color, trazo, leyenda) in estilo.items():
    y = suma[nombre]
    a.plot(x[m], (y / media(y))[m], color=color, ls=trazo, lw=1.4, label=leyenda)
a.text(1.375, 2.28, "ventana de optimización", ha="center", va="top", color=TINTA, fontsize=6.5)
a.set(xlim=(0, 3.1), ylim=(0, 2.35), xlabel="Profundidad desde la superficie del gel [mm]",
      ylabel="Dosis / dosis media")
a.legend(frameon=False, fontsize=6.5, loc="lower left", ncol=2, columnspacing=1, handlelength=2)

# (b) CV según la extensión de la ventana
T = np.arange(1, 2.501, 0.05)
b.axhline(5, color=TINTA, lw=0.7, ls=":")
b.text(2.56, 5, "5 %", color=TINTA, fontsize=6.5, va="center", ha="left", clip_on=False)
for n in (9, 10, 11):
    b.plot(T, [cv(suma[f"Analítico N{n}"], DISTAL - t, DISTAL) for t in T], color=GRIS, lw=0.7)
for nombre, (color, trazo, _) in estilo.items():
    b.plot(T, [cv(suma[nombre], DISTAL - t, DISTAL) for t in T], color=color, ls=trazo, lw=1.4)
Tm = [1, 1.25, 1.5, 1.75, 2, 2.25, 2.5]
for nombre, color, marca, leyenda in (("Original", "#2a78d6", "o", "Original"),
                                      ("Analítico N12, 25 um", "#1baf7a", "s", "Analítico N12")):
    b.plot(Tm, [cv(completa[nombre], DISTAL - t, DISTAL) for t in Tm], marca, mfc="white",
           mec=color, mew=1.1, ms=4.2, label=f"{leyenda}, geometría completa")
b.set(xlim=(0.95, 2.55), ylim=(0, 14.5), xlabel="Extensión de la ventana [mm]", ylabel="CV [%]")
b.legend(frameon=False, fontsize=6.5, loc="upper left")

for eje, letra in ((a, "(a)"), (b, "(b)")):
    eje.spines[["top", "right"]].set_visible(False)
    eje.tick_params(width=0.6, length=2.5)
    eje.text(-0.13, 1.0, letra, transform=eje.transAxes, fontweight="bold")
fig.tight_layout(h_pad=1)
fig.savefig("ridge_filter_optimizacion.pdf")
fig.savefig("ridge_filter_optimizacion.png", dpi=300)
print("\nFigura guardada en", Path.cwd())
