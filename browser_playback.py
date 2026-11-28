"""Optional external Brave playback; no changes to browser settings or player requests."""
import os,subprocess
from pathlib import Path
from urllib.parse import urlsplit
def find_brave():
 for root in ("ProgramFiles","ProgramFiles(x86)","LOCALAPPDATA"):
  base=os.environ.get(root)
  if base:
   p=Path(base)/"BraveSoftware"/"Brave-Browser"/"Application"/"brave.exe"
   if p.is_file():return p
 return None
def open_brave(url):
 try:
  p=urlsplit(url)
  if p.scheme!="https" or p.hostname not in ("youtube.com","www.youtube.com","youtu.be","vimeo.com","www.vimeo.com") or p.username or p.password or p.port not in (None,443):return False
  exe=find_brave()
  if not exe:return False
  subprocess.Popen([str(exe),url],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  return True
 except (OSError,ValueError):return False

