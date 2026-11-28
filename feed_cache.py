"""Exact recommendation snapshot cache; each computation has its own SQLite connection."""
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
import json,sqlite3
from PySide6.QtCore import QObject,Signal,Qt
import public_index,native_rank
class MemoryView:
 def __init__(self,index,keys):self.index=index;self.keys=keys
 def __len__(self):return len(self.keys)
 def __getitem__(self,i):
  if isinstance(i,slice):
   ids=self.keys[i];return [r for off in range(0,len(ids),1000) for r in self.index.get_ordered(ids[off:off+1000])]
  return self.index.get_ordered([self.keys[i]])[0]
 def __iter__(self):
  for off in range(0,len(self.keys),512):yield from self.index.get_ordered(self.keys[off:off+512])
def ids_for(idx,params):
 view=idx.query(**params)
 if isinstance(view,public_index.BalancedView):
  # Exactly the existing score/order, without expensive per-category pagination.
  return tuple(k for k, in idx.db.execute("""WITH ranked AS (SELECT id,rank,row_number() OVER(PARTITION BY domain ORDER BY rank DESC,added DESC,id) AS pos FROM videos WHERE coalesce(json_extract(payload,'$.origin'),'') <> 'user_search' AND domain IN (SELECT value FROM json_each(?))) SELECT id FROM ranked ORDER BY pos,rank DESC,id""",(json.dumps(list(public_index.tax.DOMAINS)),)))
 return tuple(k for k, in idx.db.execute(view.sql,view.args))
class Feed(QObject):
 ready=Signal(int,object,object)
 def __init__(self,path,parent):
  super().__init__(parent);self.path=path;self.pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix="rank");self.cache=OrderedDict();self.seq=0;self.closed=False;self.future=None;self.native=None;self.native_revision=None
 def key(self,params,revision):
  return (revision,json.dumps(params,sort_keys=True,ensure_ascii=True))
 def request(self,params,revision):
  self.seq+=1;seq=self.seq;k=self.key(params,revision)
  if k in self.cache:
   self.cache.move_to_end(k);return self.cache[k]
  if self.future:self.future.cancel()
  def work():
   idx=None
   try:
    idx=public_index.Index(self.path,initialize=False)
    if native_rank.supported(params):
     if self.native is None or self.native_revision!=revision:self.native=native_rank.Ranker(idx.db);self.native_revision=revision
     ids=self.native.rank(params.get("personal") or {})
    else:ids=ids_for(idx,params)
    if not self.closed:self.ready.emit(seq,k,ids)
   except Exception as e:
    if not self.closed:self.ready.emit(seq,k,str(e))
   finally:
    if idx:idx.close()
  self.future=self.pool.submit(work)
  return None
 def accept(self,seq,k,ids):
  if seq!=self.seq or self.closed:return False
  if isinstance(ids,str):return False
  self.cache[k]=ids;self.cache.move_to_end(k)
  while len(self.cache)>12:self.cache.popitem(last=False)
  return True
 def invalidate(self):self.seq+=1;self.cache.clear()
 def close(self):
  self.closed=True;self.pool.shutdown(wait=True,cancel_futures=True)

