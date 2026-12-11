"""Recalculate adopted AHP weights offline; no source GIS inputs required."""
import json,argparse,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def calculate(config):
    a=config['matrix'];n=len(a)
    if any(len(r)!=n for r in a) or any(v<=0 or not math.isfinite(v) for r in a for v in r):raise ValueError('Positive square matrix required')
    if max(abs(a[i][j]*a[j][i]-1) for i in range(n) for j in range(n))>1e-12:raise ValueError('Reciprocal matrix required')
    w=[1/n]*n
    for iteration in range(1000):
        z=[sum(a[i][j]*w[j] for j in range(n)) for i in range(n)];total=sum(z);z=[v/total for v in z]
        if max(abs(x-y) for x,y in zip(z,w))<1e-15:w=z;break
        w=z
    expected=config['weights'];error=max(abs(x-y) for x,y in zip(w,expected))
    if error>1e-12:raise AssertionError('Adopted weights not reproduced')
    lam=sum(sum(a[i][j]*w[j] for j in range(n))/w[i] for i in range(n))/n
    ri={3:0.58,5:1.12}[n];cr=((lam-n)/(n-1))/ri
    return {'weights':w,'max_error_to_adopted':error,'CR':cr,'internally_consistent':cr<0.10,'predictive_validation':False}
def run():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True);a=p.parse_args();out=Path(a.output);out.mkdir(parents=True,exist_ok=False)
    results={name:calculate(json.loads((ROOT/'config/final'/file).read_text(encoding='utf-8'))) for name,file in [('flood','flood_scoring.json'),('landslide','landslide_weights.json')]}
    (out/'adopted_matrix_check.json').write_text(json.dumps(results,indent=2));print(json.dumps(results,indent=2))
if __name__=='__main__':run()
