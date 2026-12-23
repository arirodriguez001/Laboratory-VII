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
azul="#18334c"
verde="#066c7c"
plt.rcParams.update({"font.size":10,"text.color":azul,"axes.labelcolor":azul,"axes.spines.top":False,"axes.spines.right":False,"axes.spines.left":False,"axes.spines.bottom":False,"xtick.color":azul,"ytick.color":azul})
def corte(ax,n):
    r=filas[n]
    ax.imshow(a[z[r]],cmap="gray",vmin=-1000,vmax=300,interpolation="nearest")
    ax.set(xlim=(30,112),ylim=(95,65),ylabel="Índice j")
    ax.plot(x,b[r],color="#ffbd51",lw=1.8)
    ax.plot(x,base[r],color="#50e1e6",lw=1.6,ls="--")
    for l in (48,90):
        ax.axvspan(l-.5,l+4.5,color="#51eee9",alpha=.22)
    ax.text(0.04,.88,"Superficie",color="#ffbd51",transform=ax.transAxes,va="center",size=9)
    ax.text(.77,.88,"Soporte",color="#50e1e6",transform=ax.transAxes,va="center",size=9)
def perfil(ax,n):
    ax.axvspan(64.5,79.5,color="#78b9cb",alpha=.24)
    ax.plot(x,h[filas[n]],".-",color=verde,ms=5)
    ax.hlines(med[n],64.5,79.5,color="#9a430c",linestyle="--",lw=1.6)
    ax.set(xlim=(30,112),ylim=(-.3,2.9),ylabel="Altura (mm)",xlabel="Índice i")
    ax.grid(axis="y",alpha=.2)
    ax.text(.98,.89,fmt(med[n])+" mm",ha="right",transform=ax.transAxes,weight="bold",color=verde)
def mapa(fig,ax,n):
    im=ax.imshow(h,extent=(45.5,95.5,117.5,61.5),cmap="viridis",interpolation="nearest",vmin=0,vmax=3.5)
    ax.add_patch(Rectangle((64.5,61.5),15,56,edgecolor="white",facecolor="none",lw=.8,ls=":"))
    ax.hlines(cortes[n],46,95,color="white",ls="--",lw=1)
    ax.hlines(cortes[n],64.5,79.5,color="white",lw=3)
    ax.set(xlabel="Índice i",ylabel="Índice k")
    fig.colorbar(im,ax=ax,orientation="horizontal",fraction=.07,pad=.16,label="Altura aparente (mm)")
def pie(fig):
    fig.text(.07,.044,"La altura aparente puede incluir cinta o aire bajo el tejido. Vóxeles de 0,5 mm. Índices desde cero.",size=10)
for n,k in enumerate(cortes):
    fig=plt.figure(figsize=(10,6.4))
    fig.text(.07,.93,f"Estudio 595   /   S = {fmt(s[n],1)} mm    ·    k = {k}",size=18,weight="bold")
    fig.text(.07,.87,"Altura sobre el soporte estimado. La franja central abarca los índices i = 65 a 79.",size=11)
    ax=fig.add_axes([.07,.485,.52,.30])
    corte(ax,n)
    ax.set_title("A   Corte transversal",loc="left",weight="bold")
    ax=fig.add_axes([.07,.165,.52,.185])
    perfil(ax,n)
    ax.set_title("B   Perfil y mediana central",loc="left",weight="bold")
    ax=fig.add_axes([.665,.15,.29,.62])
    mapa(fig,ax,n)
    ax.set_title("C   Ubicación del corte",loc="left",weight="bold")
    pie(fig)
    fig.savefig(f"perfil_595_k{k}.png",dpi=220)
    plt.close(fig)
fig=plt.figure(figsize=(11,8.6))
fig.text(.07,.94,"Estudio 595   /   Altura aparente del pouch",size=19,weight="bold")
fig.text(.07,.895,"La línea naranja sigue la superficie. La celeste estima el soporte a partir de las dos franjas laterales.",size=11)
for n,k in enumerate(cortes):
    top=.817-.218*n
    ax=fig.add_axes([.07,top-.15,.395,.15])
    corte(ax,n)
    ax.set_title(f"S = {fmt(s[n],1)} mm    ·    k = {k}",loc="left",weight="bold",size=11)
    ax=fig.add_axes([.55,top-.15,.39,.15])
    perfil(ax,n)
    ax.set_xlabel("")
    if n==0: ax.set_title("Perfil transversal y mediana central",loc="left",weight="bold",size=11)
fig.text(.07,.152,"Promedio de las tres medianas     "+fmt(prom)+" mm",weight="bold",color=verde,size=16)
fig.text(.07,.101,"En cada corte se tomó la mediana de 15 alturas en la banda sombreada (i = 65 a 79). El eje horizontal indica i.",size=10)
pie(fig)
fig.savefig("comparacion_595.png",dpi=220)
