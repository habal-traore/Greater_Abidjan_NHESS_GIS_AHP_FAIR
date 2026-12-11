"""Text-only source-package boundary checks. No inputs are sanitised or exported."""
import re
PROHIBITED_SUFFIXES=set('.xlsx .xls .gpkg .shp .shx .dbf .prj .tif .tiff .zip .7z .tar .gz .dlpk .aprx .pdf .png .jpg .jpeg .docx .npz .npy .parquet .feather .sqlite .pkl .pickle'.split())
def text_issues(text):
    issues=[]
    if re.search(r'(?<![A-Za-z])[A-Za-z]:[\\/]',text):issues.append('hard-coded Windows path')
    if re.search(r'/(?:Users|home)/[^/\s"<>]+',re.sub(r'https?://[^\s"<>]+','',text)):issues.append('machine-local home path')
    if re.search(r'gh[pousr]_[A-Za-z0-9]{20,}|github'+r'_pat_[A-Za-z0-9_]{20,}',text):issues.append('credential-shaped token')
    if 'authorization'+': '+'bearer' in text.lower():issues.append('embedded bearer marker')
    return issues
