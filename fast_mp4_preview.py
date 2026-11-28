"""Extract the first real video keyframe by reading MP4 indexes and one sample."""
import ssl,urllib.request,struct,re,subprocess
from urllib.parse import urlsplit,unquote,quote,urlunsplit
import media
from mp4_preview_recovery import HOSTS
def u32(b,i):return struct.unpack_from(">I",b,i)[0]
def u64(b,i):return struct.unpack_from(">Q",b,i)[0]
def boxes(b,start=0):
    p=start
    while p+8<=len(b):
        n=u32(b,p);tag=b[p+4:p+8];h=8
        if n==1:n=u64(b,p+8);h=16
        elif n==0:n=len(b)-p
        if n<h or p+n>len(b):raise ValueError("Invalid atom")
        yield tag,b[p+h:p+n]
        p+=n
def child(b,tag,start=0):
    return next((v for t,v in boxes(b,start) if t==tag),None)
def annexb(config,sample,kind):
    out=bytearray();start=b"\0\0\0\1"
    if kind=="h264":
        n=(config[4]&3)+1;p=6
        for count in (config[5]&31,):
            for _ in range(count):
                z=int.from_bytes(config[p:p+2],"big");p+=2;out+=start+config[p:p+z];p+=z
        count=config[p];p+=1
        for _ in range(count):
            z=int.from_bytes(config[p:p+2],"big");p+=2;out+=start+config[p:p+z];p+=z
    else:
        n=(config[21]&3)+1;p=23
        for _ in range(config[22]):
            p+=1;count=int.from_bytes(config[p:p+2],"big");p+=2
            for _ in range(count):
                z=int.from_bytes(config[p:p+2],"big");p+=2;out+=start+config[p:p+z];p+=z
    p=0
    while p+n<=len(sample):
        z=int.from_bytes(sample[p:p+n],"big");p+=n
        if z<1 or p+z>len(sample):raise ValueError("Invalid sample NAL")
        out+=start+sample[p:p+z];p+=z
    if p!=len(sample):raise ValueError("Truncated sample")
    return bytes(out)
def capture(url,duration_only=False):
    p=urlsplit(url)
    independent=p.hostname=="blogs.nvidia.com" and p.path=="/wp-content/uploads/2026/10/Robot_Hand_Video_Omniverse.mp4"
    if p.scheme!="https" or (p.hostname!="video.fosdem.org" and not independent) or p.username or p.password or p.port not in (None,443) or not p.path.endswith(".mp4"):raise ValueError("Unapproved source")
    def check(u):
        q=urlsplit(u)
        if independent:return q.scheme=="https" and q.hostname==p.hostname and q.path==p.path and not q.username and not q.password and q.port in (None,443)
        if q.scheme!="https" or q.username or q.password or q.port not in (None,443):return False
        if q.hostname=="video.fosdem.org":return unquote(q.path)==unquote(p.path)
        if q.hostname not in HOSTS:return False
        expected=unquote(HOSTS[q.hostname]+p.path);actual=unquote(q.path)
        if actual==expected:return True
        # Old FOSDEM rooms have a documented parenthetical name on official mirrors.
        bits=expected.rsplit("/",2)
        return len(bits)==3 and re.fullmatch(re.escape(bits[0]+"/"+bits[1])+r" \([A-Za-z0-9 ._-]{1,60}\)/"+re.escape(bits[2]),actual) is not None
    class Redirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,req,fp,code,msg,headers,newurl):
            if not check(newurl):raise ValueError("Unapproved mirror")
            q=urlsplit(newurl)
            clean=urlunsplit((q.scheme,q.netloc,quote(unquote(q.path),safe="/:@!$&'()*+,;=-._~"),q.query,""))
            return super().redirect_request(req,fp,code,msg,headers,clean)
    ctx=ssl.create_default_context();ctx.minimum_version=ssl.TLSVersion.TLSv1_3
    op=urllib.request.build_opener(urllib.request.ProxyHandler({}),Redirect(),urllib.request.HTTPSHandler(context=ctx))
    effective=urlunsplit((p.scheme,p.netloc,quote(unquote(p.path),safe="/:@!$&'()*+,;=-._~"),p.query,""));transfer=0
    def get(a,b):
        nonlocal effective,transfer
        if b<a or b-a+1>4*1024**2:raise ValueError("Range budget")
        req=urllib.request.Request(effective,headers={"Range":f"bytes={a}-{b}","Accept-Encoding":"identity","User-Agent":"Sovereign preview"})
        with op.open(req,timeout=8) as r:
            if not check(r.geturl()) or r.status!=206:raise ValueError("Range unsupported")
            m=re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)",r.headers.get("Content-Range",""))
            if not m:raise ValueError("Invalid range")
            start,end,size=map(int,m.groups())
            if start!=a or end>b or end>=size:raise ValueError("Unexpected range")
            data=r.read(end-start+2)
            if len(data)!=end-start+1:raise ValueError("Truncated range")
            effective=r.geturl();transfer+=len(data);return data,size
    head,size=get(0,65535);pos=0;moov=None
    for _ in range(32):
        if pos+8>size:break
        h=head[pos:pos+16] if pos+16<=len(head) else get(pos,min(size-1,pos+15))[0]
        n=u32(h,0);tag=h[4:8];hdr=8
        if n==1:n=u64(h,8);hdr=16
        elif n==0:n=size-pos
        if n<hdr or pos+n>size:raise ValueError("Invalid atom size")
        if tag==b"moov":
            if duration_only:
                offset=pos+hdr;end=pos+n
                for _ in range(32):
                    if offset+8>end:break
                    b=head[offset:offset+16] if offset+16<=len(head) else get(offset,min(end-1,offset+15))[0]
                    ln=u32(b,0);kind=b[4:8];hs=8
                    if ln==1:ln=u64(b,8);hs=16
                    elif ln==0:ln=end-offset
                    if ln<hs or offset+ln>end:raise ValueError("Invalid movie header")
                    if kind==b"mvhd":
                        a=offset+hs;z=min(offset+ln-1,a+47)
                        v=head[a:z+1] if z<len(head) else get(a,z)[0]
                        if v[0]==0:scale=u32(v,12);duration=u32(v,16)
                        elif v[0]==1:scale=u32(v,20);duration=u64(v,24)
                        else:raise ValueError("Unknown movie header version")
                        if scale and duration and duration not in (0xffffffff,0xffffffffffffffff):return duration/scale
                        raise ValueError("No actual movie duration")
                    offset+=ln
                raise ValueError("No movie header")
            if n>4*1024**2:raise ValueError("Metadata budget")
            moov=head[pos+hdr:pos+n] if pos+n<=len(head) else get(pos+hdr,pos+n-1)[0];break
        pos+=n
    if moov is None:raise ValueError("Missing moov")
    for tag,trak in boxes(moov):
        if tag!=b"trak":continue
        mdia=child(trak,b"mdia")
        if mdia is None:continue
        handler=child(mdia,b"hdlr")
        if not handler or handler[8:12]!=b"vide":continue
        stbl=child(child(mdia,b"minf"),b"stbl");break
    else:raise ValueError("Missing video track")
    stsd=child(stbl,b"stsd");entry=next(boxes(stsd,8))
    tag,body=entry
    if tag in (b"avc1",b"avc3"):kind="h264";config=child(body,b"avcC",78)
    elif tag in (b"hvc1",b"hev1"):kind="hevc";config=child(body,b"hvcC",78)
    else:raise ValueError("Unsupported codec "+str(tag))
    if not config:raise ValueError("Missing codec config")
    stss=child(stbl,b"stss");sample_no=u32(stss,8) if stss and u32(stss,4) else 1
    stsz=child(stbl,b"stsz");constant=u32(stsz,4);count=u32(stsz,8)
    if not 1<=sample_no<=count:raise ValueError("Invalid sample index")
    sz=lambda k:constant or u32(stsz,12+(k-1)*4)
    stco=child(stbl,b"stco");co64=child(stbl,b"co64")
    offsets=stco if stco is not None else co64
    chunks=u32(offsets,4)
    stsc=child(stbl,b"stsc");maps=[struct.unpack_from(">III",stsc,8+i*12) for i in range(u32(stsc,4))]
    seen=1;chunk=None
    for j,(first,per,desc) in enumerate(maps):
        end=maps[j+1][0] if j+1<len(maps) else chunks+1
        span=(end-first)*per
        if sample_no<seen+span:
            chunk=first+(sample_no-seen)//per
            first_sample=seen+(chunk-first)*per
            break
        seen+=span
    if chunk is None or desc!=1:raise ValueError("Unsupported sample mapping")
    offset=(u32(offsets,8+(chunk-1)*4) if stco is not None else u64(offsets,8+(chunk-1)*8))+sum(sz(k) for k in range(first_sample,sample_no))
    n=sz(sample_no)
    if n<1 or n>1024**2 or offset+n>size:raise ValueError("Sample budget")
    sample=head[offset:offset+n] if offset+n<=len(head) else get(offset,offset+n-1)[0]
    raw=annexb(config,sample,kind)
    r=subprocess.run([media.executable("ffmpeg"),"-hide_banner","-loglevel","error","-nostdin","-max_alloc","134217728","-protocol_whitelist","pipe","-threads","1","-f",kind,"-i","pipe:0","-an","-filter_threads","1","-vf","scale=320:-2","-frames:v","1","-threads","1","-c:v","mjpeg","-f","image2pipe","pipe:1"],input=raw,capture_output=True,timeout=10,creationflags=subprocess.CREATE_NO_WINDOW)
    if r.returncode or not r.stdout.startswith(b"\xff\xd8") or len(r.stdout)>250000:raise ValueError("Keyframe decode failed")
    return r.stdout,transfer
