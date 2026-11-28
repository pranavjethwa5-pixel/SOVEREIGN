"""Ordered course/playlist catalog; separate relationships, no duplicate video rows."""
import json,sqlite3,re,hashlib
from public_index import Index
def schema(db):
 db.executescript("""CREATE TABLE IF NOT EXISTS courses(id TEXT PRIMARY KEY,title TEXT NOT NULL,domain TEXT NOT NULL,subcategory TEXT NOT NULL,channel TEXT NOT NULL,expected INTEGER,available INTEGER NOT NULL,payload TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS course_lessons(course_id TEXT NOT NULL,position INTEGER NOT NULL,video_id TEXT,title TEXT NOT NULL,status TEXT NOT NULL,PRIMARY KEY(course_id,position));
 CREATE INDEX IF NOT EXISTS courses_topic ON courses(domain,subcategory);
 CREATE INDEX IF NOT EXISTS lessons_video ON course_lessons(video_id);""")
def list_courses(db,topic="ALL",sub="All subtopics",words=""):
 schema(db)
 q="SELECT payload FROM courses WHERE 1=1";a=[]
 if topic!="ALL":q+=" AND domain=?";a.append(topic)
 if sub!="All subtopics":q+=" AND subcategory=?";a.append(sub)
 for w in words.split()[:12]:
  q+=" AND (title LIKE ? OR channel LIKE ?)";a.extend(["%"+w+"%"]*2)
 rows=[json.loads(x[0]) for x in db.execute(q+" ORDER BY available DESC,title",a)]
 for i in rows:
  i["cover_id"]=i["id"];i["id"]=hashlib.sha256(i["course_id"].encode()).hexdigest()
 return rows
def lessons(db,cid):
 return db.execute("SELECT l.position,l.title,l.status,v.payload FROM course_lessons l LEFT JOIN videos v ON l.video_id=v.id WHERE l.course_id=? ORDER BY l.position",(cid,)).fetchall()
