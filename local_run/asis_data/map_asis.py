import geopandas as gpd, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
D="../data/"  # путь к папке data набора
B=gpd.read_file(D+"site1_blocks.geojson").to_crs(32636)
U=B.unary_union
def load(n): 
    g=gpd.read_file(D+n).to_crs(32636); g=g[~g.geometry.is_empty]; return g
bl=load("raw_buildings.geojson"); gr=load("raw_green.geojson"); hw=load("raw_highways.geojson"); pk=load("raw_parking.geojson"); sv=load("raw_services.geojson")
bl["lv"]=pd.to_numeric(bl["building:levels"],errors="coerce")
bl=bl[bl.representative_point().within(U)]
hw=hw[hw.geometry.intersects(U)]; hw=gpd.clip(hw,B); hw=hw[hw.geometry.type.isin(["LineString","MultiLineString"])]
gr=gpd.clip(gr[gr.geometry.type.isin(["Polygon","MultiPolygon"])],B)
pk=pk[pk.geometry.type.isin(["Polygon","MultiPolygon"])]; pk=pk[pk.representative_point().within(U)]
pk=pk[(pk.get("amenity")=="parking")]
sv=sv[sv.representative_point().within(U)]

fig,ax=plt.subplots(figsize=(13,8.2)); ax.set_facecolor("white")
gr[gr.geometry.area>1].plot(ax=ax,color="#cfe6bd",linewidth=0,zorder=1)
B.boundary.plot(ax=ax,color="#222",linewidth=1.6,linestyle="--",zorder=9)
roads=hw[hw.highway.isin(["service","residential","unclassified","tertiary","secondary","primary","living_street"])]
paths=hw[hw.highway.isin(["footway","path","pedestrian","steps","cycleway"])]
paths.plot(ax=ax,color="#9a9a9a",linewidth=0.6,zorder=2)
roads.plot(ax=ax,color="#707070",linewidth=1.8,zorder=3)
pk.plot(ax=ax,color="#9db8e8",edgecolor="#5a7fc0",linewidth=0.5,zorder=4)
def cat(r):
    t=r.building
    if t=="apartments":
        if pd.isna(r.lv): return "Жилой дом, этажность в OSM не указана"
        return "Жилой дом, 10 этажей и выше" if r.lv>=9 else "Жилой дом, до 5 этажей"
    if t=="dormitory": return "Общежитие"
    if t in ("school","kindergarten","college"): return "Школа, детский сад"
    if t in ("garage","garages"): return "Гаражи"
    return "Прочие здания"
bl["cat"]=bl.apply(cat,axis=1)
col={"Жилой дом, до 5 этажей":"#f2b27a","Жилой дом, 10 этажей и выше":"#c8571a","Жилой дом, этажность в OSM не указана":"#ffffff","Общежитие":"#e9d36a","Школа, детский сад":"#9b6bb5","Гаражи":"#b5b5b5","Прочие здания":"#dddddd"}
for c,g in bl.groupby("cat"):
    g.plot(ax=ax,facecolor=col[c],edgecolor="#333",linewidth=0.5,hatch="///" if "не указана" in c else None,zorder=5)
for _,r in bl[bl.cat=="Жилой дом, этажность в OSM не указана"].iterrows():
    p=r.geometry.representative_point(); ax.annotate(r["addr:housenumber"] or "", (p.x,p.y),ha="center",va="center",fontsize=8,zorder=7,bbox=dict(fc="white",ec="none",alpha=.8,pad=1))
for blk,r in B.iterrows():
    p=r.geometry.representative_point()
ax.set_aspect("equal"); ax.set_axis_off()
xmin,ymin,xmax,ymax=B.total_bounds; pad=40; ax.set_xlim(xmin-pad,xmax+pad); ax.set_ylim(ymin-pad,ymax+pad+60)
for _,r in B.iterrows():
    x0_,y0_,x1_,y1_=r.geometry.bounds
    ax.annotate(f"Квартал {r.block_id}, {r.area_ha:.2f} га",((x0_+x1_)/2,y1_+12),fontsize=12,fontweight="bold",ha="center",va="bottom",zorder=10)
hand=[Patch(fc=col[k],ec="#333",hatch="///" if "не указана" in k else None,label=k) for k in col]
hand+= [Patch(fc="#9db8e8",ec="#5a7fc0",label="Парковки (OSM)"),Patch(fc="#cfe6bd",label="Озеленённые территории (OSM)"),
        Line2D([0],[0],color="#707070",lw=2,label="Проезды и улицы"),Line2D([0],[0],color="#9a9a9a",lw=1,label="Дорожки"),
        Line2D([0],[0],color="#222",lw=1.6,ls="--",label="Граница участка (по осям улиц)")]
ax.legend(handles=hand,loc="upper center",bbox_to_anchor=(0.5,-0.01),ncol=3,fontsize=9,frameon=False)
x0,y0=xmin+10,ymax+75; ax.plot([x0,x0+200],[y0,y0],color="k",lw=3,zorder=11,clip_on=False); ax.text(x0+100,y0+8,"200 м",ha="center",va="bottom",fontsize=9,clip_on=False)
ax.annotate("С",xy=(xmax-20,ymax+95),xytext=(xmax-20,ymax+40),ha="center",va="top",fontsize=12,fontweight="bold",arrowprops=dict(arrowstyle="-|>",color="k"),annotation_clip=False)
ax.set_title("Участок 1 (кварталы B015 и B019): существующее положение",fontsize=14,pad=10)
ax.text(0.5,-0.22,"Источник: OpenStreetMap (выгрузка от 18.10.2026); оформление автора. Этажность и типы зданий — по тегам OSM, возможны неточности.",ha="center",fontsize=8,color="#444",transform=ax.transAxes)
fig.savefig("Участок1_как_есть.png",dpi=200,bbox_inches="tight",facecolor="white")
print(bl.cat.value_counts().to_dict(), len(pk), len(roads), len(paths))
