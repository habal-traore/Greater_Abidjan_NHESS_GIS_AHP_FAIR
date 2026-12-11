"""Check failure-prone date parsing rules using synthetic examples.
CLI: python check_crowd_chronology_parser.py SCRIPT_PATH REPORT_PATH
"""
from pathlib import Path
import importlib.util,json,sys
spec=importlib.util.spec_from_file_location('chronology_parser',sys.argv[1]);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
checks=[]
def test(name,condition):
 if not condition:raise AssertionError(name)
 checks.append({'check':name,'passed':True})
test('French day/month order preserved',module.date_candidates('Date : 11/06/2017')[0]==['2017-06-11'])
test('French month with accent parsed',module.date_candidates('Date : 6 février 2017')[0]==['2017-02-06'])
test('URL upload date excluded',module.date_candidates('Photo https://example.org/25/05/2017/image.jpg')[0]==[])
dates,_,invalid=module.date_candidates('25/05/1017');test('Year typo flagged without repair',dates==[] and len(invalid)==1)
dates,_,invalid=module.date_candidates('31/02/2017');test('Impossible calendar day rejected',dates==[] and len(invalid)==1)
test('Conflicting date candidates preserved',module.date_candidates('25/05/2017 puis 26/05/2017')[0]==['2017-05-25','2017-05-26'])
test('Wiki link markup stripped without losing source URL',module.clean_urls('[[https://example.org/report?id=3|Vidéo]] {{http://example.org/a.jpg}}')==['https://example.org/report?id=3','http://example.org/a.jpg'])
Path(sys.argv[2]).write_text(json.dumps({'scope':'Synthetic parser checks only, not event-date verification','checks':checks},indent=2),encoding='utf-8');print('Passed',len(checks),'date/URL parser checks')
