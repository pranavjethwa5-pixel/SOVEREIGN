"""Native monochrome search HUD. Indeterminate motion, actual worker phases only."""
import math,time,os
from pathlib import Path
from PySide6.QtCore import Qt,QTimer,QRectF,QPointF
from PySide6.QtGui import QPainter,QColor,QPen,QBrush,QFont,QPolygonF,QFontDatabase
from PySide6.QtWidgets import QWidget,QSizePolicy
class FetchingPanel(QWidget):
 def __init__(self,parent=None):
  super().__init__(parent);self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)
  self.font_family="Bahnschrift"
  if self.font_family not in QFontDatabase.families():
   for filename in ("bahnschrift.ttf","segoeui.ttf"):
    path=Path(os.environ.get("WINDIR",r"C:\Windows"))/"Fonts"/filename
    if path.is_file():
     fid=QFontDatabase.addApplicationFont(str(path));families=QFontDatabase.applicationFontFamilies(fid) if fid>=0 else []
     if families:self.font_family=families[0];break
  self.final_elapsed=0;self.state="idle";self.phase="QUERY DISPATCH";self.query="";self.detail="";self.start_time=0;self.motion=True
  self.timer=QTimer(self);self.timer.setTimerType(Qt.TimerType.PreciseTimer);self.timer.setInterval(12);self.timer.timeout.connect(self.update)
  self.setAccessibleName("Search status")
 def begin(self,query,motion=True):
  self.state="fetching";self.query=query;self.phase="QUERY DISPATCH";self.detail="Requesting public video metadata";self.start_time=time.monotonic();self.set_motion(motion);self.update()
 def set_motion(self,enabled):
  self.motion=enabled
  if self.state=="fetching" and enabled:self.timer.start()
  else:self.timer.stop()
  self.update()
 def stage(self,phase,detail):
  if self.state=="fetching":self.phase=phase;self.detail=detail;self.update()
 def finish(self,state,detail):
  self.final_elapsed=max(0,time.monotonic()-self.start_time);self.state=state;self.detail=detail;self.timer.stop();self.update()
 def paintEvent(self,event):
  p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
  p.fillRect(self.rect(),QColor("#000000"))
  w,h=self.width(),self.height();scale=min(w/800,h/480)
  if scale<=0:return
  p.translate((w-800*scale)/2,(h-480*scale)/2);p.scale(scale,scale)
  live=self.state=="fetching";elapsed=max(0,time.monotonic()-self.start_time) if live else self.final_elapsed
  t=elapsed if live and self.motion else 0.0
  def line(x,y,a,b,c="#555555",width=1):
   p.setPen(QPen(QColor(c),width));p.drawLine(QPointF(x,y),QPointF(a,b))
  def poly(points,c="#ffffff",fill=None,width=1):
   p.setPen(QPen(QColor(c),width));p.setBrush(QBrush(QColor(fill)) if fill else Qt.BrushStyle.NoBrush);p.drawPolygon(QPolygonF([QPointF(x,y) for x,y in points]))
  def label(x,y,ww,hh,txt,size=12,color="#ffffff",bold=False,align=Qt.AlignmentFlag.AlignLeft):
   f=QFont(self.font_family);f.setPixelSize(size);f.setBold(bold);p.setFont(f);p.setPen(QColor(color))
   p.drawText(QRectF(x,y,ww,hh),align|Qt.AlignmentFlag.AlignVCenter,txt)
  for x in range(24,800,24):line(x,12,x,468,"#111111")
  for y in range(12,480,24):line(12,y,788,y,"#111111")
  poly([(18,42),(42,18),(758,18),(782,42),(782,438),(758,462),(42,462),(18,438)],"#c4c4c4","#080808",1.4)
  for a,b in [(18,18),(782,18),(18,462),(782,462)]:
   s=1 if a<400 else -1;v=1 if b<240 else -1
   line(a,b,a+32*s,b,"#ffffff",3);line(a,b,a,b+32*v,"#ffffff",3)
  label(42,31,500,24,"SOVEREIGN  //  SEARCH CORE",14,"#ffffff",True)
  label(555,31,200,24,"YT / METADATA",12,"#a7a7a7",True,Qt.AlignmentFlag.AlignRight)
  line(42,64,758,64,"#858585")
  # Mechanical concentric segmented scanner.
  cx,cy=182,228
  for radius,width,speed,n in [(116,3,18,12),(98,1.2,-26,8),(80,5,38,6),(58,1,-42,4)]:
   for j in range(n):
    a=(j*360/n+t*speed)%360
    p.setPen(QPen(QColor("#eeeeee" if j%3==0 else "#6b6b6b"),width))
    p.drawArc(QRectF(cx-radius,cy-radius,radius*2,radius*2),int(a*16),int((360/n-10)*16))
  for j in range(24):
   a=j*math.pi/12;ra=125;rb=133 if j%3==0 else 129
   line(cx+ra*math.cos(a),cy+ra*math.sin(a),cx+rb*math.cos(a),cy+rb*math.sin(a),"#777777")
  a=t*1.6
  if live:
   line(cx,cy,cx+105*math.cos(a),cy+105*math.sin(a),"#bdbdbd",2)
  poly([(cx-32,cy-12),(cx-12,cy-32),(cx+28,cy-32),(cx+42,cy-18),(cx+42,cy+18),(cx+22,cy+38),(cx-18,cy+38),(cx-32,cy+24)],"#ffffff","#121212",2)
  label(cx-42,cy-18,84,38,"SV",28,"#ffffff",True,Qt.AlignmentFlag.AlignHCenter)
  line(326,88,326,361,"#5c5c5c",1)
  title={"fetching":"FETCHING","empty":"NO RESULTS","failed":"SEARCH FAILED","cancelled":"ABORTED","timeout":"TIMED OUT"}.get(self.state,"SEARCH")
  label(354,94,400,66,title,48 if len(title)<=10 else 35,"#ffffff",True)
  label(356,166,400,30,self.phase if live else "SEARCH TERMINATED",15,"#bcbcbc",True)
  line(356,205,752,205,"#888888")
  f=QFont(self.font_family);f.setPixelSize(16);p.setFont(f)
  query=p.fontMetrics().elidedText(self.query,Qt.TextElideMode.ElideRight,390)
  label(356,218,390,26,query,16,"#ffffff",True)
  f.setPixelSize(13);p.setFont(f);p.setPen(QColor("#b9b9b9"))
  p.drawText(QRectF(356,254,390,64),Qt.AlignmentFlag.AlignLeft|Qt.TextFlag.TextWordWrap,self.detail[:260])
  # Moving cells show activity, not a fabricated completion percentage.
  for j in range(28):
   x=356+j*14;on=live and ((j-int(t*12))%28)<7
   poly([(x,332),(x+10,332),(x+7,350),(x-3,350)],"#777777","#ffffff" if on else "#252525",.7)
  line(42,380,758,380,"#858585")
  for j in range(34):
   x=44+j*12;v=3+int(12*(.5+.5*math.sin(j*.81+t*4))) if live else 3
   line(x,414,x,414-v,"#bdbdbd",2)
  label(44,425,410,22,"ACTIVE REQUEST // INDETERMINATE" if live else "REQUEST CLOSED",11,"#999999",True)
  label(520,395,232,30,f"ELAPSED  {int(elapsed):03d}s",16,"#ffffff",True,Qt.AlignmentFlag.AlignRight)
  label(500,425,252,22,"STOP CURRENT TASK TO CANCEL" if live else "SEARCH AGAIN TO RETRY",10,"#999999",False,Qt.AlignmentFlag.AlignRight)
  p.end()


