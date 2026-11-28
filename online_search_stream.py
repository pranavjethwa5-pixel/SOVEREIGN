"""Progressive YouTube metadata and preview pipeline."""
import sys,json,re,subprocess,threading,queue,time,tempfile,concurrent.futures as cf
from pathlib import Path
import youtube_floor as yf,public_taxonomy as tax,public_ingest as ing,preview_cache as pc,media
from public_index import Index
def stream(query):
 args=[media.executable("yt-dlp"),"--ignore-config","--no-plugin-dirs","--no-cookies","--no-cookies-from-browser","--no-cache-dir","--flat-playlist","--lazy-playlist","--dump-json","--socket-timeout","12","--retries","0","--extractor-retries","0","--","ytsearch40:"+query]
 with tempfile.TemporaryFile() as err:
  p=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=err,encoding="utf-8",errors="replace",text=True,creationflags=subprocess.CREATE_NO_WINDOW)
  q=queue.Queue(maxsize=64)
  def reader():
   for line in p.stdout:q.put(line)
   q.put(None)
  threading.Thread(target=reader,daemon=True).start()
  deadline=time.monotonic()+65
  try:
   while True:
    remaining=deadline-time.monotonic()
    if remaining<=0:raise TimeoutError("Provider metadata deadline")
    line=q.get(timeout=remaining)
    if line is None:break
    if len(line)>1000000:continue
    try:e=json.loads(line)
    except ValueError:continue
    if isinstance(e,dict):yield e
   if p.wait(timeout=5):
    err.seek(0,2);err.seek(max(0,err.tell()-500));raise RuntimeError(err.read().decode("utf-8","replace")[-250:])
  finally:
   if p.poll() is None:p.kill();p.wait(timeout=5)
def run(query,dbpath):
 query=query.strip()
 if not query or len(query)>240 or any(ord(x)<32 for x in query):raise ValueError("Enter a search query (1-240 characters).")
 print("SEARCH_PHASE QUERY DISPATCH|Streaming public YouTube metadata",flush=True)
 db=Index(dbpath);rows=[];ids=set();batch=[];new=0;futures=[]
 try:
  db.db.execute("PRAGMA busy_timeout=30000")
  with cf.ThreadPoolExecutor(max_workers=6) as pool:
   def publish():
    nonlocal new
    if not batch:return
    new+=db.import_rows(batch)
    ready={"ids":[i["id"] for i in rows if db.has(i["id"])],"new":new,"results":len(rows)}
    print("SEARCH_READY "+json.dumps(ready,ensure_ascii=True),flush=True)
    for i in batch:
     if not yf.valid(i):futures.append(pool.submit(pc.fetch_one,i))
    batch.clear()
   try:
    for e in stream(query):
     v=e.get("id","");t=e.get("title","")
     if not isinstance(t,str) or not t or not re.fullmatch(r"[A-Za-z0-9_-]{11}",v):continue
     if e.get("availability") in ("private","premium_only","subscriber_only","needs_auth") or e.get("live_status")=="is_upcoming":continue
     c=tax.classify(t) or ("Search discoveries","Unclassified")
     i=ing.item(t,"https://www.youtube.com/watch?v="+v,*c,e.get("channel") or e.get("uploader") or "YouTube","YouTube","https://i.ytimg.com/vi/"+v+"/mqdefault.jpg")
     i.update(origin="user_search",duration=e.get("duration"),rank=75)
     if i["id"] in ids:continue
     ids.add(i["id"]);rows.append(i);batch.append(i)
     if len(rows)==8 or len(batch)>=16:publish()
   except Exception:
    publish();raise
   publish()
   print("SEARCH_PHASE PREVIEW ACQUISITION|Finishing cached previews",flush=True)
   for f in cf.as_completed(futures):f.result()
  return {"ids":[i["id"] for i in rows if db.has(i["id"])],"new":new,"thumbnails":sum(yf.valid(i) for i in rows),"results":len(rows)}
 finally:db.close()
if __name__=="__main__":
 try:print("SEARCH_RESULT "+json.dumps(run(sys.argv[1],Path(sys.argv[2])),ensure_ascii=True),flush=True)
 except Exception as e:print("ERROR "+str(e)[:250],flush=True);sys.exit(1)

