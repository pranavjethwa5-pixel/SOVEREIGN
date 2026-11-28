"""On-demand high-quality playback, with temporary yt-dlp cache for permitted recordings."""
import sys,json,tempfile,shutil,os,subprocess,threading,time
from pathlib import Path
from PySide6.QtCore import QProcess,QTimer,Qt,QObject,Signal
from PySide6.QtWidgets import QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QProgressBar,QMessageBox
import player, native_mpv
ROOT=Path(__file__).resolve().parent
def cache_allowed(url):
    typ=player.source_type(url)
    return typ in ("ccc","peertube") or (typ=="direct" and __import__("urllib.parse",fromlist=["urlsplit"]).urlsplit(url).hostname=="video.fosdem.org")
def main():
    url,title,mode=sys.argv[1:4];test="--test" in sys.argv[4:]
    app=QApplication([sys.argv[0]]);app.setStyleSheet("QWidget{background:#000;color:white;font-family:Bahnschrift;font-size:14px;} QPushButton{background:white;color:black;border:1px solid white;padding:10px;font-weight:bold;} QProgressBar{border:1px solid white;text-align:center;background:black;color:white;} QProgressBar::chunk{background:#dddddd;}")
    typ=player.source_type(url)
    authorized=mode=="authorized-cache" and typ in ("youtube","vimeo")
    if mode=="stream" and typ=="youtube":
        state={"cancelled":False,"player":None,"resolved":False}
        class Wait(QMainWindow):
            def closeEvent(self,event):
                state["cancelled"]=True;hud.timer.stop()
                if resolver.state()!=QProcess.ProcessState.NotRunning:resolver.kill()
                event.accept()
        wait=Wait();wait.setWindowTitle("SOVEREIGN | "+title)
        from watch_panel import WatchPanel
        body=QWidget(wait);layout=QVBoxLayout(body);layout.setContentsMargins(12,12,12,12)
        hud=WatchPanel(body);hud.begin(title,True);hud.stage("MAXIMUM SOURCE","Resolving source resolution, bitrate and original audio")
        layout.addWidget(hud,1);cancel=QPushButton("Cancel");cancel.setFixedWidth(220);cancel.setMinimumHeight(36);cancel.setStyleSheet("QPushButton{background:black;color:white;border:1px solid white;font-size:14px;font-weight:bold;} QPushButton:hover{background:white;color:black;}");layout.addWidget(cancel,0,Qt.AlignmentFlag.AlignRight);cancel.clicked.connect(wait.close)
        wait.setCentralWidget(body);wait.showFullScreen();started=time.monotonic();print("PLAYER_LOADING_VISIBLE",flush=True)
        resolver=QProcess(wait)
        resolver.setProgram(str(Path(sys.executable).with_name("python.exe")))
        resolver.setArguments([str(ROOT/"resolve_watch_source.py"),url])
        resolver.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
        def resolve():
            if not state["cancelled"]:
                print("MAXIMUM_STREAM_RESOLVING",flush=True);resolver.start()
        def finished(selected,error):
            if state["cancelled"] or state["resolved"]:return
            state["resolved"]=True
            if selected:
                try:
                    print("MAXIMUM_STREAM_SELECTED",selected["width"],selected["height"],selected["bitrate_kbps"],"RESOLVE_SECONDS",round(time.monotonic()-started,3),flush=True)
                    hud.stage("SOURCE LOCKED","Starting native decoder and playback surface")
                    state["player"]=native_mpv.play(url,title,0,test,stream=selected)
                    hud.timer.stop();wait.close();return
                except Exception as e:error=str(e)[:250]
            print("MAXIMUM_STREAM_UNAVAILABLE",error,flush=True)
            hud.finish("failed",error or "Source unavailable")
            if test:app.exit(2);return
            official=QPushButton("Use official adaptive player");layout.addWidget(official)
            def fallback():
                state["player"]=player.web_player(url,typ,title,False);wait.close()
            official.clicked.connect(fallback)
        def resolved(code,status):
            if state["cancelled"] or state["resolved"]:return
            if code!=0:return finished(None,"Source resolver exited without a usable stream.")
            try:
                result=json.loads(bytes(resolver.readAllStandardOutput()).decode("utf-8"))
                finished(result.get("selected"),result.get("error"))
            except (ValueError,UnicodeError):finished(None,"Invalid source resolver response.")
        def timeout():
            if not state["resolved"] and not state["cancelled"]:
                finished(None,"Source resolution timed out.")
                if resolver.state()!=QProcess.ProcessState.NotRunning:resolver.kill()
        resolver.finished.connect(resolved)
        resolver.errorOccurred.connect(lambda error:finished(None,"Source resolver failed to start.") if error==QProcess.ProcessError.FailedToStart else None)
        QTimer.singleShot(45000,timeout)
        QTimer.singleShot(0,resolve)
        return app.exec()
    if mode=="stream" or (not cache_allowed(url) and not authorized):
        try:
            window=native_mpv.play(url,title,0,test) if typ in ("ccc","direct","peertube") else player.web_player(url,typ,title,test)
        except Exception as e:print("PLAYER_ERROR",e,flush=True);return 1
        return app.exec()
    cache=__import__("history_cache").root(ROOT)
    if shutil.disk_usage(cache).free<8*1024**3:
        print("CACHE_SPACE_LOW_STREAMING",flush=True)
        w=native_mpv.play(url,title,0,test) if typ in ("ccc","direct","peertube") else player.web_player(url,typ,title,test);return app.exec()
    temp=tempfile.TemporaryDirectory(prefix="video-",dir=cache);state={"window":None,"output":None,"closed":False,"stream":False}
    def stop_transfer():
        if proc.state()!=QProcess.ProcessState.NotRunning:
            pid=proc.processId()
            if pid:subprocess.run(["taskkill","/PID",str(pid),"/T","/F"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=6,creationflags=subprocess.CREATE_NO_WINDOW)
            proc.waitForFinished(3000)
    class Wait(QMainWindow):
        def closeEvent(self,e):
            if proc.state()!=QProcess.ProcessState.NotRunning:
                state["closed"]=True;stop_transfer()
            e.accept()
    wait=Wait();wait.setWindowTitle("SOVEREIGN | "+title);wait.resize(700,250)
    central=QWidget();layout=QVBoxLayout(central);h=QLabel(title);h.setWordWrap(True);layout.addWidget(h)
    status=QLabel("Fetching best available video and audio...");status.setWordWrap(True);layout.addWidget(status)
    bar=QProgressBar();bar.setRange(0,0);layout.addWidget(bar)
    controls=QHBoxLayout();stream=QPushButton("Stream now");cancel=QPushButton("Cancel");controls.addWidget(stream);controls.addWidget(cancel);layout.addLayout(controls);wait.setCentralWidget(central)
    proc=QProcess(wait);proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels);buf=bytearray()
    def read():
        buf.extend(bytes(proc.readAllStandardOutput()))
        while b"\n" in buf:
            raw,_,rest=buf.partition(b"\n");buf[:]=rest
            line=raw.decode("utf-8","replace").strip();print(line,flush=True)
            if line.startswith("OUTPUT:"):state["output"]=line[7:]
            if line.startswith("[download]"):
                import re
                m=re.search(r"(\d+(?:\.\d+)?)%",line)
                if m:bar.setRange(0,1000);bar.setValue(round(float(m.group(1))*10))
                status.setText(line[:170])
            elif line.startswith("ERROR"):status.setText(line[:180])
    def open_stream():
        state["stream"]=True
        if proc.state()!=QProcess.ProcessState.NotRunning:stop_transfer()
        else:finish(1,QProcess.ExitStatus.NormalExit)
    def finish(code,kind):
        read()
        if state["closed"]:return
        path=state["output"]
        valid=False
        if code==0 and path:
            p=Path(path).resolve()
            valid=p.is_file() and p.is_relative_to(Path(temp.name).resolve())
        try:
            if valid:
                print("CACHE_PLAY",path,flush=True);state["window"]=native_mpv.play(path,title,0,test)
            else:
                print("CACHE_FALLBACK_STREAM",flush=True);state["window"]=native_mpv.play(url,title,0,test) if typ in ("ccc","direct","peertube") else player.web_player(url,typ,title,test)
            wait.hide();wait.close()
        except Exception as e:
            status.setText("Playback failed: "+str(e));print("PLAYER_ERROR",e,flush=True);bar.setRange(0,100);bar.setValue(0)
            if test:app.exit(1)
    stream.clicked.connect(open_stream);cancel.clicked.connect(wait.close);proc.readyReadStandardOutput.connect(read);proc.finished.connect(finish)
    wait.show()
    proc.start(sys.executable,[str(ROOT/"download.py"),url,temp.name,"0","0","--cache"]+(["--authorized"] if authorized else []))
    if not proc.waitForStarted(5000):temp.cleanup();return 1
    try:return app.exec()
    finally:
        if proc.state()!=QProcess.ProcessState.NotRunning:stop_transfer()
        temp.cleanup()
if __name__=="__main__":sys.exit(main())
