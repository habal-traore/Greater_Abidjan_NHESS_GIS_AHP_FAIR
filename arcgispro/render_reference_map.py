"""Render a reference class map with explicit unscored categories and numeric legend."""
import argparse,json
from pathlib import Path

def render(classes,domain,states,style_path,output,phenomenon='landslide'):
 import arcpy,numpy as np,matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 from matplotlib.colors import ListedColormap,BoundaryNorm
 from matplotlib.patches import Patch
 from matplotlib.lines import Line2D
 from matplotlib.ticker import FuncFormatter
 style=json.loads(Path(style_path).read_text(encoding='utf-8'));ref=arcpy.Raster(str(classes));r=arcpy.RasterToNumPyArray(ref,nodata_to_value=255);D=arcpy.RasterToNumPyArray(arcpy.Raster(str(domain)),nodata_to_value=255);s=arcpy.RasterToNumPyArray(arcpy.Raster(str(states)),nodata_to_value=255);assert r.shape==D.shape==s.shape;assert np.array_equal(r!=255,D==1)
 inside=D!=255;bg=np.zeros(r.shape,dtype=np.uint8);bg[inside]=3;bg[inside&(s==2)]=1;bg[inside&np.isin(s,[3,4])]=2
 plt.rcParams.update({'font.family':style['font_family'],'font.size':10,'pdf.fonttype':42});colors=[plt.get_cmap(style['sequential_palette'])(v) for v in style['class_palette_positions']];other=['white','#d7ecf6','#b6c8d0','#bb99bb'];extent=[ref.extent.XMin,ref.extent.XMax,ref.extent.YMin,ref.extent.YMax];sample=5
 fig,ax=plt.subplots(figsize=(180/25.4,150/25.4));ax.imshow(bg[::sample,::sample],extent=extent,origin='upper',cmap=ListedColormap(other),norm=BoundaryNorm(np.arange(5)-.5,4),interpolation='nearest');small=r[::sample,::sample];ax.imshow(np.ma.masked_where(small==255,small),extent=extent,origin='upper',cmap=ListedColormap(colors),norm=BoundaryNorm(np.arange(.5,6),5),interpolation='nearest');ax.contour(inside[::sample,::sample].astype(float),levels=[.5],colors='black',linewidths=.5,extent=extent,origin='upper')
 ax.set_title(f'Greater Abidjan: {phenomenon} susceptibility reference',fontsize=11,pad=11);ax.set_xlabel('Easting (km)');ax.set_ylabel('Northing (km)');ax.tick_params(labelsize=10)
 for axis in [ax.xaxis,ax.yaxis]:axis.set_major_formatter(FuncFormatter(lambda x,pos:f'{x/1000:.0f}'))
 ax.annotate('N',xy=(.94,.92),xytext=(.94,.74),xycoords='axes fraction',ha='center',arrowprops=dict(arrowstyle='->'),fontsize=10);ax.plot([extent[0]+4000,extent[0]+24000],[extent[2]+3500]*2,color='black',lw=2);ax.text(extent[0]+14000,extent[2]+5100,'20 km',ha='center',fontsize=10,bbox=dict(facecolor='white',edgecolor='none'))
 labels=['[0, 0.2)','[0.2, 0.4)','[0.4, 0.6)','[0.6, 0.8)','[0.8, 1]'];handles=[Patch(facecolor=c,edgecolor='black',linewidth=.3,label=l) for c,l in zip(colors,labels)];handles.extend([Patch(facecolor=other[1],edgecolor='black',linewidth=.3,label='Permanent water'),Patch(facecolor=other[2],edgecolor='black',linewidth=.3,label='Other mapped water'),Patch(facecolor=other[3],edgecolor='black',linewidth=.3,label='Data unavailable'),Line2D([0],[0],color='black',lw=1,label='SDUGA boundary')]);fig.legend(handles=handles,loc='lower center',bbox_to_anchor=(.5,.105),ncol=3,fontsize=10,frameon=True,title='Relative index intervals and unscored areas',title_fontsize=10);fig.text(.5,.015,'Reference assumptions; intervals are not calibrated probabilities. No loss estimate.\nWGS 84 / UTM 30N; calculation ≈12.5 m, display ≈62.5 m.\nTerrain and Sentinel-2 derivatives; water: JRC 2020; boundary: SDUGA.'+('\nFlood proximity inputs: HydroRIVERS; © OpenStreetMap contributors.' if phenomenon=='flood' else ''),ha='center',fontsize=8.5);fig.subplots_adjust(left=.1,right=.98,top=.89,bottom=.35)
 output=Path(output);fig.savefig(output/f'{phenomenon}_reference_map.png',dpi=300);fig.savefig(output/f'{phenomenon}_reference_map.pdf');plt.close(fig);print('Reference map rendered with numeric legend and separate unscored areas.',flush=True)

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for arg in ['classes','domain','states','style_path','output']:p.add_argument(arg)
 p.add_argument('--phenomenon',choices=['landslide','flood'],default='landslide')
 a=p.parse_args();render(a.classes,a.domain,a.states,a.style_path,a.output,a.phenomenon)
