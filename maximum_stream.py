"""Select publicly accessible, non-DRM streams without cookies or access workarounds.
No persistent media files; metadata inspection only.
"""
import json,re,subprocess,math
from urllib.parse import urlsplit
import media,original_audio
def number(x):
 try:
  n=float(x or 0)
  return n if math.isfinite(n) and n>0 else 0
 except (ValueError,TypeError):return 0
def allowed(f):
 if f.get("has_drm") not in (None,False):return False
 if f.get("protocol") not in ("https","m3u8","m3u8_native"):return False
 try:
  p=urlsplit(f.get("url") or "");h=p.hostname or ""
  return p.scheme=="https" and (h=="googlevideo.com" or h.endswith(".googlevideo.com")) and p.port in (None,443) and not p.username and not p.password
 except ValueError:return False
def score(f,duration):
 return (number(f.get("height")),number(f.get("width")),number(f.get("vbr") or f.get("tbr")) or number(f.get("filesize") or f.get("filesize_approx"))*8/max(1,duration)/1000,number(f.get("fps")),f.get("protocol")=="https")
def choose(info):
 if info.get("is_live") or info.get("availability") in ("private","premium_only","subscriber_only","needs_auth"):raise ValueError("Restricted or live source; use official player.")
 fs=[f for f in info.get("formats",[]) if allowed(f)]
 audio=[f for f in fs if original_audio.audio(f) and not original_audio.dubbed(f) and not re.search(r"\bDRC\b",str(f.get("format_note") or ""),re.I)]
 marked=[f for f in audio if original_audio.original(f)]
 langs={f.get("language") for f in audio if f.get("language")}
 if marked:
  if len({f.get("language") for f in marked if f.get("language")})>1:raise ValueError("Conflicting original audio")
  audio=marked
 elif len(langs)>1 or any(original_audio.dubbed(f) for f in fs):raise ValueError("Original audio ambiguous; use official player")
 if not audio:raise ValueError("No verified original audio stream")
 video=[f for f in fs if f.get("vcodec") not in (None,"none","images") and number(f.get("height"))]
 separate=[f for f in audio if f.get("vcodec") in (None,"none")]
 candidates=[f for f in video if f in audio or (f.get("acodec") in (None,"none") and separate)]
 if not candidates:raise ValueError("No usable public stream pair")
 duration=number(info.get("duration"))
 v=max(candidates,key=lambda f:score(f,duration))
 a=None if v in audio else max(separate,key=lambda f:(number(f.get("abr") or f.get("tbr")),number(f.get("asr")),f.get("protocol")=="https"))
 # Only safe standard user-agent (not cookies, credentials or custom headers).
 ua=(v.get("http_headers") or {}).get("User-Agent","")
 if not isinstance(ua,str) or len(ua)>512 or any(ord(c)<32 for c in ua):ua=""
 return {"video":v["url"],"audio":a["url"] if a else None,"height":int(number(v.get("height"))),"width":int(number(v.get("width"))),"fps":number(v.get("fps")),"bitrate_kbps":score(v,duration)[2],"video_format":v.get("format_id"),"audio_format":a.get("format_id") if a else v.get("format_id"),"audio_language":(a or v).get("language"),"user_agent":ua,"protocol":v.get("protocol")}
def inspect_legacy(url):
 from player import source_type
 if source_type(url)!="youtube":raise ValueError("Not a YouTube video")
 args=[media.executable("yt-dlp"),"--ignore-config","--no-plugin-dirs","--no-cookies","--no-cookies-from-browser","--no-cache-dir","--no-playlist","--socket-timeout","10","--retries","0","--extractor-retries","0","--skip-download","--dump-single-json","--",url]
 p=subprocess.run(args,capture_output=True,encoding="utf-8",errors="replace",timeout=45,creationflags=subprocess.CREATE_NO_WINDOW)
 if p.returncode:raise RuntimeError("Public stream metadata unavailable; no access workaround attempted")
 return choose(json.loads(p.stdout))
def inspect(url):
 from player import source_type
 if source_type(url)!="youtube":raise ValueError("Not a YouTube video")
 import search_metadata,sys,hashlib
 wheel=search_metadata.WHEEL
 if not wheel.is_file() or hashlib.sha256(wheel.read_bytes()).hexdigest()!=search_metadata.SHA256:
  raise RuntimeError("Pinned metadata runtime missing or checksum mismatch")
 if str(wheel) not in sys.path:sys.path.insert(0,str(wheel))
 from yt_dlp import YoutubeDL
 class Logger:
  def debug(self,msg):pass
  def warning(self,msg):pass
  def error(self,msg):pass
 options={"noplaylist":True,"socket_timeout":10,"retries":0,"extractor_retries":0,"cachedir":False,"skip_download":True,"quiet":True,"no_warnings":True,"logger":Logger(),"plugin_dirs":[],"js_runtimes":{},"remote_components":[]}
 try:
  with YoutubeDL(options) as ydl:return choose(ydl.extract_info(url,download=False))
 except Exception as e:raise RuntimeError("Maximum source metadata unavailable; no access workaround attempted: "+type(e).__name__) from e
if __name__=="__main__":
 import sys
 r=inspect(sys.argv[1]);print(json.dumps({k:v for k,v in r.items() if k not in ("video","audio","user_agent")}),flush=True)

