"""On-demand player. Separate process ends when closed. Never opens on startup."""
import os, sys, re, html, json, ctypes, subprocess
from urllib.parse import urlsplit
from pathlib import Path
os.environ.setdefault("QT_FFMPEG_DECODING_HW_DEVICE_TYPES","d3d11va,dxva2,cuda")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS","--disable-background-networking --disable-component-update --disable-sync --no-pings --disable-breakpad")
from PySide6.QtCore import Qt,QUrl,QTimer
from PySide6.QtWidgets import QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QSlider,QComboBox,QMessageBox
import feeds, catalog, media, embedded_controls
STYLE="QWidget{background:#0a0a0a;color:#ececec;font-family:Bahnschrift;font-size:14px;} QPushButton,QComboBox{background:#282828;border:1px solid #929292;padding:9px;color:white;} QPushButton:hover{background:#787878;} QSlider::groove:horizontal{background:#303030;height:5px;} QSlider::handle:horizontal{background:#b8b8b8;width:14px;margin:-5px 0;} "
APP_ID="Sovereign.Media.Desktop"
def source_type(url):
    p=urlsplit(url); h=p.hostname or ""
    if feeds.youtube_id(url):return "youtube"
    if h in ("vimeo.com","www.vimeo.com") and re.fullmatch(r"/\d+(?:/[A-Za-z0-9]+)?/?",p.path):return "vimeo"
    if h in ("x.com","twitter.com","www.x.com") and re.fullmatch(r"/[A-Za-z0-9_]+/status/\d+/?",p.path):return "x"
    if h in ("instagram.com","www.instagram.com") and re.fullmatch(r"/(?:p|reel|tv)/[A-Za-z0-9_-]+/?",p.path):return "instagram"
    if h=="video.blender.org" and re.fullmatch(r"/(?:videos/watch|w)/[A-Za-z0-9_-]{8,80}/?",p.path):return "peertube"
    if h=="media.ccc.de" and p.path.startswith("/v/"):return "ccc"
    if h in ("cdn.media.ccc.de","video.fosdem.org","blogs.nvidia.com") and p.path.lower().endswith((".mp4",".webm",".mkv")):return "direct"
    return ""
def progressive_score(file,duration=0):
    h=file.get("resolution",{}).get("id",0) or 0
    bitrate=file.get("bitrate") or ((file.get("size") or 0)*8/duration if duration else 0)
    return (h,bitrate,file.get("fps") or 0)
def resolve(url,height=0):
    typ=source_type(url)
    if typ=="direct":return url
    if typ=="peertube":
        ident=urlsplit(url).path.rstrip("/").split("/")[-1]
        data=json.loads(feeds.fetch("https://video.blender.org/api/v1/videos/"+ident))
        candidates=list(data.get("files",[]))
        for playlist in data.get("streamingPlaylists",[]):candidates.extend(playlist.get("files",[]))
        valid=[]
        for file in candidates:
            source=file.get("fileUrl") or "";p=urlsplit(source);h=file.get("resolution",{}).get("id",0)
            if p.scheme=="https" and p.hostname=="video.blender.org" and 0<h and (not height or h<=height) and p.path.lower().endswith((".mp4",".webm")):valid.append((progressive_score(file,data.get("duration") or 0),source))
        if not valid:raise ValueError("No same-host HTTP video file. No peer-to-peer playback is attempted.")
        return max(valid)[1]
    if typ!="ccc":raise ValueError("This source has no native stream adapter")
    cmd=[media.executable("yt-dlp"),"--ignore-config","--no-plugin-dirs","--no-cache-dir","--no-cookies","--no-cookies-from-browser","--no-playlist","--socket-timeout","12","--retries","1","--skip-download","--get-url","-f",("b" if not height else f"b[height<={height}]"),"-S","res,br,fps","--",url]
    r=subprocess.run(cmd,capture_output=True,text=True,timeout=30,creationflags=subprocess.CREATE_NO_WINDOW)
    if r.returncode:raise RuntimeError(r.stderr[-350:] or "No stream available")
    lines=r.stdout.strip().splitlines()
    if len(lines)!=1:raise RuntimeError("No single-stream recording")
    p=urlsplit(lines[0])
    if p.scheme!="https" or p.hostname not in ("cdn.media.ccc.de","media.ccc.de") or p.username or p.password or p.port not in (None,443):raise ValueError("Unexpected recording host")
    return lines[0]
def embed_html(url,typ):
    p=urlsplit(url)
    if typ=="youtube":
        v=feeds.youtube_id(url)
        src=f"https://www.youtube-nocookie.com/embed/{v}?autoplay=1&playsinline=1&cc_load_policy=0&enablejsapi=1&origin=https%3A%2F%2Fsovereign.media.desktop"
        content=f'<iframe id="yt" src="{src}" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe>'
    elif typ=="vimeo":
        parts=p.path.strip("/").split("/");src="https://player.vimeo.com/video/"+parts[0]+"?autoplay=1&quality=auto"+("&h="+parts[1] if len(parts)>1 else "")
        content=f'<iframe src="{src}" allow="autoplay; fullscreen; picture-in-picture" allowfullscreen></iframe>'
    elif typ=="instagram":
        content=f'<iframe src="https://www.instagram.com{html.escape(p.path.rstrip("/"),quote=True)}/embed/" allowfullscreen></iframe>'
    elif typ=="x":
        safe=html.escape(url,quote=True)
        content=f'<blockquote class="twitter-tweet" data-theme="dark" data-dnt="true"><a href="{safe}">Open public post</a></blockquote><script async src="https://platform.twitter.com/widgets.js" charset="utf-8"></script>'
    else:raise ValueError("Unsupported embed")
    return '<!doctype html><html><head><meta charset="utf-8"><meta name="referrer" content="strict-origin-when-cross-origin"><style>html,body{margin:0;height:100%;background:#000;color:#ddd;font-family:sans-serif}iframe{display:block;width:100%;height:100%;border:0}blockquote{margin:20px auto}</style></head><body>'+content+'</body></html>'
def web_player(url,typ,title,test=False):
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWebEngineCore import QWebEngineProfile,QWebEnginePage,QWebEngineUrlRequestInterceptor,QWebEngineSettings
    roots={
      "youtube":("youtube.com","youtube-nocookie.com","googlevideo.com","ytimg.com","google.com","gstatic.com","googleapis.com","doubleclick.net","googlesyndication.com","googleadservices.com"),
      "vimeo":("vimeo.com","vimeocdn.com","akamaized.net","cloudfront.net"),
      "instagram":("instagram.com","cdninstagram.com","fbcdn.net","facebook.com","facebook.net"),
      "x":("twitter.com","x.com","twimg.com","t.co")
    }[typ]
    class Filter(QWebEngineUrlRequestInterceptor):
        def __init__(self,parent=None):super().__init__(parent);self.allowed=0;self.blocked=0;self.hosts=set()
        def interceptRequest(self,info):
            q=info.requestUrl();scheme=q.scheme();h=q.host().lower()
            if scheme in ("data","blob","about"):return
            if scheme!="https" or not any(h==x or h.endswith("."+x) for x in roots):
                self.blocked+=1;info.block(True);return
            self.allowed+=1;self.hosts.add(h)
            if typ=="youtube" and h in ("www.youtube.com","www.youtube-nocookie.com") and q.path().startswith("/embed/"):
                info.setHttpHeader(b"Referer",b"https://sovereign.media.desktop/")
    class Page(QWebEnginePage):
        def javaScriptConsoleMessage(self,level,message,line,source):
            if message.startswith("SOVEREIGN_TEST"):print(message,flush=True)
        def acceptNavigationRequest(self,q,kind,main):
            if main and q.scheme() not in ("data","about") and q.host()!="sovereign.media.desktop":
                return False
            return True
        def createWindow(self,kind):return None
    window=QMainWindow();window.setWindowTitle("SOVEREIGN | "+title);window.resize(1200,800)
    central=QWidget();layout=QVBoxLayout(central);layout.setContentsMargins(0,0,0,0);layout.setSpacing(0)
    header=QWidget(central);hl=QVBoxLayout(header);hl.setContentsMargins(12,4,12,4);hl.setSpacing(2)
    label=QLabel(title);label.setWordWrap(True);hl.addWidget(label)
    notice=QLabel("Official "+typ+" player. Provider requests and ads may still occur.");hl.addWidget(notice);layout.addWidget(header)
    view=QWebEngineView();profile=QWebEngineProfile(view)
    profile.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies)
    profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.MemoryHttpCache)
    profile.setHttpCacheMaximumSize(32*1024*1024)
    interceptor=Filter(profile);profile.setUrlRequestInterceptor(interceptor)
    profile.downloadRequested.connect(lambda request:request.cancel())
    page=Page(profile,view);view.setPage(page)
    s=page.settings()
    for name in ("LocalContentCanAccessFileUrls","LocalContentCanAccessRemoteUrls","JavascriptCanOpenWindows","JavascriptCanAccessClipboard","PluginsEnabled","DnsPrefetchEnabled","HyperlinkAuditingEnabled","AllowRunningInsecureContent","AutoLoadIconsForPage"):
        attr=getattr(QWebEngineSettings.WebAttribute,name,None)
        if attr is not None:s.setAttribute(attr,False)
    s.setAttribute(QWebEngineSettings.WebAttribute.FullScreenSupportEnabled,True)
    s.setAttribute(QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture,False)
    page.permissionRequested.connect(lambda permission:permission.deny())
    layout.addWidget(view,1)
    status=QLabel("Loading player...");hl.addWidget(status)
    embedded_controls.attach(window,page,layout,header,status,typ,test)
    def provider_full(request):
        request.accept()
        if request.toggleOn():window.showFullScreen();window.sv_immersive_set(True)
        else:window.sv_immersive_set(False)
    page.fullScreenRequested.connect(provider_full)
    def loaded(ok):
        status.setText("Player page loaded." if ok else "Provider page failed.")
        print("WEB_PAGE_LOADED",ok,flush=True)
    view.loadFinished.connect(loaded)
    window.setCentralWidget(central);window.showFullScreen()
    page_html=embedded_controls.api_html(embed_html(url,typ),typ,test)
    view.setHtml(page_html,QUrl("https://sovereign.media.desktop/"))
    if test:
        def report():
            print("WEB_REQUESTS",interceptor.allowed,"BLOCKED",interceptor.blocked,"HOSTS",",".join(sorted(interceptor.hosts)),flush=True)
            window.close()
        QTimer.singleShot(20000,report)
    return window
def native_player(url,title,height=0,test=False):
    from PySide6.QtMultimedia import QMediaPlayer,QAudioOutput
    from PySide6.QtMultimediaWidgets import QVideoWidget
    class NativeWindow(QMainWindow):
        def closeEvent(self,event):
            if getattr(self,"player",None):
                self.player.stop()
                self.player.setVideoOutput(None)
                self.player.setAudioOutput(None)
                self.player.setSource(QUrl())
                QApplication.processEvents()
            event.accept()
    window=NativeWindow();window.setWindowTitle("SOVEREIGN | "+title);window.resize(1200,790)
    widget=QWidget();layout=QVBoxLayout(widget);layout.setContentsMargins(12,12,12,12)
    label=QLabel(title);label.setWordWrap(True);layout.addWidget(label)
    view=QVideoWidget();view.setStyleSheet("background:black");layout.addWidget(view,1)
    player=QMediaPlayer(window);window.player=player;audio=QAudioOutput(window);audio.setVolume(0 if test else .7);player.setAudioOutput(audio);player.setVideoOutput(view)
    slider=QSlider(Qt.Orientation.Horizontal);layout.addWidget(slider)
    status=QLabel("Loading...");layout.addWidget(status)
    controls=QHBoxLayout();play=QPushButton("Play / pause");stop=QPushButton("Stop");full=QPushButton("Fullscreen");close=QPushButton("Close")
    volume=QSlider(Qt.Orientation.Horizontal);volume.setRange(0,100);volume.setValue(70);volume.setMaximumWidth(100)
    rate=QComboBox();rate.addItems(["0.5x","1x","1.25x","1.5x","2x"]);rate.setCurrentIndex(1)
    for q in (play,stop,full,QLabel("Speed"),rate,QLabel("Volume"),volume,close):controls.addWidget(q)
    layout.addLayout(controls)
    player.durationChanged.connect(lambda ms:slider.setRange(0,min(ms,2147483647)))
    player.positionChanged.connect(lambda ms:(slider.setValue(ms),status.setText(f"{ms//1000}s / {player.duration()//1000}s  |  {player.mediaStatus().name}")))
    slider.sliderMoved.connect(player.setPosition)
    play.clicked.connect(lambda:player.pause() if player.playbackState()==QMediaPlayer.PlaybackState.PlayingState else player.play())
    stop.clicked.connect(player.stop);close.clicked.connect(window.close)
    full.clicked.connect(lambda:window.showNormal() if window.isFullScreen() else window.showFullScreen())
    volume.valueChanged.connect(lambda x:audio.setVolume(x/100));rate.currentTextChanged.connect(lambda x:player.setPlaybackRate(float(x[:-1])))
    player.errorOccurred.connect(lambda err,msg:(status.setText("Playback failed: "+msg),print("MEDIA_ERROR",err,msg,flush=True)))
    player.mediaStatusChanged.connect(lambda s:print("MEDIA_STATUS",s.name,flush=True))
    frames=[0,0,0]
    def frame(f):
        if f.isValid():
            frames[0]+=1;frames[1]=f.width();frames[2]=f.height()
    view.videoSink().videoFrameChanged.connect(frame)
    window.setCentralWidget(widget);window.show()
    if url.startswith("https://"):player.setSource(QUrl(resolve(url,height)))
    else:
        path=Path(url).resolve(strict=True)
        if not path.is_file() or path.suffix.lower() not in (".mp4",".mkv",".webm",".mov",".avi",".m4v",".mp3",".flac",".wav",".opus"):raise ValueError("Unsupported local file")
        player.setSource(QUrl.fromLocalFile(str(path)))
    player.play()
    if test:
        def report():
            print("NATIVE_TEST",frames,"POSITION",player.position(),"STATUS",player.mediaStatus().name,flush=True)
            window.close()
        QTimer.singleShot(7000,report)
    return window
def main():
    if len(sys.argv)<3:return 2
    mode,url=sys.argv[1:3];title=sys.argv[3] if len(sys.argv)>3 else "Player";height=int(sys.argv[4]) if len(sys.argv)>4 else 0
    test="--test" in sys.argv[5:]
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    app=QApplication([sys.argv[0]]);app.setStyleSheet(STYLE);app.setApplicationName("SOVEREIGN")
    try:
        typ=source_type(url)
        if mode=="local" or typ in ("ccc","direct","peertube"):
            from native_mpv import play
            w=play(url,title,height,test)
        elif typ in ("youtube","vimeo","instagram","x"):w=web_player(url,typ,title,test)
        else:raise ValueError("No player for this link. Use Open source.")
    except Exception as e:
        print("PLAYER_ERROR",str(e),flush=True)
        if not test:QMessageBox.critical(None,"Player",str(e))
        return 1
    return app.exec()
if __name__=="__main__":sys.exit(main())
