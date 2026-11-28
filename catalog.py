"""Source registry, deterministic local filtering and explicit manual ingestion."""
from urllib.parse import urlsplit, urlunsplit, parse_qs, urlencode
from hashlib import sha256
from datetime import datetime, timezone

DOMAINS = ("Embedded systems", "Cybersecurity", "Industrial cybersecurity", "Robotics / physical AI", "IoT / IIoT / Industry 4.0", "Cyberphysical systems", "Blender / procedural 3D", "Digital twins / simulation", "Marine automation", "F1 engineering")
# Directory entries are sources, not video recommendations or verified quality scores.
SOURCES = [
("FOSDEM", "https://fosdem.org/", 0), ("Zephyr Project", "https://www.zephyrproject.org/", 0),
("STMicroelectronics", "https://www.st.com/", 0), ("Linux Foundation", "https://www.linuxfoundation.org/", 0),
("CCC media", "https://media.ccc.de/", 1), ("DEF CON", "https://defcon.org/", 1),
("ICS Village", "https://www.icsvillage.com/", 2), ("Dragos", "https://www.dragos.com/", 2),
("ROSCon", "https://roscon.ros.org/", 3), ("ROS", "https://www.ros.org/", 3),
("NVIDIA Isaac Sim", "https://developer.nvidia.com/isaac/sim", 3),
("OPC Foundation", "https://opcfoundation.org/", 4), ("Eclipse IoT", "https://iot.eclipse.org/", 4),
("Siemens", "https://www.siemens.com/", 4), ("MIT OpenCourseWare", "https://ocw.mit.edu/", 5),
("Blender Conference", "https://conference.blender.org/", 6), ("Blender Studio", "https://studio.blender.org/", 6),
("OpenUSD", "https://openusd.org/", 7), ("NVIDIA Omniverse", "https://developer.nvidia.com/omniverse", 7),
("Kongsberg Maritime", "https://www.kongsberg.com/maritime/", 8), ("Wartsila", "https://www.wartsila.com/", 8),
("Racecar Engineering", "https://www.racecar-engineering.com/", 9), ("Formula 1", "https://www.formula1.com/", 9),
]
PLATFORMS = {"youtube.com":"YouTube", "youtu.be":"YouTube", "x.com":"X", "twitter.com":"X",
"instagram.com":"Instagram", "github.com":"GitHub", "reddit.com":"Reddit", "vimeo.com":"Vimeo",
"arxiv.org":"arXiv", "news.ycombinator.com":"Hacker News", "media.ccc.de":"CCC",
"fosdem.org":"FOSDEM", "ocw.mit.edu":"MIT OCW", "peertube.tv":"PeerTube", "video.blender.org":"PeerTube"}
TRACKING = {"fbclid","gclid","igsh","igshid","si","ref_src","ref_url","mc_cid","mc_eid"}
def normalize(raw):
    p = urlsplit(raw.strip())
    if p.scheme != "https" or not p.hostname or p.username or p.password or p.port not in (None,443):
        raise ValueError("Only HTTPS URLs without credentials or custom ports")
    host = p.hostname.lower().rstrip(".")
    if not host or "." not in host or any(ch not in "abcdefghijklmnopqrstuvwxyz0123456789.-" for ch in host):
        raise ValueError("Invalid hostname")
    if host.replace(".", "").isdigit() or host.endswith((".local",".internal",".localhost")):
        raise ValueError("Local or numeric network addresses not supported")
    if host.startswith("www.") and host[4:] in ("youtube.com","instagram.com","x.com","twitter.com"):
        host = host[4:]
    query = parse_qs(p.query, keep_blank_values=True, max_num_fields=100)
    query = {k:v for k,v in query.items() if not k.lower().startswith("utm_") and k.lower() not in TRACKING}
    if host == "youtu.be":
        vid = p.path.strip("/")
        if vid and "/" not in vid:
            host, path, query = "youtube.com", "/watch", {"v":[vid]}
        else:
            path = p.path
    else:
        path = p.path or "/"
    if host == "twitter.com":
        host = "x.com"
    return urlunsplit(("https",host,path,urlencode(sorted(query.items()),doseq=True),""))
def provider(url):
    host = urlsplit(url).hostname or ""
    for root, name in PLATFORMS.items():
        if host == root or host.endswith("." + root):
            return name
    return "Independent"
def entry(title,url,domain,kind="LINK"):
    if domain not in DOMAINS or not title.strip() or len(title)>240:
        raise ValueError("Select a valid domain and enter a title (1-240 characters)")
    url = normalize(url)
    return {"id":sha256(url.encode()).hexdigest(), "title":title.strip(), "url":url,
            "domain":domain,"provider":provider(url),"kind":kind,
            "added":datetime.now(timezone.utc).isoformat()}
def sources():
    return [entry(name,url,DOMAINS[d],"SOURCE") for name,url,d in SOURCES]
def filter_items(items,query="",domain="ALL",platform="ALL"):
    words = query.casefold().split()
    return [i for i in items if (domain=="ALL" or i["domain"]==domain)
        and (platform=="ALL" or i["provider"]==platform)
        and all(w in " ".join((i["title"],i["domain"],i["provider"],i["url"])).casefold() for w in words)]
