"""SOVEREIGN royal interface: theme-aware vector paint, no image dependencies."""
from PySide6.QtCore import Qt,QPointF,QRectF,QSettings
from PySide6.QtGui import QColor,QPainter,QPen,QBrush,QLinearGradient,QPixmap,QPalette
from PySide6.QtWidgets import QApplication
from r05_skin import cut,path,stroke,fill
D=dict(bg='#090c10',panel='#10151c',inner='#0c1117',fg='#e7e9ed',muted='#a3adb9',edge='#525e6d',fine='#303b48',accent='#c5b18a',active='#d4c4a5',activefg='#15191e',disabled='#69727e',select='#293442')
L=dict(bg='#f0f1f2',panel='#fafafa',inner='#e9edf0',fg='#202a35',muted='#4e5966',edge='#788491',fine='#c4cbd2',accent='#826136',active='#374454',activefg='#ffffff',disabled='#727c86',select='#dae2e9')
mode='dark'
def palette():return L if mode=='light' else D
def saved():
 return 'light' if QSettings('SOVEREIGN','Appearance').value('theme','dark')=='light' else 'dark'
def stylesheet():
 a=palette()
 return """
 QWidget {background:%(bg)s;color:%(fg)s;font-family:Bahnschrift,"Segoe UI";font-size:14px;}
 QLabel {background:transparent;} QLabel#muted {color:%(muted)s;font-size:12px;} QLabel#blue {color:%(fg)s;font-weight:600;font-size:12px;}
 QLabel#title {font-size:17px;font-weight:600;} QLabel#big {font-size:26px;font-weight:700;}
 QLabel#brand {font-family:"Bahnschrift";font-size:39px;font-weight:700;letter-spacing:3px;color:%(fg)s;}
 QLabel#brandSub {font-size:11px;font-weight:600;color:%(muted)s;}
 QLabel#mastStatus {font-size:12px;font-weight:700;color:%(accent)s;}
 QLabel#mastEdition {font-size:11px;color:%(muted)s;}
 QLabel#detailThumb {background:%(inner)s;border:1px solid %(fine)s;color:%(muted)s;}
 QPushButton {background:%(panel)s;border:1px solid %(edge)s;padding:7px 9px;font-weight:600;color:%(fg)s;min-height:18px;}
 QPushButton:hover,QPushButton:checked,QPushButton#primary {background:%(active)s;color:%(activefg)s;border:1px solid %(accent)s;}
 QPushButton:disabled {color:%(disabled)s;border-color:%(fine)s;}
 QLineEdit,QComboBox,QTextEdit,QListWidget,QTableWidget,QTreeWidget,QPlainTextEdit {background:%(inner)s;border:1px solid %(edge)s;color:%(fg)s;padding:7px;selection-background-color:%(active)s;selection-color:%(activefg)s;}
 QLineEdit:focus,QComboBox:focus {border-color:%(accent)s;}
 QComboBox::drop-down {width:24px;border:0;} QAbstractItemView {background:%(panel)s;color:%(fg)s;selection-background-color:%(active)s;selection-color:%(activefg)s;}
 QScrollArea {border:0;background:%(bg)s;} QScrollBar:vertical {background:%(inner)s;width:9px;margin:0;} QScrollBar::handle:vertical {background:%(edge)s;min-height:40px;} QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0px;}
 QSplitter::handle:horizontal {background:%(fine)s;border-left:2px solid %(bg)s;border-right:2px solid %(bg)s;} QSplitter::handle:horizontal:hover {background:%(accent)s;}
 QScrollBar:horizontal {height:8px;background:%(inner)s;} QScrollBar::handle:horizontal {background:%(edge)s;min-width:32px;} QScrollBar::add-line:horizontal,QScrollBar::sub-line:horizontal {width:0px;}
 QSlider::groove:horizontal {height:4px;background:%(fine)s;} QSlider::sub-page:horizontal {background:%(accent)s;} QSlider::handle:horizontal {width:12px;margin:-5px 0;background:%(fg)s;border:1px solid %(edge)s;}
 QDialog {background:%(panel)s;} QToolTip {background:%(panel)s;color:%(fg)s;border:1px solid %(edge)s;}
 """%a
def apply(value,persist=True):
 global mode
 mode='light' if value=='light' else 'dark';a=palette();app=QApplication.instance()
 p=QPalette()
 for role,key in [('Window','bg'),('WindowText','fg'),('Base','inner'),('AlternateBase','panel'),('Text','fg'),('Button','panel'),('ButtonText','fg'),('Highlight','active'),('HighlightedText','activefg'),('ToolTipBase','panel'),('ToolTipText','fg')]:
  p.setColor(getattr(QPalette.ColorRole,role),QColor(a[key]))
 p.setColor(QPalette.ColorGroup.Disabled,QPalette.ColorRole.Text,QColor(a['disabled']))
 app.setPalette(p);app.setStyleSheet(stylesheet())
 for widget in app.allWidgets():widget.update()
 if persist:
  q=QSettings('SOVEREIGN','Appearance');q.setValue('theme',mode);q.sync()
def pen(p,c,w=1):
 p.setPen(QPen(QColor(c),w));p.setBrush(Qt.BrushStyle.NoBrush)
def _mast(p,w,h,a):
 g=QLinearGradient(0,0,0,h);g.setColorAt(0,QColor(a['panel']));g.setColorAt(1,QColor(a['inner']))
 p.setBrush(g);p.setPen(QPen(QColor(a['edge']),1));p.drawPath(cut(1.5,1.5,w-3,h-3,15))
 pen(p,a['fine'],.8);p.drawPath(cut(5,5,w-10,h-10,12))
 # restrained machined trim; title and live status remain separate from ornament.
 stroke(p,[(18,2),(min(355,w*.34),2)],a['accent'],1.7)
 stroke(p,[(w-18,h-2),(max(w-270,w*.72),h-2)],a['accent'],1.7)
 x=w*.50;y=h*.5;span=min(110,w*.10)
 if w>=1050:
  for sign in (-1,1):
   stroke(p,[(x+sign*16,y),(x+sign*34,y-10),(x+sign*span,y-10),(x+sign*(span+26),y-22)],a['fine'],.9)
   stroke(p,[(x+sign*16,y),(x+sign*34,y+10),(x+sign*span,y+10),(x+sign*(span+26),y+22)],a['fine'],.9)
  pen(p,a['accent'],1.1);p.drawPath(path([(x,y-13),(x+13,y),(x,y+13),(x-13,y)]))
  fill(p,[(x,y-4),(x+4,y),(x,y+4),(x-4,y)],a['accent'])
  for sign in (-1,1):
   stroke(p,[(x+sign*(span+35),y-22),(x+sign*(span+59),y-22)],a['edge'],1)
 stroke(p,[(w-193,21),(w-193,h-21)],a['fine'],1)
def plate(self,e):
 w,h=self.width(),self.height()
 if w<32 or h<24:return
 a=palette();dpr=self.devicePixelRatioF();key=(w,h,dpr,self.kind,self.objectName(),mode)
 if getattr(self,'_royal_key',None)!=key:
  pix=QPixmap(max(1,round(w*dpr)),max(1,round(h*dpr)));pix.setDevicePixelRatio(dpr);pix.fill(QColor(a['bg']))
  p=QPainter(pix);p.setRenderHint(QPainter.RenderHint.Antialiasing)
  if self.kind=='mast':_mast(p,w,h,a)
  else:
   sel=self.objectName()=='selectedCard';p.setBrush(QColor(a['select'] if sel else a['panel']));p.setPen(QPen(QColor(a['accent'] if sel else a['edge']),1.3 if sel else .85));p.drawPath(cut(1.5,1.5,w-3,h-3,10))
   stroke(p,[(12,3),(min(73,w-12),3)],a['accent'] if sel else a['fine'],1.2)
   stroke(p,[(w-12,h-3),(max(w-64,12),h-3)],a['fine'],.8)
  p.end();self._royal_pix=pix;self._royal_key=key
 p=QPainter(self);p.drawPixmap(0,0,self._royal_pix)
 if self.kind!='mast' and self.phase>=0:
  c=QColor(a['accent']);c.setAlpha(int(65*(1-self.phase)));p.setPen(QPen(c,1));x=int(w*self.phase);p.drawLine(x,8,x,h-8)
 p.end()
def control(self,e):
 a=palette();w,h=self.width(),self.height();p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
 p.fillRect(self.rect(),QColor(a['bg']));active=self.isChecked() or self.objectName()=='primary';hover=self.underMouse() and self.isEnabled()
 if not self.isEnabled():fg,bg,edge=a['disabled'],a['inner'],a['fine']
 elif active or hover:fg,bg,edge=a['activefg'],a['active'],a['accent']
 else:fg,bg,edge=a['fg'],a['panel'],a['edge']
 p.setBrush(QColor(bg));p.setPen(QPen(QColor(edge),1));p.drawPath(cut(1.5,1.5,w-3,h-3,5))
 if active:stroke(p,[(6,7),(6,h-7)],fg,1.4)
 if self.isDown():c=QColor(fg);c.setAlpha(25);p.fillRect(QRectF(5,5,w-10,h-10),c)
 p.setPen(QColor(fg));p.setFont(self.font());align=Qt.AlignmentFlag.AlignVCenter|(Qt.AlignmentFlag.AlignLeft if self.isCheckable() and w>150 else Qt.AlignmentFlag.AlignHCenter)
 txt=p.fontMetrics().elidedText(self.text(),Qt.TextElideMode.ElideRight,max(0,w-24))
 p.drawText(12,0,w-24,h,int(align),txt)
 if self.hasFocus():p.setPen(QPen(QColor(fg),1,Qt.PenStyle.DotLine));p.setBrush(Qt.BrushStyle.NoBrush);p.drawPath(cut(4,4,w-8,h-8,4))
 p.end()
def crest(self,e):
 a=palette();p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.translate(self.width()/2,self.height()/2);sc=min(self.width()/104,self.height()/100);p.scale(sc,sc)
 p.setBrush(QColor(a['inner']));p.setPen(QPen(QColor(a['accent']),1.25));p.drawPath(cut(-43,-43,86,86,16));pen(p,a['fine'],.8);p.drawPath(cut(-38,-38,76,76,13))
 fill(p,[(-31,-19),(-19,-9),(-13,-26),(0,-14),(13,-26),(19,-9),(31,-19),(24,7),(14,19),(0,31),(-14,19),(-24,7)],a['fg'])
 fill(p,[(-21,-2),(-10,-9),(0,0),(10,-9),(21,-2),(13,10),(0,22),(-13,10)],a['inner'])
 fill(p,[(-9,1),(0,-5),(9,1),(0,10)],a['accent']);p.end()
def hud_color(*args):
 # Only used in the catalog search HUD, not the separate full-screen video player.
 c=QColor(*args)
 if mode=='light' and c.isValid() and c.red()==c.green()==c.blue():
  x=255-c.red();x=round(27+x*.86);return QColor(x,x,x,c.alpha())
 return c
