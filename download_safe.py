"""Download to isolated, resumable staging. Validate or recover a lossless remux."""
import sys,subprocess,hashlib,json,os,re,time,collections,tempfile,shutil,uuid,threading
from pathlib import Path
from urllib.parse import urlsplit
import media,original_audio
FLAGS=subprocess.CREATE_NO_WINDOW

def probe(f):
    r=subprocess.run([media.executable("ffprobe"),"-v","error","-show_entries","format=duration,size,format_name:stream=codec_name,codec_type,width,height,duration","-of","json","--",str(f)],capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=45,creationflags=FLAGS)
    if r.returncode:raise RuntimeError("ffprobe: "+r.stderr[-1800:])
    return json.loads(r.stdout)
def duration(info):
    vals=[info.get("format",{}).get("duration")]+[s.get("duration") for s in info.get("streams",[])]
    nums=[]
    for v in vals:
        try:
            x=float(v)
            if x>0:nums.append(x)
        except (TypeError,ValueError):pass
    return max(nums,default=0)
def types(info):
    return {s.get("codec_type") for s in info.get("streams",[])}
def validate(f,expected=0,require_audio=True):
    info=probe(f)
    ts=types(info);d=duration(info)
    if "video" not in ts or (require_audio and "audio" not in ts):raise RuntimeError("Missing video or audio stream")
    if not d or (expected and d<expected-max(3,expected*.025)):raise RuntimeError(f"Incomplete media duration {d:.2f}s / {expected:.2f}s")
    return info
def remux(video,audio,out,expected):
    """Stream copy only. No re-encoding and no overwrite."""
    vi=probe(video);ai=probe(audio)
    if "video" not in types(vi) or "audio" not in types(ai):raise RuntimeError("Invalid recovery tracks")
    vd,ad=duration(vi),duration(ai)
    if not vd or not ad or abs(vd-ad)>max(3,max(vd,ad)*.025):raise RuntimeError(f"Track duration mismatch: {vd:.2f}s vs {ad:.2f}s")
    if expected and min(vd,ad)<expected-max(3,expected*.025):raise RuntimeError("Recovery tracks are shorter than expected")
    args=[media.executable("ffmpeg"),"-nostdin","-hide_banner","-loglevel","warning","-n","-fflags","+genpts","-i",str(video),"-fflags","+genpts","-i",str(audio),"-map","0:v:0","-map","1:a:0","-c","copy","-avoid_negative_ts","make_zero","-f","matroska",str(out)]
    print("REMUX_START lossless stream copy",flush=True)
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=900,creationflags=FLAGS)
    if p.stderr:print("FFMPEG_DIAGNOSTIC "+p.stderr[-12000:],flush=True)
    if p.returncode:raise RuntimeError("FFmpeg remux failed: "+p.stderr[-2000:])
    return validate(out,expected or min(vd,ad))
def repair_merge(video,audio,out,expected):
    try:
        remux(video,audio,out,expected)
        return out
    except RuntimeError as e:
        message=str(e).casefold()
        if not ("unknown timestamp" in message or "timestamps are unset" in message or "invalid timestamp" in message):raise
        # Only repair demonstrably unambiguous, constant-frame-rate H.264 GOPs.
        import timestamp_repair
        repaired=out.parent/("timing-"+uuid.uuid4().hex[:10]+".mkv")
        fixed=out.parent/("merged-"+uuid.uuid4().hex[:10]+".mkv")
        timestamp_repair.repair(video,repaired)
        remux(repaired,audio,fixed,expected)
        return fixed
def recover(stage,expected):
    files=[]
    for f in stage.iterdir():
        if not f.is_file() or not re.fullmatch(r"media\.f[0-9A-Za-z_-]+\.(mp4|m4a|mkv|webm|opus|ts|aac|m4v)",f.name,re.I):continue
        try:files.append((f,probe(f)))
        except Exception as e:print("RECOVERY_TRACK_INVALID",f.name,str(e),flush=True)
    video=[(f,i) for f,i in files if "video" in types(i) and "audio" not in types(i)]
    audio=[(f,i) for f,i in files if "audio" in types(i) and "video" not in types(i)]
    if len(video)!=1 or len(audio)!=1:raise RuntimeError("No unambiguous complete video/audio pair; original tracks preserved")
    if not expected:raise RuntimeError("No expected duration; cannot certify recovery completeness")
    out=stage/"recovered.mkv"
    if out.exists():out=stage/("recovered-"+uuid.uuid4().hex[:8]+".mkv")
    return repair_merge(video[0][0],audio[0][0],out,expected)
def title_name(title,ident,ext):
    name=re.sub(r'[<>:"/\\|?*\x00-\x1f]',"_",title).strip(" .")
    name=re.sub(r"\s+","_",name)[:68].rstrip(" .") or "video"
    ident=re.sub(r"[^a-zA-Z0-9_-]","_",str(ident))[:32]
    return name+"-"+ident+ext
def main():
    url,folder,height,limit=sys.argv[1:5];authorized="--authorized" in sys.argv[5:];cache="--cache" in sys.argv[5:]
    started=time.monotonic();root=Path(folder).resolve(strict=True)
    if not root.is_dir():raise ValueError("Download destination is not a folder")
    for tool in ("yt-dlp","ffmpeg","ffprobe"):media.executable(tool)
    # Same-volume staging prevents long postprocessing filenames and duplicate copies.
    key=hashlib.sha256((url+"|"+height+"|original-audio-v1").encode()).hexdigest()[:12]
    stage=root/(".sv-"+key)
    if stage.exists():
        if not stage.is_dir() or stage.is_symlink():raise RuntimeError("Unsafe staging path")
        stage=stage.resolve()
        if stage.parent!=root:raise RuntimeError("Unsafe staging redirect")
        if not (stage/"job.json").exists():raise RuntimeError("Existing staging directory was not created by Sovereign")
        prior=json.loads((stage/"job.json").read_text(encoding="utf-8"))
        if prior.get("key")!=key:raise RuntimeError("Staging mismatch")
    else:
        stage.mkdir()
        (stage/"job.json").write_text(json.dumps({"key":key}),encoding="utf-8")
    print("PREPARING_DOWNLOAD: checking source and selected quality",flush=True)
    args=media.download_args(url,stage,int(height),limit,authorized=authorized)
    args[args.index("-o")+1]=str(stage/"media.%(ext)s")
    source_info=None;meta={}
    if urlsplit(args[-1]).hostname in ("youtube.com","www.youtube.com","youtu.be","vimeo.com","www.vimeo.com","media.ccc.de"):
        print("ORIGINAL_AUDIO_RESOLVING",flush=True)
        source_info=original_audio.metadata(args)
        selector,language,_=original_audio.select(source_info,int(height))
        meta={k:source_info.get(k) for k in ("id","title","duration")}
        (stage/"metadata.json").write_text(json.dumps(meta),encoding="utf-8")
        print("SOURCE_READY %.2fs | %s"%(time.monotonic()-started,selector),flush=True)
        # Feed extracted metadata through stdin; never persist signed media URLs.
        args=args[:-2]+["--load-info-json","-"]
        source_info.pop("webpage_url",None) # avoid duplicate automatic extraction on failure
        args[args.index("-f")+1]=selector
        args[args.index("-S")+1]="lang,res,br,fps"
        print("ORIGINAL_AUDIO "+language,flush=True)
    args[1:1]=["--encoding","utf-8","--no-write-subs","--no-write-auto-subs","--no-embed-subs","--retry-sleep","http:linear=0.5:2:0.5","--retry-sleep","fragment:linear=0.5:2:0.5"]
    args[1:1]=["--newline","--progress","--progress-delta","1","--verbose","--no-simulate","--keep-video","--fixup","never","--abort-on-unavailable-fragments","--print",'before_dl:INFO:{"id":%(id)j,"title":%(title)j,"duration":%(duration)j}',"--print","after_move:OUTPUT:%(filepath)s"]+(["--max-filesize","6G"] if cache else [])
    print("DOWNLOAD_START",flush=True);print("STAGE",str(stage),flush=True);print("ENGINE",media.executable("yt-dlp"),flush=True)
    p=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,stdin=subprocess.PIPE if source_info is not None else subprocess.DEVNULL,text=True,encoding="utf-8",errors="replace",creationflags=FLAGS)
    input_errors=[]
    def feed():
        try:
            p.stdin.write(json.dumps(source_info,ensure_ascii=True));p.stdin.close()
        except (OSError,ValueError) as e:input_errors.append(type(e).__name__)
    writer=None
    if source_info is not None:
        writer=threading.Thread(target=feed,daemon=True);writer.start()
    outputs=[];errors=collections.deque(maxlen=12);tail=collections.deque(maxlen=12);start=time.monotonic()
    try:
        for line in p.stdout:
            raw=line.rstrip()
            if raw.startswith("INFO:"):
                try:meta=json.loads(raw[5:]);(stage/"metadata.json").write_text(json.dumps(meta),encoding="utf-8")
                except Exception:pass
            if raw.startswith("OUTPUT:"):outputs.append(raw[7:])
            # Don't log actual temporary OUTPUT paths as completed files; the player waits for final OUTPUT.
            if raw.startswith(("INFO:","OUTPUT:")):continue
            # Signed HLS credentials can occur in URL paths as well as query strings.
            def mask(m):
                try:return "https://"+(urlsplit(m.group(0)).hostname or "redacted")+"/[redacted]"
                except Exception:return "[redacted URL]"
            safe=re.sub(r"https?://[^\s'\"]+",mask,raw)
            tail.append(safe)
            if safe.lstrip().startswith("ERROR:") or re.search(r"(?:SyntaxError|ValueError|OSError|PermissionError|HTTP Error|ERROR\])",safe):errors.append(safe)
            print(safe,flush=True)
        code=p.wait()
    finally:
        if p.poll() is None:p.kill();p.wait()
        if writer:writer.join(2)
    if not meta and (stage/"metadata.json").is_file():meta=json.loads((stage/"metadata.json").read_text(encoding="utf-8"))
    try:expected=float(meta.get("duration") or 0)
    except (ValueError,TypeError):expected=0
    try:
        if code:
            if any("Postprocessing:" in e for e in errors):
                print("POSTPROCESS_FAILURE: attempting lossless local recovery",flush=True)
                f=recover(stage,expected)
            else:raise RuntimeError(f"yt-dlp exit {code}: "+(" | ".join(errors or tail)[-2200:] or "Process exited without diagnostics"))
        else:
            if len(outputs)!=1:raise RuntimeError("No single completed output; original tracks preserved")
            f=Path(outputs[0]).resolve(strict=True)
            if f.parent!=stage:raise RuntimeError("Unexpected output location")
        info=validate(f,expected)
        if info.get("format",{}).get("format_name")=="mpegts" and f.suffix.lower()!=".ts":
            # Never mislabel a transport stream as MP4.
            converted=stage/("container-"+uuid.uuid4().hex[:10]+".mkv")
            p=subprocess.run([media.executable("ffmpeg"),"-nostdin","-hide_banner","-loglevel","warning","-n","-fflags","+genpts","-i",str(f),"-map","0:v:0","-map","0:a:0","-c","copy","-f","matroska",str(converted)],capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=900,creationflags=FLAGS)
            if p.returncode:raise RuntimeError("Transport stream remux failed: "+p.stderr[-1800:])
            f=converted;info=validate(f,expected)
        dst=root/title_name(meta.get("title") or "video",meta.get("id") or key,f.suffix)
        if dst.exists():
            dst=root/(dst.stem+"-"+uuid.uuid4().hex[:6]+dst.suffix)
        with f.open("rb") as stream:digest=hashlib.file_digest(stream,"sha256").hexdigest()
        # Windows rename fails on destination collision, rather than overwriting.
        f.rename(dst)
        print("OUTPUT:"+str(dst),flush=True)
        print("VERIFIED "+json.dumps({"name":dst.name,"sha256":digest,"bytes":dst.stat().st_size,"elapsed_seconds":round(time.monotonic()-started,2),"transfer_and_finalize_seconds":round(time.monotonic()-start,2),"probe":info}),flush=True)
        # Only remove this job's generated intermediates after validation and successful publication.
        for x in stage.iterdir():
            if x.is_file() and not x.is_symlink() and (x.name in ("job.json","metadata.json") or re.fullmatch(r"media(?:\.f[0-9A-Za-z_-]+)?\.(mp4|m4a|mkv|webm|opus|ts|aac|m4v|part|ytdl)",x.name,re.I) or re.fullmatch(r"(?:recovered(?:-[a-f0-9]+)?|timing-[a-f0-9]+|merged-[a-f0-9]+|container-[a-f0-9]+|media\.temp)\.mkv",x.name)):
                try:x.unlink()
                except OSError as e:print("CLEANUP_WARNING",str(e),flush=True)
        try:stage.rmdir()
        except OSError:pass
    except Exception as e:
        raise RuntimeError(str(e)+" | Saved tracks: "+str(stage)) from e
    return 0
if __name__=="__main__":
    try:sys.exit(main())
    except Exception as e:print("ERROR",str(e),flush=True);sys.exit(1)
