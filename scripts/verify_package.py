"""Offline file-boundary, syntax, notebook and manifest audit; no network or private input."""
from pathlib import Path
import json,csv,ast,re,hashlib,sys
from release_boundary import text_issues,PROHIBITED_SUFFIXES
ROOT=Path(__file__).resolve().parents[1]
def audit():
    errors=[];manifest=[];scripts=notebooks=cleared=0
    skip={'metadata/MANIFEST_SHA256.json','metadata/package_checks.json','metadata/package_checks.json'}
    for p in sorted(ROOT.rglob('*')):
        if not p.is_file():continue
        rel=p.relative_to(ROOT).as_posix()
        if any(x in p.relative_to(ROOT).parts for x in ['.git','__pycache__','.ipynb_checkpoints']) or rel.startswith('results/local_runs/') or p.suffix=='.pyc' or rel in skip:continue
        if p.suffix.lower() in PROHIBITED_SUFFIXES:errors.append(rel+': prohibited raw/binary payload')
        if 'PRIVATE' in p.name or p.name.endswith('.local.json') or p.name=='.env':errors.append(rel+': private/local file')
        if rel.startswith('data/') and p.name!='README.txt':errors.append(rel+': raw or generated data bundled')
        try:text=p.read_text(encoding='utf-8-sig')
        except UnicodeDecodeError:errors.append(rel+': binary not allowed');continue
        boundary_text=text
        if p.suffix in ['.json','.ipynb']:
            try:
                decoded=json.loads(text)
                def strings(obj):
                    if isinstance(obj,str):yield obj
                    elif isinstance(obj,list):
                        for item in obj:yield from strings(item)
                    elif isinstance(obj,dict):
                        for k,v in obj.items():yield k;yield from strings(v)
                boundary_text='\n'.join(strings(decoded))
            except json.JSONDecodeError:pass
        errors.extend(rel+': '+issue for issue in text_issues(boundary_text))
        if p.suffix=='.py':
            try:ast.parse(text);scripts+=1
            except SyntaxError as e:errors.append(rel+': '+str(e))
        if p.suffix in ['.json','.ipynb']:
            try:obj=json.loads(text)
            except Exception as e:errors.append(rel+': '+str(e));continue
            if p.suffix=='.ipynb':
                notebooks+=1
                for cell in obj['cells']:
                    if cell['cell_type']=='code':
                        if cell.get('outputs') or cell.get('execution_count') is not None:errors.append(rel+': committed notebook execution/private output')
                        source=''.join(cell['source']) if isinstance(cell['source'],list) else cell['source']
                        if not any(line.lstrip().startswith(('%','!')) for line in source.splitlines()):
                            try:ast.parse(source)
                            except SyntaxError as e:errors.append(rel+': invalid cell: '+str(e))
                cleared+=1
        if p.suffix=='.csv':
            rows=list(csv.reader(text.splitlines()))
            if rows and any(len(r)!=len(rows[0]) for r in rows[1:]):errors.append(rel+': malformed CSV')
            if rows and any(x.lower() in ['longitude','latitude','longitude_private','latitude_private','audit_id_private','respondent_name','phone','telephone'] for x in rows[0]):errors.append(rel+': record-level coordinate/identity columns')
        manifest.append({'path':rel,'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
    report={'files':len(manifest),'python_files':scripts,'notebooks':notebooks,'cleared_notebooks':cleared,'errors':errors,'private_inputs_used':False,'full_GIS_replay':False,'all_source_rights_cleared':False,'scientific_validation_claimed':False}
    (ROOT/'metadata/MANIFEST_SHA256.json').write_bytes(json.dumps(manifest,indent=2).encode('utf-8'));(ROOT/'metadata/package_checks.json').write_bytes(json.dumps(report,indent=2).encode('utf-8'));print(json.dumps(report,indent=2));return report
if __name__=='__main__':sys.exit(bool(audit()['errors']))
