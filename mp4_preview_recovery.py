"""Recover MP4 stills using bounded authenticated HTTPS ranges and a local sparse file."""
import ctypes,msvcrt,os,ssl,urllib.request,re,subprocess,tempfile,struct
from pathlib import Path
from urllib.parse import urlsplit
import media
MAX_HEAD=1024*1024
MAX_META=2*1024*1024
MAX_SAMPLE=1024*1024
HOSTS={"ftp.fau.de":"/fosdem","mirrors.dotsrc.org":"/fosdem","mirror.as35701.net":"/video.fosdem.org","ftp.belnet.be":"/mirror/FOSDEM/video","mirror.cyberbits.eu":"/fosdem"}
def capture(url):
    p=urlsplit(url)
    if p.scheme!="https" or p.hostname!="video.fosdem.org" or p.username or p.password or p.port not in (None,443) or not p.path.lower().endswith(".mp4"):raise ValueError("Not a public FOSDEM MP4")
    def check(u):
        q=urlsplit(u)
        return q.scheme=="https" and not q.username and not q.password and q.port in (None,443) and ((q.hostname=="video.fosdem.org" and q.path==p.path) or (q.hostname in HOSTS and q.path==HOSTS[q.hostname]+p.path))
    class Redirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,req,fp,code,msg,headers,newurl):
            if not check(newurl):raise ValueError("Unapproved mirror")
            return super().redirect_request(req,fp,code,msg,headers,newurl)
    ctx=ssl.create_default_context();ctx.minimum_version=ssl.TLSVersion.TLSv1_3
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),Redirect(),urllib.request.HTTPSHandler(context=ctx))
    effective=url;total_read=0
    def get(a,b):
        nonlocal effective,total_read
        if b<a or b-a+1>MAX_META:raise ValueError("Range exceeds budget")
        req=urllib.request.Request(effective,headers={"Range":f"bytes={a}-{b}","Accept-Encoding":"identity","User-Agent":"Sovereign preview"})
        with opener.open(req,timeout=6) as r:
            if not check(r.geturl()) or r.status!=206:raise ValueError("Mirror does not support bounded ranges")
            m=re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)",r.headers.get("Content-Range",""))
            if not m:raise ValueError("Invalid range")
            start,end,size=map(int,m.groups())
            if start!=a or end>b or end>=size or size>12*1024**3:raise ValueError("Unexpected content range")
            data=r.read(end-start+2)
            if len(data)!=end-start+1:raise ValueError("Truncated range")
            effective=r.geturl();total_read+=len(data);return data,size
    head,size=get(0,MAX_HEAD-1)
    pos=0;moov=None
    for _ in range(32):
        if pos+8>size:break
        h=head[pos:pos+16] if pos+16<=len(head) else get(pos,min(size-1,pos+15))[0]
        if len(h)<8:break
        length,typ=struct.unpack(">I4s",h[:8])
        if length==1:
            if len(h)<16:break
            length=struct.unpack(">Q",h[8:16])[0]
        if length==0:length=size-pos
        if length<8 or pos+length>size:raise ValueError("Invalid MP4 atom")
        if typ==b"moov":
            if length>MAX_META:raise ValueError("MP4 metadata exceeds budget")
            moov=(pos,length);break
        pos+=length
    if not moov:raise ValueError("No MP4 metadata")
    with tempfile.TemporaryDirectory(prefix="sv-frame-") as tmp:
        path=Path(tmp)/"partial.mp4"
        with path.open("w+b") as f:
            ret=ctypes.c_ulong()
            api=ctypes.windll.kernel32.DeviceIoControl
            api.argtypes=[ctypes.c_void_p,ctypes.c_ulong,ctypes.c_void_p,ctypes.c_ulong,ctypes.c_void_p,ctypes.c_ulong,ctypes.POINTER(ctypes.c_ulong),ctypes.c_void_p]
            if not api(ctypes.c_void_p(msvcrt.get_osfhandle(f.fileno())),0x900C4,None,0,None,0,ctypes.byref(ret),None):raise ValueError("Cannot safely create sparse preview file")
            f.truncate(size);f.seek(0);f.write(head)
            offset,length=moov
            if offset+length>len(head):
                data,_=get(offset,offset+length-1);f.seek(offset);f.write(data)
            f.flush()
            # Inspect packet metadata before decoding; fill the first actual video packet if it lies outside the cached prefix.
            probe=subprocess.run([media.executable("ffprobe"),"-v","error","-protocol_whitelist","file,pipe","-select_streams","v:0","-read_intervals","%+#1","-show_entries","packet=pos,size","-of","json",str(path)],capture_output=True,timeout=8,creationflags=subprocess.CREATE_NO_WINDOW)
            import json
            packets=json.loads(probe.stdout).get("packets",[])
            if not packets:raise ValueError("No first video packet")
            q=packets[0];a=int(q["pos"]);n=int(q["size"])
            if a<0 or n<1 or n>MAX_SAMPLE or a+n>size:raise ValueError("First frame outside budget")
            if a+n>len(head):
                data,_=get(a,a+n-1);f.seek(a);f.write(data);f.flush()
            result=subprocess.run([media.executable("ffmpeg"),"-hide_banner","-loglevel","error","-nostdin","-max_alloc","134217728","-protocol_whitelist","file,pipe","-threads","1","-i",str(path),"-an","-vf","scale=320:-2","-frames:v","1","-c:v","mjpeg","-f","image2pipe","pipe:1"],capture_output=True,timeout=10,creationflags=subprocess.CREATE_NO_WINDOW)
            if result.returncode or not result.stdout.startswith(b"\xff\xd8") or len(result.stdout)>250000:raise ValueError("MP4 preview decode failed")
            return result.stdout,total_read
