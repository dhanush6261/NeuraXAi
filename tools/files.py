"""Capped file listing inside explicitly approved folders."""
from pathlib import Path
from safety.paths import allowed_path
from core import config
def list_files(path, roots, limit=200):
    folder = allowed_path(path, roots)
    if not folder.is_dir(): raise ValueError("approved path is not a folder")
    entries=[]
    for item in sorted(folder.iterdir(), key=lambda p:p.name.lower()):
        if len(entries) >= limit: return {"entries":entries,"more":True}
        if item.is_symlink(): continue
        entries.append(item.name + ("/" if item.is_dir() else ""))
    return {"entries":entries,"more":False}

def list_approved_data_files():
    return list_files(config.DATA_DIR, [config.DATA_DIR])
