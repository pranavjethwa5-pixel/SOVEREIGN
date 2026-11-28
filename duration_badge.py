"""Duration metadata from source, never guessed. Native Qt pixmap cache."""
import math
from PySide6.QtGui import QPixmap,QPixmapCache,QColor,QFont,QPen
from PySide6.QtCore import QRectF,Qt
def seconds(item):
 try:
  n=item.get("duration")
  if n is None:n=float(item.get("duration_ms") or 0)/1000
  n=float(n)
  if math.isfinite(n) and n>0:return int(n)
 except (ValueError,TypeError,OverflowError):pass
 return None
def label(item):
 n=seconds(item)
 if n is None:return "--:--"
 return f"{n//3600}:{n//60%60:02d}:{n%60:02d}" if n>=3600 else f"{n//60}:{n%60:02d}"
def cached_pixmap(path):
 key=str(path)
 found=QPixmapCache.find(key)
 if found is not None and not found.isNull():return found
 pix=QPixmap(key)
 if not pix.isNull():QPixmapCache.insert(key,pix)
 return pix
def paint(p,w,item):
 if item.get("kind")!="VIDEO":return
 p.save();f=QFont("Bahnschrift");f.setPixelSize(12);f.setBold(True);p.setFont(f)
 txt=label(item);width=p.fontMetrics().horizontalAdvance(txt)+12
 rect=QRectF(w.width()-width-5,w.height()-24,width,19)
 p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor(0,0,0,225));p.drawRoundedRect(rect,3,3)
 p.setPen(QColor("#ffffff"));p.drawText(rect,Qt.AlignmentFlag.AlignCenter,txt);p.restore()

