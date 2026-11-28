"""Select verified source audio and exact format IDs from one metadata extraction."""
import json,re,subprocess,math
from urllib.parse import urlsplit
def audio(f):return f.get("acodec") not in (None,"none")
def video(f):return f.get("vcodec") not in (None,"none","images")
def dubbed(f):
 note=str(f.get("format_note") or "").lower()
 return any(x in note for x in ("dubbed","auto-translated","audio description","descriptive","described"))
def original(f):
 return not dubbed(f) and (f.get("language_preference")==10 or re.search(r"\boriginal\b",str(f.get("format_note") or ""),re.I) is not None)
def number(x):
 try:
  n=float(x or 0);return n if math.isfinite(n) and n>0 else 0
 except (ValueError,TypeError):return 0
def eligible_format(f):
 return (not f.get("has_drm") and bool(re.fullmatch(r"[A-Za-z0-9_.-]+",str(f.get("format_id") or ""))) and urlsplit(f.get("url") or "").scheme in ("http","https"))
def select(info,height=0):
 if info.get("is_live") or info.get("availability") in ("private","premium_only","subscriber_only","needs_auth"):raise ValueError("Restricted or live video")
 fs=[f for f in info.get("formats",[]) if eligible_format(f)]
 all_audio=[f for f in fs if audio(f)]
 clean=[f for f in all_audio if not dubbed(f)]
 marked=[f for f in clean if original(f)]
 langs={f.get("language") for f in clean if f.get("language")}
 if marked:
  if len({f.get("language") for f in marked if f.get("language")})>1:raise ValueError("Conflicting original audio languages")
  clean=marked
 elif len(langs)>1 or any(dubbed(f) for f in all_audio):raise ValueError("Original audio cannot be identified")
 if not clean:raise ValueError("No original audio available")
 nondrc=[f for f in clean if not re.search(r"\bDRC\b",str(f.get("format_note") or ""),re.I)]
 if nondrc:clean=nondrc
 sep=[f for f in clean if not video(f)]
 valid=[f for f in fs if video(f) and (not height or (0<number(f.get("height"))<=height)) and (f in clean or (not audio(f) and sep))]
 if not valid:raise ValueError("No video with original audio at selected quality")
 def vscore(f):return (number(f.get("height")),number(f.get("width")),number(f.get("vbr") or f.get("tbr")),number(f.get("fps")),f.get("protocol")=="https")
 v=max(valid,key=vscore)
 direct=[f for f in valid if f.get("protocol")=="https" and vscore(f)[:2]==vscore(v)[:2] and vscore(f)[2]>=.90*vscore(v)[2] and vscore(f)[3]>=vscore(v)[3]]
 if direct:v=max(direct,key=vscore)
 a=None if v in clean else max(sep,key=lambda f:(number(f.get("abr") or f.get("tbr")),number(f.get("asr")),f.get("protocol")=="https"))
 def idfilter(f):return "[format_id="+str(f["format_id"])+"]"
 selector=str(v["format_id"]) if a is None else str(v["format_id"])+"+"+str(a["format_id"])
 return selector,(a or v).get("language") or "Original audio",str((a or v)["format_id"])
def metadata(args):
 base=[args[0],"--ignore-config","--no-plugin-dirs","--no-cache-dir","--no-cookies","--no-cookies-from-browser","--no-playlist","--encoding","utf-8","--socket-timeout","12","--retries","1","--extractor-retries","1","--skip-download","--dump-single-json","--",args[-1]]
 p=subprocess.run(base,capture_output=True,encoding="utf-8",errors="replace",timeout=70,creationflags=subprocess.CREATE_NO_WINDOW)
 if p.returncode:
  errs=[x.strip() for x in p.stderr.splitlines() if "ERROR" in x or "Exception" in x]
  msg=errs[-1] if errs else p.stderr.strip().splitlines()[-1] if p.stderr.strip() else f"Exit {p.returncode}"
  msg=re.sub(r"https?://[^\s'\"]+","[URL]",msg)
  raise RuntimeError("Source inspection failed: "+msg[:500])
 info=json.loads(p.stdout)
 if not isinstance(info,dict) or info.get("_type") in ("playlist","multi_video"):raise ValueError("Expected a single video")
 return info
def inspect(args,height):return select(metadata(args),height)
