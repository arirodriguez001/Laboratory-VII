"""Búsqueda de cortes con gel (596) en los que se distinga el aire bajo la cinta.

1. Recorre S = 30 a 61 mm y cuenta los mínimos de aire a cada lado del pouch.
   Criterio, fijado antes de mirar las alturas: al menos 3 posiciones por lado.
2. En los cortes que cumplen, muestra el espesor del pouch sin gel (595).
3. En la región central, informa la altura de las burbujas de aire aisladas.

Uso (en la misma carpeta que verificar_alturas.py), sin argumentos o con las rutas:
    python buscar_cortes.py "New Study 595_CT_01.img" "New Study 596_CT_01.img"
"""
import sys
from pathlib import Path
import numpy as np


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

from verificar_alturas import a_595, p, plano_soporte, pouch_595, total_596

MINIMO_POR_LADO = 3
con_gel = np.fromfile(sys.argv[2], "<f4").reshape(365, 144, 144).astype(float)
x = np.arange(46, 96)


def hay_aire(corte, i, umbral=-250, contraste=100):
    """Mínimo local vertical de intensidad entre la superficie y el soporte."""
    v = corte[:, i]
    s = 65 + (v[65:85] > -500).argmax()
    return any(v[j] < umbral and v[j] < v[j - 1] and v[j] < v[j + 1]
               and v[s:j].max() > v[j] + contraste and v[j + 1:j + 5].max() > v[j] + contraste
               for j in range(s + 1, 79))


def base_596(k, ii):
    """Plano del soporte de la 595 llevado a la 596."""
    pl, j = plano_soporte(), np.full(len(ii), 78.)
    for _ in range(20):
        K, J, I = a_595(p, np.full(len(ii), float(k)), j, ii.astype(float))
        j = j + pl[0] + pl[1] * (I - 71) + pl[2] * (K - 112) - J
    return j


print("  S(mm)  izquierda  centro  derecha")
cumplen = []
for k in range(60, 123):
    aire = np.array([hay_aire(con_gel[k], i) for i in x])
    izq, cen, der = aire[x < 65].sum(), aire[(x >= 65) & (x <= 79)].sum(), aire[x > 79].sum()
    ok = min(izq, der) >= MINIMO_POR_LADO
    if ok:
        cumplen.append(k)
    print(f"  {k/2:5.1f}  {izq:9d}  {cen:6d}  {der:7d}  {'cumple' if ok else ''}")
print("\nCortes que cumplen: S =", ", ".join(f"{k/2:.1f}" for k in cumplen), "mm")

print("\n  S(mm)  pouch sin gel (mm)  total con gel (mm)")
for k in cumplen:
    print(f"  {k/2:5.1f}  {pouch_595(k):18.2f}  {total_596(k):18.2f}")

print("\nBurbujas en la región central (HU < -250): altura del mínimo sobre el soporte")
for k in range(62, 95):
    ii = np.arange(63, 81)
    base, alturas = base_596(k, ii), []
    for n, i in enumerate(ii):
        v = con_gel[k, :, i]
        j = 74 + v[74:78].argmin()
        if v[j] < -250 and v[j] < v[j - 1] and v[j] < v[j + 1]:
            y = j + .5 * (v[j - 1] - v[j + 1]) / (v[j - 1] + v[j + 1] - 2 * v[j])
            alturas.append((base[n] - y) * .5)
    if alturas:
        print(f"  S = {k/2:.1f} mm: {min(alturas):.2f} a {max(alturas):.2f} mm")
