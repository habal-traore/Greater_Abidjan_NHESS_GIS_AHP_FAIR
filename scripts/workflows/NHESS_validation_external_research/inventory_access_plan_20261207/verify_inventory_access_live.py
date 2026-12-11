from nhess_runtime import local_path, workspace_dir
from pathlib import Path
import json,urllib.request,urllib.parse,hashlib,datetime
from html.parser import HTMLParser
ROOT=Path(local_path('path_790316a48043'))
class Links(HTMLParser):
    def __init__(self):super().__init__();self.links=[]
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag=='a' and attrs.get('href'):self.links.append(attrs['href'])
rows=[]
for key,url in [('thesis_orbi','https://orbi.uliege.be/handle/2268/335313'),('flood_kit','https://publikationen.bibliothek.kit.edu/1000185228')]:
    row={'source':key,'url':url,'accessed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
    try:
        data=urllib.request.urlopen(url,timeout=30).read();text=data.decode('utf-8',errors='replace')
        (ROOT/(key+'_landing_PRIVATE.html')).write_bytes(data)
        parser=Links();parser.feed(text)
        links=sorted(set(urllib.parse.urljoin(url,x) for x in parser.links))
        row.update(sha256=hashlib.sha256(data).hexdigest(),relevant_links=[x for x in links if any(t in x.casefold() for t in ['bitstream','request','170198015','supp','pdf'])],has_request_copy_text='Request a copy' in text or 'Demander une copie' in text)
    except Exception as exc:row['error']=str(exc)
    rows.append(row)
(ROOT/'live_access_receipts.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(rows,ensure_ascii=True))
