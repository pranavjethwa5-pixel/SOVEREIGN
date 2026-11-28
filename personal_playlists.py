"""Private playlist operations in the existing encrypted local vault."""
import uuid
def entries(data):
 return data.setdefault("personal_playlists",[])
def create(data,name):
 name=name.strip()
 if not name or len(name)>100:raise ValueError("Playlist name must contain 1-100 characters.")
 if any(p["name"].casefold()==name.casefold() for p in entries(data)):raise ValueError("A playlist already has that name.")
 p={"id":uuid.uuid4().hex,"name":name,"videos":[]};entries(data).append(p);return p
def rename(data,p,name):
 name=name.strip()
 if not name or len(name)>100:raise ValueError("Invalid playlist name.")
 if any(x["id"]!=p["id"] and x["name"].casefold()==name.casefold() for x in entries(data)):raise ValueError("A playlist already has that name.")
 p["name"]=name
def add(p,key):
 if key not in p["videos"]:p["videos"].append(key);return True
 return False
def remove(p,key):
 if key in p["videos"]:p["videos"].remove(key);return True
 return False
def move(p,key,offset):
 a=p["videos"];i=a.index(key);j=i+offset
 if 0<=j<len(a):a[i],a[j]=a[j],a[i];return True
 return False
def remove_playlist(data,p):entries(data).remove(p)
