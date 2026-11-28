"""Bounded discovery via public provider catalogs; local ranking, no user tracking."""
import json, re, time, urllib.parse, datetime, concurrent.futures
from html.parser import HTMLParser
from collections import defaultdict, deque
from pathlib import Path
import feeds, catalog
D=catalog.DOMAINS
feeds.ALLOWED.update({"archive.fosdem.org","hn.algolia.com"})
CHANNELS=list(feeds.DEFAULT_CHANNELS)+[["UCfX55Sx5hEFjoC3cNs6mCUQ",D[0]],["UCjnmZw3h4XnpK3e5D2jvIGA",D[0]],["UCQgFyjO_YSSyoMsx6_HblPA",D[8]],["UCI_GT2-OMrsqqglv0JijHhw",D[2]]]
# Additional title terms, not blanket assignment by publisher.
EXTRA=[
("stm32","bootloader","embedded linux","low-level","linux drivers","yocto","buildroot","bare metal","cortex-m","u-boot","sbom","freertos"),
("binary exploitation","secure boot","side channel","fuzzing","cryptographic","memory corruption","security engineering"),
("operational technology","industrial cybersecurity","ics/ot","industrial network","plc","process safety"),
("robotics","robotic","roscon","autonomous navigation","robot perception","robot learning","moveit"),
("industrial iot","industrial internet","ethernet/ip","profinet","opc-ua","industrial edge","industrial protocol"),
("pid control","real-time systems","model predictive control","control theory","state estimation","real-time scheduling"),
("blender conference","geometry nodes","shader nodes","procedural animation","hard surface","3d modeling"),
("digital twins","simulation engineering","synthetic data","sim2real","robot simulation","physics engine"),
("ship automation","maritime automation","autonomous vessel","marine navigation","ship propulsion","marine control","marine robotics","marine engineering"),
("f1 telemetry","motorsport telemetry","race car","formula one","racecar","aerodynamics of f1","f1 engineering","racing engineering")]
def classify(title,desc=""):
    t=title.casefold(); d=desc.casefold()
    if any(x in t for x in ("giveaway","reaction video","daily vlog","celebrity","#shorts","subscribe now")):return None
    scores=[sum(4 if k in t else 1 if k in d else 0 for k in set(feeds.KEYWORDS[i]+EXTRA[i])) for i in range(len(D))]
    if max(scores)<4:return None
    return max(range(len(D)),key=lambda i:scores[i]+(.2 if i in (2,4,7,8,9) else 0))
class Events(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.row=False;self.col=-1;self.title=[];self.speakers=[];self.links=[];self.events=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="tr":self.row=True;self.col=-1;self.title=[];self.speakers=[];self.links=[]
        if self.row and tag=="td":self.col+=1
        if self.row and tag=="a":
            u=a.get("href","");p=urllib.parse.urlsplit(u)
            if p.scheme=="https" and p.hostname=="video.fosdem.org" and p.path.lower().endswith((".webm",".mp4")):self.links.append(u)
        if self.row and tag=="br" and self.col==0:self.title.append(" ")
    def handle_data(self,d):
        if self.row and self.col==0:self.title.append(d)
        if self.row and self.col==1:self.speakers.append(d)
    def handle_endtag(self,tag):
        if tag=="tr":
            if self.links:
                title=" ".join("".join(self.title).split())
                speakers=" ".join("".join(self.speakers).split())
                chosen=next((x for x in self.links if x.endswith(".mp4")),self.links[0])
                if title:self.events.append((title,speakers,chosen))
            self.row=False
def fosdem(year):
    parser=Events();parser.feed(feeds.fetch(f"https://archive.fosdem.org/{year}/schedule/events/",limit=6_000_000,timeout=15).decode("utf-8","replace"))
    rows=[]
    for title,speaker,url in parser.events:
        d=classify(title)
        if d is None:continue
        item=feeds.video(title[:240],url,d,"FOSDEM "+str(year),speaker or "Conference recording",rank=78)
        item["published"]=f"{year}-02-01";item["download_policy"]="conference";rows.append(item)
    return rows[:450]
def hn_page(domain,page):
    queries=("embedded linux","firmware security","industrial control","robotics","industrial automation","control theory","blender","digital twin","marine automation","formula 1 telemetry")
    # Use HN's public story-search API, never scrape platform pages.
    q=urllib.parse.urlencode({"query":queries[domain],"tags":"story","hitsPerPage":50,"page":page})
    data=json.loads(feeds.fetch("https://hn.algolia.com/api/v1/search?"+q,limit=1_800_000,timeout=10))
    rows=[]
    for h in data.get("hits",[]):
        u=h.get("url") or "";title=h.get("title") or ""
        if not title or not feeds.youtube_id(u):continue
        d=classify(title)
        if d is None:continue
        vid=feeds.youtube_id(u);item=feeds.video(title,"https://www.youtube.com/watch?v="+vid,d,"Hacker News recommendation","Community-submitted technical video",thumb="https://i.ytimg.com/vi/"+vid+"/hqdefault.jpg",rank=70)
        item["published"]=str(h.get("created_at",""))[:10];item["community_points"]=min(500,max(0,h.get("points") or 0));rows.append(item)
    return rows
def peer_page(page):
    data=json.loads(feeds.fetch(f"https://video.blender.org/api/v1/video-channels/blender_channel/videos?start={page*25}&count=25&sort=-publishedAt",timeout=10))
    rows=[]
    for v in data.get("data",[]):
        t=v.get("name",""); ident=v.get("uuid","")
        if not t or not re.fullmatch(r"[A-Za-z0-9_-]{8,80}",ident):continue
        desc=v.get("description") or ""
        if classify(t,desc) is None and "conference" not in t.lower():continue
        thumb=urllib.parse.urljoin("https://video.blender.org/",v.get("thumbnailPath") or "")
        if urllib.parse.urlsplit(thumb).hostname!="video.blender.org":thumb=""
        i=feeds.video(t,"https://video.blender.org/videos/watch/"+ident,6,"Blender PeerTube",desc,thumb=thumb,rank=76)
        i["published"]=str(v.get("publishedAt",""))[:10];rows.append(i)
    return rows
def channel_feed(cid,topic):
    import xml.etree.ElementTree as ET
    if not re.fullmatch(r"UC[A-Za-z0-9_-]{22}",cid):raise ValueError("Invalid channel ID")
    raw=feeds.fetch("https://www.youtube.com/feeds/videos.xml?channel_id="+cid,limit=1_000_000)
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():raise ValueError("Unsafe XML")
    ns={"a":"http://www.w3.org/2005/Atom","yt":"http://www.youtube.com/xml/schemas/2015","m":"http://search.yahoo.com/mrss/"}
    rows=[]
    for e in ET.fromstring(raw).findall("a:entry",ns):
        vid=e.findtext("yt:videoId","",ns);title=e.findtext("a:title","",ns);desc=e.findtext("m:group/m:description","",ns)
        d=classify(title,desc)
        if d is None or not re.fullmatch(r"[A-Za-z0-9_-]{11}",vid):continue
        i=feeds.video(title[:240],"https://www.youtube.com/watch?v="+vid,d,e.findtext("a:author/a:name","YouTube",ns),desc,thumb="https://i.ytimg.com/vi/"+vid+"/hqdefault.jpg",rank=73)
        i["published"]=e.findtext("a:published","",ns)[:10];rows.append(i)
    return rows
def discover(subs,cycle=0,archive=True):
    jobs=[("ROSCon",feeds.roscon),("CCC",feeds.ccc),("Blender PeerTube",lambda:peer_page(cycle%12))]
    if archive:jobs += [("FOSDEM 2026",lambda:fosdem(2026)),("FOSDEM 2025",lambda:fosdem(2025))]
    else:jobs += [("FOSDEM archive",lambda:fosdem(2026))]
    jobs += [("YouTube "+c,lambda c=c,d=d:channel_feed(c,d)) for c,d in subs[:20]]
    jobs += [("HN "+D[d],lambda d=d:hn_page(d,(cycle//2)%10)) for d in range((cycle%2)*5,(cycle%2)*5+5)]
    rows=[];notes=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        futures={ex.submit(fn):name for name,fn in jobs}
        for f in concurrent.futures.as_completed(futures):
            name=futures[f]
            try:
                new=f.result();rows.extend(new);notes.append(f"{name}: {len(new)}")
            except Exception as e:notes.append(f"{name}: {type(e).__name__}: {str(e)[:100]}")
    return rows,notes
def merge(old,new):
    # Preserve discovery date on repeated refreshes. Canonical YouTube ID dedup.
    result={}
    for i in old+new:
        if i.get("domain") not in D or i.get("kind")!="VIDEO":continue
        if not re.fullmatch(r"[0-9a-f]{64}",str(i.get("id",""))):continue
        key=feeds.youtube_id(i["url"]) or i["id"]
        if key in result:
            prior=result[key];v={**prior,**i}
            v["id"]=prior["id"];v["added"]=prior.get("added",i.get("added",""));v["first_seen"]=prior.get("first_seen",prior.get("added",""));v["rank"]=max(prior.get("rank",40),i.get("rank",40))
            for field in ("published","thumb","description"):
                if not v.get(field):v[field]=prior.get(field,"")
            result[key]=v
        else:
            v=dict(i);v.setdefault("first_seen",i.get("added",""));result[key]=v
    return list(result.values())[:20000]
def score(item,db,now=None):
    now=now or time.time()
    history=db.get("history",{});prefs=db.get("topic_interest",{});channel=db.get("channel_interest",{})
    base=float(item.get("rank",50))
    text=(item.get("title","")+" "+item.get("description","")).lower()
    depth=sum(1 for k in ("architecture","implementation","engineering","analysis","debug","performance","protocol","firmware","simulation","design","security","control","verification") if k in text)
    date=item.get("published","")
    try:age=max(0,(datetime.datetime.now(datetime.timezone.utc).date()-datetime.date.fromisoformat(date)).days);fresh=12/(1+age/45)
    except Exception:fresh=0
    h=history.get(item["id"],{})
    return base+min(12,depth*1.8)+fresh+min(15,prefs.get(item["domain"],0)*1.6)+min(9,channel.get(item.get("channel",""),0)*1.5)+min(8,item.get("community_points",0)/20)-(18 if h.get("opened",0) else 0)
def ranked(rows,db,topic="ALL"):
    if topic!="ALL":return sorted(rows,key=lambda i:(-score(i,db),i["title"].casefold()))
    # Interleave topic queues to keep one large conference from dominating the feed.
    groups=defaultdict(list)
    for i in rows:groups[i["domain"]].append(i)
    queues={k:deque(sorted(v,key=lambda i:(-score(i,db),i["title"].casefold()))) for k,v in groups.items()}
    out=[]
    while queues:
        for k in sorted(queues,key=lambda k:-score(queues[k][0],db)):
            out.append(queues[k].popleft())
            if not queues[k]:del queues[k]
    return out
def record(db,item,action):
    if item.get("kind")!="VIDEO":return
    h=db.setdefault("history",{}).setdefault(item["id"],{})
    h[action]=h.get(action,0)+1;h["last"]=time.time()
    for field,key in (("topic_interest",item["domain"]),("channel_interest",item.get("channel",""))):
        if key:
            p=db.setdefault(field,{});p[key]=min(25,p.get(key,0)+(2 if action=="saved" else 1))
def similar(rows,item,db):
    words=set(re.findall(r"[a-z0-9-]{4,}",item["title"].lower()))
    matches=[i for i in rows if i["id"]!=item["id"] and i["domain"]==item["domain"]]
    return sorted(matches,key=lambda i:-(score(i,db)+7*len(words&set(re.findall(r"[a-z0-9-]{4,}",i["title"].lower())))))
