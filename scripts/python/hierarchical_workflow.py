"""Publication workflow: hierarchical levels, separate phenomena and evaluation.

Pure vector drawing; no GIS inputs or model changes. Matplotlib only.
"""
from pathlib import Path
import argparse
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch,FancyArrowPatch

def draw(output):
 out=Path(output);out.mkdir(parents=True,exist_ok=True)
 plt.rcParams.update({'font.family':'DejaVu Sans','pdf.fonttype':42,'ps.fonttype':42})
 fig,ax=plt.subplots(figsize=(7.1,7.0));fig.subplots_adjust(left=.01,right=.99,top=.985,bottom=.045);ax.set(xlim=(0,100),ylim=(-1,101));ax.axis('off')
 ink='#263442';blue='#245B80';amber='#8B631B';green='#246754'
 def box(x,y,w,h,text,fill='white',edge=ink,size=8.3,bold=False):
  ax.add_patch(FancyBboxPatch((x-w/2,y-h/2),w,h,boxstyle='round,pad=.25,rounding_size=.7',fc=fill,ec=edge,lw=.85,zorder=3))
  ax.text(x,y,text,ha='center',va='center',fontsize=size,color=ink,fontweight='bold' if bold else 'normal',zorder=4,linespacing=1.18)
 def arrow(points,color=ink):
  for p,q in zip(points[:-2],points[1:-1]):ax.plot([p[0],q[0]],[p[1],q[1]],color=color,lw=.9,zorder=2)
  ax.add_patch(FancyArrowPatch(points[-2],points[-1],arrowstyle='-|>',mutation_scale=9,color=color,lw=.9,zorder=2))
 def band(bottom,top,label,number,color,fill):
  ax.add_patch(FancyBboxPatch((.8,bottom),98.4,top-bottom,boxstyle='round,pad=.25,rounding_size=1.4',fc='white',ec=color,lw=.85,linestyle=(0,(3,2)),zorder=0))
  ax.add_patch(FancyBboxPatch((1.6,bottom+.8),16,top-bottom-1.6,boxstyle='round,pad=.15,rounding_size=1',fc=fill,ec='none',zorder=1))
  ax.text(9.6,(top+bottom)/2+1.4,label,ha='center',va='center',fontsize=8.5,fontweight='bold',color=ink,linespacing=1.2)
  ax.text(9.6,(top+bottom)/2-2.7,'LEVEL '+str(number),ha='center',va='center',fontsize=7.1,color=color)
 band(89,100,'Objective',0,blue,'#eaf1f6')
 band(76,88,'Components',1,blue,'#eaf1f6')
 band(40,75,'Indicators',2,blue,'#eaf1f6')
 band(21,39,'Processing\n& outputs',3,amber,'#fbf2df')
 band(0,20,'Observations\n& evaluation',4,green,'#eaf3ef')
 box(59,94.5,76,7,'Flood and landslide susceptibility\nand potential exposure',fill='#f1f5f8',edge=blue,size=10,bold=True)
 box(45.5,82,48,6.6,'Environmental susceptibility',fill='#eaf1f6',edge=blue,size=9,bold=True)
 box(85.5,82,25,6.6,'Potential exposure',fill='#fbf2df',edge=amber,size=9,bold=True)
 arrow([(59,90.75),(59,87),(45.5,87),(45.5,85.3)],blue)
 arrow([(59,87),(85.5,87),(85.5,85.3)],amber)
 # Framed columns group the criteria without dense crossing connectors.
 for x,w,c,fc in [(33.5,25,blue,'#f5f8fa'),(59.5,23,blue,'#f5f8fa'),(85.5,25,amber,'#fdfaf4')]:
  ax.add_patch(FancyBboxPatch((x-w/2,41),w,32,boxstyle='round,pad=.2,rounding_size=1',fc=fc,ec=c,lw=.65,zorder=1))
 for x,w,t,c,fc in [(33.5,24,'Flood',blue,'#eaf1f6'),(59.5,22,'Landslide',blue,'#eaf1f6'),(85.5,24,'Population & assets',amber,'#fbf2df')]:box(x,69.5,w,4.7,t,fc,c,8.5,True)
 arrow([(45.5,78.7),(45.5,74.5),(33.5,74.5),(33.5,71.85)],blue)
 arrow([(45.5,74.5),(59.5,74.5),(59.5,71.85)],blue)
 arrow([(85.5,78.7),(85.5,71.85)],amber)
 for y,t in zip([64,59,54,49,44],['Topographic wetness\nindex (TWI)','Slope','Land cover','Distance to rivers','Distance to roads']):box(33.5,y,22.2,4.1,t,size=8)
 for y,t in zip([64,59,54],['Slope','Topographic wetness\nindex (TWI)','Land cover']):box(59.5,y,20.2,4.1,t,size=8)
 ax.text(59.5,46,'ASF-derived terrain\nCommon terrestrial\ndomain',ha='center',va='center',fontsize=7.7,color=ink,linespacing=1.3)
 for y,t in zip([64,59,54],['Population estimates','Building polygons','Health-site records']):box(85.5,y,22.2,4.1,t,size=8)
 box(85.5,46,22.2,7.6,'Check spatial support,\nsource dates and\nrecord completeness',fill='#fbf2df',edge=amber,size=7.9)
 arrow([(33.5,40.8),(33.5,37.5)],blue);arrow([(59.5,40.8),(59.5,37.5)],blue)
 box(46.5,34,49,7,'Author pairwise judgements → weights (CR)\nCriterion scores → weighted aggregation',fill='#f1f5f8',edge=blue,size=8.5)
 box(46.5,25.5,49,6,'Separate flood and landslide indices\nLocal comparisons • sensitivity checks',fill='#eaf1f6',edge=blue,size=8.3,bold=True)
 arrow([(46.5,30.5),(46.5,28.5)],blue)
 box(85.5,29.8,25,14.4,'Overlay each index\nwith population\nand asset records\n\nPotential exposure\nSeparate phenomena',fill='#fbf2df',edge=amber,size=8.2)
 arrow([(85.5,40.8),(85.5,37)],amber);arrow([(71,25.5),(73,25.5)],amber)
 box(37.8,14.2,34.4,8,'CATNAT • EM-DAT • crowdsourcing\nAudit source, hazard, dates/sites\nContext / exploratory subset',fill='#f1f7f4',edge=green,size=7.8)
 box(37.8,4.8,34.4,7,'Field-survey damage sites\nHeld out from AHP adjustment',fill='#f1f7f4',edge=green,size=8.2)
 box(80.4,9,35,14.5,'Presence–area evaluation\nSurvey / documentary results\nreported separately\n\nDamage locations;\nno verified absences',fill='#eaf3ef',edge=green,size=8.2)
 arrow([(55,14.2),(62.9,14.2)],green);arrow([(55,4.8),(62.9,4.8)],green)
 arrow([(46.5,22.5),(46.5,20.5),(80.4,20.5),(80.4,16.25)],blue)
 fig.text(.5,.008,'Observations do not adjust AHP weights or scores. Damage sites do not identify landslide rupture initiation.',ha='center',fontsize=7.3,color=ink)
 for ext in ['pdf','svg','png']:fig.savefig(out/f'revised_workflow.{ext}',dpi=300)
 plt.close(fig)
 return out/'revised_workflow.pdf'
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True);a=p.parse_args();print(draw(a.output))
