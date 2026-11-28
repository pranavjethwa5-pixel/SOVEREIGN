"""SQLite catalog; bounded page materialization and FTS5 search."""
import sqlite3,json,time
from pathlib import Path
import public_taxonomy as tax
class View:
    def __init__(self,db,sql,args,count_sql=None,count_args=()):
        self.db=db;self.sql=sql;self.args=args
        self.n=db.execute(count_sql or "SELECT count(*) FROM ("+sql+")",count_args if count_sql else args).fetchone()[0]
    def __len__(self):return self.n
    def __getitem__(self,i):
        if isinstance(i,slice):
            start,stop,step=i.indices(self.n)
            if step!=1:raise ValueError("Only contiguous pages")
            return [json.loads(x[0]) for x in self.db.execute(self.sql+" LIMIT ? OFFSET ?",(*self.args,max(0,stop-start),start))]
        if i<0:i+=self.n
        a=self[i:i+1]
        if not a:raise IndexError(i)
        return a[0]
    def __iter__(self):
        for x in self.db.execute(self.sql,self.args):yield json.loads(x[0])
class IdView(View):
    """Rank IDs, then decode payloads only for the visible page."""
    def __init__(self,index,sql,args,count_sql,count_args):
        self.index=index
        super().__init__(index.db,sql,args,count_sql,count_args)
    def __getitem__(self,i):
        if isinstance(i,slice):
            start,stop,step=i.indices(self.n)
            if step!=1:raise ValueError("Only contiguous pages")
            keys=[r[0] for r in self.db.execute(self.sql+" LIMIT ? OFFSET ?",(*self.args,max(0,stop-start),start))]
            return [x for off in range(0,len(keys),1000) for x in self.index.get_ordered(keys[off:off+1000])]
        if i<0:i+=self.n
        a=self[i:i+1]
        if not a:raise IndexError(i)
        return a[0]
    def __iter__(self):
        cursor=self.db.execute(self.sql,self.args)
        while True:
            rows=cursor.fetchmany(512)
            if not rows:break
            yield from self.index.get_ordered([r[0] for r in rows])

TECH_FILTER="coalesce(json_extract(payload,'$.origin'),'') <> 'user_search'"
class BalancedView:
    """Exact default feed, using rank-indexed slices instead of a full catalog sort."""
    def __init__(self,index):
        self.index=index;self.db=index.db
        self.counts=dict(self.db.execute("SELECT domain,count(*) FROM videos WHERE "+TECH_FILTER+" AND domain IN (SELECT value FROM json_each(?)) GROUP BY domain",(json.dumps(list(tax.DOMAINS)),)))
        self.n=sum(self.counts.values())
    def __len__(self):return self.n
    def __getitem__(self,i):
        if not isinstance(i,slice):
            if i<0:i+=self.n
            a=self[i:i+1]
            if not a:raise IndexError(i)
            return a[0]
        start,stop,step=i.indices(self.n)
        if step!=1:raise ValueError("Only contiguous pages")
        if start>=stop or not self.counts:return []
        def before(level):return sum(min(n,level) for n in self.counts.values())
        def find(target):
            lo,hi=0,max(self.counts.values())
            while lo<hi:
                mid=(lo+hi+1)//2
                if before(mid)<=target:lo=mid
                else:hi=mid-1
            return lo
        first,last=find(start),find(stop-1)
        keys=[]
        for domain,n in self.counts.items():
            if n<=first:continue
            for offset,(key,rank) in enumerate(self.db.execute("SELECT id,rank FROM videos WHERE domain=? AND "+TECH_FILTER+" ORDER BY rank DESC,added DESC,id LIMIT ? OFFSET ?",(domain,last-first+1,first))):
                keys.append((first+offset,-rank,key))
        keys.sort()
        skip=start-before(first)
        ids=[r[2] for r in keys[skip:skip+stop-start]]
        return [x for off in range(0,len(ids),1000) for x in self.index.get_ordered(ids[off:off+1000])]
    def __iter__(self):
        for start in range(0,self.n,240):yield from self[start:start+240]

class Index:
    def __init__(self,path,initialize=True):
        self.db=sqlite3.connect(path,timeout=15)
        if not initialize:return
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript("""CREATE TABLE IF NOT EXISTS videos(id TEXT PRIMARY KEY, title TEXT NOT NULL, domain TEXT NOT NULL, subcategory TEXT NOT NULL, provider TEXT NOT NULL, channel TEXT NOT NULL, rank REAL NOT NULL, added TEXT NOT NULL, payload TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS topic_rank ON videos(domain,subcategory,rank DESC);
CREATE INDEX IF NOT EXISTS provider_rank ON videos(provider,rank DESC);
CREATE INDEX IF NOT EXISTS rank_idx ON videos(rank DESC);
CREATE INDEX IF NOT EXISTS technical_domain_rank ON videos(domain,rank DESC,added DESC,id) WHERE coalesce(json_extract(payload,'$.origin'),'') <> 'user_search';
CREATE VIRTUAL TABLE IF NOT EXISTS search USING fts5(id UNINDEXED,title,domain,subcategory,channel,description);
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT);""")
    def import_rows(self,rows,reclassify=False):
        inserted=0
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            for i in rows:
                if i.get("kind")!="VIDEO" or not i.get("id") or not i.get("url","").startswith("https://"):continue
                i=dict(i)
                if reclassify or (i.get("domain") not in tax.TOPICS and not(i.get("domain")=="Search discoveries" and i.get("origin")=="user_search")):
                    out=tax.classify(i.get("title",""),i.get("description",""),i.get("domain"))
                    if not out:continue
                    i["domain"],i["subcategory"]=out
                i.setdefault("subcategory","General / specialist lectures")
                existing=self.db.execute("SELECT payload FROM videos WHERE id=?",(i["id"],)).fetchone()
                if existing:
                    try:
                        old=json.loads(existing[0]);duration=float(i.get("duration") or 0)
                        if duration>0 and not old.get("duration") and not old.get("duration_ms"):
                            old["duration"]=duration
                            self.db.execute("UPDATE videos SET payload=? WHERE id=?",(json.dumps(old,ensure_ascii=False,separators=(",",":")),i["id"]))
                    except (ValueError,TypeError,OverflowError):pass
                    continue
                self.db.execute("INSERT INTO videos VALUES(?,?,?,?,?,?,?,?,?)",(i["id"],i["title"],i["domain"],i["subcategory"],i["provider"],i.get("channel",""),i.get("rank",50),i.get("added",""),json.dumps(i,ensure_ascii=False,separators=(",",":"))))
                self.db.execute("INSERT INTO search VALUES(?,?,?,?,?,?)",(i["id"],i["title"],i["domain"],i["subcategory"],i.get("channel",""),i.get("description","")))
                inserted+=1
        return inserted
    def has(self,k):return self.db.execute("SELECT 1 FROM videos WHERE id=?",(k,)).fetchone() is not None
    def query(self,topic="ALL",sub="All subtopics",provider="All platforms",words="",ids=None,related=None,personal=None,balance=False,technical_feed=False):
        if technical_feed and balance and topic=="ALL" and sub=="All subtopics" and provider=="All platforms" and not words.strip() and ids is None and not related and not any((personal or {}).get(k) for k in ("topic_interest","channel_interest","history")):
            return BalancedView(self)
        clauses=[];args=[]
        if topic!="ALL":clauses.append("v.domain=?");args.append(topic)
        if sub!="All subtopics":clauses.append("v.subcategory=?");args.append(sub)
        if provider!="All platforms":clauses.append("v.provider=?");args.append(provider)
        if words.strip():
            import re
            tokens=re.findall(r"[\w-]+",words)[:15]
            if tokens:
                clauses.append("v.id IN (SELECT id FROM search WHERE search MATCH ?)");args.append(" AND ".join('"'+x.replace('"','')+'"*' for x in tokens))
        if ids is not None:
            clauses.append("v.id IN (SELECT value FROM json_each(?))");args.append(json.dumps(list(ids)))
        if related:
            clauses.extend(["v.domain=?","v.id<>?"]);args.extend([related["domain"],related["id"]])
        # Search imports remain searchable, but are not automatically injected into the curated feed.
        if technical_feed:
            clauses.append("v.domain IN (SELECT value FROM json_each(?))");args.append(json.dumps(list(tax.DOMAINS)))
            clauses.append("coalesce(json_extract(v.payload,'$.origin'),'') <> 'user_search'")
        source=" FROM videos v"+(" WHERE "+" AND ".join(clauses) if clauses else "")
        count_sql="SELECT count(*)"+source
        if personal is not None and any(personal.get(k) for k in ("topic_interest","channel_interest","history")):
            interests=json.dumps(personal.get("topic_interest",{}));channels=json.dumps(personal.get("channel_interest",{}))
            opened=json.dumps([k for k,x in personal.get("history",{}).items() if x.get("opened")])
            score="""v.rank + min(15,1.6*coalesce((SELECT value FROM json_each(?) WHERE key=v.domain),0)) + min(9,1.5*coalesce((SELECT value FROM json_each(?) WHERE key=v.channel),0)) - CASE WHEN v.id IN (SELECT value FROM json_each(?)) THEN 18 ELSE 0 END"""
            params=(interests,channels,opened,*args)
        else:score="v.rank";params=tuple(args)
        scored="SELECT v.domain,v.added,v.id,("+score+") AS score"+source
        if balance and topic=="ALL" and not words.strip():
            sql="WITH scored AS ("+scored+"), ranked AS (SELECT *,row_number() OVER(PARTITION BY domain ORDER BY score DESC,added DESC,id) AS position FROM scored) SELECT id FROM ranked ORDER BY position,score DESC,id"
        else:sql="SELECT id FROM ("+scored+") ORDER BY score DESC,added DESC,id"
        return IdView(self,sql,tuple(params),count_sql,tuple(args))
    def get_ordered(self,ids):
        ids=list(dict.fromkeys(ids))[:1000]
        if not ids:return []
        return [json.loads(x[0]) for x in self.db.execute("SELECT v.payload FROM json_each(?) j JOIN videos v ON v.id=j.value ORDER BY CAST(j.key AS INTEGER)",(json.dumps(ids),))]
    def quick_search(self,words,limit=120):
        import re
        tokens=re.findall(r"[\w-]+",words)[:15]
        if not tokens:return []
        expr=" AND ".join('"'+k.replace('"','')+'"*' for k in tokens)
        # FTS ranks matching IDs before loading JSON or evaluating personal ranking.
        sql="""SELECT v.payload FROM (SELECT id,bm25(search,0,8,2,2,1,0.5) AS relevance FROM search WHERE search MATCH ? ORDER BY relevance LIMIT ?) AS matches JOIN videos v ON v.id=matches.id ORDER BY matches.relevance"""
        return [json.loads(row[0]) for row in self.db.execute(sql,(expr,min(120,max(1,int(limit)))))]
    def stats(self):
        return dict(self.db.execute("SELECT domain,count(*) FROM videos GROUP BY domain"))
    def close(self):self.db.close()
