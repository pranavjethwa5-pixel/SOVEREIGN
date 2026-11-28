"""Discover technical playlists, enumerate entire public lesson list, cache real previews."""
import collections,concurrent.futures as cf,json,re,time,sys,os,hashlib,sqlite3,contextlib,urllib.parse
from pathlib import Path
import youtube_floor as yf,public_ingest as ing,public_taxonomy as tax,preview_cache as pc,course_library as lib
from public_index import Index
ROOT=Path(__file__).parent
def search(d):
 q=d+" full course lectures"
 if d=="Mobile systems":q="Android Kotlin iOS Swift development course"
 if d=="Autonomous maritime systems":q="autonomous ships marine navigation lectures"
 url="https://www.youtube.com/results?"+urllib.parse.urlencode({"search_query":q,"sp":"EgIQAw=="})
 out=[]
 for e in yf.fetch(url):
  if not isinstance(e,dict):continue
  pid=e.get("id","");title=e.get("title","")
  if not re.fullmatch(r"PL[A-Za-z0-9_-]{10,80}",pid) or not title or re.search(r"\b(shorts|vlog|reaction|music|trailer)\b",title,re.I):continue
  sub=yf.match(d,title)
  if not sub:continue
  out.append((pid,d,sub,title))
 return out
def expand(spec):
 pid,d,sub,st=spec
 # No playlist-end truncation: retain inaccessible positions too.
 import subprocess,media
 url="https://www.youtube.com/playlist?list="+pid
 args=[media.executable("yt-dlp"),"--ignore-config","--no-plugin-dirs","--no-cookies","--no-cookies-from-browser","--no-cache-dir","--flat-playlist","--dump-single-json","--socket-timeout","15","--retries","0","--extractor-retries","0","--",url]
 p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=150,creationflags=subprocess.CREATE_NO_WINDOW)
 if p.returncode:
  if re.search(r"HTTP Error (429|403)|too many requests|sign in to confirm",p.stderr,re.I):yf.STOP.set()
  raise RuntimeError(p.stderr[-250:])
 x=json.loads(p.stdout);entries=x.get("entries",[])
 if len(entries)<3:return None
 rows=[];positions=[];channel=x.get("channel") or x.get("uploader") or "YouTube";title=x.get("title") or st
 # The playlist's stated subject is inherited by individual lesson titles, including "Lecture 1".
 for n,e in enumerate(entries,1):
  e=e or {};v=e.get("id","");t=e.get("title") or "Unavailable lesson";pos=n
  if not e.get("title") or not re.fullmatch(r"[A-Za-z0-9_-]{11}",v) or re.search(r"\[(private|deleted) video\]",t,re.I) or e.get("availability") in ("private","premium_only","subscriber_only","needs_auth"):
   positions.append((pos,None,t,"unavailable"));continue
  i=ing.item(t,"https://www.youtube.com/watch?v="+v,d,yf.match(d,t) or sub,e.get("channel") or e.get("uploader") or channel,"YouTube","https://i.ytimg.com/vi/"+v+"/mqdefault.jpg",title)
  i["duration"]=e.get("duration");i["rank"]=79
  rows.append(i);positions.append((pos,i["id"],t,"listed"))
 expected=x.get("playlist_count") or len(entries)
 if not isinstance(expected,int):expected=len(entries)
 return pid,d,sub,title,channel,expected,rows,positions
def save(db,x):
 pid,d,sub,title,ch,expected,rows,pos=x
 # SQLite serializes concurrent writers; existing videos are reused, never reassigned.
 db.db.execute("PRAGMA busy_timeout=30000")
 n=db.import_rows(rows)
 available=[i for i in rows if db.has(i["id"])]
 if not available:return 0,0
 first=available[0];cover=first["id"]
 cid="course-"+pid
 item={"id":cover,"course_id":cid,"kind":"COURSE","title":title,"domain":d,"subcategory":sub,"provider":"YouTube","channel":ch,"url":"https://www.youtube.com/playlist?list="+pid,"description":f"{len(available)} listed lessons / {expected} reported. Open to see the ordered syllabus."}
 with db.db:
  db.db.execute("INSERT OR REPLACE INTO courses VALUES(?,?,?,?,?,?,?,?)",(cid,title,d,sub,ch,expected,len(available),json.dumps(item,ensure_ascii=False)))
  db.db.execute("DELETE FROM course_lessons WHERE course_id=?",(cid,))
  db.db.executemany("INSERT INTO course_lessons VALUES(?,?,?,?,?)",[(cid,p,k,t,s) for p,k,t,s in pos])
 return n,len(available)
def main():
 db=Index(ROOT/"public-catalog.sqlite");lib.schema(db.db)
 prior={x[0].removeprefix("course-") for x in db.db.execute("SELECT id FROM courses")}
 added=0;processed=0;errors=[];thumbs=0;start=time.monotonic()
 topics=list(tax.DOMAINS)
 if "pilot" in sys.argv:topics=["Operating systems","Embedded systems","Semiconductors and VLSI"]
 def report():
  r={"courses":db.db.execute("SELECT count(*) FROM courses").fetchone()[0],"lesson_positions":db.db.execute("SELECT count(*) FROM course_lessons").fetchone()[0],"unique_lessons":db.db.execute("SELECT count(DISTINCT video_id) FROM course_lessons").fetchone()[0],"course_categories":db.db.execute("SELECT count(DISTINCT domain) FROM courses").fetchone()[0],"new_videos":added,"new_thumbnails":thumbs,"processed_topics":processed,"catalog_total":len(db.query()),"errors":errors[-60:],"elapsed_seconds":round(time.monotonic()-start,1)}
  p=ROOT/"course-audit.json";t=p.with_suffix(".tmp");t.write_text(json.dumps(r,indent=2,ensure_ascii=False),encoding="utf-8");os.replace(t,p);print("COURSES",json.dumps(r,ensure_ascii=True),flush=True)
 with cf.ThreadPoolExecutor(max_workers=3) as discover,cf.ThreadPoolExecutor(max_workers=3) as expanders,cf.ThreadPoolExecutor(max_workers=6) as images:
  for offset in range(0,len(topics),3):
   if yf.STOP.is_set() or (ROOT/"STOP-COURSES").exists():break
   group=topics[offset:offset+3];jobs={discover.submit(search,d):d for d in group}
   candidates=[]
   for f in cf.as_completed(jobs):
    try:
     # Initial pass: up to three complete playlists per topic; not three videos.
     for s in f.result()[:3]:
      if s[0] not in prior:prior.add(s[0]);candidates.append(s)
    except Exception as e:errors.append([jobs[f],str(e)[:200]])
   jobs={expanders.submit(expand,s):s for s in candidates}
   for f in cf.as_completed(jobs):
    try:
     x=f.result()
     if not x:continue
     n,count=save(db,x);added+=n
     need=[i for i in x[6] if not yf.valid(i)]
     for k,s,b in images.map(pc.fetch_one,need):
      if s=="downloaded":thumbs+=1
     print("PLAYLIST",x[3],count,"/",x[5],"new",n,flush=True)
    except Exception as e:errors.append([jobs[f][3],str(e)[:200]])
    report()
   processed+=len(group);report()
 report();print("INTEGRITY",db.db.execute("PRAGMA integrity_check").fetchone()[0],flush=True);db.close()
if __name__=="__main__":main()
