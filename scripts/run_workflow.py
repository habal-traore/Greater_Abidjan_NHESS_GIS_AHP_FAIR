"""Inspect a workflow by default; execute only with --execute and private config."""
from pathlib import Path
import argparse,json,os,runpy,sys
ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('workflow');p.add_argument('--config');p.add_argument('--execute',action='store_true');a=p.parse_args()
    rows=json.loads((ROOT/'metadata/workflow_registry.json').read_text(encoding='utf-8'));job=next((x for x in rows if x['id']==a.workflow),None)
    if not job:raise SystemExit('Unknown workflow; inspect metadata/workflow_registry.json')
    print(json.dumps(job,indent=2))
    if not a.execute:return
    if not a.config:raise SystemExit('--config is required for execution')
    os.environ['NHESS_WORKSPACE_CONFIG']=str(Path(a.config).resolve())
    from nhess_runtime import workspace_root
    workspace_root()
    script=ROOT/job['script'];sys.path.insert(0,str(ROOT/'scripts'));sys.path.insert(0,str(script.parent));sys.argv=[str(script)]
    runpy.run_path(str(script),run_name='__main__')
if __name__=='__main__':main()
