"""Fill per-category YouTube floor with real public metadata and decoded previews."""
import sys,json,collections,concurrent.futures as cf,subprocess,re,time,sqlite3,contextlib,os,threading
from pathlib import Path
from PySide6.QtGui import QImage
import public_taxonomy as tax,public_ingest as ing,preview_cache as pc,media
from public_index import Index
ROOT=Path(__file__).parent
FLOOR=20
STOP=threading.Event()
def valid(i):
   import thumb_store
   b=thumb_store.get(i["id"])
   if not b:return False
   im=QImage.fromData(b)
   return not im.isNull() and 160<=im.width()<=4096 and 56<=im.height()<=4096
def fetch(query):
 cmd=[media.executable("yt-dlp"),"--ignore-config","--no-plugin-dirs","--no-cookies","--no-cookies-from-browser","--no-cache-dir","--flat-playlist","--dump-single-json","--socket-timeout","12","--retries","0","--extractor-retries","0","--",query]
 p=subprocess.run(cmd,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=65,creationflags=subprocess.CREATE_NO_WINDOW)
 if p.returncode:
  if re.search(r"HTTP Error (429|403)|too many requests|sign in to confirm",p.stderr,re.I):STOP.set()
  raise RuntimeError(p.stderr[-300:])
 return json.loads(p.stdout).get("entries",[])
def patterns(d):
 return [(s,[(re.compile(r"(?<!\w)"+re.escape(k)+r"(?!\w)",re.I),k) for k in ks]) for s,ks in tax.TOPICS[d].items()]
def match(d,t):
 scores=[(sum(1+len(k.split()) for p,k in ps if p.search(t)),s) for s,ps in patterns(d)]
 a,s=max(scores)
 return s if a else None
def collect(d,need,used,roundno=0):
 queries=[d+" engineering lecture" if "engineering" not in d else d+" lecture"]
 subs=tax.TOPICS[d]
 for s,ks in subs.items():queries.append(ks[0]+" lecture tutorial")
 # use specific topic searches rather than trusting search rank
 out=[];seen=set(used);notes=[]
 for q in queries[roundno:]+queries[:roundno]:
  if len(out)>=need or STOP.is_set():break
  try:entries=fetch("ytsearch35:"+q)
  except Exception as e:
   notes.append(str(e)[:180]);continue
  for v in entries:
   if not isinstance(v,dict):continue
   ident=v.get("id","");t=v.get("title","");dur=v.get("duration") or 0
   if not re.fullmatch(r"[A-Za-z0-9_-]{11}",ident) or not isinstance(t,str) or dur<180:continue
   if v.get("live_status") in ("is_live","is_upcoming") or v.get("availability") in ("private","premium_only","subscriber_only","needs_auth"):continue
   if re.search(r"\b(shorts|reaction|giveaway|vlog|trailer|teaser|career advice)\b",t,re.I):continue
   sub=match(d,t)
   if not sub:continue
   i=ing.item(t,"https://www.youtube.com/watch?v="+ident,d,sub,v.get("channel") or v.get("uploader") or "YouTube","YouTube","https://i.ytimg.com/vi/"+ident+"/mqdefault.jpg")
   if i["id"] in seen:continue
   i["duration"]=dur;i["rank"]=78
   seen.add(i["id"]);k,status,n=pc.fetch_one(i)
   if status in ("downloaded","cached") and valid(i):out.append(i)
   if len(out)>=need or STOP.is_set():break
  time.sleep(.5)
 return out,notes
def audit(db):
 rows=list(db.query(provider="YouTube"));counts=collections.Counter(i["domain"] for i in rows if valid(i))
 allcounts=collections.Counter(i["domain"] for i in rows)
 return rows,counts,allcounts
def main():
 db=Index(ROOT/"public-catalog.sqlite")
 rows,counts,totals=audit(db)
 before=dict(counts);used={i["id"] for i in db.query()}
 todo=[(d,max(0,FLOOR-counts[d])) for d in tax.DOMAINS if counts[d]<FLOOR]
 print("BASE",len(rows),"PASS",sum(counts[d]>=FLOOR for d in tax.DOMAINS),"DEFICITS",len(todo),"NEEDED",sum(n for d,n in todo),flush=True)
 if len(sys.argv)>1 and sys.argv[1]=="pilot":todo=todo[:3]
 backup=ROOT/"checkpoint-youtube-floor.sqlite"
 if not backup.exists():
  with contextlib.closing(sqlite3.connect(backup)) as dst:db.db.backup(dst)
 start=time.monotonic();added=0;notes={}
 def report():
  r={"target":FLOOR,"categories":len(tax.DOMAINS),"satisfied":sum(counts[d]>=FLOOR for d in tax.DOMAINS),"new":added,"remaining":{d:FLOOR-counts[d] for d in tax.DOMAINS if counts[d]<FLOOR},"counts":{d:counts[d] for d in tax.DOMAINS},"before":before,"notes":notes,"elapsed_seconds":round(time.monotonic()-start,1)}
  p=ROOT/"youtube-floor-audit.json";tmp=p.with_suffix(".tmp");tmp.write_text(json.dumps(r,indent=2,ensure_ascii=False),encoding="utf-8");os.replace(tmp,p)
  print("CHECKPOINT",r["satisfied"],"/",r["categories"],"NEW",added,"NEED",sum(r["remaining"].values()),flush=True)
 report()
 # Work in bounded groups, prevent duplicate assignment between categories.
 with cf.ThreadPoolExecutor(max_workers=4) as pool:
  for offset in range(0,len(todo),4):
   if STOP.is_set():print("PROVIDER_BACKPRESSURE",flush=True);break
   group=todo[offset:offset+4]
   jobs={pool.submit(collect,d,n+4,set(used)):(d,n) for d,n in group}
   for f in cf.as_completed(jobs):
    d,n=jobs[f]
    try:
     candidates,errors=f.result()
     new=[i for i in candidates if i["id"] not in used][:n]
     k=db.import_rows(new);used.update(i["id"] for i in new);counts[d]+=k;added+=k;notes[d]={"added":k,"errors":errors}
    except Exception as e:notes[d]={"error":str(e)[:200]}
    print("CATEGORY",d,counts[d],notes[d],flush=True);report()
 # Full disk audit rather than trusting inserted counts.
 _,counts,totals=audit(db);report()
 print("INTEGRITY",db.db.execute("PRAGMA integrity_check").fetchone()[0],flush=True);db.close()
if __name__=="__main__":main()

