"""Replay two public-input validation audits with Python's standard library.
Run from the prepared repository:
  python scripts/python/replay_public_validation.py --output NEW_DIRECTORY
The output directory must not exist. Source files are never overwritten.
"""
from pathlib import Path
import argparse,json,subprocess,sys,tempfile,hashlib

def run(root,output):
 root=Path(root).resolve();output=Path(output).resolve()
 jobs=[('usage','consolidate_evaluation_status.py','results/tables/evaluation_usage_v04',{'registry':'results/tables/observation_dependency_registry_v02/observation_support_registry.csv','hazard_decisions':'metadata/crowd_hazard_decisions.json','episode_decisions':'metadata/episode_review_decisions.json','bagnon_support':'metadata/author_bagnon_spatial_support.json','author_point_reviews':'metadata/author_point_review_decisions.json'}),('catnat_support','audit_catnat_baseline_support.py','results/tables/catnat_baseline_support',{'historical_registry':'results/tables/observation_dependency_registry/observation_support_registry.csv','decisions':'metadata/catnat_baseline_review_decisions.json','receipts':'metadata/catnat_corroboration_receipts.json'})]
 for name,script,expected,inputs in jobs:
  for rel in ['scripts/python/'+script,expected]+list(inputs.values()):
   if not (root/rel).exists():raise FileNotFoundError('Required public package input missing: '+rel)
 output.mkdir(parents=True,exist_ok=False);results=[]
 with tempfile.TemporaryDirectory(prefix='nhess-replay-') as temporary:
  for name,script,expected,inputs in jobs:
   cfg={key:str(root/rel) for key,rel in inputs.items()};cfg['public_output']=str(output/name);config=Path(temporary)/(name+'.local.json');config.write_text(json.dumps(cfg,indent=2),encoding='utf-8')
   if name=='usage':cfg['review_date']='2026-12-07';config.write_text(json.dumps(cfg,indent=2),encoding='utf-8')
   completed=subprocess.run([sys.executable,str(root/'scripts/python'/script),str(config)],cwd=temporary,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=120)
   entry={'case':name,'exit_code':completed.returncode,'uses_private_input':False,'comparisons':[],'script_sha256':hashlib.sha256((root/'scripts/python'/script).read_bytes()).hexdigest()}
   if completed.returncode:
    (output/(name+'_failure.log')).write_text(completed.stdout+'\n'+completed.stderr,encoding='utf-8')
   else:
    for reference in sorted((root/expected).iterdir()):
     if reference.suffix not in ['.csv','.json']:continue
     actual=output/name/reference.name
     equal=json.loads(reference.read_text(encoding='utf-8'))==json.loads(actual.read_text(encoding='utf-8')) if reference.suffix=='.json' else reference.read_bytes()==actual.read_bytes()
     entry['comparisons'].append({'file':reference.name,'equal':equal})
   entry['passed']=entry['exit_code']==0 and bool(entry['comparisons']) and all(c['equal'] for c in entry['comparisons']);results.append(entry)
 report={'cases':results,'all_passed':all(r['passed'] for r in results),'uses_private_inputs':False,'uses_network':False,'scope':'Two exported audit scripts and their prepared public inputs only. No scientific validation, clean-machine installation, full GIS workflow or FAIR certification is established.'}
 (output/'public_replay_report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report,indent=2));return report

if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',required=True,help='New output directory; must not already exist.');args=parser.parse_args()
 report=run(Path(__file__).resolve().parents[2],args.output);sys.exit(0 if report['all_passed'] else 1)
