"""Metadata-only search via pinned local wheel; no executable bootloader."""
from pathlib import Path
import sys,hashlib
WHEEL=Path(__file__).resolve().parent/"runtime"/"search-wheel"/"yt_dlp-2026.11.23-py3-none-any.whl"
SHA256="e9188e0c559905f7ee05acc1ba0b6fb3f310e7565bf6dea5f62b5300e0775e35"
def stream(query):
 if not WHEEL.is_file() or hashlib.sha256(WHEEL.read_bytes()).hexdigest()!=SHA256:
  raise RuntimeError("Search runtime missing or failed checksum")
 sys.path.insert(0,str(WHEEL))
 from yt_dlp import YoutubeDL
 class Logger:
  def debug(self,msg):pass
  def warning(self,msg):pass
  def error(self,msg):pass
 options={"extract_flat":"in_playlist","lazy_playlist":True,"playlistend":40,"socket_timeout":12,"extractor_retries":0,"retries":0,"cachedir":False,"skip_download":True,"quiet":True,"no_warnings":True,"logger":Logger(),"plugin_dirs":[],"js_runtimes":{},"remote_components":[]}
 with YoutubeDL(options) as ydl:
  result=ydl.extract_info("ytsearch40:"+query,download=False)
  if not isinstance(result,dict):return
  for n,e in enumerate(result.get("entries") or []):
   if n>=40:break
   if isinstance(e,dict):yield e
if __name__=="__main__":
 import time
 t=time.monotonic()
 for n,e in enumerate(stream(sys.argv[1]),1):
  if n in (1,8,40):print("METADATA",n,round(time.monotonic()-t,3),e.get("id"),flush=True)

