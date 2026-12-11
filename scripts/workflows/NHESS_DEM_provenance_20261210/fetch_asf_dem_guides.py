from nhess_runtime import workspace_dir, local_path
from pathlib import Path
import requests,json,hashlib
R=workspace_dir('NHESS_DEM_provenance_20261210')
urls=[('ASF_ALOS_RTC_guide_v1_2.pdf','https://media.asf.alaska.edu/uploads/RTC/rtc_product_guide_v1.2.pdf'),('NASA_ASF_ALOS_RTC_user_guide.pdf','https://earthdata.nasa.gov/s3fs-public/2024-10/ASF-SAR-ALOS-PALSAR-RTC-User-Guide.pdf')]
report=[]
for name,url in urls:
    try:
        response=requests.get(url,timeout=(15,35));response.raise_for_status();assert response.content.startswith(b'%PDF');p=R/name;p.write_bytes(response.content);report.append({'url':url,'file':name,'sha256':hashlib.sha256(response.content).hexdigest(),'bytes':len(response.content),'status':'downloaded'})
    except Exception as e:report.append({'url':url,'status':'not_acquired','error':str(e)})
    print(json.dumps(report[-1]),flush=True)
(R/'official_guide_manifest.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
