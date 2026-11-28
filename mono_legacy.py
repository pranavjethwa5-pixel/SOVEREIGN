"""High-contrast machined monochrome geometry, all original vector drawing."""
import math,time
from PySide6.QtCore import Qt,QPointF,QRectF
from PySide6.QtGui import QPainter,QPainterPath,QPolygonF,QPen,QBrush,QColor,QLinearGradient,QFont,QPixmap
from mono_skin import hud_color, mode as _initial_mode
import mono_skin
def path(pts):
    p=QPainterPath();p.addPolygon(QPolygonF([QPointF(x,y) for x,y in pts]));p.closeSubpath();return p
def cut(x,y,w,h,c):
    return path([(x+c,y),(x+w-c,y),(x+w,y+c),(x+w,y+h-c),(x+w-c,y+h),(x+c,y+h),(x,y+h-c),(x,y+c)])
def fill(p,pts,color):
    p.setPen(Qt.PenStyle.NoPen);p.setBrush(hud_color(color));p.drawPath(path(pts))
def stroke(p,pts,color="#ffffff",width=1):
    p.setPen(QPen(hud_color(color),width));p.setBrush(Qt.BrushStyle.NoBrush);p.drawPolyline(QPolygonF([QPointF(x,y) for x,y in pts]))
def _plate_static(self,p,w,h):
    mast=self.kind=="mast";card=self.kind=="card";selected=self.objectName()=="selectedCard"
    c=22 if mast else 15
    p.fillRect(QRectF(0,0,w,h),hud_color("#000000"));p.setBrush(hud_color("#000000"));p.setPen(QPen(hud_color("#ffffff"),2 if mast or selected else 1.15));p.drawPath(cut(2,2,w-4,h-4,c))
    p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(hud_color("#ffffff"),.65));p.drawPath(cut(6,6,w-12,h-12,max(5,c-5)))
    a=min(w*.34,155 if not mast else 250)
    fill(p,[(c,2),(c+a,2),(c+a-12,11),(c+9,11),(9,26),(2,26),(2,c)],"#ffffff")
    fill(p,[(w-c,h-2),(w-c-a*.65,h-2),(w-c-a*.65+12,h-9),(w-c-9,h-9),(w-9,h-23),(w-2,h-23),(w-2,h-c)],"#ffffff")
    # Independent mechanical plates, inset teeth and stepped rails.
    for side in (0,1):
        x=2 if side==0 else w-2;sign=1 if side==0 else -1
        for frac in (.27,.72):
            y=h*frac
            stroke(p,[(x,y-16),(x+sign*5,y-11),(x+sign*5,y+11),(x,y+16)],"#ffffff",1)
            fill(p,[(x,y-7),(x+sign*3,y-4),(x+sign*3,y+4),(x,y+7)],"#ffffff")
    for i in range(5 if mast else 3):
        x=w-c-12-i*10
        fill(p,[(x,4),(x+5,4),(x+1,10),(x-4,10)],"#ffffff")
    if selected:stroke(p,[(12,h*.33),(12,h*.65)],"#ffffff",3)
    if mast:
        left=w*.40;right=w*.76;mid=(left+right)/2
        # Segmented asymmetric crown rails, mirrored ribs and recessed black blade motif.
        for j in range(3):
            y=16+j*8;end=right-j*32
            stroke(p,[(left+j*23,y),(left+58+j*15,y),(left+77+j*15,y+12),(end-48,y+12),(end,y)],"#ffffff",1 if j else 2)
            stroke(p,[(left+j*23,h-y),(left+58+j*15,h-y),(left+77+j*15,h-y-12),(end-48,h-y-12),(end,h-y)],"#ffffff",1)
        for j in range(11):
            x=mid-83+j*15
            fill(p,[(x,h/2-7),(x+10,h/2-7),(x+3,h/2+7),(x-7,h/2+7)],"#ffffff" if j in (0,1,4,5,6,9,10) else "#191919")
        for side in (-1,1):
            x=mid+side*112
            fill(p,[(x,h*.36),(x+side*22,h*.44),(x+side*22,h*.56),(x,h*.64),(x+side*8,h*.5)],"#ffffff")
def plate(self,e):
    w=self.width();h=self.height()
    if w<32 or h<24:return
    dpr=self.devicePixelRatioF();key=(w,h,dpr,self.kind,self.objectName(),mono_skin.mode)
    if getattr(self,"_plate_key",None)!=key:
        pix=QPixmap(max(1,round(w*dpr)),max(1,round(h*dpr)));pix.setDevicePixelRatio(dpr);pix.fill(hud_color("#000000"))
        painter=QPainter(pix);painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        _plate_static(self,painter,w,h);painter.end();self._plate_pix=pix;self._plate_key=key
    p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.drawPixmap(0,0,self._plate_pix)
    if self.kind=="mast":
        # White traveling gradient clipped to narrow upper and lower structural rails.
        phase=getattr(self,"ambient",0)
        x=(w+280)*phase-140
        g=QLinearGradient(x-140,0,x+140,0);g.setColorAt(0,hud_color(255,255,255,0));g.setColorAt(.5,hud_color(255,255,255,255));g.setColorAt(1,hud_color(255,255,255,0))
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(g);p.drawRect(QRectF(24,12,w-48,3));p.drawRect(QRectF(24,h-15,w-48,3))
    if self.phase>=0:
        t=self.phase;spread=(1-t)*min(40,w*.10);alpha=int(110*(1-t))
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(hud_color(255,255,255,alpha))
        p.drawPath(path([(8,12),(8+spread,12),(8+spread*.3,h*.5),(8+spread,h-12),(8,h-12)]))
        p.drawPath(path([(w-8,12),(w-8-spread,12),(w-8-spread*.3,h*.5),(w-8-spread,h-12),(w-8,h-12)]))
        x=(w+90)*t-45
        p.setPen(QPen(hud_color(255,255,255,210),2));p.drawLine(int(max(10,x-45)),9,int(min(w-10,x+45)),9)
        p.drawLine(int(max(10,x-45)),h-9,int(min(w-10,x+45)),h-9)
    p.end()
def control(self,e):
    p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
    w=self.width();h=self.height();active=self.isChecked() or self.objectName()=="primary";hover=self.underMouse() and self.isEnabled()
    p.fillRect(self.rect(),hud_color("#000000"))
    if not self.isEnabled():fg="#777777";bg="#080808";edge="#303030"
    elif active or hover:fg="#000000";bg="#ffffff";edge="#ffffff"
    else:fg="#ffffff";bg="#000000";edge="#ffffff"
    p.setBrush(hud_color(bg));p.setPen(QPen(hud_color(edge),1.2));p.drawPath(cut(2,2,w-4,h-4,8))
    fill(p,[(5,10),(9,6),(9,h-6),(5,h-10)],fg)
    stroke(p,[(w-26,h-6),(w-14,h-6),(w-8,h-12)],fg,1.2)
    if self.isDown():p.setBrush(hud_color(127,127,127,80));p.setPen(Qt.PenStyle.NoPen);p.drawPath(cut(3,3,w-6,h-6,7))
    p.setPen(hud_color(fg));p.setFont(self.font())
    align=Qt.AlignmentFlag.AlignVCenter|(Qt.AlignmentFlag.AlignLeft if self.isCheckable() and w>170 else Qt.AlignmentFlag.AlignHCenter)
    p.drawText(14,1,w-28,h-2,int(align),self.text())
    if self.hasFocus():p.setPen(QPen(hud_color(fg),1,Qt.PenStyle.DotLine));p.setBrush(Qt.BrushStyle.NoBrush);p.drawPath(cut(4,4,w-8,h-8,6))
    p.end()
def crest(self,e):
    p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.fillRect(self.rect(),hud_color("#000000"))
    w=self.width();h=self.height();p.save();p.translate(w/2,h/2);scale=min(w/104,h/100);p.scale(scale,scale)
    p.setPen(QPen(hud_color("#ffffff"),2));p.setBrush(hud_color("#000000"));p.drawPath(cut(-48,-46,96,92,19));p.setPen(QPen(hud_color("#ffffff"),1));p.drawPath(cut(-42,-40,84,80,15))
    fill(p,[(-37,-20),(-22,-9),(-15,-28),(0,-16),(15,-28),(22,-9),(37,-20),(29,8),(16,21),(0,34),(-16,21),(-29,8)],"#ffffff")
    fill(p,[(-25,-2),(-11,-10),(0,0),(11,-10),(25,-2),(16,12),(0,25),(-16,12)],"#000000")
    fill(p,[(-12,1),(0,-7),(12,1),(0,13)],"#ffffff")
    stroke(p,[(-33,-32),(-19,-32),(-12,-25)],"#ffffff",1.4);stroke(p,[(33,-32),(19,-32),(12,-25)],"#ffffff",1.4)
    for i in range(4):stroke(p,[(-33+i*6,29),(-29+i*6,34)],"#ffffff",1)
    p.restore();p.end()
