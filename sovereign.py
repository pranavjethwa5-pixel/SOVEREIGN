"""SOVEREIGN / R03. Native offline catalog. External services only on click."""
import sys, os, json, msvcrt, subprocess, tempfile, time, re
from pathlib import Path
from PySide6.QtCore import Qt,QTimer,QUrl,QPointF,QSize,QEvent
from PySide6.QtGui import QColor,QPainter,QPainterPath,QPen,QBrush,QLinearGradient,QPolygonF,QPixmap,QFont,QDesktopServices
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QFrame,QVBoxLayout,QHBoxLayout,QGridLayout,QLabel,QPushButton,QLineEdit,QComboBox,QScrollArea,QDialog,QFormLayout,QDialogButtonBox,QFileDialog,QMessageBox,QSizePolicy,QTextEdit,QToolTip)
import security,catalog,feeds,media,live_feed,bulk_catalog,r05_skin
import public_taxonomy as tax, public_index, public_ingest, course_library, playlist_ui
from worker import Worker
from mono_fetching_panel import FetchingPanel
import browser_playback
import history_controls, history_cache
import window_monitor, duration_badge,thumb_loader,thumb_store,feed_cache,hud_sfx_mainmenu as hud_sfx
from PySide6.QtWidgets import QStackedWidget,QSlider,QSplitter
from PySide6.QtCore import QSettings
import background_music,mono_skin as royal_skin,mono_motion
from player import source_type
ROOT=Path(__file__).resolve().parent
BLUE="#d1d1d1"; INK="#070707"; PANEL="#101010"; STEEL="#686868"; WHITE="#ececec"
CSS="""
QWidget {background:#070707;color:#ececec;font-family:Bahnschrift,"Segoe UI";font-size:14px;}
QFrame#card {background:#131313;border:1px solid #666666;border-bottom:3px solid #373737;}
QFrame#card:hover {border:1px solid #d6d6d6;border-bottom:3px solid #d6d6d6;background:#1d1d1d;}
QFrame#selectedCard {background:#212121;border:1px solid #f6f6f6;border-bottom:3px solid #e5e5e5;}
QLabel {background:transparent;} QLabel#muted {color:#a2a2a2;font-size:12px;} QLabel#blue {color:#e6e6e6;font-weight:700;font-size:12px;}
QLabel#title {font-size:17px;font-weight:700;} QLabel#big {font-size:26px;font-weight:700;} QLabel#brand {font-size:42px;font-weight:800;letter-spacing:2px;}
QPushButton {background:#1b1b1b;border:1px solid #7b7b7b;border-left:3px solid #adadad;padding:9px 13px;font-weight:700;color:#ececec;text-align:center;min-height:18px;}
QPushButton:hover {background:#525252;border-color:#f9f9f9;}
QPushButton:checked,QPushButton#primary {background:#727272;color:white;border:1px solid #f9f9f9;border-left:4px solid #e8e8e8;}
QPushButton#primary:hover {background:#9d9d9d;}
QPushButton:disabled {color:#939393;background:#111111;border-color:#313131;}
QLineEdit,QComboBox,QTextEdit {background:#0c0c0c;border:1px solid #6e6e6e;color:#ececec;padding:8px;selection-background-color:#7c7c7c;}
QLineEdit:focus,QComboBox:focus {border-color:#efefef;}
QComboBox::drop-down {width:24px;border:0;} QComboBox QAbstractItemView {background:#141414;color:white;selection-background-color:#727272;}
QScrollArea {border:0;background:#070707;} QScrollBar:vertical {background:#101010;width:9px;margin:0;} QScrollBar::handle:vertical {background:#868686;min-height:40px;} QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0px;}
QDialog {background:#121212;} QToolTip {background:#232323;color:white;border:1px solid #adadad;}
"""
def text(s="",kind="",wrap=False):
    l=QLabel(s);l.setTextFormat(Qt.TextFormat.PlainText);l.setWordWrap(wrap)
    if kind:l.setObjectName(kind)
    return l
class ForgeButton(QPushButton):
    def __init__(self,*a,**kw):
        super().__init__(*a,**kw);mono_motion.driver().register(self)
    def sizeHint(self):
        hint=super().sizeHint()
        if self.property("topicButton"):return QSize(120,hint.height())
        hint.setWidth(max(44,self.fontMetrics().horizontalAdvance(self.text())+28))
        return hint
    def minimumSizeHint(self):
        if self.property("topicButton"):return QSize(85,super().minimumSizeHint().height())
        return self.sizeHint()
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w=self.width();h=self.height();active=self.isChecked() or self.objectName()=="primary"
        gradient=QLinearGradient(0,0,0,h);gradient.setColorAt(0,QColor("#a0a0a0" if active else "#3d3d3d"));gradient.setColorAt(.16,QColor("#777777" if active else "#242424"));gradient.setColorAt(1,QColor("#484848" if active else "#161616"))
        if self.underMouse() and self.isEnabled():gradient.setColorAt(.4,QColor("#909090"))
        p.setBrush(gradient if self.isEnabled() else QBrush(QColor("#131313")));p.setPen(QPen(QColor("#ffffff" if active else "#8c8c8c"),1))
        p.drawPath(chamfer(1,1,w-2,h-2,7))
        p.setBrush(QColor("#e4e4e4" if active else "#a4a4a4"));p.setPen(Qt.PenStyle.NoPen)
        p.drawPath(path_poly([(6,8),(9,5),(9,h-5),(6,h-8)]))
        p.setPen(QPen(QColor("#ffffff" if active else "#7c7c7c"),1));p.drawLine(w-25,h-5,w-12,h-5)
        if self.hasFocus():p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(QColor("#ffffff"),1));p.drawPath(chamfer(3,3,w-6,h-6,6))
        p.setPen(QColor("#f1f1f1" if self.isEnabled() else "#989898"));p.setFont(self.font())
        align=Qt.AlignmentFlag.AlignVCenter | (Qt.AlignmentFlag.AlignLeft if self.isCheckable() and w>170 else Qt.AlignmentFlag.AlignHCenter)
        p.drawText(14,1,w-28,h-2,int(align),self.text());p.end()
def button(label,fn,primary=False,check=False):
    b=ForgeButton(label);b.clicked.connect(fn);b.setCursor(Qt.CursorShape.PointingHandCursor)
    if primary:b.setObjectName("primary")
    if check:b.setCheckable(True)
    return b
def path_poly(points):
    p=QPainterPath();p.addPolygon(QPolygonF([QPointF(x,y) for x,y in points]));p.closeSubpath();return p
def chamfer(x,y,w,h,c=14):
    return path_poly([(x+c,y),(x+w-c,y),(x+w,y+c),(x+w,y+h-c),(x+w-c,y+h),(x+c,y+h),(x,y+h-c),(x,y+c)])
class Armor(QFrame):
    """Static layered machine-cut panels. No timer, animation, shadow or web engine."""
    def __init__(self,kind="panel",parent=None):
        super().__init__(parent);self.kind=kind;self.phase=-1;self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground,False)
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w=self.width();h=self.height()
        if w<40 or h<35:return
        c=21 if self.kind=="mast" else 13
        base=QLinearGradient(0,0,w,h);base.setColorAt(0,QColor("#8b8b8b"));base.setColorAt(.055,QColor("#373737"));base.setColorAt(.35,QColor("#1a1a1a"));base.setColorAt(.78,QColor("#111111"));base.setColorAt(1,QColor("#7a7a7a"))
        p.setBrush(base);p.setPen(QPen(QColor("#959595"),1));p.drawPath(chamfer(1,1,w-2,h-2,c))
        p.setBrush(QColor("#202020" if self.objectName()=="selectedCard" else "#111111"));p.setPen(QPen(QColor("#efefef" if self.objectName()=="selectedCard" else "#343434"),1));p.drawPath(chamfer(6,6,w-12,h-12,max(6,c-4)))
        p.setPen(QPen(QColor("#acacac"),1));p.drawLine(c+3,2,w-c-4,2)
        p.setPen(QPen(QColor("#313131"),1));p.drawLine(c+3,h-3,w-c-4,h-3)
        p.setBrush(QColor("#cecece"));p.setPen(Qt.PenStyle.NoPen)
        a=min(132,w*.32);p.drawPath(path_poly([(c+8,4),(c+a,4),(c+a-7,8),(c+8,8)]))
        if self.kind=="mast":
            for i in range(11):
                x=w-165+i*12
                p.drawPath(path_poly([(x,h-10),(x+7,h-10),(x+1,h-4),(x-6,h-4)]))
            p.setPen(QPen(QColor("#6e6e6e"),1))
            p.drawPolyline(QPolygonF([QPointF(w*.51,10),QPointF(w*.58,10),QPointF(w*.61,26),QPointF(w*.72,26),QPointF(w*.74,14),QPointF(w*.87,14)]))
            p.drawPolyline(QPolygonF([QPointF(w*.56,h-12),QPointF(w*.64,h-12),QPointF(w*.66,h-21),QPointF(w*.76,h-21)]))
        else:
            p.setPen(QPen(QColor("#b1b1b1"),1));p.drawLine(w-41,h-7,w-18,h-7)
            p.setBrush(QColor("#3a3a3a"));p.setPen(QPen(QColor("#d2d2d2"),1))
            for cx,cy in ((11,11),(w-11,11),(11,h-11),(w-11,h-11)):
                p.drawPath(path_poly([(cx-3,cy-2),(cx,cy-4),(cx+3,cy-2),(cx+3,cy+2),(cx,cy+4),(cx-3,cy+2)]))
                p.drawLine(cx-2,cy,cx+2,cy)
        # Layered milled metal, inset ribs, angular vents, and a transient scan pass.
        p.setPen(QPen(QColor("#bcbcbc"),1));p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(chamfer(3,3,w-6,h-6,max(7,c-2)))
        p.setPen(QPen(QColor("#5c5c5c"),1));p.drawPath(chamfer(9,9,w-18,h-18,max(6,c-5)))
        for side in (0,1):
            x=12 if side==0 else w-12
            sign=1 if side==0 else -1
            for y in (h*.24,h*.76):
                p.setPen(QPen(QColor("#939393"),1))
                p.drawPolyline(QPolygonF([QPointF(x,y-13),QPointF(x+sign*4,y-8),QPointF(x+sign*4,y+8),QPointF(x,y+13)]))
        if self.kind=="mast":
            x=w*.45;z=w*.72
            p.setPen(QPen(QColor("#737373"),1))
            p.drawPolyline(QPolygonF([QPointF(x,13),QPointF(x+20,29),QPointF(z-32,29),QPointF(z,9)]))
            p.drawPolyline(QPolygonF([QPointF(x,97),QPointF(x+20,81),QPointF(z-32,81),QPointF(z,107)]))
            for j in range(9):
                p.setBrush(QColor("#cfcfcf" if j in (0,4,8) else "#434343"));p.setPen(Qt.PenStyle.NoPen)
                xx=x+42+j*16
                p.drawPath(path_poly([(xx,39),(xx+10,39),(xx+3,50),(xx-7,50)]))
        if self.phase>=0:
            # Split mechanical aperture plus alternating metal bands; finite event motion.
            t=self.phase;fade=1-t
            p.setBrush(QColor(220,220,220,int(32*fade)));p.setPen(Qt.PenStyle.NoPen)
            slide=min(w*.12,w*.12*fade)
            p.drawPath(path_poly([(10,10),(10+slide,10),(10+slide*.55,h*.5),(10+slide,h-10),(10,h-10)]))
            p.drawPath(path_poly([(w-10,10),(w-10-slide,10),(w-10-slide*.55,h*.5),(w-10-slide,h-10),(w-10,h-10)]))
            p.setBrush(QColor(240,240,240,int(80*fade)))
            for j in range(4):
                y=14+j*6
                p.drawPath(path_poly([(c+2,y),(c+2+slide,y),(c+slide-2,y+3),(c+2,y+3)]))
            x=int((w+90)*self.phase)-45
            p.setPen(QPen(QColor(255,255,255,190),2));p.drawLine(max(c,x-30),5,min(w-c,x+30),5)
            p.drawLine(max(c,x-30),h-5,min(w-c,x+30),h-5)
            p.setPen(QPen(QColor(255,255,255,80),1));p.drawLine(x,8,x,h-8)
        p.end()
class Sigil(QWidget):
    def __init__(self):super().__init__();self.setFixedSize(92,86)
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        grad=QLinearGradient(0,0,92,86);grad.setColorAt(0,QColor("#dbdbdb"));grad.setColorAt(.13,QColor("#373737"));grad.setColorAt(.55,QColor("#0c0c0c"));grad.setColorAt(1,QColor("#a3a3a3"))
        p.setBrush(grad);p.setPen(QPen(QColor("#efefef"),1));p.drawPath(chamfer(4,3,84,80,15))
        p.setBrush(QColor("#0f0f0f"));p.setPen(QPen(QColor("#7a7a7a"),1));p.drawPath(chamfer(11,10,70,66,12))
        p.setBrush(QColor("#e5e5e5"));p.setPen(Qt.PenStyle.NoPen)
        p.drawPath(path_poly([(20,28),(32,38),(45,19),(59,38),(72,28),(65,52),(55,58),(45,69),(35,58),(26,52)]))
        p.setBrush(QColor("#0f0f0f"));p.drawPath(path_poly([(30,43),(45,33),(61,43),(54,52),(45,59),(37,52)]))
        p.setPen(QPen(QColor("#ffffff"),1));p.drawLine(22,19,34,19);p.drawLine(58,19,70,19);p.end()
class Thumb(QLabel):
    def __init__(self,item,parent=None):
        super().__init__(parent);self.item=item;self.phase=-1;self.setMinimumHeight(120);self.setAlignment(Qt.AlignmentFlag.AlignCenter);self.setObjectName("detailThumb")
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Fixed)
        self.setFixedHeight(144)
        self.original=QPixmap();self.setText("");self.preview_state="Preview not cached";self.bind(item)
    def bind(self,item):
        self.item=item;self.original=QPixmap();self.clear();self.preview_state="Preview not cached"
        self.parentWidget().owner.thumb_loader.request(item.get("cover_id",item["id"]),self)
    def apply_preview(self,key,pix):
        if key!=self.item.get("cover_id",self.item["id"]):return
        self.original=pix
        if not pix.isNull():self.setPixmap(pix.scaled(self.size(),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
        self.update()
        owner=self.parentWidget().owner
        if owner.selected and key==owner.selected.get("cover_id",owner.selected["id"]):owner.apply_detail_preview(key,pix)
    def reload_preview(self):
        self.parentWidget().owner.thumb_loader.request(self.item.get("cover_id",self.item["id"]),self)
        return True
    def resizeEvent(self,e):
        if not self.original.isNull():
            self.setPixmap(self.original.scaled(self.size(),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
        super().resizeEvent(e)
    def paintEvent(self,e):
        super().paintEvent(e)
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.original.isNull():
            w=self.width();h=self.height();p.fillRect(self.rect(),royal_skin.hud_color("#000000"))
            p.setPen(QPen(royal_skin.hud_color("#ffffff"),1));p.setBrush(Qt.BrushStyle.NoBrush);p.drawPath(chamfer(7,7,w-14,h-14,16))
            p.setBrush(royal_skin.hud_color("#ffffff"));p.setPen(Qt.PenStyle.NoPen);p.drawPath(path_poly([(w/2-17,h/2-24),(w/2+20,h/2-4),(w/2-17,h/2+16)]))
            p.setPen(royal_skin.hud_color("#ffffff"));p.setFont(QFont("Bahnschrift",10));p.drawText(8,h-28,w-16,22,int(Qt.AlignmentFlag.AlignCenter),self.item["provider"].upper()+"  /  "+self.preview_state.upper())
        if self.phase<0:duration_badge.paint(p,self,item=self.item);p.end();return
        w=self.width();h=self.height();t=self.phase
        # Six overlapping angular iris segments. Close on entry, open to expose the real thumbnail.
        q=max(0,1-t*1.6);a=w*.5*q
        p.setPen(QPen(royal_skin.hud_color("#c0c0c0"),1));p.setBrush(royal_skin.hud_color(8,8,8,int(230*q)))
        for j in range(3):
            y=j*h/3;z=(j+1)*h/3
            p.drawPath(path_poly([(0,y),(a,y),(max(0,a-15),y+10),(a,z-10),(max(0,a-10),z),(0,z)]))
            p.drawPath(path_poly([(w,y),(w-a,y),(min(w,w-a+15),y+10),(w-a,z-10),(min(w,w-a+10),z),(w,z)]))
        p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(royal_skin.hud_color(245,245,245,int(175*(1-t))),2))
        p.drawRect(1,1,w-3,h-3)
        x=int(w*t);p.setPen(QPen(royal_skin.hud_color(255,255,255,int(120*(1-t))),1));p.drawLine(x,0,x,h)
        duration_badge.paint(p,self,item=self.item)
        p.end()
class Card(Armor):
    def __init__(self,item,owner):
        super().__init__("card",owner.container);self.setMinimumHeight(318);self.item=item;self.owner=owner;self.setObjectName("card");self.setCursor(Qt.CursorShape.PointingHandCursor);self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        l=QVBoxLayout(self);l.setContentsMargins(13,13,13,13);l.setSpacing(5)
        self.thumb=Thumb(item,self);l.addWidget(self.thumb);meta=QHBoxLayout();self.provider_label=text("","blue");meta.addWidget(self.provider_label);meta.addStretch()
        self.tag_label=text("","muted");meta.addWidget(self.tag_label);l.addLayout(meta)
        self.title_label=text("","title",True);self.title_label.setMinimumHeight(60);self.title_label.setMaximumHeight(81);l.addWidget(self.title_label)
        self.channel_label=text("","muted",True);self.channel_label.setMaximumHeight(31);l.addWidget(self.channel_label)
        self.sub_label=text("","muted",True);l.addWidget(self.sub_label);l.addStretch()
        actions=QHBoxLayout();self.watch=button("Watch",lambda:owner.open_item(self.item),True);actions.addWidget(self.watch,1)
        self.dl=button("DL",lambda:(owner.pick(self.item),owner.download()));self.dl.setFixedWidth(44);actions.addWidget(self.dl)
        self.remove=button("Remove",lambda:owner.remove_history_item(self.item["id"]));actions.addWidget(self.remove);l.addLayout(actions)
        self.bind(item,initial=True)
    def bind(self,item,initial=False):
        old=self.item;self.item=item;owner=self.owner
        self.provider_label.setText(item["provider"].upper())
        self.tag_label.setText("NEW" if item["id"] in owner.new_ids else "Saved" if item["id"] in owner.db["saved"] else item["kind"])
        self.title_label.setText(item["title"]);self.channel_label.setText(item.get("channel",item["domain"]));self.sub_label.setText(item.get("subcategory",item["domain"]))
        self.watch.setText("View lessons" if item["kind"]=="COURSE" else "Watch" if source_type(item["url"]) else "Open")
        self.dl.setVisible(item["kind"]!="COURSE" and owner.mode!="HISTORY");self.remove.setVisible(owner.mode=="HISTORY")
        if not initial:
            if old.get("cover_id",old["id"])!=item.get("cover_id",item["id"]):self.thumb.bind(item)
            else:self.thumb.item=item;self.thumb.update()
    def mousePressEvent(self,e):
        self.owner.pick(self.item);super().mousePressEvent(e)
    def mouseDoubleClickEvent(self,e):self.owner.open_item(self.item)
    def keyPressEvent(self,e):
        if e.key() in (Qt.Key.Key_Return,Qt.Key.Key_Space):self.owner.pick(self.item)
        else:super().keyPressEvent(e)
class Main(QMainWindow):
    def __init__(self,root=ROOT):
        super().__init__();QApplication.instance().installEventFilter(self);self.base=Path(root);self.task=None;self.job=None;self.tmp=None;self.log=None;self.selected=None;self.topic="ALL";self.mode="VIDEO";self.cards=[];self.rows=[];self._page_items=[];self._page_signature=None;self.cols=0;self.page_size=24;self.visible_count=0;self.live=False;self.cycle=0;self.related=None;self.new_ids=set();self.sweep_start=0;self.animation_enabled=True
        self.previews=True;self.preview_job=None;self.preview_tmp=None;self.preview_log=None;self.preview_failed=set();self.preview_closing=False
        security.self_test();d=self.base/"local-data";d.mkdir(exist_ok=True)
        self.lock=open(d/"instance.lock","a+b");self.lock.seek(0)
        try:msvcrt.locking(self.lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:self.lock.close();raise RuntimeError("Another SOVEREIGN window is open.")
        self.vault=security.Vault(d);self.db=self.vault.load();self.db.setdefault("subscriptions",[]);self.index=public_index.Index(self.base/"public-catalog.sqlite")
        self.public=self.load_public()
        self.sfx=hud_sfx.Audio(ROOT/"runtime"/"hud-nightcity-study-v1");self.thumb_loader=thumb_loader.Loader(self);self.feed_cache=feed_cache.Feed(self.base/"public-catalog.sqlite",self);self.feed_cache.ready.connect(self.feed_ready);self.feed_revision=0;self._rank_waiting=False
        self.window_monitor=window_monitor.Monitor(self.base);self.window_monitor_timer=QTimer(self);self.window_monitor_timer.setInterval(1000);self.window_monitor_timer.timeout.connect(self.window_monitor.drain);self.window_monitor_timer.start()
        try:self.new_ids=set(json.loads((self.base/"public-refresh.json").read_text(encoding="utf-8")).get("new_ids",[]))
        except Exception:pass
        self.online_ids=[];self.online_query="";self.session_search_cache={};self.search_pending=False;self.search_terminal=False;self.search_local_ids=[];self.search_remote_ids=[];self.search_visible=False;self.search_detached=False;self.search_queued=False;self.social_rows=[];self.setWindowTitle("SOVEREIGN");self.resize(1500,900);self.setMinimumSize(1100,740)
        self.timer=QTimer(self);self.timer.setInterval(150);self.timer.timeout.connect(self.poll)
        self.live_timer=QTimer(self);self.live_timer.setInterval(5*60*1000);self.live_timer.timeout.connect(self.auto_refresh)
        self.animation=QTimer(self);self.animation.setTimerType(Qt.TimerType.PreciseTimer);self.animation.setInterval(12);self.animation.timeout.connect(self.animate_step)
        self.ambient_timer=QTimer(self);self.ambient_timer.setTimerType(Qt.TimerType.PreciseTimer);self.ambient_timer.setInterval(16);self.ambient_timer.timeout.connect(self.ambient_step)
        self.resize_debounce=QTimer(self);self.resize_debounce.setSingleShot(True);self.resize_debounce.setInterval(90);self.resize_debounce.timeout.connect(self.rebuild)
        self.query_debounce=QTimer(self);self.query_debounce.setSingleShot(True);self.query_debounce.setInterval(120);self.query_debounce.timeout.connect(self.apply_query_change)
        self.preview_debounce=QTimer(self);self.preview_debounce.setSingleShot(True);self.preview_debounce.setInterval(250);self.preview_debounce.timeout.connect(self.fetch_visible_previews)
        self.preview_timer=QTimer(self);self.preview_timer.setInterval(350);self.preview_timer.timeout.connect(self.poll_previews)
        try:self.cycle=int(json.loads((self.base/"catalog-seed.json").read_text(encoding="utf-8")).get("cycle",0))+1
        except Exception:pass
        central=QWidget();self.setCentralWidget(central);outer=QVBoxLayout(central);outer.setContentsMargins(14,12,14,10);outer.setSpacing(10)
        mast=Armor("mast");self.mast=mast;mast.setFixedHeight(94);head=QHBoxLayout(mast);head.setContentsMargins(22,6,26,6);head.setSpacing(14);head.addWidget(Sigil())
        brand=QVBoxLayout();brand.setSpacing(0);brand.addWidget(text("SOVEREIGN","brand"));brand.addWidget(text("TECHNICAL VIDEOS","brandSub"));head.addLayout(brand);head.addStretch()
        right=QVBoxLayout();right.addWidget(text("LIBRARY","mastEdition"));self.live_label=text("REFRESH OFF","mastStatus");right.addWidget(self.live_label);head.addLayout(right);outer.addWidget(mast)
        nav_host=QWidget();nav=QHBoxLayout(nav_host);nav.setContentsMargins(0,0,0,0);nav.setSpacing(6);self.nav={}
        nav_scroll=QScrollArea();nav_scroll.setWidgetResizable(True);nav_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff);nav_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded);nav_scroll.setFixedHeight(45);nav_scroll.setWidget(nav_host)
        for label,mode in [("For you","VIDEO"),("Courses","COURSES"),("New","NEW"),("Watch later","SAVED"),("History","HISTORY"),("My links","LINK"),("Sources","SOURCE")]:
            b=button(label,lambda _,m=mode:self.set_mode(m),check=True);b.setChecked(mode==self.mode);nav.addWidget(b);self.nav[mode]=b
        nav.addStretch();nav.addWidget(button("My playlists",lambda:playlist_ui.manager(self)));nav.addWidget(button("Add link",self.add));nav.addWidget(button("Local file",self.local));nav.addWidget(button("Channels",self.channels));self.live_btn=button("Live: OFF",self.toggle_live,check=True);nav.addWidget(self.live_btn);self.refresh_btn=button("Refresh",self.refresh_online,True);nav.addWidget(self.refresh_btn);outer.addWidget(nav_scroll)
        body=QHBoxLayout();body.setSpacing(8);outer.addLayout(body,1)
        self.topic_splitter=QSplitter(Qt.Orientation.Horizontal);self.topic_splitter.setHandleWidth(8);self.topic_splitter.setChildrenCollapsible(False);body.addWidget(self.topic_splitter,1)
        side=Armor();self.sidebar=side;side.setMinimumWidth(213);side.setMaximumWidth(540);s=QVBoxLayout(side);s.setContentsMargins(13,14,13,15);s.setSpacing(5);s.addWidget(text("TOPICS","blue"))
        self.topics={}
        topic_scroll=QScrollArea();topic_scroll.setWidgetResizable(True);topic_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        topic_widget=QWidget();topic_layout=QVBoxLayout(topic_widget);topic_layout.setContentsMargins(0,0,3,0);topic_layout.setSpacing(4)
        topic_scroll.setWidget(topic_widget);s.addWidget(topic_scroll,1)
        for d in ("ALL",)+tax.DOMAINS:
            b=button("All topics" if d=="ALL" else d,lambda _,d=d:self.set_topic(d),check=True);b.setChecked(d=="ALL");b.setProperty("topicButton",True);b.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Fixed);b.setAccessibleName(b.text());b.setStyleSheet("text-align:left;padding:8px 6px;font-size:12px;");topic_layout.addWidget(b);self.topics[d]=b
        topic_layout.addStretch();self.preview_btn=button("Previews: ON",self.toggle_previews,check=True);self.preview_btn.setChecked(True);s.addWidget(self.preview_btn);s.addWidget(button("Motion: ON",self.toggle_motion));self.sfx_btn=button("SFX: ON",self.toggle_sfx,check=True);self.sfx_btn.setChecked(True);s.addWidget(self.sfx_btn)
        self.music=background_music.Music(self)
        self.music_btn=button("Music: ON",self.toggle_music,check=True);s.addWidget(self.music_btn)
        self.music_volume=QSlider(Qt.Orientation.Horizontal);self.music_volume.setRange(0,100);self.music_volume.setFixedHeight(20);self.music_volume.setValue(self.music.volume);self.music_volume.setAccessibleName("Background music volume");self.music_volume.valueChanged.connect(self.music.set_volume);s.addWidget(self.music_volume)
        self.theme_btn=button("Theme: DARK",self.toggle_theme,check=True);s.addWidget(self.theme_btn);self.theme_btn.setChecked(royal_skin.mode=="light");self.theme_btn.setText("Theme: "+royal_skin.mode.upper())
        self.brave_btn=button("External Brave: ON" if self.db.get("brave_playback",False) else "External Brave: OFF",self.toggle_brave,check=True);self.brave_btn.setChecked(bool(self.db.get("brave_playback",False)));s.addWidget(self.brave_btn);s.addWidget(button("Privacy / network",self.privacy));s.addWidget(text("Library encrypted on this PC.","muted",True));self.topic_splitter.addWidget(side)
        mid=QWidget();ml=QVBoxLayout(mid);ml.setContentsMargins(0,0,0,0);ml.setSpacing(8);self.topic_splitter.addWidget(mid);self.topic_splitter.setStretchFactor(0,0);self.topic_splitter.setStretchFactor(1,1)
        sr=Armor();sl=QHBoxLayout(sr);sl.setContentsMargins(12,10,12,10);self.query=QLineEdit();self.query.setPlaceholderText("Search videos, topics, creators...");self.query.textChanged.connect(self.query_changed);self.query.returnPressed.connect(self.search_online);sl.addWidget(self.query,1);self.online_btn=button("Search YouTube",self.search_online,True);sl.addWidget(self.online_btn);self.refetch_btn=button("Re-fetch",lambda:self.search_online(force=True));sl.addWidget(self.refetch_btn)
        self.provider=QComboBox();self.provider.addItems(["All platforms","YouTube","Vimeo","CCC","FOSDEM","PeerTube","Internet Archive","TIB","Independent"]);self.provider.currentTextChanged.connect(self.rebuild);sl.addWidget(self.provider)
        self.subcat=QComboBox();self.subcat.setMinimumWidth(170);self.subcat.addItem("All subtopics");self.subcat.currentTextChanged.connect(self.rebuild);sl.addWidget(self.subcat);ml.addWidget(sr)
        line=QHBoxLayout();self.heading=text("Videos","big");line.addWidget(self.heading);line.addStretch();self.clear_history_btn=button("Clear history + cache / reset feed",self.clear_watch_history);line.addWidget(self.clear_history_btn);self.clear_history_btn.hide();self.count=text("","muted");line.addWidget(self.count);ml.addLayout(line)
        self.scroll=QScrollArea();self.scroll.setWidgetResizable(True);self.container=QWidget();self.grid=QGridLayout(self.container);self.grid.setContentsMargins(0,0,5,0);self.grid.setHorizontalSpacing(10);self.grid.setVerticalSpacing(10);self.grid.setAlignment(Qt.AlignmentFlag.AlignTop);self.scroll.setWidget(self.container);self.search_stack=QStackedWidget();self.fetch_hud=FetchingPanel();self.search_stack.addWidget(self.scroll);self.search_stack.addWidget(self.fetch_hud);ml.addWidget(self.search_stack,1)
        pages=QHBoxLayout();self.prev_btn=button("Previous",self.previous);self.more_btn=button("Next page",self.more,True);pages.addWidget(self.prev_btn);pages.addWidget(self.more_btn,1);ml.addLayout(pages)
        self.scroll.verticalScrollBar().valueChanged.connect(self.on_scroll)
        self.scroll.verticalScrollBar().valueChanged.connect(self.queue_previews)
        detail=Armor();self.detail_panel=detail;detail.setFixedWidth(285)
        shell=QVBoxLayout(detail);shell.setContentsMargins(14,14,14,16)
        detail_scroll=QScrollArea();detail_scroll.setWidgetResizable(True);detail_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner=QWidget();dl=QVBoxLayout(inner);dl.setContentsMargins(0,0,4,0);dl.setSpacing(4);dl.addWidget(text("SELECTED","blue"))
        detail_scroll.setWidget(inner);shell.addWidget(detail_scroll)
        self.detail_thumb=QLabel("Pick a video");self.detail_thumb.setAlignment(Qt.AlignmentFlag.AlignCenter);self.detail_thumb.setFixedHeight(82);self.detail_thumb.setObjectName("detailThumb");dl.addWidget(self.detail_thumb)
        self.detail_title=text("Nothing selected","title",True);self.detail_title.setMinimumHeight(54);self.detail_title.setMaximumHeight(85);dl.addWidget(self.detail_title)
        self.detail_meta=text("","muted",True);dl.addWidget(self.detail_meta)
        self.detail_desc=text("Pick a card to see what it covers.","",True);self.detail_desc.setMaximumHeight(60);dl.addWidget(self.detail_desc)
        self.watch_btn=button("Watch",lambda:self.open_item(self.selected),True);dl.addWidget(self.watch_btn)
        self.stream_btn=button("Stream now",lambda:self.open_item(self.selected,stream=True));dl.addWidget(self.stream_btn)
        self.cache_btn=button("Provider playback",lambda:None);self.cache_btn.hide()
        self.save_btn=button("Watch later",self.save);dl.addWidget(self.save_btn);self.playlist_btn=button("Add to playlist",lambda:playlist_ui.add_selected(self));dl.addWidget(self.playlist_btn);self.related_btn=button("More like this",self.more_like);dl.addWidget(self.related_btn)
        self.open_btn=button("Open source",lambda:self.open_external(self.selected));dl.addWidget(self.open_btn)
        dl.addWidget(text("DOWNLOAD QUALITY","blue"));self.quality=QComboBox();self.quality.addItems(["Best available","720p","1080p","1440p","2160p","4320p"]);self.quality.setCurrentText("Best available");dl.addWidget(self.quality)
        dl.addWidget(text("SPEED LIMIT","blue"));self.limit=QComboBox();self.limit.addItems(["Unlimited","1 MiB/s","2 MiB/s","5 MiB/s","10 MiB/s","20 MiB/s"]);self.limit.setCurrentText("Unlimited");dl.addWidget(self.limit)
        self.download_btn=button("Download options",self.download);dl.addWidget(self.download_btn);self.dl_note=text("Select a video.","muted",True);dl.addWidget(self.dl_note);self.stop_btn=button("Stop current task",self.cancel);dl.addWidget(self.stop_btn)
        dl.addWidget(button("Download log",self.show_download_log))
        dl.addStretch();dl.addWidget(text("Official players may show ads.","muted",True));body.addWidget(detail)
        foot=Armor();foot.setFixedHeight(45);fl=QHBoxLayout(foot);fl.setContentsMargins(14,9,14,9);self.status=text("Ready.","muted");fl.addWidget(self.status,1);fl.addWidget(text("vP04.21","blue"));outer.addWidget(foot)
        try:side_width=max(213,min(540,int(QSettings("SOVEREIGN","Appearance").value("topics_width",213))))
        except (ValueError,TypeError):side_width=213
        self.topic_splitter.setSizes([side_width,900]);QTimer.singleShot(0,lambda:self.restore_topics_width(side_width))
        self.topic_splitter.handle(1).setToolTip("Drag to resize Topics")
        self.topic_splitter.splitterMoved.connect(self.topics_resized)
        self.music.changed.connect(self.music_controls);QApplication.instance().applicationStateChanged.connect(self.music_context);self.music_controls()
        QTimer.singleShot(0,self.music_context)
        self.rebuild();self.pick(self.rows[0] if self.rows else None);self.update_controls();QTimer.singleShot(0,self.animate);self.ambient_timer.start()
    def load_social(self):
        f=self.base/"social-data"/"library.enc"
        if not f.exists():return []
        try:return security.Vault(f.parent).load()["items"]
        except Exception:return []
    def load_public(self):
        return self.index.query()

    def get_rows(self):
        mode=self.mode;prov=self.provider.currentText();words=self.query.text();sub=self.subcat.currentText()
        if mode=="ONLINE":
            return self.index.get_ordered(self.online_ids)
        if mode=="COURSES":
            return course_library.list_courses(self.index.db,self.topic,sub,words) if prov in ("All platforms","YouTube") else []
        if mode in ("LINK","SOURCE"):
            rows=self.db["items"] if mode=="LINK" else [catalog.entry(n,"https://www.youtube.com/"+("channel/"+h if h.startswith("UC") else h),tax.DOMAINS[0],"SOURCE") for n,h in public_ingest.SOURCES]
            return [i for i in rows if (mode=="SOURCE" or self.topic=="ALL" or i["domain"]==self.topic) and (prov=="All platforms" or i["provider"]==prov) and all(w in (i["title"]+" "+i["domain"]).casefold() for w in words.casefold().split())]
        ids=None
        if mode=="SAVED":ids=self.db["saved"]
        elif mode=="HISTORY":ids=[k for k,v in self.db.get("history",{}).items() if v.get("opened")]
        elif mode=="NEW":ids=self.new_ids
        view=self.index.query(self.topic,sub,prov,words,ids,self.related if mode=="VIDEO" else None,personal=self.db if mode=="VIDEO" else None,balance=mode=="VIDEO" and not self.related,technical_feed=mode=="VIDEO" and not self.related and not words.strip())
        if mode=="SAVED":
            extra=[i for i in self.db["items"] if i["id"] in ids and (self.topic=="ALL" or i["domain"]==self.topic)]
            return list(view)+extra
        return view

    def eventFilter(self,obj,event):
        # Application-local, no text is recorded; secret fields stay silent.
        if hasattr(self,"sfx") and self.sfx.enabled and isinstance(obj,QWidget):
            kind=event.type()
            if kind in (QEvent.Type.Enter,QEvent.Type.KeyPress,QEvent.Type.MouseButtonPress):
                parent=obj
                while parent is not None and parent is not self:
                    parent=parent.parentWidget()
                if parent is self and obj.isEnabled():
                    if kind==QEvent.Type.Enter and isinstance(obj,(QPushButton,QComboBox)) and obj.isVisible():
                        self.sfx.play("hover")
                    elif kind==QEvent.Type.MouseButtonPress and isinstance(obj,(QPushButton,QComboBox)) and obj.isVisible() and event.button()==Qt.MouseButton.LeftButton:
                        self.sfx.play("click")
                    elif kind==QEvent.Type.KeyPress and isinstance(obj,(QLineEdit,QTextEdit)) and not obj.isReadOnly():
                        secret=isinstance(obj,QLineEdit) and obj.echoMode()!=QLineEdit.EchoMode.Normal
                        if not secret:
                            key=event.key()
                            if key in (Qt.Key.Key_Backspace,Qt.Key.Key_Delete):
                                self.sfx.play("erase")
                            elif key in (Qt.Key.Key_Return,Qt.Key.Key_Enter):
                                self.sfx.play("enter")
                            elif event.text() and event.text().isprintable() and not event.modifiers() & (Qt.KeyboardModifier.ControlModifier|Qt.KeyboardModifier.MetaModifier):
                                self.sfx.play("type")
        # Tooltips are native transient top-level surfaces; do not recreate them
        # while the catalog is changing underneath the pointer.
        if event.type()==QEvent.Type.ToolTip:return True
        if event.type()==QEvent.Type.Show and isinstance(obj,(Armor,Thumb,Card,Sigil,ForgeButton)) and obj.isWindow() and obj is not self:
            obj.hide();return True
        return super().eventFilter(obj,event)
    def query_changed(self,*_):
        if self.search_pending:return
        self.query_debounce.start()
    def apply_query_change(self):
        if self.search_pending:return
        if self.search_terminal:self.clear_search_hud()
        if self.mode=="ONLINE":self.set_mode("VIDEO")
        else:self.rebuild()
    def search_online(self,force=False):
        self.query_debounce.stop()
        q=self.query.text().strip()
        if not q or self.job or self.search_queued:return
        if len(q)>240 or any(ord(x)<32 for x in q):
            self.status.setText("Search query must be 1-240 characters.");return
        self.online_query=q;self.search_pending=True;self.search_terminal=False;self.search_detached=False
        self.search_remote_ids=[];self.search_local_ids=[];self.search_visible=False
        key=" ".join(q.casefold().split());now=time.monotonic()
        self.session_search_cache={k:v for k,v in self.session_search_cache.items() if now-v[0]<300}
        prior=None if force else self.session_search_cache.get(key)
        self.fetch_hud.begin(q,self.animation_enabled);self.search_stack.setCurrentWidget(self.fetch_hud);self.sfx.play("fetch")
        self.heading.setText("Fetching YouTube");self.count.setText("QUERY ACTIVE");self.online_btn.setText("FETCHING")
        self.search_queued=True;self.update_controls()
        # Give Qt one complete paint cycle before process launch. Local FTS runs in the worker.
        QTimer.singleShot(20,lambda:self.dispatch_search(q,prior))
    def dispatch_search(self,q,prior):
        self.search_queued=False
        if getattr(self,"_closing",False) or self.job:return
        if prior and prior[1]:
            self.search_remote_ids=list(prior[1])
            if not self.search_detached:
                self.clear_search_hud();self.show_search_results(self.search_remote_ids,"Cached YouTube + local results")
            self.status.setText("Recent search reused. Re-fetch for fresh results.");self.update_controls();return
        self.start("Online search",[sys.executable,str(ROOT/"online_search.py"),q,str(self.base/"public-catalog.sqlite")])
        if not self.job and self.search_pending:self.end_search_hud("failed","Search worker could not start.")
    def show_search_results(self,ids,heading):
        incoming=list(dict.fromkeys(ids))
        if self.search_visible and self.mode=="ONLINE" and incoming==self.online_ids:
            self.heading.setText(heading);return
        if self.search_detached:return
        self.online_ids=incoming;self.search_visible=True
        if self.fetch_hud.state=="fetching":self.sfx.play("lock")
        self.fetch_hud.finish("idle","");self.search_stack.setCurrentWidget(self.scroll)
        pending=self.search_pending;self.search_pending=False
        try:self.set_mode("ONLINE");self.heading.setText(heading)
        finally:self.search_pending=pending
    def refresh_search_thumbs(self):
        for c in self.cards:
            if c.thumb.original.isNull():c.thumb.reload_preview()
    def clear_search_hud(self):
        self.search_pending=False;self.search_terminal=False
        self.fetch_hud.finish("idle","");self.search_stack.setCurrentWidget(self.scroll);self.online_btn.setText("Search YouTube")
    def end_search_hud(self,state,detail):
        if self.search_visible and self.online_ids:
            self.search_pending=False;self.search_terminal=False
            self.fetch_hud.finish(state,detail);self.heading.setText("Available search results");self.online_btn.setText("Search YouTube")
            self.status.setText(detail);return
        self.search_pending=False;self.search_terminal=True
        self.fetch_hud.finish(state,detail);self.search_stack.setCurrentWidget(self.fetch_hud)
        self.heading.setText({"failed":"Search failed","empty":"No online results","timeout":"Search timed out","cancelled":"Search cancelled"}[state])
        self.count.setText("0 videos" if state=="empty" else "REQUEST CLOSED")
        self.online_btn.setText("Search YouTube")
    def set_mode(self,mode):
        if self.search_pending and mode!="ONLINE":
            self.search_detached=True;self.clear_search_hud()
        if self.search_terminal:self.clear_search_hud()
        self.mode=mode;self.related=None
        for k,b in self.nav.items():b.setChecked(k==mode)
        self.rebuild()
    def set_topic(self,d):
        self.sfx.play("navigate")
        if self.search_pending or self.search_queued or self.task=="Online search":
            self.search_detached=True;self.clear_search_hud()
        if self.search_terminal:self.clear_search_hud()
        self.query_debounce.stop();self.query.blockSignals(True);self.query.clear();self.query.blockSignals(False)
        if self.mode=="ONLINE":
            self.mode="VIDEO"
            for k,b in self.nav.items():b.setChecked(k=="VIDEO")
        self.topic=d;self.related=None
        self.subcat.blockSignals(True);self.subcat.clear();self.subcat.addItem("All subtopics")
        if d!="ALL":self.subcat.addItems(list(tax.TOPICS[d])+["General / specialist lectures"])
        self.subcat.blockSignals(False)
        for k,b in self.topics.items():b.setChecked(k==d)
        self.update_controls();self.rebuild()
    def rebuild(self,*_):
        if getattr(self,"_closing",False) or not hasattr(self,"grid") or self.search_pending or self.search_terminal:return
        self.clear_history_btn.setVisible(self.mode=="HISTORY");self.clear_history_btn.setEnabled(not self.job)
        if self.mode=="VIDEO":
            personal={k:self.db.get(k,{}) for k in ("topic_interest","channel_interest","history")}
            params=dict(topic=self.topic,sub=self.subcat.currentText(),provider=self.provider.currentText(),words=self.query.text(),related=self.related,personal=personal,balance=not self.related,technical_feed=not self.related and not self.query.text().strip())
            rev=(self.feed_revision,self.index.db.execute("PRAGMA data_version").fetchone()[0])
            keys=self.feed_cache.request(params,rev)
            if keys is None:
                self._rank_waiting=True;self.heading.setText("Updating recommendations...");return
            self._rank_waiting=False;self.render_rows(feed_cache.MemoryView(self.index,keys))
        else:
            self.feed_cache.seq+=1;self._rank_waiting=False;self.render_rows(self.get_rows())
    def feed_ready(self,seq,key,ids):
        if self.mode!="VIDEO" or self.search_pending or not self._rank_waiting:return
        if isinstance(ids,str):
            if seq==self.feed_cache.seq:self._rank_waiting=False;self.status.setText("Ranking failed: "+ids[:140])
            return
        if self.feed_cache.accept(seq,key,ids):
            self._rank_waiting=False;self.render_rows(feed_cache.MemoryView(self.index,ids))
    def render_rows(self,rows):
        self.rows=rows;self.heading.setText("Related videos" if self.related and self.mode=="VIDEO" else {"VIDEO":"For you","NEW":"New","HISTORY":"History","SAVED":"Watch later","ONLINE":"YouTube search results","LINK":"My links","SOURCE":"Sources","COURSES":"Full courses and playlists"}[self.mode]);self.count.setText(str(len(rows))+" videos" if self.mode in ("VIDEO","NEW","ONLINE") else str(len(rows))+" items")
        self.cols=max(1,min(4,(max(300,self.scroll.viewport().width())-5)//270))
        self.visible_count=0;self.page_offset=0
        changed=self.append_page()
        if not changed:return
        for i in range(self.cols):self.grid.setColumnStretch(i,1)
        if self.selected and not any(i["id"]==self.selected["id"] for i in self._page_items):self.pick(self._page_items[0] if self._page_items else None)
        elif self.selected:self.highlight()
        self.scroll.verticalScrollBar().setValue(0)
        self.animate()
    def append_page(self):
        start=self.page_offset;page=list(self.rows[start:start+self.page_size])
        saved=set(self.db["saved"])
        sig=(self.mode,self.cols,start,len(self.rows),tuple((i["id"],i.get("duration"),i.get("duration_ms"),i.get("title"),i["id"] in saved,i["id"] in self.new_ids) for i in page))
        if self._page_signature==sig and len(self.cards)==len(page):
            self.visible_count=min(len(self.rows),start+self.page_size);return False
        self._page_signature=sig;self._page_items=page
        while self.grid.count():
            it=self.grid.takeAt(0);w=it.widget()
            if w and w not in self.cards:w.hide();w.deleteLater()
        for i,r in enumerate(self._page_items):
            if i<len(self.cards):c=self.cards[i];c.bind(r)
            else:c=Card(r,self);self.cards.append(c)
            self.grid.addWidget(c,i//self.cols,i%self.cols);c.show()
        for c in self.cards[len(self._page_items):]:c.hide();c.deleteLater()
        self.cards=self.cards[:len(self._page_items)]
        if not self.cards:
            empty=text("Watch history is empty." if self.mode=="HISTORY" else "No matching videos yet.","muted",True);empty.setParent(self.container);self.grid.addWidget(empty,0,0)
        self.visible_count=min(len(self.rows),start+self.page_size)
        self.more_btn.setText(f"Next page  /  {start+1 if len(self.rows) else 0}-{self.visible_count} of {len(self.rows):,}")
        self.more_btn.setEnabled(self.visible_count<len(self.rows));self.prev_btn.setEnabled(start>0)
        self.highlight();self.queue_previews();return True

    def toggle_previews(self):
        self.previews=not self.previews
        self.preview_btn.setChecked(self.previews)
        self.preview_btn.setText("Previews: ON" if self.previews else "Previews: OFF")
        if self.previews:
            self.preview_failed.clear();self.queue_previews()
        else:
            self.stop_previews()
            for c in self.cards:
                if c.thumb.original.isNull():c.thumb.preview_state="Preview not cached";c.thumb.update()
    def queue_previews(self,*_):
        if self.preview_closing or not (self.previews or self.live) or self.preview_job or self.job or self.isMinimized():return
        self.preview_debounce.start()
    def fetch_visible_previews(self):
        if self.preview_closing or not (self.previews or self.live) or self.preview_job or self.job or not self.isVisible() or self.isMinimized():return
        visible=self.scroll.viewport().rect().translated(0,self.scroll.verticalScrollBar().value())
        candidates=[]
        if self.selected:candidates.append(self.selected)
        candidates.extend(c.item for c in self.cards if c.geometry().intersects(visible.adjusted(0,-40,0,180)))
        todo={}
        for i in candidates:
            k=i["id"]
            if i.get("kind")=="VIDEO" and k not in self.preview_failed and not thumb_store.has(k):todo[k]=i
        if not todo:return
        batch=list(todo.values())[:12]
        self.preview_keys={i["id"] for i in batch}
        for c in self.cards:
            if c.item["id"] in self.preview_keys:c.thumb.preview_state="Loading preview";c.thumb.update()
        try:
            self.preview_tmp=tempfile.TemporaryDirectory(prefix="preview-",dir=history_cache.root(self.base))
            p=Path(self.preview_tmp.name);(p/"batch.json").write_text(json.dumps(batch),encoding="utf-8")
            self.preview_log=(p/"run.log").open("w+b")
            exe=Path(sys.executable);exe=exe.with_name("python.exe") if exe.name.lower()=="pythonw.exe" else exe
            self.preview_job=Worker([str(exe),str(ROOT/"preview_cache.py"),"batch",str(p/"batch.json")],self.preview_log)
            self.preview_started=time.monotonic();self.preview_timer.start()
        except Exception:
            self.preview_failed.update(self.preview_keys);self.stop_previews()
    def poll_previews(self):
        if not self.preview_job:return
        if time.monotonic()-self.preview_started>55:
            self.preview_failed.update(self.preview_keys);self.stop_previews();return
        if self.preview_job.proc.poll() is None:return
        try:
            log=Path(self.preview_tmp.name)/"run.log"
            report=json.loads(log.read_text(encoding="utf-8").splitlines()[-1])
            failed={k for k,s,n in report["results"] if s not in ("downloaded","cached")}
            self.preview_failed.update(failed)
        except Exception:self.preview_failed.update(self.preview_keys)
        self.stop_previews()
        for c in self.cards:
            if c.thumb.original.isNull():
                if not c.thumb.reload_preview() and c.item["id"] in self.preview_failed:
                    c.thumb.preview_state="Preview unavailable";c.thumb.update()
        if self.selected:
            self.request_detail_preview(self.selected)
        self.queue_previews()
    def stop_previews(self):
        self.preview_debounce.stop();self.preview_timer.stop()
        if self.preview_job:
            try:self.preview_job.close()
            except Exception:pass
        self.preview_job=None
        if self.preview_log:self.preview_log.close();self.preview_log=None
        if self.preview_tmp:self.preview_tmp.cleanup();self.preview_tmp=None
    def more(self):
        if self.visible_count<len(self.rows):
            self.sfx.play("navigate");self.page_offset+=self.page_size;self.append_page();self.scroll.verticalScrollBar().setValue(0);self.animate()
    def previous(self):
        if self.page_offset:
            self.sfx.play("navigate");self.page_offset=max(0,self.page_offset-self.page_size);self.append_page();self.scroll.verticalScrollBar().setValue(0);self.animate()

    def on_scroll(self,value):
        return

    def more_like(self):
        if not self.selected:return
        item=self.selected;self.topic="ALL";self.subcat.setCurrentIndex(0)
        for k,b in self.topics.items():b.setChecked(k=="ALL")
        self.provider.setCurrentIndex(0);self.query.clear();self.set_mode("VIDEO");self.related=item;self.rebuild()
    def animate(self):
        if not getattr(self,"animation_enabled",False) or not hasattr(self,"animation"):return
        for c in self.cards:
            if hasattr(c,"thumb"):c.thumb.phase=-1;c.thumb.update()
        self.sweep_start=time.monotonic();self.animation.start();self.sfx.play("sweep")
    def animate_step(self):
        t=(time.monotonic()-self.sweep_start)/0.28
        targets=[self.mast,self.detail_panel]+[c for c in self.cards if c.isVisible() and c.geometry().intersects(self.scroll.viewport().rect().translated(0,self.scroll.verticalScrollBar().value()))][:8]
        if t>=1:
            self.animation.stop()
            for c in [self.mast,self.detail_panel]+self.cards:
                c.phase=-1;c.update()
                if hasattr(c,"thumb"):c.thumb.phase=-1;c.thumb.update()
        else:
            for j,c in enumerate(targets):
                c.phase=max(0,min(1,t*1.20-j*.036));c.update()
                if hasattr(c,"thumb"):c.thumb.phase=c.phase;c.thumb.update()
    def ambient_step(self):
        if not self.animation_enabled or not self.isVisible() or self.isMinimized():return
        self.mast.ambient=(time.monotonic()%7.0)/7.0;self.mast.update()
    def changeEvent(self,e):
        super().changeEvent(e)
        if e.type()==QEvent.Type.WindowStateChange and hasattr(self,"ambient_timer"):
            if self.isMinimized():self.ambient_timer.stop();self.stop_previews()
            else:
                if self.animation_enabled:self.ambient_timer.start()
                self.queue_previews()
    def music_controls(self):
        self.music_btn.setEnabled(self.music.available);self.music_volume.setEnabled(self.music.available and self.music.enabled)
        self.music_btn.setChecked(self.music.available and self.music.enabled)
        self.music_btn.setText("Music: ON" if self.music.available and self.music.enabled else "Music: OFF" if self.music.available else "Music unavailable")
        self.music_volume.setToolTip(f"Background music volume: {self.music.volume}%")
    def restore_topics_width(self,width):
        total=max(1,self.topic_splitter.width()-self.topic_splitter.handleWidth());self.topic_splitter.setSizes([width,max(1,total-width)])
    def topics_resized(self,*_):
        if not hasattr(self,"scroll"):return
        QSettings("SOVEREIGN","Appearance").setValue("topics_width",self.sidebar.width())
        QTimer.singleShot(0,self.reflow_topics)
    def reflow_topics(self):
        if getattr(self,"_closing",False) or self.search_pending or self.search_terminal:return
        cols=max(1,min(4,(max(300,self.scroll.viewport().width())-5)//270))
        if cols!=self.cols and self.cards:
            self.cols=cols;self._page_signature=None;self.append_page()
            for i in range(4):self.grid.setColumnStretch(i,1 if i<cols else 0)
    def toggle_theme(self):
        royal_skin.apply("light" if royal_skin.mode=="dark" else "dark")
        self.theme_btn.setChecked(royal_skin.mode=="light");self.theme_btn.setText("Theme: "+royal_skin.mode.upper())
    def toggle_music(self):
        self.music.set_enabled(not self.music.enabled)
    def music_context(self,*_):
        if hasattr(self,"music"):
            self.music.set_context(QApplication.applicationState()==Qt.ApplicationState.ApplicationActive,self.task=="Player" or getattr(self,"_closing",False))
    def toggle_sfx(self):
        self.sfx.enabled=not self.sfx.enabled;self.sfx_btn.setChecked(self.sfx.enabled);self.sfx_btn.setText("SFX: ON" if self.sfx.enabled else "SFX: OFF")
        if self.sfx.enabled:self.sfx.play("lock")
    def toggle_motion(self):
        self.animation_enabled=not self.animation_enabled;mono_motion.driver().set_enabled(self.animation_enabled)
        self.fetch_hud.set_motion(self.animation_enabled)
        self.sender().setText("Motion: ON" if self.animation_enabled else "Motion: OFF")
        if self.animation_enabled:self.animate();self.ambient_timer.start()
        else:
            self.ambient_timer.stop();self.animation.stop()
            for c in [self.mast,self.detail_panel]+self.cards:
                c.phase=-1;c.update()
                if hasattr(c,"thumb"):c.thumb.phase=-1;c.thumb.update()
    def resizeEvent(self,e):
        super().resizeEvent(e)
        if hasattr(self,"scroll") and hasattr(self,"resize_debounce"):
            new=max(1,min(4,(max(300,self.scroll.viewport().width())-5)//270))
            if new!=self.cols:self.resize_debounce.start()
    def highlight(self):
        for c in self.cards:
            name="selectedCard" if self.selected and c.item["id"]==self.selected["id"] else "card"
            if c.objectName()!=name:c.setObjectName(name);c.style().unpolish(c);c.style().polish(c)
    def apply_detail_preview(self,key,pix):
        if self.selected and key==self.selected.get("cover_id",self.selected["id"]) and not pix.isNull():
            self.detail_thumb.setPixmap(pix.scaled(235,96,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
    def apply_preview(self,key,pix):self.apply_detail_preview(key,pix)
    def request_detail_preview(self,item):
        self.thumb_loader.request(item.get("cover_id",item["id"]),self)
    def pick(self,item):
        self.selected=item
        if not hasattr(self,"detail_title"):return
        self.detail_thumb.clear();self.detail_title.setText(item["title"] if item else "Nothing selected")
        self.detail_meta.setText((item.get("channel",item["provider"])+"  /  "+item["domain"]+("  /  "+duration_badge.label(item) if item["kind"]=="VIDEO" else "")) if item else "")
        self.detail_desc.setText((item.get("description") or ("Source website" if item["kind"]=="SOURCE" else "Imported link")) if item else "Pick a card to see what it covers.")
        self.detail_thumb.setText("VIDEO  >" if item and item["kind"]=="VIDEO" else "Pick a video" if not item else item["provider"])
        if item:self.request_detail_preview(item)
        self.highlight();self.update_controls();self.animate();self.queue_previews()
    def update_controls(self):
        if not hasattr(self,"download_btn"):return
        item=self.selected;busy=self.job is not None or self.search_queued
        self.watch_btn.setEnabled(bool(item) and not busy);self.stream_btn.setEnabled(bool(item) and not busy);self.save_btn.setEnabled(bool(item));self.open_btn.setEnabled(bool(item))
        self.download_btn.setEnabled(bool(item) and not busy)
        self.related_btn.setEnabled(bool(item and item["kind"]=="VIDEO"))
        typ=source_type(item["url"]) if item else ""
        permitted=bool(item and item["kind"]=="VIDEO" and (typ in ("youtube","vimeo","ccc","peertube") or (typ=="direct" and item["provider"]=="FOSDEM")))
        self.download_btn.setText("Download" if permitted else "Unavailable")
        self.download_btn.setEnabled(bool(permitted) and not busy)
        self.cache_btn.setEnabled(typ in ("youtube","vimeo"))
        self.cache_btn.setText("Revoke cache permission" if item and item["id"] in self.db.get("cache_approved",[]) else "Allow cache on Watch")
        self.dl_note.setText("yt-dlp / best available" if permitted else "No supported download" if item else "Select a video.")
        if item and item["kind"]=="COURSE":
            self.watch_btn.setText("View lessons");self.save_btn.setEnabled(False);self.download_btn.setEnabled(False)
        else:self.watch_btn.setText("Watch")
        self.playlist_btn.setEnabled(bool(item and item["kind"]=="VIDEO"))
        self.save_btn.setText("Remove from Watch later" if item and item["id"] in self.db["saved"] else "Watch later")
        self.online_btn.setEnabled(not busy);self.refetch_btn.setEnabled(not busy);self.query.setEnabled(not self.search_pending)
        for b in list(self.nav.values())+list(self.topics.values()):b.setEnabled(True)
        self.subcat.setEnabled(not self.search_pending);self.provider.setEnabled(not self.search_pending)
        if self.search_pending:self.prev_btn.setEnabled(False);self.more_btn.setEnabled(False)
        self.stop_btn.setEnabled(busy);self.refresh_btn.setEnabled(not busy)
        self.clear_history_btn.setEnabled(not busy and True)
    def history_item(self,key):
        row=self.index.db.execute("SELECT payload FROM videos WHERE id=?",(key,)).fetchone()
        return json.loads(row[0]) if row else next((i for i in self.db["items"] if i["id"]==key),None)
    def remove_history_item(self,key):
        if self.job or self.mode!="HISTORY":return
        import copy
        updated=copy.deepcopy(self.db)
        if not history_controls.remove(updated,key,self.history_item):return
        try:self.vault.save(updated)
        except Exception as e:self.status.setText("History change failed: "+str(e)[:140]);return
        self.db=updated;self.rebuild();self.status.setText("History entry removed; recommendation interests recalculated.")
    def clear_watch_history(self):
        if self.job:return
        if QMessageBox.question(self,"Clear watch history and reset recommendations","Clear ALL watch history, learned preferences, recent search cache, disposable search thumbnails and temporary playback files? Your Watch Later, playlists, saved links, catalog metadata and curated thumbnails remain intact.",QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Cancel)!=QMessageBox.StandardButton.Yes:return
        import copy
        self.stop_previews()
        session_ids=set(self.online_ids)|set(self.search_remote_ids)|set(self.search_local_ids)
        for stamp,ids in self.session_search_cache.values():session_ids.update(ids)
        try:cache_ids=history_cache.keys(self.db,self.index,session_ids)
        except Exception as e:self.status.setText("Cache inventory failed: "+str(e)[:140]);return
        updated=copy.deepcopy(self.db);history_controls.clear(updated)
        try:self.vault.save(updated)
        except Exception as e:self.status.setText("History reset failed: "+str(e)[:140]);return
        self.db=updated;self.related=None;self.session_search_cache.clear();self.online_ids=[];self.search_remote_ids=[];self.search_local_ids=[];self.online_query=""
        self.query.blockSignals(True);self.query.clear();self.query.blockSignals(False);self.query_debounce.stop()
        self.provider.blockSignals(True);self.provider.setCurrentIndex(0);self.provider.blockSignals(False)
        self.pick(None);self.set_topic("ALL");self.rebuild()
        from PySide6.QtGui import QPixmapCache
        QPixmapCache.clear();self.thumb_loader.clear();self.feed_cache.invalidate();self.preview_failed.clear()
        try:
            count,size,errors=history_cache.purge(self.base,cache_ids,ROOT/"thumbs")
            self.status.setText(f"History and preferences reset. {count} cache entries cleared ({size/1048576:.1f} MiB)."+(f" {errors} cache removal errors." if errors else " Library preserved."))
        except Exception as e:self.status.setText("History reset; cache cleanup incomplete: "+str(e)[:130])
    def save(self):
        if not self.selected:return
        key=self.selected["id"];saved=self.db["saved"]
        if key in saved:saved.remove(key)
        else:saved.append(key);live_feed.record(self.db,self.selected,"saved")
        self.vault.save(self.db);self.rebuild();self.status.setText("Watch later updated.")
    def add(self):
        d=QDialog(self);d.setWindowTitle("Add a link");l=QFormLayout(d);url=QLineEdit();url.setPlaceholderText("YouTube, Vimeo, PeerTube or HTTPS link");title=QLineEdit();topic=QComboBox();topic.addItems(catalog.DOMAINS)
        l.addRow("Link",url);l.addRow("Title",title);l.addRow("Topic",topic)
        bs=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel);bs.accepted.connect(d.accept);bs.rejected.connect(d.reject);l.addRow(bs);d.resize(570,210)
        if d.exec()!=QDialog.DialogCode.Accepted:return
        try:
            u=catalog.normalize(url.text());typ=source_type(u)
            if typ in ("x","instagram"):raise ValueError("X and Instagram are postponed.")
            kind="VIDEO" if typ else "LINK"
            item=feeds.video(title.text().strip() or catalog.provider(u)+" link",u,topic.currentText(),catalog.provider(u),kind=kind,rank=100)
            if self.index.has(item["id"]) or any(i["id"]==item["id"] for i in self.db["items"]):raise ValueError("Already in your library.")
            self.db["items"].append(item);self.vault.save(self.db);self.set_topic("ALL");self.provider.setCurrentIndex(0);self.query.clear();self.set_mode("LINK");self.pick(item)
        except Exception as e:QMessageBox.warning(self,"Add link",str(e))
    def channels(self):
        d=QDialog(self);d.setWindowTitle("YouTube channels");l=QVBoxLayout(d)
        l.addWidget(text("Add a public channel ID (starts with UC). Refresh checks the channel feed for technical videos. No login.",wrap=True))
        ed=QTextEdit();ed.setPlaceholderText("One channel ID per line, then | and a topic");ed.setPlainText("\n".join(c+" | "+t for c,t in self.db["subscriptions"]));l.addWidget(ed)
        l.addWidget(text("Topics: "+", ".join(catalog.DOMAINS),"muted",True))
        bs=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel);bs.accepted.connect(d.accept);bs.rejected.connect(d.reject);l.addWidget(bs);d.resize(660,350)
        if d.exec()!=QDialog.DialogCode.Accepted:return
        try:
            subs=[]
            for line in ed.toPlainText().splitlines():
                if not line.strip():continue
                c,t=(x.strip() for x in line.split("|",1))
                if not re.fullmatch(r"UC[A-Za-z0-9_-]{22}",c) or t not in catalog.DOMAINS:raise ValueError("Invalid channel ID or topic.")
                subs.append([c,t])
            if len(subs)>20:raise ValueError("Limit: twenty feeds per refresh.")
            self.db["subscriptions"]=subs;self.vault.save(self.db);self.status.setText("Channels saved. Click Refresh to connect.")
        except Exception as e:QMessageBox.warning(self,"Channels",str(e))
    def social_settings(self):
        d=QDialog(self);d.setWindowTitle("Social feeds");l=QFormLayout(d);old=self.db.get("social",{})
        info=text("Optional. X requires API access and may charge per request. Instagram requires an approved professional-account token. Nothing is fetched until you click Refresh social.",wrap=True);l.addRow(info)
        xt=QLineEdit(old.get("x_token",""));xt.setEchoMode(QLineEdit.EchoMode.Password);xq=QLineEdit(old.get("x_query",'"embedded firmware" OR "industrial control"'))
        it=QLineEdit(old.get("ig_token",""));it.setEchoMode(QLineEdit.EchoMode.Password);uid=QLineEdit(old.get("ig_uid",""));name=QLineEdit(old.get("ig_name",""))
        topic=QComboBox();topic.addItems(catalog.DOMAINS);topic.setCurrentText(old.get("topic",catalog.DOMAINS[0]))
        for label,widget in [("X bearer token",xt),("X search",xq),("Meta access token",it),("Your IG professional ID",uid),("Public business username",name),("Topic",topic)]:l.addRow(label,widget)
        actions=QHBoxLayout()
        def store():
            self.db["social"]={"x_token":xt.text().strip(),"x_query":xq.text().strip(),"ig_token":it.text().strip(),"ig_uid":uid.text().strip(),"ig_name":name.text().strip(),"topic":topic.currentText()}
            self.vault.save(self.db)
        def save_close():store();d.accept();self.status.setText("Social settings encrypted and saved.")
        def go():
            store()
            if not (xt.text().strip() or it.text().strip()):QMessageBox.information(d,"Social","Enter authorized API credentials first.");return
            if self.job:QMessageBox.information(d,"Social","Stop the current task first.");return
            if QMessageBox.question(d,"API requests","Make one request to each configured social API? Your provider may charge for API usage.")!=QMessageBox.StandardButton.Yes:return
            d.accept();QMessageBox.information(self,"Social","Social refresh is not included in this release.")
        actions.addWidget(button("Save",save_close));actions.addWidget(button("Refresh social",go,True));actions.addWidget(button("Cancel",d.reject));l.addRow(actions);d.resize(690,450);d.exec()
    def toggle_brave(self):
        enabled=not self.db.get("brave_playback",False)
        if enabled and not browser_playback.find_brave():
            self.brave_btn.setChecked(False);self.status.setText("Brave is not installed. Default browser retained.");return
        self.db["brave_playback"]=enabled;self.vault.save(self.db)
        self.brave_btn.setChecked(enabled);self.brave_btn.setText("External Brave: ON" if enabled else "External Brave: OFF")
        self.status.setText("Applies only to explicit browser links. Watch and Stream now use SOVEREIGN.")
    def open_provider(self,url):
        if self.db.get("brave_playback",False) and browser_playback.open_brave(url):
            self.status.setText("Opened Brave. Browser Shields settings apply.");return
        QDesktopServices.openUrl(QUrl(url));self.status.setText("Opened official provider player.")
    def open_external(self,item):
        if item and QMessageBox.question(self,"Open source","Open this provider in your regular browser? Its privacy settings apply.")==QMessageBox.StandardButton.Yes:self.open_provider(item["url"])
    def toggle_cache_permission(self):
        if not self.selected:return
        ids=self.db.setdefault("cache_approved",[]);key=self.selected["id"]
        if key in ids:ids.remove(key)
        elif QMessageBox.question(self,"Cache permission","Enable download-first playback for this video only? Confirm you own it or the provider and rights holder permit saving a copy.")==QMessageBox.StandardButton.Yes:ids.append(key)
        else:return
        self.vault.save(self.db);self.update_controls()
    def course_dialog(self,item):
        from PySide6.QtWidgets import QListWidget,QListWidgetItem
        from PySide6.QtGui import QIcon
        d=QDialog(self);d.setWindowTitle(item["title"]);l=QVBoxLayout(d)
        l.addWidget(text(item["title"],"title",True));l.addWidget(text(item["description"],"muted",True))
        rows=course_library.lessons(self.index.db,item["course_id"]);lst=QListWidget();lst.setIconSize(QSize(112,63));l.addWidget(lst,1)
        links={};sinks={}
        class LessonPreview:
            def __init__(self,row,key):self.row=row;self.key=key
            def apply_preview(self,key,pix):
                if key==self.key and not pix.isNull():
                    try:self.row.setIcon(QIcon(pix))
                    except RuntimeError:pass
        for pos,title,status,payload in rows:
            lesson=json.loads(payload) if payload else None
            label=f"{pos:03d}  {title}"+("  /  "+duration_badge.label(lesson) if lesson else "  [Unavailable]")
            e=QListWidgetItem(label);lst.addItem(e)
            if lesson:
                links[pos]=lesson;sinks[pos]=LessonPreview(e,lesson["id"]);e.setData(Qt.ItemDataRole.UserRole,pos)
            else:e.setFlags(e.flags() & ~Qt.ItemFlag.ItemIsEnabled)
        requested=set()
        def preview_visible(*_):
            first=lst.indexAt(lst.viewport().rect().topLeft()).row()
            first=max(0,first)
            for j in range(first,min(lst.count(),first+30)):
                e=lst.item(j);pos=e.data(Qt.ItemDataRole.UserRole)
                if pos in sinks and pos not in requested:
                    requested.add(pos);sink=sinks[pos];self.thumb_loader.request(sink.key,sink)
        lst.verticalScrollBar().valueChanged.connect(preview_visible);pt=QTimer(d);pt.setSingleShot(True);pt.timeout.connect(preview_visible);pt.start(0)
        def play(e=None):
            e=e or lst.currentItem()
            if e and e.data(Qt.ItemDataRole.UserRole) in links:
                lesson=links[e.data(Qt.ItemDataRole.UserRole)];d.accept();self.open_item(lesson,stream=True)
        lst.itemDoubleClicked.connect(play)
        bar=QHBoxLayout();bar.addWidget(button("Play selected lesson",lambda:play(),True));bar.addWidget(button("Open playlist in browser",lambda:self.open_provider(item["url"])));bar.addWidget(button("Close",d.accept));l.addLayout(bar);d.resize(900,680);d.exec()
    def open_item(self,item,stream=False):
        if not item:return
        if self.selected is not item:self.pick(item)
        if item["kind"]=="COURSE":self.course_dialog(item);return
        typ=source_type(item["url"])
        if not typ:self.open_external(item);return
        if self.job:
            if self.task in ("Refresh","Player"):self.cancel()
            else:self.status.setText(self.task+" active. Stop it before playing.");return
        live_feed.record(self.db,item,"opened");self.vault.save(self.db)
        self.status.setText("PLAYER / resolving maximum source");self.sfx.play("launch")
        self.start("Player",[sys.executable,str(ROOT/"watch_r05.py"),item["url"],item["title"],"stream"])
    def local(self):
        if self.job:return
        f,_=QFileDialog.getOpenFileName(self,"Play local file","","Media (*.mp4 *.mkv *.webm *.mov *.avi *.m4v *.mp3 *.flac *.wav *.opus)")
        if f:self.start("Player",[sys.executable,str(ROOT/"player.py"),"local",f,Path(f).name,"0"])
    def toggle_live(self):
        if self.live:
            self.live=False;self.live_timer.stop();self.live_btn.setChecked(False);self.live_btn.setText("Live: OFF");self.live_label.setText("REFRESH OFF")
            if self.task=="Refresh":self.cancel()
            if not self.previews:self.stop_previews()
            return
        if QMessageBox.question(self,"Live feed","Refresh every five minutes while this window is open? Public catalog requests only. No autoplay, video preloading or background service.")!=QMessageBox.StandardButton.Yes:
            self.live_btn.setChecked(False);return
        self.live=True;self.live_btn.setChecked(True);self.live_btn.setText("Live: ON");self.live_label.setText("REFRESH ON");self.live_timer.start();self.auto_refresh();self.queue_previews()
    def auto_refresh(self):
        if self.live and not self.job:self.run_refresh()
    def run_refresh(self):
        self.start("Refresh",[sys.executable,str(ROOT/"public_ingest.py"),"refresh",json.dumps(self.db["subscriptions"]),str(self.cycle)])
    def refresh_online(self):
        if self.job:return
        if not self.live and QMessageBox.question(self,"Refresh","Fetch more technical videos and thumbnails now?")!=QMessageBox.StandardButton.Yes:return
        self.run_refresh()
    def download(self):
        if not self.selected or self.job:return
        typ=source_type(self.selected["url"])
        if self.selected["kind"]!="VIDEO" or not (typ in ("youtube","vimeo","ccc","peertube") or (typ=="direct" and self.selected["provider"]=="FOSDEM")):return
        if QMessageBox.question(self,"Download","Confirm that you own this video or have permission to download it under the source terms. No login or access-control bypass is used.")!=QMessageBox.StandardButton.Yes:return
        folder=QFileDialog.getExistingDirectory(self,"Download folder")
        if folder:
            height="0" if self.quality.currentIndex()==0 else self.quality.currentText()[:-1]
            limit="0" if self.limit.currentIndex()==0 else self.limit.currentText().split()[0]+"M"
            self.status.setText("DOWNLOAD / preparing maximum source streams");self.sfx.play("download")
            args=[sys.executable,str(ROOT/"download.py"),self.selected["url"],folder,height,limit,"--authorized"];QTimer.singleShot(0,lambda:self.start("Download",args))
    def show_download_log(self):
        log=self.base/"download-logs"/"last-download.log"
        if not log.exists():QMessageBox.information(self,"Download log","No saved download log yet.");return
        d=QDialog(self);d.setWindowTitle("Last download log");layout=QVBoxLayout(d);edit=QTextEdit();edit.setReadOnly(True)
        edit.setPlainText(log.read_text(encoding="utf-8",errors="replace"));layout.addWidget(edit)
        layout.addWidget(button("Close",d.accept));d.resize(860,480);d.exec()
    def persist_download_log(self):
        if self.task!="Download" or not self.tmp:return
        try:
            folder=self.base/"download-logs";folder.mkdir(exist_ok=True)
            src=Path(self.tmp.name)/"run.log";dst=folder/"last-download.log"
            with src.open("rb") as f:
                size=src.stat().st_size
                if size<=2*1024*1024:data=f.read()
                else:
                    head=f.read(256*1024);f.seek(size-1536*1024)
                    data=head+b"\n[Middle of progress log omitted]\n"+f.read()
            temp=dst.with_suffix(".tmp");temp.write_bytes(data);os.replace(temp,dst)
        except OSError:pass
    def start(self,kind,args):
        if self.job:return
        if kind=="Player" and hasattr(self,"music"):self.music.set_context(False,True)
        self.stop_previews()
        try:
            self.tmp=tempfile.TemporaryDirectory(prefix="worker-",dir=history_cache.root(self.base));self.log=open(Path(self.tmp.name)/"run.log","w+b")
            # Always use console Python for workers so redirected stdout/stderr is reliable.
            if Path(args[0]).name.lower()=="pythonw.exe":
                candidate=Path(args[0]).with_name("python.exe")
                if candidate.is_file():args[0]=str(candidate)
            self.job=Worker(args,self.log);self.task=kind;self.job_started=time.monotonic();self.status.setText(kind+" running...");self.timer.start();self.update_controls()
        except Exception as e:
            if kind=="Online search":self.end_search_hud("failed",str(e)[:220]);self.cleanup()
            else:self.cleanup();QMessageBox.warning(self,kind,str(e))
    def poll(self):
        if not self.job:return
        if self.task in ("Refresh","Online search") and time.monotonic()-self.job_started>120:
            if self.task=="Online search":self.end_search_hud("timeout","The provider did not finish responding. Your existing catalog was retained.")
            self.cleanup();self.status.setText("Network task timed out. Existing catalog retained.");return
        try:
            with open(Path(self.tmp.name)/"run.log","rb") as reader:
                reader.seek(0,2);size=reader.tell();reader.seek(max(0,size-16000));lines=reader.read().decode("utf-8","replace").splitlines()
            if lines and self.task not in ("Player","Online search","Download"):self.status.setText(self.task+": "+lines[-1][:155])
            if lines and self.task=="Download":
                status=next((x for x in reversed(lines) if x.startswith(("[download]","[Merger]","REMUX_START","SOURCE_READY","ORIGINAL_AUDIO_RESOLVING","PREPARING_DOWNLOAD","VERIFIED "))),"")
                if status.startswith("[download]"):self.status.setText("Download: "+status[10:].strip()[:145])
                elif status.startswith(("[Merger]","REMUX_START")):self.status.setText("Merging video and audio...")
                elif status.startswith("SOURCE_READY"):self.status.setText("Source found. Starting download...")
                elif status.startswith("VERIFIED "):self.status.setText("Download complete. File verified.")
                elif status:self.status.setText("Finding video...")
            if self.task=="Online search":
                local=next((x[13:] for x in reversed(lines) if x.startswith("SEARCH_LOCAL ")),None)
                if local and not self.search_local_ids:
                    try:self.search_local_ids=json.loads(local)
                    except json.JSONDecodeError:pass
                packet=next((x[13:] for x in reversed(lines) if x.startswith("SEARCH_READY ")),None)
                if packet:
                    try:early=json.loads(packet)
                    except json.JSONDecodeError:early=None
                    if early and early["ids"]!=self.search_remote_ids:
                        self.search_remote_ids=early["ids"]
                        merged=list(dict.fromkeys(self.search_remote_ids+self.search_local_ids))
                        if merged and not self.search_detached:self.show_search_results(merged,"YouTube + local / caching previews")
                if self.search_visible and not self.search_detached:self.refresh_search_thumbs()
                for phase_line in reversed(lines):
                    if phase_line.startswith("SEARCH_PHASE "):
                        phase,_,detail=phase_line[13:].partition("|")
                        self.fetch_hud.stage(phase,detail);break
            code=self.job.proc.poll()
            if code is None:return
            kind=self.task
            if kind=="Download":self.persist_download_log()
            if kind=="Refresh" and code==0:
                data=json.loads((self.base/"public-refresh.json").read_text(encoding="utf-8"));self.feed_revision+=1;self.feed_cache.invalidate();self.public=self.load_public();self.new_ids=set(data["new_ids"]);self.cycle+=1;self.rebuild()
                self.status.setText(f"{len(self.new_ids)} new videos / {len(self.public)} total. Refresh complete.")
                self.status.setToolTip("\n".join(data.get("notes",[])))
            elif kind=="Online search" and code==0:
                payload=next((x[14:] for x in reversed(lines) if x.startswith("SEARCH_RESULT ")),None)
                if payload is None:raise RuntimeError("Missing online search report")
                report=json.loads(payload)
                if report["ids"]:
                    key=" ".join(self.online_query.casefold().split());self.session_search_cache[key]=(time.monotonic(),list(dict.fromkeys(report["ids"]+self.search_local_ids)))
                    if len(self.session_search_cache)>64:self.session_search_cache.pop(next(iter(self.session_search_cache)))
                self.online_ids=list(dict.fromkeys(report["ids"]+self.search_local_ids));previous_index=self.index;self.index=public_index.Index(self.base/"public-catalog.sqlite",initialize=False);previous_index.close();self.feed_revision+=1;self.feed_cache.invalidate();self.public=self.load_public()
                if self.search_detached:
                    self.clear_search_hud();self.rebuild()
                elif self.online_ids:
                    if self.fetch_hud.state=="fetching":self.sfx.play("lock")
                    self.clear_search_hud();self.set_mode("ONLINE");self.refresh_search_thumbs()
                else:self.end_search_hud("empty","YouTube returned no accessible matching videos. Try a different query.")
                self.status.setText(f"YouTube: {report['results']} results / {report['new']} new / {report['thumbnails']} cached previews / {len(self.online_ids)} combined")
            elif kind=="Social" and code==0:
                self.social_rows=self.load_social();self.set_mode("POST");self.status.setText((lines[-1] if lines else "Social feed refreshed.")[:190])
            elif kind=="Download" and code==0:
                verified=[x for x in lines if x.startswith("VERIFIED ")]
                self.status.setText("Download complete. File verified." if verified else "Download finished.")
            else:
                detail=next((line for line in reversed(lines) if line.startswith("ERROR")),lines[-1] if lines else "")
                if kind=="Online search" and not self.search_detached:self.end_search_hud("failed",detail[:220] or "Provider request failed. Try again.")
                self.status.setText(kind+(" closed." if code==0 else " failed: "+detail[:170]))
                if code and kind=="Download":self.status.setToolTip(detail+"\nOpen Download log for full details.")
            self.cleanup()
        except Exception as e:
            if self.search_pending:self.end_search_hud("failed",str(e)[:220])
            self.status.setText("Task error: "+str(e)[:150]);self.cleanup()
    def cleanup(self):
        if self.search_pending:self.end_search_hud("cancelled","The request stopped. Existing catalog entries are retained.")
        self.timer.stop()
        if self.job:
            try:self.job.close()
            except Exception:pass
        self.persist_download_log()
        self.job=None;self.task=None
        if hasattr(self,"music"):self.music_context()
        if self.log:self.log.close();self.log=None
        if self.tmp:self.tmp.cleanup();self.tmp=None
        self.update_controls();self.queue_previews()
        if self.mode=="ONLINE" and self.search_visible and self.online_ids:
            self.more_btn.setEnabled(self.visible_count<len(self.rows));self.prev_btn.setEnabled(self.page_offset>0)
    def cancel(self):
        if self.job:self.cleanup();self.status.setText("Stopped. Offline.")
    def privacy(self):
        QMessageBox.information(self,"Privacy / network","Live refresh is optional, only while open. No telemetry or sign-in. Saved links and preferences are AES-256-GCM encrypted. Thumbnails and public catalog records are local cache files. Web players run only on demand in a separate temporary session; requests outside provider allowlists are blocked. PeerTube uses direct HTTP, not P2P. Social API tokens stay encrypted. Official ads are not bypassed. Providers can still see playback. Downloads and local files remain unencrypted. Closing stops assigned workers.")
    def closeEvent(self,e):
        self._closing=True;mono_motion.driver().set_enabled(False);self.music.close();self.sfx.close();self.query_debounce.stop();self.resize_debounce.stop();QApplication.instance().removeEventFilter(self);self.feed_cache.close();self.thumb_loader.close();self.window_monitor_timer.stop();self.window_monitor.close();self.fetch_hud.timer.stop();self.preview_closing=True;self.stop_previews();self.live_timer.stop();self.animation.stop();self.ambient_timer.stop();self.cleanup();self.index.close();self.lock.close();e.accept()
Armor.paintEvent=royal_skin.plate
ForgeButton.paintEvent=royal_skin.control
Sigil.paintEvent=royal_skin.crest
CSS=CSS.replace("#070707","#000000").replace("#131313","#000000").replace("#1d1d1d","#050505").replace("#212121","#000000").replace("#ececec","#ffffff").replace("#666666","#ffffff").replace("#373737","#ffffff").replace("#727272","#ffffff").replace("#6e6e6e","#ffffff")
royal_skin.css_dark=CSS
catalog.DOMAINS=tax.DOMAINS
def main():
    import ctypes
    from PySide6.QtGui import QIcon
    if sys.platform=="win32":ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SOVEREIGN.Desktop")
    app=QApplication(sys.argv);app.setApplicationName("SOVEREIGN");app.setWindowIcon(QIcon(str(ROOT/"sovereign.ico")));royal_skin.apply(royal_skin.saved(),persist=False)
    try:w=Main();w.show()
    except Exception as e:QMessageBox.critical(None,"Startup failed",str(e));return 1
    return app.exec()
if __name__=="__main__":sys.exit(main())
