"""Public thumbnail fetches only; bounded parallelism, image validation, atomic cache."""
import concurrent.futures, json, re, os, sys, tempfile, time, collections
from pathlib import Path
from urllib.parse import urlsplit
import feeds,thumb_store
ROOT=Path(__file__).resolve().parent
CACHE=ROOT/"thumbs"
MAX_BYTES=250_000

def fetch_one(item):
    key=item.get("id","")
    if not re.fullmatch(r"[0-9a-f]{64}",key):return key,"invalid-id",0
    if item.get("kind")!="VIDEO":return key,"no-preview",0
    p=CACHE/(key+".jpg")
    if thumb_store.has(key):return key,"cached",0
    try:
        vid=feeds.youtube_id(item["url"])
        if item.get("provider")=="FOSDEM":
            if urlsplit(item["url"]).path.lower().endswith(".mp4"):
                import fast_mp4_preview
                data,transfer=fast_mp4_preview.capture(item["url"])
            else:
                import preview_frames
                data,transfer=preview_frames.capture(item["url"])
        elif item["url"]=="https://blogs.nvidia.com/wp-content/uploads/2026/10/Robot_Hand_Video_Omniverse.mp4":
            import fast_mp4_preview
            data,transfer=fast_mp4_preview.capture(item["url"])
        elif item.get("provider")=="TIB":
            feeds.ALLOWED.add("av.tib.eu")
            u=item.get("thumb","")
            if not re.fullmatch(r"https://av\.tib\.eu/thumbnail/[0-9]+",u):raise ValueError("Invalid TIB preview")
            data=feeds.fetch(u,limit=MAX_BYTES,timeout=8);transfer=len(data)
        elif item.get("provider")=="Internet Archive":
            import urllib.request,ssl
            u=item.get("thumb","")
            if not re.fullmatch(r"https://archive\.org/services/img/[A-Za-z0-9_.-]+",u):raise ValueError("Invalid archive image")
            class Redirect(urllib.request.HTTPRedirectHandler):
                def redirect_request(self,req,fp,code,msg,headers,newurl):
                    q=urlsplit(newurl)
                    if q.scheme!="https" or q.username or q.password or q.port not in (None,443) or not (q.hostname=="archive.org" or re.fullmatch(r"(?:ia\d+|[a-z0-9-]+)\.archive\.org",q.hostname or "")):raise ValueError("Unapproved archive preview host")
                    return super().redirect_request(req,fp,code,msg,headers,newurl)
            ctx=ssl.create_default_context();ctx.minimum_version=ssl.TLSVersion.TLSv1_3
            op=urllib.request.build_opener(urllib.request.ProxyHandler({}),Redirect(),urllib.request.HTTPSHandler(context=ctx))
            with op.open(u,timeout=8) as r:data=r.read(MAX_BYTES+1)
            if len(data)>MAX_BYTES:raise ValueError("Image byte limit")
            transfer=len(data)
        else:
            url=item.get("thumb") or ""
            if vid:url="https://i.ytimg.com/vi/"+vid+"/mqdefault.jpg"
            elif not url:url=feeds.thumbnail_url(item)
            if not url:return key,"no-provider-preview",0
            data=feeds.fetch(url,limit=MAX_BYTES,timeout=6)
            transfer=len(data)
        from PySide6.QtGui import QImage
        im=QImage.fromData(data)
        if im.isNull() or im.width()<100 or im.height()<56 or im.width()>4096 or im.height()>4096:
            return key,"invalid-preview",0
        # YouTube's unavailable-image placeholder is 120x90; mqdefault is 320x180.
        if vid and im.width()<=120:return key,"provider-placeholder",0
        thumb_store.put(key,data)
        return key,"downloaded",transfer
    except Exception as e:return key,("HTTP "+str(e.code) if hasattr(e,"code") and isinstance(e.code,int) else type(e).__name__),0

def run(items,workers=6):
    stats=collections.Counter();total=0;results=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        for key,state,size in pool.map(fetch_one,items):
            stats[state]+=1;total+=size;results.append([key,state,size])
    return {"results":results,"counts":dict(stats),"bytes":total}

def main():
    mode=sys.argv[1]
    if mode=="batch":
        items=json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
        if not isinstance(items,list) or len(items)>24:raise ValueError("Invalid preview batch")
        result=run(items,4)
    elif mode=="prefill":
        import live_feed
        from public_index import Index
        idx=Index(ROOT/"public-catalog.sqlite")
        try:rows=list(idx.query())
        finally:idx.close()
        rows=[i for i in live_feed.ranked(rows,{}) if not thumb_store.has(i["id"]) and i.get("provider")!="FOSDEM"]
        limit=min(600,max(1,int(sys.argv[2])))
        result=run(rows[:limit],8)
        result["cache_total"]=thumb_store.conn().execute("SELECT count(*) FROM thumbs").fetchone()[0]
        (ROOT/"preview-prefill-audit.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    else:raise ValueError("Invalid mode")
    print(json.dumps({k:v for k,v in result.items() if k!="results"} if mode=="prefill" else result),flush=True)
if __name__=="__main__":main()
