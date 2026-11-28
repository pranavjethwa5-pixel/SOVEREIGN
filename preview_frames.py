"""Extract one real still from a bounded prefix of a public FOSDEM recording."""
import urllib.request,ssl,subprocess
from urllib.parse import urlsplit
import media,feeds
LIMIT=1024*1024
def capture(url):
    p=urlsplit(url)
    if p.scheme!="https" or p.hostname!="video.fosdem.org" or p.username or p.password or p.port not in (None,443) or not p.path.lower().endswith((".mp4",".webm")):
        raise ValueError("Not a FOSDEM recording")
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,req,fp,code,msg,headers,newurl):
            dest=urlsplit(newurl)
            prefixes={"ftp.fau.de":"/fosdem","mirrors.dotsrc.org":"/fosdem","mirror.as35701.net":"/video.fosdem.org","ftp.belnet.be":"/mirror/FOSDEM/video","mirror.cyberbits.eu":"/fosdem"}
            prefix=prefixes.get(dest.hostname)
            if dest.scheme!="https" or not prefix or dest.path!=prefix+p.path or dest.username or dest.password or dest.port not in (None,443):raise ValueError("Unapproved FOSDEM mirror")
            return super().redirect_request(req,fp,code,msg,headers,newurl)
    ctx=ssl.create_default_context();ctx.minimum_version=ssl.TLSVersion.TLSv1_3
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),urllib.request.HTTPSHandler(context=ctx))
    req=urllib.request.Request(url,headers={"Range":f"bytes=0-{LIMIT-1}","Accept-Encoding":"identity","User-Agent":"Sovereign preview"})
    with opener.open(req,timeout=6) as r:data=r.read(LIMIT)
    result=subprocess.run([media.executable("ffmpeg"),"-hide_banner","-loglevel","error","-nostdin","-max_alloc","134217728","-protocol_whitelist","pipe","-threads","1","-i","pipe:0","-an","-vf","scale=320:-2","-frames:v","1","-c:v","mjpeg","-f","image2pipe","pipe:1"],input=data,capture_output=True,timeout=8,creationflags=subprocess.CREATE_NO_WINDOW)
    if not result.stdout.startswith(b"\xff\xd8") or len(result.stdout)>250000:raise ValueError("No decodable frame in bounded prefix")
    return result.stdout,len(data)
