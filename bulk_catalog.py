"""Public metadata-only catalog expansion. No video downloads or credential access."""
import sys, json, re, subprocess, time, concurrent.futures, collections
from pathlib import Path
import feeds, live_feed, media, catalog
ROOT=Path(__file__).resolve().parent
D=catalog.DOMAINS
# label, official channel handle or ID, fallback topic only for specialist channels, entry budget
CHANNELS=[
("DEF CON","@DEFCONConference",1,950),("USENIX","@USENIX",None,900),
("Black Hat","@BlackHatOfficialYT",1,650),("LiveOverflow","@LiveOverflow",1,250),
("John Hammond","@JohnHammond010",1,400),("Low Level","@LowLevelLearning",None,400),
("Linux Foundation","UCfX55Sx5hEFjoC3cNs6mCUQ",None,900),("STMicroelectronics","UCjnmZw3h4XnpK3e5D2jvIGA",None,750),
("Zephyr Project","@ZephyrProject",0,350),("Memfault","@Memfault",0,250),
("Blender","UCSMOQeBJ2RAnuFungnQOxLg",6,900),("Blender Studio","@BlenderStudio",6,500),
("NVIDIA Omniverse","UCSKUoczbGAcMld7HjpCR8OA",None,600),
("Open Robotics","@OpenRobotics",3,450),("Robotics and AI","@TheConstruct",3,400),
("OPC Foundation","@OPCFoundation",4,350),("Eclipse IoT","@EclipseIoT",4,250),
("ICS Village","UCI_GT2-OMrsqqglv0JijHhw",2,450),("S4","@S4Events",2,400),
("Dragos","@DragosInc",2,400),("Kongsberg Maritime","UCQgFyjO_YSSyoMsx6_HblPA",None,450),
("Wartsila","@wartsila",None,400),("Mercedes-AMG F1","UC7_VGkwCoKfqh1eZEkzey3A",None,550),
("Driver61","@Driver61",None,500),("Racecar Engineering","@RacecarEngineering",None,350),
("MIT OCW","@mitocw",None,750),("Brian Douglas","@BrianBDouglas",5,300),
("Phil's Lab","@PhilsLab",0,400),("Art of Electronics","@AndreasSpiess",None,400),
("Siemens","@Siemens",None,400)]
# More specific match terms for topic balance.
SUBS=[
{"Firmware / RTOS":("firmware","rtos","freertos","zephyr","bare metal","bootloader"),"Microcontrollers":("stm32","esp32","microcontroller","risc-v","cortex","arduino"),"Embedded Linux":("embedded linux","yocto","buildroot","kernel","driver","linux"),"PCB / interfaces":("pcb","jtag","spi","i2c","uart","hardware design","electronics")},
{"Reverse engineering":("reverse engineering","binary","debugger","disassembly","malware"),"Cryptography":("cryptograph","encryption","cipher","tls","pki"),"Software security":("exploit","vulnerability","fuzz","memory safety","web security","bug bounty"),"CTF / research":("ctf","def con","black hat","hacking","security research")},
{"OT / ICS security":("ics","scada","ot security","industrial security","industrial cybersecurity"),"PLC / networks":("plc","modbus","industrial network","fieldbus","protocol"),"Safety / resilience":("safety","resilience","risk","incident","detection")},
{"Motion / control":("motion","kinematic","actuator","control","manipulation"),"ROS / ROS 2":("ros","roscon","moveit","nav2"),"Perception / SLAM":("slam","perception","lidar","vision","localization"),"Physical AI":("humanoid","robot learning","physical ai","sim-to-real","autonomous")},
{"Industrial protocols":("opc","mqtt","modbus","ethercat","profinet","fieldbus"),"Factory automation":("factory","plc","industrial automation","production","industry 4"),"Edge / IIoT":("iot","iiot","edge","sensor","gateway")},
{"Feedback / PID":("pid","feedback","control theory","control system"),"Modeling / estimation":("state estimation","kalman","system identification","dynamics","model predictive"),"Real-time systems":("real-time","realtime","scheduling","cyberphysical","cyber-physical")},
{"Geometry Nodes":("geometry nodes","procedural","node"),"Modeling / CAD":("modeling","modelling","hard surface","sculpt","cad"),"Animation / rigging":("rigging","animation","motion capture"),"Rendering / materials":("render","cycles","shader","material","lighting","composit")},
{"Digital twins":("digital twin","openusd","usd","factory"),"Physics simulation":("physics","simulation","gazebo","isaac sim","sim2real"),"Synthetic data":("synthetic data","omniverse","training","sim-to-real")},
{"Dynamic positioning":("dynamic positioning","station keeping","dp system","autodocking"),"Marine control":("vessel","ship","marine","maritime","bridge","navigation"),"Propulsion / energy":("propulsion","thruster","power","engine","fuel")},
{"Aerodynamics":("aero","downforce","drag","wind tunnel","wing"),"Telemetry / data":("telemetry","data","sensor","simulation","strategy"),"Vehicle dynamics":("suspension","brake","tyre","tire","chassis","vehicle dynamics"),"Powertrain":("powertrain","engine","hybrid","gearbox","ers")}]
TECH_EXTRA=[("embedded","electronics","microcontroller","pcb","firmware","rtos","fpga","verilog","device driver","boot","kernel"),
("security","hack","exploit","malware","vulnerability","reverse engineer","cryptograph","ctf","pentest","phishing","ransomware","forensic"),
("industrial cyber","ics security","ot security","industrial control","scada","plc security","ics village"),
("robot","roscon","slam","moveit","nav2","kinematic","manipulation","autonomous robot"),
("opc ua","mqtt","industrial iot","iiot","factory automation","industry 4.0","industrial automation","modbus","ethercat"),
("control theory","pid control","feedback control","state space","state-space","kalman filter","control system","cyber-physical","cyberphysical"),
("blender","geometry nodes","3d modeling","rigging","procedural","cycles","shader"),
("digital twin","isaac sim","omniverse","openusd","physics simulation","synthetic data","sim-to-real"),
("maritime automation","marine automation","ship automation","dynamic positioning","autodocking","autonomous vessel","propulsion system","vessel control","marine engine","marine technology"),
("f1 car","formula 1","formula one","racecar","race car","motorsport","race engineering","f1 engineering","aerodynamics","downforce","race telemetry","race strategy")]
def topic(title,fallback):
    s=title.casefold()
    if any(x in s for x in ("#shorts","giveaway","reaction video","daily vlog","subscribe now","happy holidays","welcome to","opening remarks","closing remarks","event recap","highlights of","best moments","trailer","teaser")):return None
    a=[sum(1 for x in terms if x in s) for terms in TECH_EXTRA]
    if max(a)>0:return max(range(10),key=lambda n:(a[n],n in (2,4,7,8,9)))
    return fallback
def subcategory(item):
    t=(item.get("title","")+" "+item.get("description","")).casefold()
    m=SUBS[D.index(item["domain"])]
    scores={k:sum(x in t for x in terms) for k,terms in m.items()}
    return max(scores,key=scores.get) if max(scores.values()) else "Other technical talks"
def channel(spec):
    label,ident,fallback,limit=spec
    path="channel/"+ident if ident.startswith("UC") else ident
    url="https://www.youtube.com/"+path+"/videos"
    args=[media.executable("yt-dlp"),"--ignore-config","--no-plugin-dirs","--no-cookies","--no-cookies-from-browser","--no-cache-dir","--flat-playlist","--playlist-end",str(limit),"--dump-single-json","--socket-timeout","12","--retries","1","--extractor-retries","1","--",url]
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=100,creationflags=subprocess.CREATE_NO_WINDOW)
    if p.returncode:raise RuntimeError(p.stderr[-240:].strip())
    data=json.loads(p.stdout);rows=[]
    real=data.get("channel") or data.get("uploader") or data.get("title") or label
    for e in data.get("entries",[]):
        if not isinstance(e,dict):continue
        vid=e.get("id","");t=e.get("title","");duration=e.get("duration")
        if not re.fullmatch(r"[A-Za-z0-9_-]{11}",vid) or not t or (duration is not None and duration<120):continue
        if t.lower() in ("[private video]","[deleted video]") or e.get("live_status")=="is_upcoming":continue
        d=topic(t,fallback)
        if d is None:continue
        i=feeds.video(t[:240],"https://www.youtube.com/watch?v="+vid,d,str(real)[:160],"",thumb="https://i.ytimg.com/vi/"+vid+"/hqdefault.jpg",rank=72)
        if duration:i["duration"]=duration
        i["subcategory"]=subcategory(i);rows.append(i)
    return rows,str(real)
def fos(year):
    rows=live_feed.fosdem(year)
    return rows,"FOSDEM "+str(year)
def peer(page):
    rows=live_feed.peer_page(page)
    return rows,"PeerTube "+str(page)
def merge_all(old,new):
    by={}
    for i in old+new:
        if i.get("kind")!="VIDEO" or i.get("domain") not in D:continue
        key=feeds.youtube_id(i["url"]) or i["id"]
        if key in by:
            prior=by[key];v={**prior,**i};v["id"]=prior["id"];v["added"]=prior.get("added",i.get("added",""));v["rank"]=max(prior.get("rank",40),i.get("rank",40))
            for k in ("description","published","thumb"):
                if not v.get(k):v[k]=prior.get(k,"")
            by[key]=v
        else:by[key]=dict(i)
    for i in by.values():i["subcategory"]=subcategory(i)
    return list(by.values())
def main():
    dest=ROOT/"catalog-seed.json";before=json.loads(dest.read_text(encoding="utf-8"));old=before["items"];allrows=old[:];notes=[]
    tasks=[(label,lambda s=s:channel(s)) for s in CHANNELS for label in [s[0]]]+[(f"FOSDEM {y}",lambda y=y:fos(y)) for y in range(2013,2025)]+[(f"PeerTube {p}",lambda p=p:peer(p)) for p in range(2,18)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
        jobs={ex.submit(fn):name for name,fn in tasks}
        for f in concurrent.futures.as_completed(jobs):
            name=jobs[f]
            try:
                rows,actual=f.result();allrows=merge_all(allrows,rows);note=f"{name} ({actual}): {len(rows)} / total {len(allrows)}"
            except Exception as e:note=f"{name}: {type(e).__name__} {str(e)[:180]}"
            notes.append(note);print(note,flush=True)
            pending=ROOT/"bulk-progress.json"
            pending.write_text(json.dumps({"items":allrows,"notes":notes},ensure_ascii=False),encoding="utf-8")
    new_ids=sorted({i["id"] for i in allrows}-{i["id"] for i in old})
    tmp=dest.with_suffix(".tmp");tmp.write_text(json.dumps({**before,"items":allrows,"notes":notes,"new_ids":new_ids},ensure_ascii=False),encoding="utf-8");tmp.replace(dest)
    print("FINAL",len(allrows),"NEW",len(new_ids),dict(collections.Counter(i["domain"] for i in allrows)),flush=True)
if __name__=="__main__":main()
