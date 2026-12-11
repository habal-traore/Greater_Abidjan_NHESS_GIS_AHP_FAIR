"""Build interoperable provisional exposure tables from checked aggregate CSVs.
Use CLI arguments; preserves source record/people units and separate denominators.
"""
import argparse,csv,json,math,hashlib
from pathlib import Path

def build(inputs,output):
 inputs,output=Path(inputs),Path(output);output.mkdir(parents=True,exist_ok=False)
 specs=[('population','population_exposure_candidates_v01.csv','estimated_people','estimated_people','percent_of_population_in_scored_domain'),('building_records','building_exposure_candidates_v01/building_exposure.csv','source_polygon_records','polygon_records','percent_of_scored_records'),('health_records','healthsite_exposure_candidates_v02.csv','source_records','health_source_records','percent_of_scored_records')]
 normalized=[];summary=[];provenance=[]
 for asset,filename,valuefield,unit,percentfield in specs:
  path=inputs/filename;rows=list(csv.DictReader(path.open(encoding='utf-8-sig',newline='')));models=sorted(set(r['candidate'] for r in rows));denominators=[]
  for model in models:
   subset=sorted((r for r in rows if r['candidate']==model),key=lambda r:int(r['index_class']));assert [int(r['index_class']) for r in subset]==[1,2,3,4,5]
   denominator=sum(float(r[valuefield]) for r in subset);denominators.append(denominator);assert denominator>0
   for r in subset:
    c=int(r['index_class']);v=float(r[valuefield]);reported=float(r[percentfield]);assert v>=0 and math.isclose(reported,v/denominator*100,abs_tol=1e-8)
    normalized.append(dict(asset_type=asset,candidate=model,index_class=c,index_lower=(c-1)/5,index_upper=c/5,upper_inclusive=c==5,value=v,unit=unit,denominator=denominator,percent=v/denominator*100,status='provisional_candidate'))
   upper=sum(float(r[valuefield]) for r in subset if int(r['index_class'])>=4);summary.append(dict(asset_type=asset,candidate=model,interval='[0.6,1]',value=upper,unit=unit,denominator=denominator,percent=upper/denominator*100,status='diagnostic_intervals_not_calibrated'))
  assert all(math.isclose(v,denominators[0],rel_tol=1e-11) for v in denominators)
  provenance.append(dict(asset_type=asset,input_filename=filename,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),value_field=valuefield,unit=unit,record_rows=len(rows)))
 assert len(normalized)==75 and len(summary)==15
 for name,rows in [('exposure_classes_long.csv',normalized),('exposure_upper_intervals_summary.csv',summary)]:
  with (output/name).open('w',encoding='utf-8',newline='') as h:w=csv.DictWriter(h,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 metadata=dict(status='Provisional synthesis; no final exposure estimates or FAIR certification',parents=provenance,checks=['All five classes present','Input percentages reproduced','Common denominator across candidate models per asset','75 long-format rows and 15 summary rows'],interpretation=['Diagnostic class intervals are not probabilities','Do not sum counts between assets or hazards','Population counts are native-cell estimates','Asset counts are source records, not semantically deduplicated facilities/buildings','Landslide exposure here excludes unmodelled runout','No damage/loss/capacity inference'],reuse='Source-specific redistribution conditions and final versions remain under review')
 (output/'provenance.json').write_text(json.dumps(metadata,indent=2),encoding='utf-8')
 dictionary={'asset_type':'population/building_records/health_records','candidate':'Identifier of candidate model; weights/scores not final','index_class':'Five fixed diagnostic intervals on index0..1','value':'Quantity in explicitly recorded unit; never add unlike units','unit':'estimated_people, polygon_records or health_source_records','denominator':'Quantity of same asset assigned to provisional scored domain','percent':'100*value/denominator','upper_inclusive':'Only upper boundary1 is included; internal intervals lower-inclusive upper-exclusive','status':'All rows are development candidates'}
 (output/'data_dictionary.json').write_text(json.dumps(dictionary,indent=2),encoding='utf-8');print(json.dumps({'long_rows':len(normalized),'summary_rows':len(summary),'checks_passed':True}),flush=True)

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('inputs');p.add_argument('output');a=p.parse_args();build(a.inputs,a.output)
