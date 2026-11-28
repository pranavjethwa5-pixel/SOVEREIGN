"""C++ exact balanced-feed ranker; no Python-side per-query catalog sorting."""
import ctypes as c,json
from pathlib import Path
import public_taxonomy as tax
class Record(c.Structure):
 _fields_=[("rank",c.c_double),("domain",c.c_uint32),("channel",c.c_uint32),("added",c.c_uint32),("id",c.c_uint32)]
class Ranker:
 def __init__(self,db):
  self.dll=c.CDLL(str(Path(__file__).resolve().parent/"runtime"/"sv_rank.dll"))
  self.fn=self.dll.sv_rank
  self.fn.argtypes=[c.POINTER(Record),c.c_uint32,c.POINTER(c.c_double),c.c_uint32,c.POINTER(c.c_double),c.c_uint32,c.POINTER(c.c_uint8),c.POINTER(c.c_uint32)]
  self.fn.restype=c.c_int
  rows=db.execute("SELECT id,domain,channel,rank,added FROM videos WHERE coalesce(json_extract(payload,'$.origin'),'') <> 'user_search' AND domain IN (SELECT value FROM json_each(?)) ORDER BY id",(json.dumps(list(tax.DOMAINS)),)).fetchall()
  self.ids=[r[0] for r in rows];self.idpos={k:i for i,k in enumerate(self.ids)}
  self.domains={k:i for i,k in enumerate(sorted({r[1] for r in rows}))};self.channels={k:i for i,k in enumerate(sorted({r[2] for r in rows}))}
  added={k:i for i,k in enumerate(sorted({r[4] for r in rows}))}
  self.n=len(rows);self.records=(Record*self.n)(*(Record(r[3],self.domains[r[1]],self.channels[r[2]],added[r[4]],i) for i,r in enumerate(rows)))
 def rank(self,personal):
  if not self.n:return ()
  topics=(c.c_double*len(self.domains))();channels=(c.c_double*len(self.channels))();opened=(c.c_uint8*self.n)();out=(c.c_uint32*self.n)()
  for k,v in personal.get("topic_interest",{}).items():
   if k in self.domains:topics[self.domains[k]]=float(v)
  for k,v in personal.get("channel_interest",{}).items():
   if k in self.channels:channels[self.channels[k]]=float(v)
  for k,v in personal.get("history",{}).items():
   if v.get("opened") and k in self.idpos:opened[self.idpos[k]]=1
  n=self.fn(self.records,self.n,topics,len(topics),channels,len(channels),opened,out)
  if n!=self.n:raise RuntimeError("Native ranker error "+str(n))
  return tuple(self.ids[i] for i in out)
def supported(p):
 return p.get("topic","ALL")=="ALL" and p.get("sub","All subtopics")=="All subtopics" and p.get("provider","All platforms")=="All platforms" and not p.get("words","").strip() and p.get("ids") is None and not p.get("related") and p.get("balance") and p.get("technical_feed")

