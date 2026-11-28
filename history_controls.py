"""Local history management. No video, playlist or saved-item deletion."""
import copy
def clear(data):
    for key in ("history","topic_interest","channel_interest"):
        data[key]={}
def remove(data,key,lookup):
    history=data.get("history",{})
    if key not in history:return False
    history.pop(key)
    topics={};channels={}
    for vid,event in history.items():
        item=lookup(vid)
        if not item:continue
        weight=max(0,int(event.get("opened",0)))+2*max(0,int(event.get("saved",0)))
        if not weight:continue
        for counts,name in ((topics,item.get("domain")),(channels,item.get("channel"))):
            if name:counts[name]=min(25,counts.get(name,0)+weight)
    data["topic_interest"]=topics;data["channel_interest"]=channels
    return True

