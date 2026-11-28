"""Optional, local-only background soundtrack. No audio assets shipped."""
import json,os
from pathlib import Path
from PySide6.QtCore import QObject,QSettings,QUrl,QTimer,Qt,Signal
from PySide6.QtMultimedia import QMediaPlayer,QAudioOutput
class Music(QObject):
 changed=Signal()
 def __init__(self,parent=None,source=None,settings=None):
  super().__init__(parent)
  self.settings=settings if settings is not None else QSettings("SOVEREIGN","BackgroundMusic")
  self.enabled=str(self.settings.value("enabled","true")).lower() in ("true","1")
  try:self.volume=max(0,min(100,int(self.settings.value("volume",16))))
  except (ValueError,TypeError):self.volume=16
  self.closed=False;self.active=False;self.busy=False;self.error=""
  self.player=QMediaPlayer(self);self.audio=QAudioOutput(self);self.audio.setVolume(0)
  self.player.setAudioOutput(self.audio);self.player.setLoops(QMediaPlayer.Loops.Infinite)
  self.player.errorOccurred.connect(self.on_error)
  self.fade=QTimer(self);self.fade.setInterval(25);self.fade.timeout.connect(self.ramp)
  if source is None:
   try:
    config=Path(os.environ["LOCALAPPDATA"])/"SOVEREIGN-PRIVATE-AUDIO"/"music.json"
    source=json.loads(config.read_text(encoding="utf-8"))["path"]
   except (OSError,KeyError,ValueError,TypeError):source=None
  self.source=Path(source) if source else None
  self.available=bool(self.source and self.source.is_file() and self.source.suffix.lower() in (".flac",".wav",".ogg",".mp3"))
  if self.available:self.player.setSource(QUrl.fromLocalFile(str(self.source.resolve())))
 def on_error(self,error,message):
  if self.closed:return
  self.error=message;self.available=False;self.fade.stop();self.audio.setVolume(0);self.player.stop();self.changed.emit()
 def set_context(self,active,busy):
  self.active=bool(active);self.busy=bool(busy);self.sync()
 def set_enabled(self,enabled):
  self.enabled=bool(enabled);self.settings.setValue("enabled",self.enabled);self.settings.sync();self.sync();self.changed.emit()
 def set_volume(self,value):
  self.volume=max(0,min(100,int(value)));self.settings.setValue("volume",self.volume)
  if self.should_play():self.fade.start()
  self.changed.emit()
 def should_play(self):return not self.closed and self.available and self.enabled and self.active and not self.busy
 def sync(self):
  if self.should_play():
   if self.player.playbackState()!=QMediaPlayer.PlaybackState.PlayingState:
    self.audio.setVolume(0);self.player.play()
   self.fade.start()
  else:
   self.fade.stop();self.audio.setVolume(0)
   if self.player.playbackState()!=QMediaPlayer.PlaybackState.StoppedState:self.player.pause()
 def ramp(self):
  if not self.should_play():self.fade.stop();return
  target=self.volume/100;current=self.audio.volume()
  delta=target-current
  if abs(delta)<=.012:self.audio.setVolume(target);self.fade.stop()
  else:self.audio.setVolume(current+(.012 if delta>0 else -.012))
 def close(self):
  self.closed=True;self.fade.stop();self.audio.setVolume(0);self.player.stop();self.player.setSource(QUrl());self.settings.sync()
