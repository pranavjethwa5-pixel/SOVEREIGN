"""Original monochrome frame system, updated imperial masthead."""
from pathlib import Path
import re
from PySide6.QtCore import Qt,QRectF,QSettings
from PySide6.QtGui import QColor,QPainter,QPen,QLinearGradient,QPixmap
from PySide6.QtWidgets import QApplication
import royal_skin as base
import mono_motion
from r05_skin import cut,path
mode='dark'
css_dark=''
def saved():return base.saved()
def hud_color(*args):
 c=QColor(*args)
 if mode=='light' and c.isValid() and c.red()==c.green()==c.blue():
  v=255-c.red();return QColor(v,v,v,c.alpha())
 return c
def apply(value,persist=True):
 global mode
 mode='light' if value=='light' else 'dark'
 base.D=dict(bg='#000000',panel='#000000',inner='#080808',fg='#ffffff',muted='#aaaaaa',edge='#ffffff',fine='#444444',accent='#ffffff',active='#ffffff',activefg='#000000',disabled='#777777',select='#171717')
 base.L=dict(bg='#ffffff',panel='#ffffff',inner='#f7f7f7',fg='#000000',muted='#555555',edge='#000000',fine='#bbbbbb',accent='#000000',active='#000000',activefg='#ffffff',disabled='#888888',select='#e8e8e8')
 base.apply(mode,persist)
 if css_dark:
  css=css_dark
  if mode=='light':
   def invert(m):
    h=m.group(1);return '#'+''.join(f'{255-int(h[i:i+2],16):02x}' for i in (0,2,4))
   css=re.sub(r'#([0-9a-fA-F]{6})\b',invert,css)
   css=re.sub(r'\bwhite\b','black',css)
  # Restore old stylesheet and preserve the newer functional widget selectors.
  a=base.palette()
  css+=f"""
 QLabel#brandSub {{font-size:11px;font-weight:600;color:{a['muted']};}}
 QLabel#mastStatus {{font-size:12px;font-weight:700;color:{a['fg']};}}
 QLabel#mastEdition {{font-size:11px;color:{a['muted']};}}
 QLabel#detailThumb {{background:{a['inner']};border:1px solid {a['fine']};color:{a['muted']};}}
 QSplitter::handle:horizontal {{background:{a['fine']};border-left:2px solid {a['bg']};border-right:2px solid {a['bg']};}}
 QSplitter::handle:horizontal:hover {{background:{a['fg']};}}
 QScrollBar:horizontal {{height:8px;background:{a['inner']};}} QScrollBar::handle:horizontal {{background:{a['muted']};min-width:32px;}} QScrollBar::add-line:horizontal,QScrollBar::sub-line:horizontal {{width:0px;}}
 QSlider::groove:horizontal {{height:4px;background:{a['fine']};}} QSlider::sub-page:horizontal {{background:{a['fg']};}} QSlider::handle:horizontal {{width:12px;margin:-5px 0;background:{a['fg']};border:1px solid {a['edge']};}}
 """
  QApplication.instance().setStyleSheet(css)
 for w in QApplication.instance().allWidgets():w.update()
def control(self,e):mono_motion.paint(self,e,mode=='light')
def line(p,pts,c,width=1):
 from PySide6.QtCore import QPointF
 from PySide6.QtGui import QPolygonF
 p.setPen(QPen(hud_color(c),width));p.setBrush(Qt.BrushStyle.NoBrush);p.drawPolyline(QPolygonF([QPointF(x,y) for x,y in pts]))
def solid(p,pts,c):
 p.setPen(Qt.PenStyle.NoPen);p.setBrush(hud_color(c));p.drawPath(path(pts))
def mast_static(p,w,h):
 p.fillRect(QRectF(0,0,w,h),hud_color('#000000'))
 p.setBrush(hud_color('#000000'));p.setPen(QPen(hud_color('#ffffff'),1.3));p.drawPath(cut(2,2,w-4,h-4,20))
 p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(hud_color('#777777'),.75));p.drawPath(cut(6,6,w-12,h-12,16))
 solid(p,[(20,2),(min(370,w*.36),2),(min(355,w*.36-15),7),(25,7),(7,25),(2,25),(2,20)],'#ffffff')
 solid(p,[(w-20,h-2),(w-210,h-2),(w-196,h-7),(w-25,h-7),(w-7,h-25),(w-2,h-25),(w-2,h-20)],'#ffffff')
 x=w*.54;y=h*.5;span=min(w*.13,190)
 if w>=1200:
  for sign in (-1,1):
   for j in range(3):
    yy=8+j*6;end=span+25-j*14
    line(p,[(x+sign*22,y-yy),(x+sign*42,y-yy-10),(x+sign*end,y-yy-10),(x+sign*(end+15),y-yy-21)],'#ffffff' if j==0 else '#666666',1 if j==0 else .7)
    line(p,[(x+sign*22,y+yy),(x+sign*42,y+yy+10),(x+sign*end,y+yy+10),(x+sign*(end+15),y+yy+21)],'#ffffff' if j==0 else '#666666',1 if j==0 else .7)
  p.setPen(QPen(hud_color('#ffffff'),1.2));p.setBrush(Qt.BrushStyle.NoBrush);p.drawPath(path([(x,y-21),(x+21,y),(x,y+21),(x-21,y)]))
  solid(p,[(x,y-10),(x+10,y),(x,y+10),(x-10,y)],'#ffffff')
  for sign in (-1,1):
   for j in range(4):
    q=x+sign*(58+j*13);line(p,[(q,y-3),(q+sign*5,y),(q,y+3)],'#999999',1)
 line(p,[(w-190,18),(w-190,h-18)],'#555555')
def plate(self,e):
 if self.kind!='mast':return old_plate(self,e)
 w,h=self.width(),self.height()
 if w<32 or h<24:return
 d=self.devicePixelRatioF();key=(w,h,d,mode)
 if getattr(self,'_mono_mast_key',None)!=key:
  pix=QPixmap(max(1,round(w*d)),max(1,round(h*d)));pix.setDevicePixelRatio(d);pix.fill(hud_color('#000000'));p=QPainter(pix);p.setRenderHint(QPainter.RenderHint.Antialiasing);mast_static(p,w,h);p.end();self._mono_mast_key=key;self._mono_mast_pix=pix
 p=QPainter(self);p.drawPixmap(0,0,self._mono_mast_pix)
 phase=getattr(self,'ambient',0)
 # Broad slow monochrome specular ribbon, extending across the masthead surface.
 # Cached underlying geometry is unchanged. Transparent child labels stay readable.
 if mono_motion.driver().enabled:
  radius=max(90,min(260,w*.17));x=(w+radius*2)*phase-radius
  v=hud_color('#ffffff').red()
  p.save();p.setClipPath(cut(3,3,w-6,h-6,19))
  g=QLinearGradient(x-radius,0,x+radius,0)
  for pos,alpha in ((0,0),(.23,5),(.46,23),(.55,40),(.70,13),(1,0)):
   g.setColorAt(pos,QColor(v,v,v,alpha))
  p.fillRect(QRectF(3,3,w-6,h-6),g)
  rail=QLinearGradient(x-radius,0,x+radius,0)
  for pos,alpha in ((0,0),(.25,18),(.50,200),(.75,18),(1,0)):
   rail.setColorAt(pos,QColor(v,v,v,alpha))
  p.fillRect(QRectF(23,9,w-46,2),rail);p.fillRect(QRectF(23,h-11,w-46,2),rail)
  p.restore()
 p.end()

from mono_legacy import plate as old_plate,crest
