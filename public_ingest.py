"""Public catalog ingestion. Explicit execution, no login or cookies. API keys never logged."""
import sys,json,os,time,concurrent.futures as cf,urllib.parse,urllib.request,ssl,re,hashlib,datetime
from pathlib import Path
import feeds,catalog,live_feed,public_taxonomy as tax
from public_index import Index
ROOT=Path(__file__).parent
# Broad educational and specialist publishers. Handles are discovery candidates, not verified catalog counts.
SOURCES=[
("NPTEL","UC640y4UvDAlya_WOj5U4pfA"),("NPTEL IIT Delhi","UC2f8Yv7uTOwRqecRZbgsAuA"),("MIT OpenCourseWare","@mitocw"),("Stanford","@stanford"),("Stanford Online","@stanfordonline"),("UC Berkeley","@ucberkeley"),("Harvard CS50","@cs50"),("Computerphile","@Computerphile"),("Numberphile","@numberphile"),("3Blue1Brown","@3blue1brown"),("The Linux Foundation","@linuxfoundation"),("Zephyr Project","@ZephyrProject"),("STMicroelectronics","@STMicroelectronics"),("Phil's Lab","@PhilsLab"),("EEVblog","@EEVblog"),("FOSDEM","@FOSDEM"),("RISC-V International","@RISCVInternational"),("Low Level","@LowLevelLearning"),("CppCon","@CppCon"),("C++Now","@CppNow"),("Rust Foundation","@RustFoundation"),("LLVM","@LLVMPROJ"),("USENIX","@USENIX"),("CNCF","@cncf"),("Kubernetes","@kubernetescommunity"),("PostgreSQL","@PostgreSQL"),("ACM","@ACM"),("NVIDIA Developer","@NVIDIADeveloper"),("NVIDIA Omniverse","@NVIDIAOmniverse"),("IEEE","@IEEE"),("DEF CON","@DEFCONConference"),("Black Hat","@BlackHatOfficialYT"),("LiveOverflow","@LiveOverflow"),("S4","@S4Events"),("Dragos","@DragosInc"),("ICS Village","@ICSVillage"),("Open Robotics","@OpenRobotics"),("The Construct","@TheConstruct"),("Boston Dynamics","@BostonDynamics"),("Brian Douglas","@BrianBDouglas"),("OPC Foundation","@OPCFoundation"),("RealPars","@realpars"),("Siemens","@Siemens"),("ABB","@ABB"),("Kongsberg Maritime","@KongsbergMaritime"),("Wartsila","@wartsila"),("NASA","@NASA"),("ESA","@EuropeanSpaceAgency"),("CERN","@CERN"),("Fermilab","@fermilab"),("NIST","@NIST"),("KYLE.ENGINEERS","@KYLEENGINEERS"),("Driver61","@Driver61"),("Engineering Explained","@EngineeringExplained"),("ANSYS","@Ansys"),("FreeCAD","@FreeCAD"),("OpenFOAM","@OpenFOAM"),("RF","@w2aew"),("MATLAB","@MATLAB"),("Sixty Symbols","@sixtysymbols"),("PyData","@PyDataTV"),("PyCon US","@PyConUS"),("NeurIPS","@NeurIPS"),("Hugging Face","@HuggingFace"),("DeepLearningAI","@Deeplearningai"),("Blender","@BlenderOfficial"),("Blender Studio","@BlenderStudio"),("GDC","@Gdconf"),("Unreal Engine","@UnrealEngine"),("Godot","@GodotEngine"),("ACM SIGGRAPH","@ACMSIGGRAPH"),("CHI","@acmsigchi")]
def item(title,url,domain,sub,channel,provider,thumb="",description="",published=""):
    u=catalog.normalize(url)
    return {"id":hashlib.sha256(u.encode()).hexdigest(),"title":title[:240],"url":u,"kind":"VIDEO","domain":domain,"subcategory":sub,"provider":provider,"channel":channel[:160],"description":description[:600],"thumb":thumb,"published":published[:10],"added":datetime.datetime.now(datetime.timezone.utc).isoformat(),"rank":76}
def fosdem(year):
    feeds.ALLOWED.add("archive.fosdem.org")
    p=live_feed.Events();p.feed(feeds.fetch(f"https://archive.fosdem.org/{year}/schedule/events/",limit=8_000_000,timeout=12).decode("utf-8","replace"))
    out=[]
    for title,speaker,url in p.events:
        c=tax.classify(title)
        if c:out.append(item(title,url,*c,"FOSDEM "+str(year),"FOSDEM",description=speaker,published=f"{year}-02-01"))
    return out
def rss(cid):
    import xml.etree.ElementTree as ET
    if not re.fullmatch(r"UC[A-Za-z0-9_-]{22}",cid):raise ValueError("Invalid channel ID")
    raw=feeds.fetch("https://www.youtube.com/feeds/videos.xml?channel_id="+cid,limit=1_000_000,timeout=10)
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():raise ValueError("Unsafe XML")
    ns={"a":"http://www.w3.org/2005/Atom","yt":"http://www.youtube.com/xml/schemas/2015","m":"http://search.yahoo.com/mrss/"}
    out=[]
    for e in ET.fromstring(raw).findall("a:entry",ns):
        vid=e.findtext("yt:videoId","",ns);t=e.findtext("a:title","",ns);desc=e.findtext("m:group/m:description","",ns)
        c=tax.classify(t,desc)
        if c and re.fullmatch(r"[A-Za-z0-9_-]{11}",vid):
            out.append(item(t,"https://www.youtube.com/watch?v="+vid,*c,e.findtext("a:author/a:name","YouTube",ns),"YouTube","https://i.ytimg.com/vi/"+vid+"/mqdefault.jpg",desc,e.findtext("a:published","",ns)))
    return out
def public_refresh(idx,subs=(),cycle=0,initial=False):
    tasks=[(f"FOSDEM {y}",lambda y=y:fosdem(y)) for y in (range(2013,2027) if initial else [2026])]
    ids={c for _,c in SOURCES if c.startswith("UC")}|{c for c,_ in feeds.DEFAULT_CHANNELS+live_feed.CHANNELS}
    ids|={c for c,_ in subs if re.fullmatch(r"UC[A-Za-z0-9_-]{22}",c)}
    tasks.extend((c,lambda c=c:rss(c)) for c in sorted(ids))
    notes=[];new=[]
    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        jobs={ex.submit(fn):name for name,fn in tasks}
        for f in cf.as_completed(jobs):
            try:
                rows=f.result();added=[i for i in rows if not idx.has(i["id"])];n=idx.import_rows(added);new.extend(i["id"] for i in added);note=f"{jobs[f]}: {len(rows)} matched / {n} new"
            except Exception as e:note=f"{jobs[f]}: {type(e).__name__}"
            notes.append(note);print(note,flush=True)
    return new,notes
def api_fetch(resource,params,key):
    if resource not in ("channels","playlistItems","videos"):raise ValueError("Invalid API resource")
    uri="https://www.googleapis.com/youtube/v3/"+resource+"?"+urllib.parse.urlencode({**params,"key":key})
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*a,**k):raise ValueError("API redirect refused")
    ctx=ssl.create_default_context();ctx.minimum_version=ssl.TLSVersion.TLSv1_3
    op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),urllib.request.HTTPSHandler(context=ctx))
    try:
        with op.open(uri,timeout=20) as r:
            b=r.read(3_000_001)
            if len(b)>3_000_000:raise ValueError("API response limit")
            return json.loads(b)
    except urllib.error.HTTPError as e:raise RuntimeError(f"YouTube API HTTP {e.code}") from None
def api_import(idx,key,budget=500):
    """Official API uploads pagination, with resumable per-channel cursor and request budget."""
    calls=0;added=0
    for label,handle in SOURCES:
        if calls+3>budget:break
        statekey="cursor:"+handle
        prior=idx.db.execute("SELECT v FROM meta WHERE k=?",(statekey,)).fetchone()
        state=json.loads(prior[0]) if prior else {}
        if state.get("done"):continue
        if not state.get("playlist"):
            p={"part":"contentDetails,snippet",("id" if handle.startswith("UC") else "forHandle"):handle}
            data=api_fetch("channels",p,key);calls+=1
            if not data.get("items"):print("UNRESOLVED",label,flush=True);continue
            ch=data["items"][0];state={"playlist":ch["contentDetails"]["relatedPlaylists"]["uploads"],"channel":ch["snippet"]["title"],"page":""}
        while calls+2<=budget:
            p={"part":"snippet,contentDetails","playlistId":state["playlist"],"maxResults":50}
            if state["page"]:p["pageToken"]=state["page"]
            data=api_fetch("playlistItems",p,key);calls+=1
            ids=[x["contentDetails"]["videoId"] for x in data.get("items",[]) if x.get("contentDetails",{}).get("videoId")]
            if ids:
                detailed=api_fetch("videos",{"part":"snippet,status,contentDetails","id":",".join(ids)},key);calls+=1
                rows=[]
                for v in detailed.get("items",[]):
                    if v.get("status",{}).get("privacyStatus")!="public" or not v.get("status",{}).get("embeddable"):continue
                    s=v["snippet"];t=s["title"];desc=s.get("description","");c=tax.classify(t,desc)
                    if not c:continue
                    thumbs=s.get("thumbnails",{});thumb=(thumbs.get("medium") or thumbs.get("default") or {}).get("url","")
                    rows.append(item(t,"https://www.youtube.com/watch?v="+v["id"],*c,s.get("channelTitle",state["channel"]),"YouTube",thumb,desc,s.get("publishedAt","")))
                added+=idx.import_rows(rows)
            state["page"]=data.get("nextPageToken","");state["done"]=not bool(state["page"])
            with idx.db:idx.db.execute("INSERT OR REPLACE INTO meta VALUES(?,?)",(statekey,json.dumps(state)))
            print("API",state["channel"],"requests",calls,"new",added,flush=True)
            if state["done"]:break
    return added
def main():
    idx=Index(ROOT/"public-catalog.sqlite")
    mode=sys.argv[1]
    if mode=="bootstrap":
        seed=ROOT/"catalog-seed.json"
        if seed.is_file():
            rows=json.loads(seed.read_text(encoding="utf-8"))["items"]
            print("BASE IMPORT",idx.import_rows(rows,True),flush=True)
        else:print("Using installed catalog",flush=True)
        new,notes=public_refresh(idx,initial=True)
    elif mode=="refresh":
        new,notes=public_refresh(idx,json.loads(sys.argv[2]),int(sys.argv[3]))
    elif mode=="api":
        key=os.environ.get("SOVEREIGN_YOUTUBE_API_KEY","")
        if not key:raise SystemExit("Set SOVEREIGN_YOUTUBE_API_KEY locally; no key supplied.")
        print("API_ADDED",api_import(idx,key,min(5000,int(sys.argv[2]))),flush=True);new=[];notes=[]
    else:raise ValueError("Unknown mode")
    report={"total":len(idx.query()),"new_ids":new,"notes":notes,"categories":idx.stats()}
    tmp=ROOT/"public-refresh.tmp";tmp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8");tmp.replace(ROOT/"public-refresh.json")
    print("TOTAL",report["total"],"CATEGORIES",len(report["categories"]),flush=True);idx.close()
if __name__=="__main__":main()
