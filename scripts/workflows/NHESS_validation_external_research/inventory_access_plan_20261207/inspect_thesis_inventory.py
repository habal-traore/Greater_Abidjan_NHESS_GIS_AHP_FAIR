from nhess_runtime import local_path, workspace_dir
from pathlib import Path
import json,urllib.request,hashlib,datetime,re
from pypdf import PdfReader
ROOT=Path(local_path('path_790316a48043'))
receipts=json.loads((ROOT/'live_access_receipts.json').read_text(encoding='utf-8'))
url=next(x for r in receipts if r['source']=='thesis_orbi' for x in r['relevant_links'] if '/bitstream/' in x)
data=urllib.request.urlopen(url,timeout=60).read();assert data.startswith(b'%PDF')
path=ROOT/'Gnagne_thesis_2025_PRIVATE.pdf';path.write_bytes(data)
pdf=PdfReader(path)
pages=[{'pdf_page':i+1,'text':p.extract_text() or ''} for i,p in enumerate(pdf.pages)]
(ROOT/'Gnagne_thesis_pages_PRIVATE.json').write_text(json.dumps(pages,ensure_ascii=False,indent=2),encoding='utf-8')
receipt={'url':url,'accessed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data),'pages':len(pages),'downloaded_from_observed_public_link':True,'vector_inventory_obtained':False}
(ROOT/'thesis_download_receipt.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
print(json.dumps(receipt))
for p in pages:
    t=p['text']
    matches=list(re.finditer(r'coordonn[ée]es|annexe|confidentiel|disponibilit[ée]|inventaire|escarpements|longitude|latitude|shapefile|geopackage',t,re.I))
    if matches:
        snippets=[' '.join(t[max(0,m.start()-70):m.end()+110].split()) for m in matches[:2]]
        print(json.dumps({'pdf_page':p['pdf_page'],'hits':len(matches),'snippets':snippets},ensure_ascii=True))
