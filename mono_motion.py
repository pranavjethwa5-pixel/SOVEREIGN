"""High-density monochrome button motion. Native Qt, shared 8ms scheduler."""
import time,math,weakref
from PySide6.QtCore import QObject,QTimer,QEvent,Qt,QRectF,QPointF
from PySide6.QtGui import QColor,QPainter,QPen,QLinearGradient,QPolygonF,QPixmap
from PySide6.QtWidgets import QApplication,QPushButton
from r05_skin import cut,path
class Motion(QObject):
 def __init__(self):
  super().__init__(QApplication.instance());self.active=weakref.WeakSet();self.buttons=weakref.WeakSet();self._visible=weakref.WeakSet();self._scan_at=0.;self.enabled=True;self.timer=QTimer(self);self.timer.setTimerType(Qt.TimerType.PreciseTimer);self.timer.setInterval(8);self.timer.timeout.connect(self.tick);self.ticks=0;QApplication.instance().installEventFilter(self)
 def register(self,b):
  if getattr(b,'_motion_registered',False):return
  b.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent,True)
  b._motion_registered=True;b._motion_at=0.;b._motion_kind='hover';b._motion_duration=.55;b._motion_hover=False;b._motion_press_at=0.;b._motion_toggle_at=0.
  b._motion_distance=0.;b._idle_phase=0.;b._motion_clock=time.perf_counter();self.buttons.add(b)
  ref=weakref.ref(b)
  def signal(k):
   w=ref()
   if w is not None:self.trigger(w,k)
  b.pressed.connect(lambda:signal('press'));b.released.connect(lambda:signal('release'));b.toggled.connect(lambda _:signal('toggle'))
 def trigger(self,b,kind):
  if not self.enabled or not b.isEnabled() or not b.isVisible():return
  now=time.perf_counter()
  if kind=='hover':b._motion_hover=True
  elif kind=='leave':b._motion_hover=False
  elif kind=='press':b._motion_press_at=now
  elif kind=='toggle':b._motion_toggle_at=now
  b._motion_at=now;b._motion_kind=kind;b._motion_duration={'hover':.36,'leave':.20,'press':.22,'release':.46,'toggle':.48,'focus':.36}.get(kind,.55)
  self.active.add(b);self._visible.add(b);b.update()
  if not self.timer.isActive():self.timer.start()
 def eventFilter(self,b,e):
  if not isinstance(b,QPushButton):
   if self.enabled and e.type()==QEvent.Type.WindowStateChange and not self.timer.isActive():self.timer.start()
   return False
  if not getattr(b,'_motion_registered',False):
   if e.type() in (QEvent.Type.Polish,QEvent.Type.Show):self.register(b)
   else:return False
  k=e.type()
  if self.enabled and k in (QEvent.Type.Show,QEvent.Type.EnabledChange):
   self._scan_at=0.
   if not self.timer.isActive():self.timer.start()
  if k==QEvent.Type.Paint and type(b) is QPushButton:
   import mono_skin
   paint(b,e,mono_skin.mode=='light');return True
  if k==QEvent.Type.Enter:self.trigger(b,'hover')
  elif k==QEvent.Type.Leave:self.trigger(b,'leave')
  elif k==QEvent.Type.FocusIn:self.trigger(b,'focus')
  elif k in (QEvent.Type.Hide,QEvent.Type.EnabledChange):
   if not b.isVisible() or not b.isEnabled():
    self.active.discard(b);b._motion_hover=False;b._motion_at=b._motion_press_at=b._motion_toggle_at=0.
  return False
 def tick(self):
  self.ticks+=1;now=time.perf_counter();visible=0
  if now-self._scan_at>=.08:
   self._scan_at=now
   for b in list(self.buttons):
    try:
     if b.isVisible() and not b.window().isMinimized() and not b.visibleRegion().isEmpty():self._visible.add(b)
     else:
      self._visible.discard(b);self._visible.discard(b);self.active.discard(b);b._motion_clock=now;b._motion_hover=False;b._motion_at=b._motion_press_at=b._motion_toggle_at=0.
    except RuntimeError:self._visible.discard(b);self.active.discard(b);self.buttons.discard(b)
  for b in list(self._visible):
   try:
    if not b.isVisible() or b.window().isMinimized():
     self._visible.discard(b);self.active.discard(b);b._motion_clock=now;b._motion_hover=False;b._motion_at=b._motion_press_at=b._motion_toggle_at=0.
     continue
    visible+=1
    if b in self.active and (not b._motion_hover and now-b._motion_at>=b._motion_duration and now-b._motion_press_at>=.46 and now-b._motion_toggle_at>=.48):
     self.active.discard(b);b._motion_at=b._motion_press_at=b._motion_toggle_at=0.
    dt=min(.15,max(0,now-b._motion_clock));b._motion_clock=now
    fast=activity(b,now)
    cat=category(b);idle=IDLE_SPEED[cat];speed=idle+(FAST_SPEED[cat]-idle)*fast
    b._motion_distance+=dt*speed
    b._idle_phase=(b._idle_phase+dt/IDLE_PERIOD[cat])%1.
    if b in self.active or self.ticks%2==0:b.update()
   except RuntimeError:self.active.discard(b);self.buttons.discard(b)
  if not visible or not self.enabled:self.timer.stop()
 def set_enabled(self,x):
  self.enabled=bool(x)
  if not x:
   for b in list(self.buttons):
    try:b._motion_at=b._motion_press_at=b._motion_toggle_at=0.;b._motion_hover=False;b.update()
    except RuntimeError:pass
   self.active.clear();self.timer.stop()
  else:
   now=time.perf_counter()
   for b in list(self.buttons):
    try:b._motion_clock=now;b._motion_hover=b.underMouse() and b.isEnabled()
    except RuntimeError:pass
   self._scan_at=0.;self.timer.start()

_driver=None
def driver():
 global _driver
 if _driver is None:_driver=Motion()
 return _driver
def category(b):
 if b.property('topicButton'):return 'topic'
 t=b.text().lower()
 if any(x in t for x in ('music:','sfx:','theme:','motion:','previews:','external brave:','live:')):return 'toggle'
 if 'stop' in t or 'clear' in t or 'remove' in t:return 'critical'
 if t in ('watch','stream now','view lessons','open','open source') or 'download' in t or t=='dl':return 'media'
 if 'search' in t or 'fetch' in t or 'refresh' in t:return 'search'
 if t in ('for you','courses','new','watch later','history','my links','sources','my playlists','channels','previous') or t.startswith('next page'):return 'nav'
 return 'command'
def clamp(x):return max(0.,min(1.,x))
def ease(x):return 1-(1-clamp(x))**3
def gray(x,a=255):return QColor(x,x,x,max(0,min(255,int(a))))

FAST_SPEED={'nav':1050,'topic':820,'media':1240,'search':1500,'toggle':900,'critical':1120,'command':1000}
IDLE_PERIOD={"nav":4.8,"topic":6.2,"media":5.4,"search":4.2,"toggle":5.8,"critical":6.8,"command":5.1}
IDLE_SPEED={'nav':32,'topic':24,'media':38,'search':45,'toggle':26,'critical':30,'command':34}
def activity(b,now):
 if not b.isEnabled():return 0.
 if getattr(b,'_motion_hover',False):return 1.
 at=getattr(b,'_motion_at',0)
 return max(0.,1-(now-at)/getattr(b,'_motion_duration',.36)) if at else 0.

def passive_paint(b,p,w,h,bg,fg,edge,bg0,distance):
 """Cache static armour, label and smooth specular illumination."""
 dpr=b.devicePixelRatioF();cat=category(b);key=(w,h,dpr,bg,fg,edge,bg0,b.text(),b.font().key(),b.isCheckable(),b.hasFocus(),b.isEnabled(),cat,b.isChecked())
 cache=getattr(b,'_idle_cache',None)
 if cache is None or cache[0]!=key:
  def pix(ww,hh):
   q=QPixmap(max(1,round(ww*dpr)),max(1,round(hh*dpr)));q.setDevicePixelRatio(dpr);q.fill(Qt.GlobalColor.transparent);return q
  base=pix(w,h);q=QPainter(base);q.setRenderHint(QPainter.RenderHint.Antialiasing);q.fillRect(QRectF(0,0,w,h),gray(bg0));shape=cut(2,2,w-4,h-4,8);q.setBrush(gray(bg));q.setPen(QPen(gray(edge),1.2));q.drawPath(shape);q.end()
  overlay=pix(w,h);q=QPainter(overlay);q.setRenderHint(QPainter.RenderHint.Antialiasing)
  q.setPen(Qt.PenStyle.NoPen);q.setBrush(gray(fg));q.drawPath(path([(5,10),(9,6),(9,h-6),(5,h-10)]))
  q.setPen(QPen(gray(fg),1.2));q.drawLine(w-26,h-6,w-14,h-6);q.drawLine(w-14,h-6,w-8,h-12)
  q.setFont(b.font());align=Qt.AlignmentFlag.AlignVCenter|(Qt.AlignmentFlag.AlignLeft if b.isCheckable() and w>170 else Qt.AlignmentFlag.AlignHCenter)
  pad=5 if w<65 else 14;txt=q.fontMetrics().elidedText(b.text(),Qt.TextElideMode.ElideRight,max(0,w-2*pad))
  tw=min(w-2*pad,q.fontMetrics().horizontalAdvance(txt)+14);tx=pad-4 if align&Qt.AlignmentFlag.AlignLeft else (w-tw)/2;th=min(h-9,q.fontMetrics().height()+5);yy=(h-th)/2
  q.setPen(Qt.PenStyle.NoPen);q.setBrush(gray(bg,220));q.drawPath(cut(tx,yy,tw,th,min(5,th/4)))
  q.setPen(gray(fg));q.drawText(pad,1,w-2*pad,h-2,int(align),txt)
  if b.hasFocus():q.setPen(QPen(gray(fg),1));q.setBrush(Qt.BrushStyle.NoBrush);q.drawPath(cut(4,4,w-8,h-8,6))
  q.end()
  # Pre-rasterized smooth specular ribbon. No geometric pattern, repeated shapes, or stripes.
  ribbon_width=max(26,min(140,round(w*.48)))
  ribbon=pix(ribbon_width,h);q=QPainter(ribbon)
  g=QLinearGradient(0,0,ribbon_width,0)
  peak=65 if b.isEnabled() else 20
  for pos,alpha in ((0,0),(.12,.04),(.30,.32),(.48,.9),(.55,1),(.72,.42),(.88,.06),(1,0)):
   g.setColorAt(pos,gray(fg,peak*alpha))
  q.fillRect(QRectF(0,0,ribbon_width,h),g);q.end()
  cache=(key,base,overlay,shape,ribbon,ribbon_width,cat);b._idle_cache=cache
 _,base,overlay,shape,ribbon,ribbon_width,cat=cache
 p.drawPixmap(0,0,base);p.save();p.setClipPath(shape)
 phase=getattr(b,'_idle_phase',0.)
 # Smooth periodic movement, with category-specific directions and paired reflections.
 u=.5-.5*math.cos(math.tau*phase)
 x=-ribbon_width+(w+ribbon_width)*u
 if cat=='critical' or (cat=='toggle' and not b.isChecked()):x=w-ribbon_width-x
 if cat=='media':
  p.setOpacity(.72);p.drawPixmap(QPointF(x,0),ribbon);p.drawPixmap(QPointF(w-ribbon_width-x,0),ribbon)
 elif cat=='topic':
  p.setOpacity(.8);p.drawPixmap(QPointF(x,0),ribbon)
 elif cat=='toggle':
  p.setOpacity(.50+.50*math.sin(math.pi*phase)**2);p.drawPixmap(QPointF(x,0),ribbon)
 else:p.drawPixmap(QPointF(x,0),ribbon)
 # Continuous upper/lower metallic edge illumination, no dashed or segmented linework.
 a=10+15*(.5-.5*math.cos(math.tau*phase))
 p.setPen(Qt.PenStyle.NoPen);p.fillRect(QRectF(10,3,max(0,w-20),1),gray(fg,a));p.fillRect(QRectF(10,h-4,max(0,w-20),1),gray(fg,a*.65))
 p.restore();p.drawPixmap(0,0,overlay)

def burst_geometry(w,h,distance,speed):
 # Two equal, non-overlapping silhouettes, then a completely empty interval.
 depth=min(24,max(7,h*.50));width=max(10,min(38,h*.90))
 spacing=width+depth+max(7,h*.19)
 gap=max(60,speed*.22)
 travel=w+width+depth+spacing
 cycle=travel+gap
 x=distance%cycle-depth
 return (x,x-spacing),width,depth,travel,cycle

def paint(b,e,light=False):
 p=QPainter(b);p.setRenderHint(QPainter.RenderHint.Antialiasing)
 w,h=b.width(),b.height()
 if w<12 or h<12:p.end();return
 bg0=255 if light else 0;fg0=255-bg0
 enabled=b.isEnabled();active=b.isChecked() or b.objectName()=='primary';hover=b.underMouse() and enabled
 if not enabled:bg,fg,edge=bg0,130,90 if not light else 175
 elif active or hover:bg,fg,edge=fg0,bg0,fg0
 else:bg,fg,edge=bg0,fg0,fg0
 if _driver and _driver.enabled and not getattr(b,'_motion_at',0) and not getattr(b,'_motion_hover',False) and not b.isDown():
  passive_paint(b,p,w,h,bg,fg,edge,bg0,getattr(b,'_motion_distance',0.));p.end();return
 p.fillRect(b.rect(),gray(bg0));shape=cut(2,2,w-4,h-4,8)
 p.setBrush(gray(bg));p.setPen(QPen(gray(edge),1.2));p.drawPath(shape)
 now=time.perf_counter();at=getattr(b,'_motion_at',0)
 t=clamp((now-at)/getattr(b,'_motion_duration',.36)) if at else 1
 held=getattr(b,'_motion_hover',False) and enabled
 pa=getattr(b,'_motion_press_at',0);ta=getattr(b,'_motion_toggle_at',0)
 press=clamp((now-pa)/.46) if pa else 1
 toggle=clamp((now-ta)/.48) if ta else 1
 motion_on=bool(_driver and _driver.enabled)
 passive=0.
 strength=max(passive,1-t,.88 if held else 0,1-press,1-toggle) if motion_on else 0.
 if strength>0:
  p.save();p.setClipPath(shape);p.setPen(Qt.PenStyle.NoPen)
  cat=category(b);distance=getattr(b,"_motion_distance",0.)
  # Constant physical velocity; evenly spaced filled silhouettes, never dashed strokes.
  # Motion phase is integrated in the shared scheduler, with no jump on hover.
  def solid(pts,a=255):
   p.setBrush(gray(fg,a*strength));p.drawPolygon(QPolygonF([QPointF(x,y) for x,y in pts]))
  def arrow(x,y0,y1,width,depth,direction=1,a=255):
   mid=(y0+y1)/2;d=direction
   solid([(x-d*width,y0),(x,y0),(x+d*depth,mid),(x,y1),(x-d*width,y1),(x-d*width+d*depth,mid)],a)
  def slab(x,y0,y1,extent,slope,direction=1,a=255):
   d=direction
   solid([(x,y0),(x+d*extent,y0),(x+d*(extent+slope),y1),(x+d*slope,y1)],a)
  top=3;bottom=h-3;depth=min(22,max(7,h*.47));width=max(8,min(21,h*.43));pitch=width+depth+8
  if cat in ('nav','command','topic'):
   direction=-1 if b.text().lower()=='previous' else 1
   if cat=='topic':width=max(12,h*.64);pitch=width+depth+10
   shift=(distance)%pitch
   for i in range(-2,int(w/pitch)+3):
    x=i*pitch+shift
    if direction<0:x=w-x
    arrow(x,top,bottom,width,depth,direction,210)
  elif cat=='search':
   # Wide continuous diagonal plates fly through, in one direction.
   pitch=max(36,h*1.6);shift=(distance)%pitch
   for i in range(-2,int(w/pitch)+3):
    slab(i*pitch+shift,top,bottom,pitch*.54,-h*.48,1,215)
  elif cat in ('media','toggle'):
   # Pair burst: both full-height chevrons follow one direction, never collide.
   direction=-1 if cat=='toggle' and not b.isChecked() else 1
   positions,bw,bd,_,_=burst_geometry(w,h,distance,FAST_SPEED[cat])
   for x in positions:
    if direction<0:x=w-x
    arrow(x,top,bottom,bw,bd,direction,245)
  else:
   # Reverse-flow broad solid chevrons for destructive controls.
   shift=(distance)%pitch
   for i in range(-2,int(w/pitch)+3):arrow(w-i*pitch-shift,top,bottom,width,depth,-1,235)
  # One unbroken click illumination, rather than two opposing wedges.
  impact=max(1-press,1-toggle)
  if enabled and impact>0:
   p.setBrush(Qt.BrushStyle.NoBrush)
   p.setPen(QPen(gray(fg,180*impact),2))
   p.drawPath(cut(3,3,w-6,h-6,7))
  p.restore()
 # Stable original static armour details.
 p.setPen(Qt.PenStyle.NoPen);p.setBrush(gray(fg));p.drawPath(path([(5,10),(9,6),(9,h-6),(5,h-10)]))
 p.setPen(QPen(gray(fg),1.2));p.drawLine(w-26,h-6,w-14,h-6);p.drawLine(w-14,h-6,w-8,h-12)
 if b.isDown():p.setPen(Qt.PenStyle.NoPen);p.setBrush(gray(fg,42));p.drawPath(cut(3,3,w-6,h-6,7))
 p.setFont(b.font());align=Qt.AlignmentFlag.AlignVCenter|(Qt.AlignmentFlag.AlignLeft if b.isCheckable() and w>170 else Qt.AlignmentFlag.AlignHCenter)
 pad=5 if w<65 else 14;txt=p.fontMetrics().elidedText(b.text(),Qt.TextElideMode.ElideRight,max(0,w-2*pad))
 if strength>0:
  # Solid angular nameplate keeps text crisp while the full-height geometry moves behind.
  tw=min(w-2*pad,p.fontMetrics().horizontalAdvance(txt)+14);tx=pad-4 if align&Qt.AlignmentFlag.AlignLeft else (w-tw)/2
  th=min(h-9,p.fontMetrics().height()+5);yy=(h-th)/2
  p.setPen(Qt.PenStyle.NoPen);p.setBrush(gray(bg,248 if strength>.45 else 220));p.drawPath(cut(tx,yy,tw,th,min(5,th/4)))
 p.setPen(gray(fg));p.drawText(pad,1,w-2*pad,h-2,int(align),txt)
 if b.hasFocus():p.setPen(QPen(gray(fg),1));p.setBrush(Qt.BrushStyle.NoBrush);p.drawPath(cut(4,4,w-8,h-8,6))
 p.end()
