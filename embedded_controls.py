"""SOVEREIGN controls for official embedded playback APIs; no iframe DOM injection."""
import json
from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QShortcut,QKeySequence
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QPushButton,QSlider,QComboBox,QLabel

YT_SCRIPT="""<script src="https://www.youtube.com/iframe_api"></script><script>
let svPlayer=null,svReady=false,svError=null,svQuality="unknown";
function onYouTubeIframeAPIReady(){
 svPlayer=new YT.Player('yt',{events:{
 onReady:function(){svReady=true;console.log('SOVEREIGN_TEST YT_READY');if(window.svTest){svPlayer.mute();svPlayer.playVideo();}},
 onError:function(e){svError=e.data;console.log('SOVEREIGN_TEST YT_ERROR '+e.data);},
 onPlaybackQualityChange:function(e){svQuality=e.data;},
 onStateChange:function(e){console.log('SOVEREIGN_TEST YT_STATE '+e.data+' '+svQuality);}
 }});
}
window.svControl=function(action,value){
 if(!svReady)return false;
 if(action==='toggle'){if(svPlayer.getPlayerState()===1)svPlayer.pauseVideo();else svPlayer.playVideo();}
 else if(action==='pause')svPlayer.pauseVideo();
 else if(action==='play')svPlayer.playVideo();
 else if(action==='seek')svPlayer.seekTo(Math.max(0,value),true);
 else if(action==='relative')svPlayer.seekTo(Math.max(0,svPlayer.getCurrentTime()+value),true);
 else if(action==='volume')svPlayer.setVolume(value);
 else if(action==='mute'){if(svPlayer.isMuted())svPlayer.unMute();else svPlayer.mute();}
 else if(action==='rate')svPlayer.setPlaybackRate(value);
 else return false;
 return true;
};
window.svStatus=function(){
 if(!svReady)return JSON.stringify({ready:false,error:svError});
 return JSON.stringify({ready:true,error:svError,position:svPlayer.getCurrentTime(),duration:svPlayer.getDuration(),playing:svPlayer.getPlayerState()===1,volume:svPlayer.getVolume(),muted:svPlayer.isMuted(),rate:svPlayer.getPlaybackRate(),rates:svPlayer.getAvailablePlaybackRates(),quality:svQuality!=="unknown"?svQuality:(typeof svPlayer.getPlaybackQuality==="function"?svPlayer.getPlaybackQuality():"unknown")});
};
</script>"""
VIMEO_SCRIPT=r"""<script src="https://player.vimeo.com/api/player.js"></script><script>
let svPlayer=new Vimeo.Player(document.querySelector('iframe')),sv={ready:false,position:0,duration:0,playing:false,volume:70,muted:false,rate:1,rates:[0.5,0.75,1,1.25,1.5,2]};
function svHeight(q){let m=String(q.id||"").match(/^(\d+)p$/i);if(m)return Number(m[1]);return ({"4k":2160,"2k":1440,"8k":4320})[String(q.id||"").toLowerCase()]||0;}
svPlayer.ready().then(async()=>{
 sv.ready=true;sv.qualityMode="Checking available quality";
 try{
  let choices=(await svPlayer.getQualities()).filter(q=>svHeight(q)>0).sort((a,b)=>svHeight(b)-svHeight(a));
  if(choices.length){sv.targetQuality=choices[0].id;await svPlayer.setQuality(sv.targetQuality);}
  sv.quality=await svPlayer.getQuality();sv.qualityMode=sv.targetQuality&&sv.quality===sv.targetQuality?"Maximum selected":"Provider quality";
 }catch(e){sv.qualityMode="Provider controls quality";try{sv.quality=await svPlayer.getQuality();}catch(_){}}
 try{sv.duration=await svPlayer.getDuration();sv.volume=100*await svPlayer.getVolume();if(window.svTest){await svPlayer.setMuted(true);await svPlayer.play();}}catch(e){sv.error=e.name;}
});
svPlayer.on('timeupdate',e=>{sv.position=e.seconds;sv.duration=e.duration;});svPlayer.on('play',()=>sv.playing=true);svPlayer.on('pause',()=>sv.playing=false);
svPlayer.on('qualitychange',e=>{sv.quality=e.quality;sv.qualityMode=sv.quality===sv.targetQuality?'Maximum selected':'Provider/user quality';});
svPlayer.on('volumechange',e=>{sv.volume=e.volume*100;});svPlayer.on('playbackratechange',e=>sv.rate=e.playbackRate);svPlayer.on('error',e=>sv.error=e.name);
window.svStatus=()=>JSON.stringify(sv);
window.svControl=function(a,v){if(!sv.ready)return false;
 let p;if(a==='toggle')p=sv.playing?svPlayer.pause():svPlayer.play();else if(a==='pause')p=svPlayer.pause();else if(a==='play')p=svPlayer.play();else if(a==='seek')p=svPlayer.setCurrentTime(Math.max(0,v));else if(a==='relative')p=svPlayer.setCurrentTime(Math.max(0,sv.position+v));else if(a==='volume')p=svPlayer.setVolume(v/100);else if(a==='mute'){sv.muted=!sv.muted;p=svPlayer.setMuted(sv.muted);}else if(a==='rate')p=svPlayer.setPlaybackRate(v);else return false;
 if(p)p.catch(e=>{sv.error=e.name;});return true;};
</script>"""
def api_html(body,typ,test):
 script=YT_SCRIPT if typ=="youtube" else VIMEO_SCRIPT if typ=="vimeo" else ""
 return body.replace("</body>","<script>window.svTest="+("true" if test else "false")+";</script>"+script+"</body>")
def attach(window,page,layout,header,status,typ,test=False):
 panel=QWidget(window);pl=QVBoxLayout(panel);pl.setContentsMargins(12,3,12,8);pl.setSpacing(4)
 seek=QSlider(Qt.Orientation.Horizontal);seek.setRange(0,10000);pl.addWidget(seek)
 row=QHBoxLayout();pl.addLayout(row)
 def button(name,fn):
  b=QPushButton(name);b.clicked.connect(fn);row.addWidget(b);return b
 state={"ready":False,"position":0,"duration":0,"playing":False,"muted":False}
 window.sv_state=state
 supported=typ in ("youtube","vimeo")
 def command(name,value=None):
  if not state.get("ready"):return
  page.runJavaScript("window.svControl && window.svControl("+json.dumps(name)+","+json.dumps(value)+")")
 window.sv_command=command
 back=button("-10s",lambda:command("relative",-10));play=button("Play",lambda:command("toggle"));forward=button("+10s",lambda:command("relative",10));mute=button("Mute",lambda:command("mute"))
 row.addWidget(QLabel("Speed"));speed=QComboBox();speed.addItems(["0.5x","0.75x","1x","1.25x","1.5x","2x"]);speed.setCurrentText("1x");row.addWidget(speed)
 row.addWidget(QLabel("Volume"));vol=QSlider(Qt.Orientation.Horizontal);vol.setRange(0,100);vol.setValue(70);vol.setMaximumWidth(115);row.addWidget(vol)
 clock=QLabel("Waiting for player");row.addWidget(clock,1)
 def immersive(enabled):
  window.sv_immersive=enabled;header.setVisible(not enabled);panel.setVisible(not enabled);layout.setContentsMargins(0,0,0,0);layout.setSpacing(0)
 window.sv_immersive=False
 def toggle_full():
  immersive(False)
  if window.isFullScreen():window.showNormal();full.setText("Fullscreen")
  else:window.showFullScreen();full.setText("Windowed")
 full=button("Windowed",toggle_full)
 button("Cinema [F11]",lambda:(window.showFullScreen(),immersive(not window.sv_immersive)))
 button("Close",window.close)
 for b in (back,play,forward,mute,speed,vol,seek):b.setEnabled(False)
 seek.sliderReleased.connect(lambda:command("seek",seek.value()*state.get("duration",0)/10000))
 speed.currentTextChanged.connect(lambda x:command("rate",float(x[:-1])))
 vol.valueChanged.connect(lambda v:command("volume",v))
 def esc():
  if window.sv_immersive:immersive(False)
  elif window.isFullScreen():toggle_full()
  else:window.close()
 for key,fn in (("F11",lambda:(window.showFullScreen(),immersive(not window.sv_immersive))),("Escape",esc),("F",toggle_full),("Space",lambda:command("toggle")),("Left",lambda:command("relative",-10)),("Right",lambda:command("relative",10)),("M",lambda:command("mute"))):
  shortcut=QShortcut(QKeySequence(key),window);shortcut.setContext(Qt.ShortcutContext.WindowShortcut);shortcut.activated.connect(fn)
 window.sv_immersive_set=immersive
 window.sv_panel=panel;window.sv_header=header;window.sv_play=play;window.sv_seek=seek
 layout.addWidget(panel)
 def stamp(v):
  v=max(0,int(v or 0));return f"{v//3600}:{v//60%60:02d}:{v%60:02d}" if v>=3600 else f"{v//60}:{v%60:02d}"
 def receive(raw):
  if not raw:return
  try:data=json.loads(raw)
  except (ValueError,TypeError):return
  state.update(data);ready=bool(state.get("ready"))
  for b in (back,play,forward,mute,speed,vol,seek):b.setEnabled(ready)
  if state.get("error") is not None:status.setText("Provider status: "+str(state["error"]))
  elif ready:
   if typ=="youtube":status.setText("YouTube adaptive quality | Select highest available in player Settings > Quality")
   elif typ=="vimeo":status.setText(state.get("qualityMode","Checking available quality")+(" / target "+state["targetQuality"] if state.get("targetQuality") else ""))
   else:status.setText("Embedded player ready")
  if not ready:return
  dur=state.get("duration") or 0;pos=state.get("position") or 0
  if dur and not seek.isSliderDown():seek.setValue(round(min(1,pos/dur)*10000))
  play.setText("Pause" if state.get("playing") else "Play");mute.setText("Unmute" if state.get("muted") else "Mute")
  if not vol.isSliderDown():
   vol.blockSignals(True);vol.setValue(round(state.get("volume",70)));vol.blockSignals(False)
  rate=str(state.get("rate",1))+"x";rate=rate.replace(".0x","x")
  if speed.findText(rate)>=0:speed.blockSignals(True);speed.setCurrentText(rate);speed.blockSignals(False)
  clock.setText(stamp(pos)+" / "+stamp(dur)+"  "+str(state.get("quality","")))
 timer=QTimer(window);timer.setInterval(300);timer.timeout.connect(lambda:page.runJavaScript("window.svStatus ? window.svStatus() : null",receive))
 if supported:timer.start()
 else:clock.setText("Provider controls inside video")
 window.sv_timer=timer
 return panel

