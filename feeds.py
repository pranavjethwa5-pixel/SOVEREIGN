"""Explicit, bounded catalog fetches. No requests at import/startup."""
import json, re, ssl, urllib.request, urllib.parse, xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from datetime import datetime, timezone
import catalog
D=catalog.DOMAINS
DEFAULT_CHANNELS=[["UCSMOQeBJ2RAnuFungnQOxLg",D[6]],["UCSKUoczbGAcMld7HjpCR8OA",D[7]],["UC7_VGkwCoKfqh1eZEkzey3A",D[9]]]
ROOT=Path(__file__).resolve().parent
SEED=[
("Embedded Linux Security: The Good, the Bad and the Ugly","https://media.ccc.de/v/glt24-476-embedded-linux-security-the-good-the-bad-and-the-ugly",0,"CCC","Security issues in Linux-based embedded products."),
("Lessons from Building an Open-Architecture Secure Element","https://media.ccc.de/v/39c3-lessons-from-building-an-open-architecture-secure-element",0,"CCC","Hardware architecture and firmware verification."),
("JTAG/Serial/FLASH/PCB Embedded Reverse Engineering Tools and Techniques","https://media.ccc.de/v/27c3-4011-en-embedded_reverse_engineering",0,"CCC","Debug interfaces and hardware analysis."),
("Writing secure software","https://media.ccc.de/v/37c3-11811-writing_secure_software",1,"CCC","Security architecture and engineering choices."),
("Reverse Engineering of Embedded Devices","https://media.ccc.de/v/24c3-2166-en-embedded_devices_reverse_engineering",1,"CCC","Embedded device analysis; archival lecture."),
("Hacking washing machines","https://media.ccc.de/v/39c3-hacking-washing-machines",1,"CCC","Appliance control boards and firmware analysis."),
("SCADA - Gateway to (s)hell","https://media.ccc.de/v/34c3-8956-scada_-_gateway_to_s_hell",2,"CCC","Industrial gateways and security research."),
("Closing the Sim-to-Real Gap: Training Humanoids in 3D Gaussian Environments","https://www.youtube.com/watch?v=1XtBPY4i780",3,"NVIDIA Omniverse","Robot training, perception and physics simulation."),
("Introduction OPCF UA over MQTT by Alexander Allmendinger","https://www.youtube.com/watch?v=QrddT-s4W88",4,"OPC Foundation","Industrial publish/subscribe communication."),
("Underactuated Robotics - MIT - 01","https://www.youtube.com/watch?v=pZ5-yS4X0wg",5,"MIT course recording","Dynamics and feedback control."),
("From Pen Plotters to Robots: Geometry Nodes for Parametric Toolpathing","https://www.youtube.com/watch?v=QD6pp3p7WMM",6,"Blender Conference","Procedural toolpath generation for hardware."),
("Making a music video in geometry nodes for OK Go","https://www.youtube.com/watch?v=SQhJllRhOTU",6,"Blender Conference","Procedural production workflow."),
("Factory Digital Twin in NVIDIA Isaac Sim: Full Sim2Real Pipeline","https://www.youtube.com/watch?v=Rr96Cah_63U",7,"WIM Robotics","Factory simulation demonstration."),
("From Dynamic Positioning (DP) to Autocrossing, and Autodocking","https://www.youtube.com/watch?v=gWIV96by6L0",8,"Kongsberg Maritime","Marine positioning and automated docking."),
("How Much Data Does an F1 Car Generate?","https://www.youtube.com/watch?v=JDkePD2-scY",9,"Mercedes-AMG F1","Race data and telemetry overview."),
("Robot hand video - Omniverse","https://blogs.nvidia.com/wp-content/uploads/2026/10/Robot_Hand_Video_Omniverse.mp4",7,"NVIDIA Blog","Publisher-hosted robotics simulation clip."),
("Lessons learned from deploying boot security features on embedded systems","https://video.fosdem.org/2025/ub4136/fosdem-2025-5244-lessons-learned-from-deploying-boot-security-features-on-embedded-systems.av1.webm",0,"FOSDEM 2025","Direct conference recording; source AV1."),
("Building firmware with firmware-action","https://video.fosdem.org/2025/ub4136/fosdem-2025-5197-building-firmware-with-firmware-action.av1.webm",0,"FOSDEM 2025","Direct conference recording."),
("Build a Household Robot Workflow With NVIDIA Isaac and Cosmos","https://www.youtube.com/watch?v=QCpelD3TqWk",3,"NVIDIA Omniverse","CAD, ROS, simulation and robot deployment."),
]
KEYWORDS=[
("firmware","embedded","zephyr","rtos","microcontroller","secure element","kernel","device driver","risc-v","arm cortex"),
("security","cryptography","reverse engineering","vulnerability","sandbox","memory safety","ctf","exploit"),
("scada","industrial security","ot security","ics security","plc security","industrial control","iec 62443","industrial gateway"),
("robot","ros 2","ros2","slam","motion planning","kinematics","physical ai","humanoid"),
("opc ua","mqtt","modbus","iiot","industrial automation","fieldbus","industry 4.0","industrial ethernet","ethercat"),
("cyberphysical","cyber-physical","control system","feedback control","underactuated","real-time control","system identification"),
("blender","geometry nodes","procedural modeling","procedural modelling","cycles rendering","rigging"),
("digital twin","isaac sim","openusd","omniverse","sim-to-real","sim2real","physics simulation","gazebo"),
("marine automation","autodocking","dynamic positioning","autonomous ship","maritime","vessel automation"),
("formula 1","formula one","f1 car","motorsport","race telemetry","vehicle dynamics","race engineering")]
def classify(title,description=""):
    t=title.casefold(); d=description.casefold()
    scores=[sum(4 if k in t else 1 if k in d else 0 for k in ks) for ks in KEYWORDS]
    # Narrow technical matches only; avoid generic news, unrelated talks and hype.
    if max(scores)<4 or any(x in t for x in ("giveaway","reaction video","celebrity","daily vlog","#shorts")):return None
    return max(range(len(scores)),key=lambda i:scores[i]+(0.1 if i in (2,4,7,8,9) else 0))
def video(title,url,domain,channel,description="",kind="VIDEO",thumb="",rank=None):
    r=catalog.entry(title,url,D[domain] if isinstance(domain,int) else domain,kind)
    r.update(channel=channel[:160],description=description[:600],thumb=thumb,rank=rank if rank is not None else 50)
    return r
def youtube_id(url):
    p=urllib.parse.urlsplit(url)
    if p.hostname not in ("youtube.com","www.youtube.com","youtu.be"):return None
    v=p.path.strip("/") if p.hostname=="youtu.be" else urllib.parse.parse_qs(p.query).get("v",[""])[0]
    if p.path.startswith(("/shorts/","/embed/")):v=p.path.split("/")[2]
    return v if re.fullmatch(r"[A-Za-z0-9_-]{11}",v or "") else None
def seed():
    result=[]
    for title,url,d,channel,desc in SEED:
        vid=youtube_id(url)
        item=video(title,url,d,channel,desc,thumb=f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg" if vid else "",rank=90 if d in (0,2,4,7) else 80)
        result.append(item)
    return result
ALLOWED={"media.ccc.de","api.media.ccc.de","cdn.media.ccc.de","discourse.openrobotics.org","www.youtube.com","youtube.com","i.ytimg.com","vimeo.com","player.vimeo.com","i.vimeocdn.com","static.media.ccc.de","video.blender.org","video.fosdem.org","blogs.nvidia.com","api.github.com","export.arxiv.org"}
class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        check_url(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)
def check_url(url):
    p=urllib.parse.urlsplit(url)
    if p.scheme!="https" or p.hostname not in ALLOWED or p.username or p.password or p.port not in (None,443):
        raise ValueError("Blocked non-approved catalog host")
    return url
def fetch(url,limit=3_000_000,timeout=12):
    check_url(url)
    ctx=ssl.create_default_context(); ctx.minimum_version=ssl.TLSVersion.TLSv1_3
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),Redirect(),urllib.request.HTTPSHandler(context=ctx))
    req=urllib.request.Request(url,headers={"User-Agent":"Sovereign/0.3 (manual catalog fetch)","Accept-Encoding":"identity"})
    with opener.open(req,timeout=timeout) as r:
        check_url(r.geturl()); data=r.read(limit+1)
        if len(data)>limit:raise ValueError("Response exceeded byte limit")
        return data
class Links(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True);self.current=None;self.rows=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="a" and a.get("href","").startswith("https://vimeo.com/"):self.current=[a["href"],""]
    def handle_data(self,data):
        if self.current:self.current[1]+=data
    def handle_endtag(self,tag):
        if tag=="a" and self.current:self.rows.append(tuple(self.current));self.current=None
def roscon():
    data=json.loads(fetch("https://discourse.openrobotics.org/t/51241.json"))
    parser=Links();parser.feed(data["post_stream"]["posts"][0]["cooked"])
    rows=[]
    for url,title in parser.rows:
        if re.fullmatch(r"https://vimeo.com/\d+(?:/[A-Za-z0-9]+)?",url) and len(title.strip())>8 and not any(t in title.lower() for t in ("lightning","opening remarks","panel","rtest")):
            d=classify(title)
            if d is None:d=3
            rows.append(video(title.strip(),url,d,"ROSCon 2025","Conference recording",rank=75))
    return rows[:60]
def ccc():
    data=json.loads(fetch("https://api.media.ccc.de/public/events/recent"))
    rows=[]
    for e in data.get("events",[])[:100]:
        title=e.get("title") or ""; desc=e.get("description") or e.get("abstract") or ""
        if e.get("original_language") not in ("en","eng",None,""):continue
        d=classify(title,desc)
        url=e.get("frontend_link") or ""
        if d is None or not url.startswith("https://media.ccc.de/v/"):continue
        thumb=e.get("thumb_url") or ""
        if urllib.parse.urlsplit(thumb).hostname not in ALLOWED:thumb=""
        rows.append(video(title,url,d,"CCC",desc,thumb=thumb,rank=70))
    return rows[:40]
def youtube_feed(channel,domain):
    if not re.fullmatch(r"UC[A-Za-z0-9_-]{22}",channel):raise ValueError("Use a 24-character YouTube channel ID beginning UC")
    raw=fetch("https://www.youtube.com/feeds/videos.xml?channel_id="+channel,limit=1_000_000)
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():raise ValueError("Unsafe XML")
    root=ET.fromstring(raw);ns={"a":"http://www.w3.org/2005/Atom","yt":"http://www.youtube.com/xml/schemas/2015","m":"http://search.yahoo.com/mrss/"}
    rows=[]
    for e in root.findall("a:entry",ns):
        vid=e.findtext("yt:videoId","",ns); title=e.findtext("a:title","",ns); desc=e.findtext("m:group/m:description","",ns)
        if not re.fullmatch(r"[A-Za-z0-9_-]{11}",vid) or classify(title,desc) is None:continue
        rows.append(video(title,"https://www.youtube.com/watch?v="+vid,domain,e.findtext("a:author/a:name","YouTube",ns),desc,thumb="https://i.ytimg.com/vi/"+vid+"/hqdefault.jpg",rank=65))
    return rows
class Meta(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True);self.image=""
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="meta" and a.get("property")=="og:image":self.image=a.get("content","")
def thumbnail_url(item):
    url=item.get("thumb") or ""
    if url:return check_url(url)
    p=urllib.parse.urlsplit(item["url"])
    if p.hostname=="media.ccc.de":
        m=Meta();m.feed(fetch(item["url"],limit=700_000,timeout=7).decode("utf-8","replace"));return check_url(urllib.parse.urljoin(item["url"],m.image)) if m.image else ""
    if p.hostname=="vimeo.com":
        meta=json.loads(fetch("https://vimeo.com/api/oembed.json?"+urllib.parse.urlencode({"url":item["url"],"maxwidth":480}),limit=200_000,timeout=7))
        return check_url(meta.get("thumbnail_url","")) if meta.get("thumbnail_url") else ""
    return ""
def peertube():
    data=json.loads(fetch("https://video.blender.org/api/v1/video-channels/blender_channel/videos?start=0&count=25&sort=-publishedAt"))
    rows=[]
    for v in data.get("data",[]):
        title=v.get("name","");desc=v.get("description") or ""
        if not title or not re.fullmatch(r"[A-Za-z0-9_-]{8,80}",v.get("uuid","")):continue
        if classify(title,desc) is None and "conference" not in title.casefold():continue
        thumb=urllib.parse.urljoin("https://video.blender.org/",v.get("thumbnailPath") or "")
        if urllib.parse.urlsplit(thumb).hostname!="video.blender.org":thumb=""
        rows.append(video(title,"https://video.blender.org/videos/watch/"+v["uuid"],6,"Blender PeerTube",desc,thumb=thumb,rank=76))
    return rows[:25]
def refresh(subscriptions=()):
    rows=[]; status=[]
    for name,fn in [("ROSCon",roscon),("CCC",ccc),("Blender PeerTube",peertube)]+[("YouTube channel "+c,lambda c=c,d=d:youtube_feed(c,d)) for c,d in subscriptions[:10]]:
        try:
            new=fn();rows.extend(new);status.append(f"{name}: {len(new)} matches")
        except Exception as e:status.append(f"{name}: {type(e).__name__}: {str(e)[:140]}")
    return rows,status
def merge(*groups):
    out={}
    for group in groups:
        for item in group:out[item["id"]]=item
    return list(out.values())
def recommendation_key(i):
    return (-i.get("rank",40),i["title"].casefold())
