"""Import only open-licensed video metadata; ignore transcript/analysis payloads."""
import json,zipfile,re,collections,time,sys
from pathlib import Path
import public_taxonomy as tax,public_ingest as ing
from public_index import Index
ROOT=Path(__file__).parent
SUBJECTS={"mathematics":"Applied mathematics","physics":"Physics and quantum science","chemistry":"Chemistry and molecular science","information technology":"Systems programming","computer science":"Systems programming","engineering":"Mechanical engineering","electrical engineering":"PCB and electronics","architecture":"Structural engineering","geosciences":"Earth and climate science","biology":"Biotechnology and bioinformatics","medicine":"Biomedical engineering","energy":"Energy and power systems"}
# For descriptive titles with no discipline keyword, accept the source's subject metadata.
def val(x):
 if isinstance(x,dict):return str(x.get("value",""))
 return str(x or "")
def names(a):return ", ".join(str(x.get("name","")) for x in a if isinstance(x,dict) and x.get("name"))
def main():
 d=Index(ROOT/"public-catalog.sqlite");p=ROOT/"tib-open-20261123.zip"
 start=time.monotonic();seen=0;added=0;rows=[];langs=collections.Counter();newids=[]
 with zipfile.ZipFile(p) as z:
  zi=z.getinfo("media.jsonl")
  if zi.file_size>15*1024**3:raise ValueError("Uncompressed data budget")
  with z.open(zi) as f:
   for line in f:
    if len(line)>30_000_000:continue
    x=json.loads(line);seen+=1
    if x.get("type")!="media":continue
    m=x.get("metadata",{});ident=x.get("id");title=val(m.get("title"));lic=[a.get("uri","") for a in m.get("licenses",[]) if isinstance(a,dict)]
    lic=next((u for u in lic if isinstance(u,str) and "creativecommons.org/" in u),"")
    if not isinstance(ident,int) or ident<=0 or not title or not lic or x.get("duration",0)<30000:continue
    language=m.get("language","")
    subjects=[s.get("labels",{}).get("en","") for s in m.get("subjects",[]) if isinstance(s,dict)]
    fallback=next((SUBJECTS[s.casefold()] for s in subjects if s.casefold() in SUBJECTS),None)
    desc=" ".join(val(v) for v in m.get("descriptions",[]) if isinstance(v,(dict,str)))[:600] if isinstance(m.get("descriptions",[]),list) else ""
    c=tax.classify(title,desc,fallback)
    if not c:continue
    i=ing.item(title,f"https://av.tib.eu/media/{ident}",*c,names(m.get("publishers",[])) or names(m.get("creators",[])) or "TIB AV-Portal","TIB",f"https://av.tib.eu/thumbnail/{ident}",desc,str(m.get("publicationYear","")))
    i.update(license_url=lic,language=language,duration_ms=x.get("duration"),rank=80,subjects=subjects)
    rows.append(i);langs[str(language)]+=1
    if len(rows)>=500:
     fresh=[v["id"] for v in rows if not d.has(v["id"])];added+=d.import_rows(rows);newids.extend(fresh);rows=[]
     print("TIB_SEEN",seen,"NEW",added,flush=True)
   if rows:
    newids.extend(v["id"] for v in rows if not d.has(v["id"]));added+=d.import_rows(rows)
 report={"seen":seen,"added":added,"total":len(d.query()),"populated":len(d.stats()),"languages":dict(langs),"seconds":round(time.monotonic()-start,1),"new_ids":newids}
 (ROOT/"tib-import-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
 print("TIB_FINAL",{k:v for k,v in report.items() if k!="new_ids"},flush=True);d.close()
if __name__=="__main__":main()
