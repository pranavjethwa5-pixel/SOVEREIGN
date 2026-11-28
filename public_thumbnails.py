"""Local development cache only. Bounded foreground maintenance; actual decoded previews."""
import sys,collections,time,json,concurrent.futures as cf
from pathlib import Path
from PySide6.QtGui import QImage
import preview_cache as pc
from public_index import Index
ROOT=Path(__file__).parent
def audit(rows):
    count=collections.Counter();missing=[];size=0
    for i in rows:
        p=ROOT/"thumbs"/(i["id"]+".jpg")
        im=QImage(str(p)) if p.is_file() else QImage()
        if not im.isNull() and im.width()>=100 and im.height()>=56 and not (i["provider"]=="YouTube" and im.width()<=120):
            count[i["provider"]]+=1;size+=p.stat().st_size
        else:missing.append(i)
    return count,missing,size
def main():
    db=Index(ROOT/"public-catalog.sqlite");rows=list(db.query());db.close()
    count,missing,size=audit(rows)
    print("BEFORE",sum(count.values()),"MISSING",len(missing),flush=True)
    seconds=min(240,max(1,int(sys.argv[1])));deadline=time.monotonic()+seconds
    todo=iter(missing);done=collections.Counter()
    with cf.ThreadPoolExecutor(max_workers=10) as pool:
        pending={pool.submit(pc.fetch_one,i) for i in [next(todo,None) for _ in range(10)] if i}
        while pending:
            finished,pending=cf.wait(pending,return_when=cf.FIRST_COMPLETED)
            for f in finished:
                try:k,s,n=f.result();done[s]+=1
                except Exception as e:done[type(e).__name__]+=1
                if time.monotonic()<deadline:
                    i=next(todo,None)
                    if i:pending.add(pool.submit(pc.fetch_one,i))
            if sum(done.values())%50==0:print("PROGRESS",dict(done),flush=True)
    count,missing,size=audit(rows)
    r={"real_records":len(rows),"valid_previews":sum(count.values()),"missing":len(missing),"bytes":size,"providers":dict(count),"attempts":dict(done),"remaining":[{"id":i["id"],"url":i["url"],"provider":i["provider"],"title":i["title"]} for i in missing]}
    (ROOT/"public-preview-audit.json").write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding="utf-8")
    print("FINAL",json.dumps({k:v for k,v in r.items() if k!="remaining"}),flush=True)
if __name__=="__main__":main()
