from nhess_runtime import workspace_dir, local_path
from pathlib import Path
import json,csv,hashlib,itertools
R=workspace_dir('NHESS_AHP_justification_20261210');B=R.parent
inputs={'flood':B/'NHESS_flood_reference/flood_reference_scoring.json','landslide':B/'NHESS_reproducibility_check/repository/config/final/landslide_weights.json'}
mechanisms={'TWI':'Topographic potential for wetness/convergence through contributing area and slope; not observed saturation or drainage capacity.','Slope':'Local gradient: lower-gradient accumulation hypothesis for floods; geometric slope-failure predisposition for landslides.','Land cover':'Hypotheses about sealing, vegetation and human surface/slope modification; source classification and mechanisms are uncertain.','River distance':'Proximity to selected mapped channels, not a hydraulic connection or lagoon-shoreline distance.','Road distance':'Exploratory proximity proxy for anthropogenic surface/drainage modification; not observed obstruction or road density.'}
rows=[];report={'date':'2026-12-10','purpose':'Explain adopted hypotheses without new elicitation or calibration','new_judgements_elicited':False,'matrices_changed':False,'empirical_pairwise_calibration':False,'sources':{},'models':{}}
for phenomenon,path in inputs.items():
 c=json.loads(path.read_text(encoding='utf-8'));names=c.get('criteria_order',c.get('criteria'));A=c['matrix'];weights=c['weights'];n=len(A);assert all(abs(A[i][j]*A[j][i]-1)<1e-12 for i in range(n) for j in range(n));w=[1/n]*n
 for step in range(1000):
  new=[sum(A[i][j]*w[j] for j in range(n)) for i in range(n)];total=sum(new);new=[x/total for x in new]
  if max(abs(x-y) for x,y in zip(new,w))<1e-15:w=new;break
  w=new
 assert max(abs(x-y) for x,y in zip(w,weights))<1e-12
 terrain=sum(x for name,x in zip(names,w) if name in ['TWI','Slope']);report['models'][phenomenon]={'criteria':names,'matrix':A,'weights':w,'combined_terrain_weight_percent':100*terrain,'eigenvector_agreement_max_absolute':max(abs(x-y) for x,y in zip(w,weights)),'judgement_interpretation':'Qualitative interpretation of the adopted matrix, not a recovered dated interview or an independently observed importance ratio.'};report['sources'][phenomenon]={'path':str(path),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
 for i,j in itertools.combinations(range(n),2):
  ni,nj=names[i],names[j];value=A[i][j]
  interpretation=('Equal direct judgement; eigenvector weights still depend on all other comparisons.' if value==1 else f'Author-adopted relative preference {value:g}; exact intensity not calibrated from observations or uniquely determined by cited literature.')
  rows.append({'phenomenon':phenomenon,'criterion_i':ni,'criterion_j':nj,'a_ij':value,'interpretation':interpretation,'mechanism_i':mechanisms[ni],'mechanism_j':mechanisms[nj],'evidence_status':'Existing author-adopted hypothesis; physical rationale does not establish exact numerical ratio'})
with (R/'pairwise_judgement_traceability.csv').open('w',encoding='utf-8',newline='') as f:w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
with (B/'NHESS_reference_sensitivity/reference_sensitivity.csv').open(encoding='utf-8',newline='') as f:tests=list(csv.DictReader(f))
report['criterion_omissions']=[{k:x[k] for k in ['phenomenon','scenario','class_changed_percent','upper_intervals_area_km2']} for x in tests if x['scenario'] in ['without_twi','without_slope']]
report['literature']=[{'DOI':'10.5194/hess-10-101-2006','supports':'TWI formula, dependence on slope and method/site-specific performance; does not determine AHP ratios'},{'DOI':'10.5194/nhess-23-1059-2023','supports':'Geometric and hydrological predisposition and limits of topographic wetness; not direct evidence for Abidjan weights'},{'DOI':'10.1186/s40677-016-0044-y','supports':'Local precedent for terrain/land-cover flood assessment; does not establish current criteria, scores or weights'}]
report['limits']=['Physical-role distinction does not establish statistical or preferential independence.','For floods, low-slope and high-TWI scores reinforce a shared low-gradient component.','For landslides, increasing slope score and the TWI slope term oppose each other; ordinal weighted scores do not cancel algebraically.','Omission tests renormalise remaining weights, so differences are not isolated causal effects or predictive proof.','Flood and landslide combined terrain weights quantify numerical dominance, not percentages of explained hazard.']
(R/'AHP_rationale_audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report['models'],indent=2));print('Traceable pairwise judgements:',len(rows))
