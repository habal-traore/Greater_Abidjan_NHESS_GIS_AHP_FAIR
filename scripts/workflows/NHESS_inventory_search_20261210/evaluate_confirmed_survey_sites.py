from nhess_runtime import workspace_dir, local_path
"""Presence-area evaluation of author-confirmed damage sites, held out from tuning."""
from pathlib import Path
import csv,json,hashlib
import numpy as np
from osgeo import gdal
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
R=workspace_dir('NHESS_inventory_search_20261210_PRIVATE');BASE=R.parent;OUT=R/'survey_damage_site_evaluation';OUT.mkdir(exist_ok=True)
confirm=json.loads((R/'author_survey_damage_confirmation_20261210.json').read_text(encoding='utf-8'))
assert all(confirm['gps_matches_reported_damage_site'].values()) and not confirm['survey_used_to_adjust_ahp_weights_or_scores']
data=list(csv.DictReader((R/'survey_susceptibility_crossing/sampled_responses_PRIVATE.csv').open(encoding='utf-8-sig')))
prior=json.loads((R/'survey_susceptibility_crossing/provenance.json').read_text(encoding='utf-8'))
gdal.UseExceptions()
domainpath=BASE/'NHESS_domain_check/primary_domain/primary_terrestrial_domain.tif';d=gdal.Open(str(domainpath));a=d.ReadAsArray();mask=(a>0)&(a!=d.GetRasterBand(1).GetNoDataValue());assert int(mask.sum())==22496001
results=[];curves={};ranks=[]
for hazard in ['flood','landslide']:
    p=next(x for x in prior['rasters'] if x['path'].endswith(f'{hazard}_reference_index.tif'));fp=Path(p['path']);assert hashlib.sha256(fp.read_bytes()).hexdigest()==p['sha256']
    ds=gdal.Open(str(fp));assert ds.GetGeoTransform()==d.GetGeoTransform() and ds.GetProjection()==d.GetProjection()
    image=ds.ReadAsArray();background=image[mask];assert np.isfinite(background).all() and (background>=0).all() and (background<=1).all()
    values,counts=np.unique(background,return_counts=True);N=int(counts.sum());descending=values[::-1];x=np.r_[0,np.cumsum(counts[::-1])/N]
    for group in (['flood_all','flood_recall_year','flood_undated'] if hazard=='flood' else ['landslide_all']):
        observations=[r for r in data if r['group']==group]
        for unit in ['respondents','unique_coordinates','unique_cells']:
            if unit=='respondents':chosen=observations
            else:
                keys=['longitude_PRIVATE','latitude_PRIVATE'] if unit=='unique_coordinates' else ['raster_row_PRIVATE','raster_column_PRIVATE']
                chosen=list({tuple(r[k] for k in keys):r for r in observations}.values())
            scores=np.array([float(r['score']) for r in chosen]);n=len(scores)
            # Exact ties: area enters the curve at the same inclusive threshold as sites.
            y=np.r_[0,[(scores>=t).sum()/n for t in descending]]
            area=float(np.trapezoid(y,x))
            cumulative=np.cumsum(counts);idx=np.searchsorted(values,scores);assert np.array_equal(values[idx],scores)
            site_ranks=1-((N-cumulative[idx])+counts[idx]/2)/N
            assert abs(area-float(site_ranks.mean()))<1e-12
            result={'group':group,'hazard':hazard,'unit':unit,'n':n,'presence_area_integral':area,'background_cells':N,'held_out_from_weight_score_tuning':True,'statistically_independent_events_established':False,'target':'damage-site presence, not initiation' if hazard=='landslide' else 'author-confirmed flood damage-site presence'}
            results.append(result)
            if unit=='unique_cells':
                curves[group]=(x.copy(),y.copy())
                with (OUT/f'{group}_presence_area_curve.csv').open('w',encoding='utf-8',newline='') as f:w=csv.writer(f);w.writerow(['fraction_terrestrial_area_at_or_above','fraction_damage_site_cells_at_or_above']);w.writerows(zip(x,y))
                for row,rank in zip(chosen,site_ranks):ranks.append({'group':group,'audit_id_PRIVATE':row['audit_id_PRIVATE'],'midrank':float(rank)})
    del image,background
for name,rows in [('evaluation_summary.csv',results),('site_ranks_PRIVATE.csv',ranks)]:
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
plt.rcParams.update({'font.size':12,'pdf.fonttype':42})
fig,axes=plt.subplots(2,1,figsize=(9,9),layout='constrained')
for ax,hazard in zip(axes,['flood','landslide']):
    specs=[('flood_all','All flood damage sites','#0072B2','-'),('flood_recall_year','Compatible recalled flood year','#D55E00','--'),('flood_undated','No recalled flood date','#009E73',':')] if hazard=='flood' else [('landslide_all','Landslide damage sites','#0072B2','-')]
    for group,label,col,ls in specs:
        x,y=curves[group];r=next(r for r in results if r['group']==group and r['unit']=='unique_cells')
        ax.plot(x,y,color=col,ls=ls,lw=2,label=f"{label}\nn={r['n']}, integral={r['presence_area_integral']:.3f}")
    ax.plot([0,1],[0,1],color='.5',ls='--',lw=1,label='Area-proportional reference')
    ax.set(xlim=(0,1),ylim=(0,1),xlabel='Fraction of terrestrial area at or above threshold',ylabel='Fraction of damage-site cells\nat or above threshold',title='(a) Flood susceptibility' if hazard=='flood' else '(b) Landslide susceptibility');ax.grid(alpha=.2);ax.legend(loc='lower right',fontsize=11)
fig.suptitle('Survey damage sites held out from AHP weight/score tuning\nAuthor-confirmed locations; presence–area evaluation',fontsize=12)
fig.savefig(OUT/'survey_damage_presence_area.png',dpi=220);fig.savefig(OUT/'survey_damage_presence_area.pdf');plt.close(fig)
report={'date':'2026-12-10','confirmation':confirm,'spatial_unit':'each distinct raster cell weight 1; cells are not established independent events','results':results,'domain_cells':22496001,'model_unchanged':True,'membership_unchanged_from_screened_survey':True,'background_verified_absences':False,'presence_absence_ROC':False,'confidence_intervals_computed':False,'final_reviewer_request_fully_resolved':False,'limitations':['Survey targeting of affected sites and reporting/recall biases; no representative probability sample.','Damage-site presence is different from landslide rupture initiation.','Event dates and shared-event/spatial dependence unresolved; distinct cells not independent events.','Author-confirmed field protocol, not an external audit of each site.','Held out from weight/score adjustment; no claim that all aspects of model development were externally independent.'],'input_sha256':{str(p.name):hashlib.sha256(p.read_bytes()).hexdigest() for p in [R/'author_survey_damage_confirmation_20261210.json',R/'survey_susceptibility_crossing/sampled_responses_PRIVATE.csv',domainpath]},'index_sha256':{x['path']:x['sha256'] for x in prior['rasters'] if x['path'].endswith('_index.tif')}}
(OUT/'provenance.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps([r for r in results if r['unit']=='unique_cells'],ensure_ascii=False,indent=2))
