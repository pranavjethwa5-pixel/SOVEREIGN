"""Edition-scoped disposable cache. Never delete shared catalog or saved assets."""
from pathlib import Path
import os,re,shutil,stat
def root(base):
 p=Path(base)/"local-data"/"session-cache"
 p.mkdir(parents=True,exist_ok=True)
 if p.is_symlink() or getattr(p.lstat(),"st_file_attributes",0)&stat.FILE_ATTRIBUTE_REPARSE_POINT:raise ValueError("Unsafe cache directory")
 return p
def keys(db,index,session_ids):
 protected=set(db.get("saved",[]))
 protected.update(i["id"] for i in db.get("items",[]) if i.get("id"))
 for p in db.get("personal_playlists",[]):protected.update(p.get("videos",[]))
 candidates=set(db.get("history",{}))|set(session_ids)
 # Search-origin previews are disposable, not curated course or engineering thumbnails.
 # Also covers past sessions after history itself was already cleared.
 candidates.update(k for k, in index.db.execute("SELECT id FROM videos WHERE json_extract(payload,'$.origin')='user_search'"))
 out=[]
 for k in candidates-protected:
  if not isinstance(k,str) or not re.fullmatch(r"[a-f0-9]{64}",k):continue
  row=index.db.execute("SELECT json_extract(payload,'$.origin') FROM videos WHERE id=?",(k,)).fetchone()
  if not row or row[0]!="user_search":continue
  if index.db.execute("SELECT 1 FROM course_lessons WHERE video_id=? LIMIT 1",(k,)).fetchone():continue
  out.append(k)
 return out
def purge(base,ids,thumbdir):
 import thumb_store
 removed,bytes_removed=thumb_store.delete_many(ids);errors=0
 for k in ids:
  if not re.fullmatch(r"[a-f0-9]{64}",k):continue
  p=Path(thumbdir)/(k+".jpg")
  try:
   if not p.is_file() or p.is_symlink():continue
   n=p.stat().st_size;p.unlink();removed+=1;bytes_removed+=n
  except OSError:errors+=1
 # Only the dedicated edition-owned cache root; no global TEMP cleanup.
 for p in root(base).iterdir():
  try:
   if p.is_symlink() or getattr(p.lstat(),"st_file_attributes",0)&stat.FILE_ATTRIBUTE_REPARSE_POINT:errors+=1;continue
   if not p.is_dir() or not p.name.startswith(("worker-","preview-","mpv-","video-")):continue
   n=sum(f.stat().st_size for f in p.rglob("*") if f.is_file() and not f.is_symlink())
   shutil.rmtree(p);bytes_removed+=n;removed+=1
  except OSError:errors+=1
 return removed,bytes_removed,errors

