from pathlib import Path
import csv
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

ruta = Path(sys.argv[1]) if len(sys.argv)>1 else Path("New Study 595_CT_01.img")
if not ruta.exists() and len(sys.argv)==1 and Path("595.img").exists():
    ruta=Path("595.img")
if ruta.suffix.lower()==".mhd":
    datos=dict(line.split("=",1) for line in ruta.read_text().splitlines() if "=" in line)
    datos={k.strip():v.strip() for k,v in datos.items()}
    ruta=ruta.parent/datos["ElementDataFile"]
if ruta.stat().st_size!=30274560:
    raise ValueError("Se requiere el volumen original del estudio 595, de 144 x 144 x 365 vóxeles float32.")
a=np.memmap(ruta,dtype="<f4",mode="r",shape=(365,144,144))
paso=0.5
s=np.array([34.,40.5,47.])
cortes=np.rint(s/paso).astype(int)
x=np.arange(46,96)
z=np.arange(62,118)
y=np.arange(65,85)
v=a[np.ix_(z,y,x)].transpose(0,2,1)
centro=(x>=65)&(x<=79)
filas=np.searchsorted(z,cortes)
def medir(umbral=-500,d=0):
    k=(v>umbral).argmax(2)
    if np.any(k==0):
        raise ValueError("Verificar que se haya elegido el estudio 595.")
    i,j=np.indices(k.shape)
    u=v[i,j,k-1]
    b=y[k-1]+(umbral-u)/(v[i,j,k]-u)
    refs=(abs(x-50-d)<=2)|(abs(x-92+d)<=2)
    m,c=np.polyfit(x[refs],b[:,refs].T,1)
    base=m[:,None]*x+c[:,None]
    return (base-b)*paso,b,base
h,b,base=medir()
w=h[filas][:,centro]
med=np.median(w,axis=1)
prom=med.mean()
pruebas=[np.median(medir(t,d)[0][filas][:,centro],axis=1).mean() for t in (-650,-500,-350) for d in (-2,0,2)]
def fmt(n,d=2):
    return f"{n:.{d}f}".replace(".",",")
def exportar(nombre,contenido):
    with open(nombre+".csv","w",encoding="utf-8-sig",newline="") as f:
        csv.writer(f,delimiter=";").writerows(contenido)
res=[["Resultado","S_mm","k","i_inicial","i_final","Altura_aparente_mm","Estadistico"]]
det=[["S_mm","k","i","j_superficie","j_base","Altura_aparente_mm","Zona_central"]]
for n,r in enumerate(filas):
    res.append(["Corte",fmt(s[n],1),z[r],65,79,fmt(med[n],6),"Mediana de 15 posiciones"])
    for j,xi in enumerate(x):
        det.append([fmt(s[n],1),z[r],xi,fmt(b[r,j],6),fmt(base[r,j],6),fmt(h[r,j],6),int(centro[j])])
res.append(["Promedio","","",65,79,fmt(prom,6),"Media aritmética de las tres medianas"])
exportar("resumen_595",res)
exportar("perfiles_detalle_595",det)
print("Alturas aparentes (mm)",med,"Promedio (mm)",prom)
print("Sensibilidad del promedio (mm)",min(pruebas),max(pruebas))
azul = "#18334c"
verde = "#066c7c"

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Computer Modern Roman", "CMU Serif", "DejaVu Serif"],
    "mathtext.fontset": "cm",
    "font.size": 12,
    "axes.labelsize": 12,
    "axes.titlesize": 13,
    "xtick.labelsize": 11,
    "ytick.labelsize": 11,
    "text.color": "black",
    "axes.labelcolor": "black",
    "xtick.color": "black",
    "ytick.color": "black",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.spines.left": False,
    "axes.spines.bottom": False,
    "pdf.fonttype": 42
})

def corte(ax, n):
    r = filas[n]

    ax.imshow(
        a[z[r]],
        cmap="gray",
        vmin=-1000,
        vmax=300,
        interpolation="nearest"
    )

    ax.set(
        xlim=(30,112),
        ylim=(95,65),
        ylabel=r"Índice $j$ (píxeles)",
        xlabel=r"Índice $i$ (píxeles)"
    )

    ax.plot(x, b[r], color="#ffbd51", lw=1.8)
    ax.plot(x, base[r], color="#50e1e6", lw=1.6, ls="--")

    for l in (48,90):
        ax.axvspan(l-.5, l+4.5, color="#51eee9", alpha=.22)

    ax.text(
        .04,.88,"Superficie",
        color="#ffbd51",
        transform=ax.transAxes,
        va="center",
        fontsize=10
    )

    ax.text(
        .77,.88,"Soporte",
        color="#50e1e6",
        transform=ax.transAxes,
        va="center",
        fontsize=10
    )

def perfil(ax, n):
    ax.axvspan(64.5,79.5,color="#78b9cb",alpha=.24)

    ax.plot(
        x,h[filas[n]],
        ".-",color=verde,ms=4,lw=1.5
    )

    ax.hlines(
        med[n],64.5,79.5,
        color="#9a430c",
        linestyle="--",
        lw=1.5
    )

    ax.set(
        xlim=(30,112),
        ylim=(-.3,2.9),
        ylabel="Altura (mm)",
        xlabel=r"Índice $i$ (píxeles)"
    )

    ax.grid(axis="y",alpha=.18)

    ax.text(
        .98,.89,
        fmt(med[n])+r" $\mathrm{mm}$",
        ha="right",
        transform=ax.transAxes,
        fontsize=12,
        color=verde
    )

fig, axs = plt.subplots(
    3,2,
    figsize=(11,6.8),
    gridspec_kw={"width_ratios":[1,1.1]}
)

for n in range(3):
    corte(axs[n,0],n)
    perfil(axs[n,1],n)

    if n != 2:
        axs[n,0].set_xlabel("")
        axs[n,1].set_xlabel("")

axs[0,0].set_title("Cortes transversales")
axs[0,1].set_title("Perfiles transversales y medianas centrales")

fig.subplots_adjust(
    left=.09,
    right=.97,
    bottom=.10,
    top=.93,
    wspace=.28,
    hspace=.32
)

fig.savefig(
    "comparacion_sin_gel.png",
    dpi=600,
    bbox_inches="tight",
    facecolor="white"
)

fig.savefig(
    "comparacion_sin_gel.pdf",
    bbox_inches="tight",
    facecolor="white"
)

plt.close(fig)
