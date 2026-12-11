from nhess_runtime import workspace_dir, local_path
from pathlib import Path
from zipfile import ZipFile
import xml.etree.ElementTree as ET
from openpyxl import load_workbook
from collections import Counter,defaultdict
import json,sys
sys.stdout.reconfigure(encoding='utf-8')
R=workspace_dir('NHESS_inventory_search_20261210_PRIVATE')
B=Path(local_path('path_63635587b846'))
for p in [next(B.glob('V2*.docx')),B/'Dossier_enquêteurs/RAPPORT DES ENQUETEURS_DEFINITVE_070408.docx']:
    with ZipFile(p) as z: tree=ET.fromstring(z.read('word/document.xml'))
    ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    paras=[''.join(t.text or '' for t in a.findall('.//w:t',ns)) for a in tree.findall('.//w:p',ns)]
    (R/(p.stem+'_text_PRIVATE.txt')).write_text('\n'.join(f'{i+1}: {t}' for i,t in enumerate(paras)),encoding='utf-8')
    indexes=set()
    for i,t in enumerate(paras):
        if any(s in t.lower() for s in ['dommage','dernière inondation','si oui','si non','2023','2022','date','filtr','résiden','logement','impactés']):
            indexes.update(range(max(0,i-1),min(len(paras),i+3)))
    print(p.name)
    for i in sorted(indexes):print(f'{i+1}: {paras[i]}')
p=B/'Données/S123_0a96227dbbff491faa21f28f8a74fddb_EXCEL.xlsx'
w=load_workbook(p,read_only=True,data_only=True);v=list(w['survey_0'].values);h=list(v[0]);rows=v[1:]
datefields=[i for i,f in enumerate(h) if f and ('Date' in f or 'date' in f)]
print('DATE FIELDS')
for i in datefields:
    vals=[r[i] for r in rows if r[i] is not None]
    print(h[i],len(vals),str(min(vals,key=str)) if vals else '',str(max(vals,key=str)) if vals else '',Counter(str(x)[:7] for x in vals))
f=h.index('Avez-vous déjà subi des dommages liés aux inondations ?')
l=h.index('Avez-vous déjà subi des dommages liés aux glissements de terrain ?')
print('POTENTIAL ROUTING')
for i in [12,22,32,33,34,67,68,69]:
    print(h[i],dict(Counter((str(r[i]),'present' if r[f] is not None else 'missing') for r in rows)))
print('MISSING SAME',sum((r[f] is None)==(r[l] is None) for r in rows))
