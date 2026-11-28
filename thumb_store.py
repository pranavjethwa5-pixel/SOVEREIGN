"""SSD thumbnail BLOB store; per-thread SQLite connections, no UI-thread disk fallback."""
from pathlib import Path
import sqlite3,threading,os
ROOT=Path(__file__).resolve().parent
DB=ROOT/"thumbnails.sqlite"
local=threading.local()
def conn():
 d=getattr(local,"db",None)
 if d is None:
  d=sqlite3.connect(DB,timeout=15)
  d.execute("PRAGMA busy_timeout=15000");d.execute("PRAGMA journal_mode=WAL");d.execute("PRAGMA synchronous=NORMAL");d.execute("PRAGMA cache_size=-16384")
  d.execute("CREATE TABLE IF NOT EXISTS thumbs(id TEXT PRIMARY KEY,data BLOB NOT NULL)");d.commit()
  local.db=d
 return d
def get(k):
 row=conn().execute("SELECT data FROM thumbs WHERE id=?",(k,)).fetchone()
 return row[0] if row else None
def has(k):
 return conn().execute("SELECT 1 FROM thumbs WHERE id=?",(k,)).fetchone() is not None
def put(k,b):
 with conn():conn().execute("INSERT OR REPLACE INTO thumbs VALUES(?,?)",(k,b))
def delete_many(ids):
 d=conn();n=0;size=0
 with d:
  for k in ids:
   r=d.execute("SELECT length(data) FROM thumbs WHERE id=?",(k,)).fetchone()
   if r:d.execute("DELETE FROM thumbs WHERE id=?",(k,));n+=1;size+=r[0]
 return n,size

