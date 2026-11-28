"""Cached monochrome industrial source HUD. No simulated progress or artificial delay."""
import time,math
from PySide6.QtCore import Qt,QRectF,QPointF
from PySide6.QtGui import QPainter,QColor,QPen,QFont,QPixmap,QPolygonF
from r05_skin import cut
class IndustrialHUD:
 core="PLAYBACK CORE"
 def setup_industrial(self):
  self.timer.setInterval(8);self._industrial_key=None
  self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent,True)
 def tone(self,v,a=255):
  if self.core=="SEARCH CORE":
   import mono_skin
   if mono_skin.mode=="light":v=255-v
  return QColor(v,v,v,a)
 def label(self,p,x,y,w,h,text,size,weight=False,value=255):
  f=QFont(self.font_family);f.setPixelSize(size);f.setBold(weight);p.setFont(f);p.setPen(self.tone(value))
  p.drawText(QRectF(x,y,w,h),Qt.AlignmentFlag.AlignVCenter|Qt.AlignmentFlag.AlignLeft,p.fontMetrics().elidedText(str(text),Qt.TextElideMode.ElideRight,max(0,int(w))))
 def polygon(self,p,pts,value,a=255):
  p.setPen(Qt.PenStyle.NoPen);p.setBrush(self.tone(value,a));p.drawPolygon(QPolygonF([QPointF(x,y) for x,y in pts]))
 def rail(self,p,x,y,w,h,value):
  p.fillRect(QRectF(x,y,w,h),self.tone(value))
 def frame(self,p,x,y,w,h,c=14,value=110):
  p.setPen(QPen(self.tone(value),1));p.setBrush(Qt.BrushStyle.NoBrush);p.drawPath(cut(x,y,w,h,c))
 def status_text(self):
  if self.state!="fetching":
   return {"failed":"Couldn't load video" if self.core=="PLAYBACK CORE" else "Search failed","empty":"No results","cancelled":"Cancelled","timeout":"Timed out"}.get(self.state,"Closed")
  if self.core=="PLAYBACK CORE":
   return "Starting video" if self.phase=="SOURCE LOCKED" else "Finding video"
  phase=self.phase.upper()
  if "THUMB" in phase or "PREVIEW" in phase or "CACHE" in phase:return "Loading previews"
  if "MERGE" in phase or "INDEX" in phase:return "Sorting results"
  return "Finding videos"
 def static(self,p):
  live=self.state=="fetching"
  self.frame(p,16,16,968,528,24,255);self.frame(p,22,22,956,516,20,90)
  self.polygon(p,[(40,16),(340,16),(324,23),(45,23),(23,45),(16,45),(16,40)],255)
  self.polygon(p,[(960,544),(660,544),(676,537),(955,537),(977,515),(984,515),(984,520)],255)
  self.label(p,46,33,800,35,"SOVEREIGN",21,True)
  self.rail(p,46,78,908,1,115)
  # Large open mechanical chamber, no circular spinner or decorative grid.
  self.frame(p,46,100,320,316,20,140)
  self.frame(p,54,108,304,300,16,55)
  self.polygon(p,[(46,100),(116,100),(100,108),(54,108),(54,150),(46,158)],255)
  self.polygon(p,[(366,416),(296,416),(312,408),(358,408),(358,366),(366,358)],255)
  self.rail(p,390,104,1,312,95)
  title={"fetching":"FETCHING","failed":"FAILED" if self.core=="PLAYBACK CORE" else "SEARCH FAILED","empty":"NO RESULTS","cancelled":"CANCELLED","timeout":"TIMED OUT"}.get(self.state,"CLOSED")
  self.label(p,414,99,540,78,title,67 if len(title)<10 else 45,True)
  self.label(p,418,183,530,31,self.status_text(),21,True,190)
  self.rail(p,418,229,536,1,120)
  self.label(p,418,246,536,34,self.query,20,True)
  f=QFont(self.font_family);f.setPixelSize(17);p.setFont(f);p.setPen(self.tone(190))
  p.drawText(QRectF(418,293,536,78),Qt.AlignmentFlag.AlignLeft|Qt.TextFlag.TextWordWrap,("Opening the video." if self.phase=="SOURCE LOCKED" else "Looking for the best available quality.") if live and self.core=="PLAYBACK CORE" else ("Please wait." if live else self.detail[:260]))
  self.frame(p,418,385,536,31,5,150)
  self.rail(p,46,440,908,1,115)
 def chevron(self,p,x,y,h,thick,depth,value,a=255):
  self.polygon(p,[(x-thick,y),(x,y),(x+depth,y+h/2),(x,y+h),(x-thick,y+h),(x-thick+depth,y+h/2)],value,a)
 def paintEvent(self,event):
  w,h=self.width(),self.height()
  if w<1 or h<1:return
  d=self.devicePixelRatioF();sc=min(w/1000,h/560);ox=(w-1000*sc)/2;oy=(h-560*sc)/2
  mode=None
  if self.core=="SEARCH CORE":
   import mono_skin
   mode=mono_skin.mode
  key=(w,h,d,mode,self.state,self.phase,self.query,self.detail)
  def setup(q):q.setRenderHint(QPainter.RenderHint.Antialiasing);q.translate(ox,oy);q.scale(sc,sc)
  if self._industrial_key!=key:
   self._industrial_cache=QPixmap(max(1,round(w*d)),max(1,round(h*d)));self._industrial_cache.setDevicePixelRatio(d);self._industrial_cache.fill(self.tone(0))
   q=QPainter(self._industrial_cache);setup(q);self.static(q);q.end();self._industrial_key=key
  p=QPainter(self);p.drawPixmap(0,0,self._industrial_cache);setup(p)
  live=self.state=="fetching";elapsed=max(0,time.monotonic()-self.start_time) if live else self.final_elapsed
  t=elapsed if live and self.motion else 0
  # Two enormous solid directional blades, in sequence with a deliberate empty gap.
  # The chamber is clipped; both travel in the same direction, never intersect.
  p.save();p.setClipPath(cut(61,115,290,286,13))
  p.fillRect(QRectF(61,115,290,286),self.tone(8))
  if live:
   # Continuous low-contrast steel face beneath the rapid foreground.
   for y in (121,389):self.rail(p,67,y,278,3,70)
   x=(t*2400+180)%1050-110
   for off in (0,155):
    self.chevron(p,61+x-off,136,244,61,80,255)
  else:
   self.chevron(p,192,155,205,52,68,110)
  p.restore()
  # Continuous solid slanted conveyor lane, two pieces and a clear gap.
  if live:
   p.save();p.setClipPath(cut(421,388,530,25,4));p.fillRect(QRectF(421,388,530,25),self.tone(17))
   x=(t*3200+100)%1450-125
   for off in (0,132):
    self.polygon(p,[(421+x-off,388),(421+x-off+104,388),(421+x-off+90,413),(421+x-off-14,413)],255)
   p.restore()
  self.label(p,735,462,219,44,f"{elapsed:.1f} s",30,True)
  p.end()
