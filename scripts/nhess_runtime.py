"""Explicit private workspace for original analysis recipes; no hard-coded local paths."""
import json,os
from pathlib import Path
def configuration():
    source=os.environ.get('NHESS_WORKSPACE_CONFIG')
    if not source:raise RuntimeError('Set NHESS_WORKSPACE_CONFIG to your external local JSON; see config/workspace.example.json')
    path=Path(source).expanduser().resolve()
    result=json.loads(path.read_text(encoding='utf-8'));result['_config_parent']=str(path.parent)
    return result
def workspace_root():
    cfg=configuration();path=Path(cfg['workspace_root']).expanduser()
    if not path.is_absolute():path=Path(cfg['_config_parent'])/path
    path=path.resolve();repo=Path(__file__).resolve().parents[1]
    if path==repo or repo in path.parents:raise ValueError('Private workspace must be outside the public repository')
    if not path.is_dir():raise FileNotFoundError('Create and populate a separate workspace following docs/WORKSPACE.md')
    return path
def workspace_dir(group):
    path=workspace_root()/group
    if not path.is_dir():raise FileNotFoundError('Missing populated workspace group: '+group)
    return path
def local_path(key):
    cfg=configuration();value=cfg.get('path_overrides',{}).get(key)
    if not value or value.startswith('REPLACE_'):raise ValueError('Missing explicit private path override: '+key)
    return value
