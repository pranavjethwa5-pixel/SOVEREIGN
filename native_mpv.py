"""Native, local mpv child player. No IPC server, no scripts, no ytdl, no history."""
import os,sys,subprocess,ctypes,tempfile,time,json,uuid
from pathlib import Path
from ctypes import wintypes
from PySide6.QtCore import Qt,QTimer,QProcess,QEvent,QObject
from PySide6.QtGui import QShortcut,QKeySequence
from PySide6.QtWidgets import QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QSlider,QComboBox
from PySide6.QtNetwork import QLocalSocket
ROOT=Path(__file__).resolve().parent
def binary():
    files=list((ROOT/"runtime"/"mpv").rglob("mpv.exe"))
    if len(files)!=1:raise RuntimeError("Verified portable mpv not installed")
    return str(files[0])
def play(url,title,height,test=False,stream=None):
    from player import resolve,source_type
    if stream is not None:source=stream["video"]
    elif url.startswith("https://"):source=resolve(url,height)
    else:
        p=Path(url).resolve(strict=True)
        if not p.is_file() or p.suffix.lower() not in (".mp4",".mkv",".webm",".mov",".avi",".m4v",".mp3",".flac",".wav",".opus"):raise ValueError("Unsupported local file")
        source=str(p)
    class Window(QMainWindow):
        def closeEvent(self,e):
            if hasattr(self,"keyboard_filter"):QApplication.instance().removeEventFilter(self.keyboard_filter)
            self.timer.stop();self.ipc.disconnectFromServer()
            if self.proc.state()!=QProcess.ProcessState.NotRunning:
                # Ask only the mpv children of our own native video surface to close.
                u=ctypes.WinDLL("user32",use_last_error=True)
                fn=ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
                u.EnumChildWindows.argtypes=[wintypes.HWND,fn,wintypes.LPARAM];u.PostMessageW.argtypes=[wintypes.HWND,wintypes.UINT,wintypes.WPARAM,wintypes.LPARAM]
                @fn
                def each(hwnd,param):
                    u.PostMessageW(hwnd,0x0010,0,0);return True
                u.EnumChildWindows(int(self.surface.winId()),each,0)
                if not self.proc.waitForFinished(1200):
                    self.proc.terminate()
                    if not self.proc.waitForFinished(1200):self.proc.kill();self.proc.waitForFinished(1500)
            self.collect()
            self.temp.cleanup();e.accept()
        def collect(self):
            if self.reported:return
            self.reported=True
            f=Path(self.temp.name)/"mpv.log"
            if f.exists():
                s=f.read_text(encoding="utf-8",errors="replace")
                for line in s.splitlines():
                    if any(t in line.lower() for t in ("using hardware decoding","vo:","video:","av:","error","failed","dropped","exit")):
                        if test:
                            import re
                            print(re.sub(r"https?://[^\s\"\x27]+","[media URL]",line)[:400],flush=True)
                if test:print("MPV_LOG", "NVDEC" if "using hardware decoding (nvdec" in s.lower() else "OTHER",flush=True)
    w=Window();w.setWindowTitle("SOVEREIGN | "+title);w.resize(1240,820);w.reported=False;w.temp=tempfile.TemporaryDirectory(prefix="mpv-",dir=__import__("history_cache").root(ROOT))
    central=QWidget();lay=QVBoxLayout(central);lay.setContentsMargins(12,12,12,12)
    heading=QLabel(title+(f" | MAX SOURCE: {stream['width']}x{stream['height']}  /  {stream['bitrate_kbps']/1000:.2f} Mbps reported" if stream else ""));heading.setWordWrap(True);lay.addWidget(heading)
    surface=w.surface=QWidget();surface.setAttribute(Qt.WidgetAttribute.WA_NativeWindow,True);surface.setStyleSheet("background:black");lay.addWidget(surface,1)
    seek=QSlider(Qt.Orientation.Horizontal);seek.setRange(0,10000);lay.addWidget(seek)
    bar=QHBoxLayout();status=QLabel("Loading...");bar.addWidget(status,1)
    pause=QPushButton("Pause");back=QPushButton("-10s");forward=QPushButton("+10s");mute=QPushButton("Mute")
    speed=QComboBox();speed.addItems(["0.5x","0.75x","1x","1.25x","1.5x","2x"]);speed.setCurrentText("1x")
    vol=QSlider(Qt.Orientation.Horizontal);vol.setRange(0,100);vol.setValue(70);vol.setMaximumWidth(100)
    for ctrl in (back,pause,forward,mute,QLabel("Speed"),speed,QLabel("Volume"),vol):bar.addWidget(ctrl)
    full=QPushButton("Windowed");bar.addWidget(full)
    cinema=QPushButton("Cinema [F11]");bar.addWidget(cinema)
    immersive=[False]
    def set_cinema(enabled):
        immersive[0]=enabled;heading.setVisible(not enabled);seek.setVisible(not enabled)
        for j in range(bar.count()):
            item=bar.itemAt(j)
            if item.widget():item.widget().setVisible(not enabled)
        lay.setContentsMargins(*(0,0,0,0) if enabled else (12,12,12,12));lay.setSpacing(0 if enabled else 6)
    def toggle_full():
        set_cinema(False)
        if w.isFullScreen():w.showNormal();full.setText("Fullscreen")
        else:w.showFullScreen();full.setText("Windowed")
    def toggle_cinema():
        w.showFullScreen();set_cinema(not immersive[0])
    full.clicked.connect(toggle_full);cinema.clicked.connect(toggle_cinema)
    if stream:
        def alternate():
            from player import web_player
            w.alternate=web_player(url,"youtube",title,False);w.close()
        alternate_btn=QPushButton("Official adaptive");alternate_btn.clicked.connect(alternate);bar.addWidget(alternate_btn)
    def escape():
        if immersive[0]:set_cinema(False)
        elif w.isFullScreen():toggle_full()
        else:w.close()
    for key,fn in (("F",toggle_full),("F11",toggle_cinema),("Escape",escape)):
        sc=QShortcut(QKeySequence(key),w);sc.activated.connect(fn)
    close=QPushButton("Close");close.clicked.connect(w.close);bar.addWidget(close);lay.addLayout(bar)
    w.setCentralWidget(central);w.showFullScreen();QApplication.processEvents()
    proc=w.proc=QProcess(w);proc.setProgram(binary())
    pipe="sovereign-"+uuid.uuid4().hex
    w.ipc=QLocalSocket(w);state={"duration":0,"time-pos":0,"pause":False,"volume":70};buf=bytearray();w.ready=False
    def cmd(*command):
        if w.ipc.state()==QLocalSocket.LocalSocketState.ConnectedState:
            w.ipc.write((json.dumps({"command":list(command)})+"\n").encode());w.ipc.flush()
    def connected():
        w.ready=True
        for i,name in enumerate(("duration","time-pos","pause","volume","video-params","video-bitrate","audio-params","audio-bitrate","speed","mute"),1):cmd("observe_property",i,name)
        cmd("set_property","volume",0 if test else 70)
    def received():
        buf.extend(bytes(w.ipc.readAll()))
        while b"\n" in buf:
            raw,_,rest=buf.partition(b"\n");buf[:]=rest
            try:
                data=json.loads(raw)
                if data.get("event")!="property-change":continue
                n=data.get("name");v=data.get("data")
                if v is None:continue
                state[n]=v
                if n=="pause":pause.setText("Play" if v else "Pause")
                if n=="mute":mute.setText("Unmute" if v else "Mute")
                if n in ("time-pos","duration"):
                    dur=state.get("duration") or 0;pos=state.get("time-pos") or 0
                    if dur and not seek.isSliderDown():seek.setValue(round(pos/dur*10000))
                    video=state.get("video-params") or {};br=state.get("video-bitrate") or 0
                    status.setText(f"{int(pos)//60}:{int(pos)%60:02d} / {int(dur)//60}:{int(dur)%60:02d}   {video.get('w','?')}x{video.get('h','?')}  {f"{br/1e6:.2f} Mbps measured" if br else (f"{stream['bitrate_kbps']/1000:.2f} Mbps reported" if stream else "bitrate unavailable")}")
            except (ValueError,TypeError):pass
    w.ipc.connected.connect(connected);w.ipc.readyRead.connect(received)
    def seek_step(seconds):cmd("seek",seconds,"relative+exact")
    pause.clicked.connect(lambda:cmd("cycle","pause"));back.clicked.connect(lambda:seek_step(-10));forward.clicked.connect(lambda:seek_step(10))
    # Qt controls and the native MPV child have separate keyboard event paths.
    class PlaybackKeys(QObject):
        def eventFilter(self,obj,event):
            if event.type() in (QEvent.Type.ShortcutOverride,QEvent.Type.KeyPress) and isinstance(obj,QWidget) and obj.window() is w:
                k=event.key()
                if k in (Qt.Key.Key_Left,Qt.Key.Key_Right) and not (event.modifiers() & (Qt.KeyboardModifier.ControlModifier|Qt.KeyboardModifier.AltModifier|Qt.KeyboardModifier.MetaModifier)):
                    event.accept()
                    if event.type()==QEvent.Type.KeyPress and not event.isAutoRepeat():seek_step(-10 if k==Qt.Key.Key_Left else 10)
                    return True
            return False
    w.keyboard_filter=PlaybackKeys(w);QApplication.instance().installEventFilter(w.keyboard_filter)
    mute.clicked.connect(lambda:cmd("cycle","mute"));speed.currentTextChanged.connect(lambda x:cmd("set_property","speed",float(x[:-1])))
    vol.valueChanged.connect(lambda x:cmd("set_property","volume",x));seek.sliderReleased.connect(lambda:cmd("seek",seek.value()/100,"absolute-percent"))
    w.control_state=state;w.control_cmd=cmd;w.seek_control=seek;w.pause_control=pause
    args=["--no-config","--input-ipc-server=\\\\.\\pipe\\"+pipe,"--load-scripts=no","--ytdl=no","--load-unsafe-playlists=no","--save-position-on-quit=no","--resume-playback=no","--no-terminal","--msg-level=all=v","--log-file="+str(Path(w.temp.name)/"mpv.log"),"--wid="+str(int(surface.winId())&0xffffffff),"--vo=gpu-next","--gpu-api=d3d11","--hwdec=nvdec-copy","--hwdec-codecs=all","--osc=yes","--keep-open=no","--cache=yes" if source.startswith("https://") else "--cache=no","--demuxer-max-bytes=64MiB","--demuxer-max-back-bytes=16MiB","--network-timeout=15","--sub-auto=no","--audio-file-auto=no","--tls-verify=yes"]
    keyfile=Path(w.temp.name)/"input.conf"
    keyfile.write_text("LEFT seek -10 relative+exact\nRIGHT seek 10 relative+exact\n",encoding="ascii")
    args+=["--input-conf="+str(keyfile),"--input-vo-keyboard=yes"]
    if stream:
        args+=["--cache-on-disk=no","--demuxer-max-bytes=128MiB","--demuxer-max-back-bytes=32MiB"]
        if stream.get("audio"):args+=["--audio-file="+stream["audio"]]
        if stream.get("user_agent"):args+=["--user-agent="+stream["user_agent"]]
    if test:args+=["--length=7","--mute=yes"]
    args+=["--",source];proc.setArguments(args)
    def done(code,state):
        status.setText("Playback finished." if code==0 else "Selected stream failed; no automatic quality downgrade. Use Official adaptive if desired." if stream else "Player stopped / failed: "+str(code))
        print("MPV_EXIT",code,state.name,flush=True);w.collect()
        if test:QTimer.singleShot(100,w.close)
    proc.finished.connect(done);proc.errorOccurred.connect(lambda err:status.setText("Player error: "+err.name))
    proc.start()
    if not proc.waitForStarted(5000):w.temp.cleanup();raise RuntimeError("mpv failed to start")
    w.timer=QTimer(w)
    def check():
        if not w.ready and w.ipc.state()==QLocalSocket.LocalSocketState.UnconnectedState:w.ipc.connectToServer(pipe)
        if w.ready:return
        f=Path(w.temp.name)/"mpv.log"
        if f.exists():
            try:
                s=f.read_text(encoding="utf-8",errors="replace")[-6000:]
                if "Using hardware decoding" in s:status.setText("Hardware decoding. Space: pause, arrows: seek, wheel: volume.")
            except OSError:pass
    w.timer.timeout.connect(check);w.timer.start(200);check()
    if test:
        def verify_controls():
            print("IPC_CONNECTED",w.ready,"STATE",json.dumps(state),flush=True)
            cmd("set_property","pause",True)
            QTimer.singleShot(450,lambda:(print("IPC_PAUSE",state.get("pause"),flush=True),cmd("set_property","pause",False),cmd("seek",2,"absolute")))
        QTimer.singleShot(2000,verify_controls);QTimer.singleShot(26000,w.close)
    return w
