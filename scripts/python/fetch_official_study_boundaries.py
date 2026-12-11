"""Fetch the pinned CNTIG/OCHA COD-AB shapefile archive used in the map.
CLI: python fetch_official_study_boundaries.py destination_directory
The institutional dataset is CC BY 3.0 IGO. Do not silently substitute a new
resource revision if its checksum differs from the recorded version.
"""
from pathlib import Path
import sys,hashlib,urllib.request,zipfile,tempfile,json
URL='https://data.humdata.org/dataset/503a9167-ba56-4174-b160-bdb0fb703719/resource/778ab2c3-b5b9-4b92-9bf2-45d2ef15b555/download/civ_admin_boundaries.shp.zip'
SHA256='0861c9a6d0682e2009a6f6dd9af62507b175a6173a249032af333b9e8a082ef1'
def fetch(destination):
 target=Path(destination).resolve();target.mkdir(parents=True,exist_ok=True)
 with tempfile.TemporaryDirectory(prefix='nhess_cod_') as folder:
  archive=Path(folder)/'official.zip'
  with urllib.request.urlopen(URL,timeout=30) as source,archive.open('wb') as dest:
   for block in iter(lambda:source.read(1024*1024),b''):dest.write(block)
  if hashlib.sha256(archive.read_bytes()).hexdigest()!=SHA256:raise ValueError('Official resource has changed; review its metadata before updating the pinned checksum')
  with zipfile.ZipFile(archive) as z:
   for member in z.infolist():
    resolved=(target/member.filename).resolve()
    if not resolved.is_relative_to(target):raise ValueError('ZIP member escapes destination')
    if resolved.exists() and not member.is_dir():
     if hashlib.sha256(resolved.read_bytes()).hexdigest()!=hashlib.sha256(z.read(member)).hexdigest():raise FileExistsError('Refusing to overwrite an unrelated source file: '+resolved.name)
   z.extractall(target)
 print(json.dumps({'verified_sha256':SHA256,'source':'CNTIG via OCHA/HDX COD-AB v01','licence':'CC BY 3.0 IGO','resource_url':URL}))
if __name__=='__main__':fetch(sys.argv[1])
