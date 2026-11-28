"""On-demand media helpers. No downloads on import or startup."""
import os, shutil, subprocess
from pathlib import Path
from urllib.parse import urlsplit
import catalog

# Limited initial providers; social providers remain link-only in R01.
DOWNLOAD_HOSTS = ("media.ccc.de", "video.fosdem.org", "video.blender.org")
def executable(name):
    local=Path(__file__).resolve().parent/"runtime"/"yt-dlp-2026.11.23"/"yt-dlp.exe"
    if name=="yt-dlp" and local.is_file():return str(local)
    if name=="ffprobe":
        ff=shutil.which("ffmpeg")
        if ff:
            candidate=Path(ff).with_name("ffprobe.exe")
            if candidate.is_file():return str(candidate)
    local_tool=Path(__file__).resolve().parent/"runtime"/"ffmpeg"/(name+".exe")
    if local_tool.is_file():return str(local_tool)
    p = shutil.which(name)
    if not p:
        raise RuntimeError(name + " is not available on PATH")
    return p
def download_args(url, folder, max_height=2160, limit="5M", authorized=False):
    url = catalog.normalize(url)
    host = urlsplit(url).hostname
    if host=="video.blender.org":
        import feeds,json,re
        ident=urlsplit(url).path.rstrip("/").split("/")[-1]
        if not re.fullmatch(r"[A-Za-z0-9_-]{8,80}",ident):raise ValueError("Invalid PeerTube video")
        info=json.loads(feeds.fetch("https://video.blender.org/api/v1/videos/"+ident))
        if info.get("downloadEnabled") is not True or info.get("privacy",{}).get("id")!=1:raise ValueError("Creator has not enabled public downloads.")
        candidates=[]
        for f in info.get("files",[])+[f for pl in info.get("streamingPlaylists",[]) for f in pl.get("files",[])]:
            u=f.get("fileUrl","");p=urlsplit(u);h=f.get("resolution",{}).get("id",0)
            if p.scheme=="https" and p.hostname=="video.blender.org" and p.port in (None,443) and not p.username and not p.password and 0<h and (not max_height or h<=max_height) and p.path.lower().endswith((".mp4",".webm")):candidates.append((h,u))
        if not candidates:raise ValueError("No permitted direct file at selected quality.")
        url=max(candidates)[1];host="video.blender.org"
    if not any(host == h or host.endswith("." + h) for h in DOWNLOAD_HOSTS) and not (authorized and host in ("youtube.com","www.youtube.com","youtu.be","vimeo.com","www.vimeo.com")):
        raise ValueError("This source does not have an approved download adapter.")
    if max_height not in (0,720,1080,1440,2160,4320) or limit not in ("0","1M","2M","5M","10M","20M"):
        raise ValueError("Unsupported quality or bandwidth selection")
    folder = Path(folder).resolve()
    direct=urlsplit(url).path.lower().endswith((".mp4",".webm",".mkv"))
    return [executable("yt-dlp"), "--ignore-config", "--no-plugin-dirs", "--no-cache-dir",
        "--no-playlist", "--no-cookies", "--no-cookies-from-browser", "--no-write-info-json",
        "--no-mtime", "--no-overwrites", "--restrict-filenames", "--socket-timeout","15",
        "--retries","3","--fragment-retries","3","--concurrent-fragments",("8" if limit=="0" else "1"),*(["--limit-rate",limit] if limit!="0" else []),
        "--ffmpeg-location",str(Path(executable("ffmpeg")).parent),
        "-f",("b" if direct else "bv*+ba/b" if max_height==0 else f"bv*[height<={max_height}]+ba/b[height<={max_height}]/b[height<=?{max_height}]"),"-S","res,br,fps",
        "--merge-output-format","mkv","-o",str(folder / "%(title).80B-%(id)s.%(ext)s"),"--",url]
def local_player_args(path):
    p = Path(path).resolve(strict=True)
    if not p.is_file() or p.suffix.lower() not in (".mp4",".mkv",".webm",".mov",".avi",".m4v",".mp3",".flac",".wav",".opus"):
        raise ValueError("Select a supported local media file")
    return [executable("ffplay"), "-hide_banner","-loglevel","warning","-autoexit",
        "-protocol_whitelist","file,pipe","-i",str(p)]
def launch(args, log):
    # No shell, no commands from metadata, no inherited stdin.
    return subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
