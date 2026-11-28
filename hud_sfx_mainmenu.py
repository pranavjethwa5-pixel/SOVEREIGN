"""Low-latency native polyphonic HUD audio. No external dependencies."""
import ctypes as c, threading, queue, time, random, wave, os, json, hashlib
from pathlib import Path
from ctypes import wintypes as w
class Format(c.Structure):
 _pack_=1
 _fields_=[('tag',w.WORD),('channels',w.WORD),('rate',w.DWORD),('bytes',w.DWORD),('align',w.WORD),('bits',w.WORD),('extra',w.WORD)]
class Header(c.Structure):
 _fields_=[('data',c.c_void_p),('length',w.DWORD),('recorded',w.DWORD),('user',c.c_size_t),('flags',w.DWORD),('loops',w.DWORD),('next',c.c_void_p),('reserved',c.c_size_t)]
class Audio:
 priority={'hover':0,'click':2,'type':1,'erase':1,'enter':2,'sweep':2,'navigate':3,'fetch':4,'lock':5,'launch':4,'download':4}
 def __init__(self,root):
  self.enabled=True;self.closed=False;self.q=queue.Queue(32);self.last_result=None;self.history=[];self.errors=[];self.last={};self.bags={};self.previous={};self.buffers={};self.rng=random.Random()
  local=Path(os.environ.get('LOCALAPPDATA',''))/'SOVEREIGN-PRIVATE-AUDIO'/'cp77-mainmenu-v221-clean'
  try:
   entries=json.loads((local/'manifest.json').read_text(encoding='utf-8'))
   assert set(self.priority)=={x['key'] for x in entries}
   assert all(Path(x['filename']).name==x['filename'] and hashlib.sha256((local/x['filename']).read_bytes()).hexdigest()==x['sha256'] for x in entries)
   self.local_mode=True
  except (OSError,ValueError,AssertionError,KeyError,TypeError):
   self.local_mode=False
  self.shared_last={};self.last={}
  for k in self.priority:
   self.buffers[k]=[]
   for f in sorted((local if self.local_mode else root).glob((k if self.local_mode or k!='click' else 'enter')+'-*.wav')):
    with wave.open(str(f),'rb') as x:
     assert (x.getnchannels(),x.getsampwidth(),x.getframerate())==(2,2,48000)
     raw=x.readframes(x.getnframes())
    self.buffers[k].append((f.name,c.create_string_buffer(raw),len(raw)))
   assert len(self.buffers[k])>=1 if self.local_mode else len(self.buffers[k])==8,k
   self.bags[k]=[]
  self.win=c.WinDLL('winmm')
  signatures={'waveOutOpen':[c.POINTER(c.c_void_p),w.UINT,c.POINTER(Format),c.c_size_t,c.c_size_t,w.DWORD],
   'waveOutPrepareHeader':[c.c_void_p,c.POINTER(Header),w.UINT],
   'waveOutWrite':[c.c_void_p,c.POINTER(Header),w.UINT],
   'waveOutUnprepareHeader':[c.c_void_p,c.POINTER(Header),w.UINT],
   'waveOutReset':[c.c_void_p],'waveOutClose':[c.c_void_p]}
  for name,args in signatures.items():
   f=getattr(self.win,name);f.argtypes=args;f.restype=w.UINT
  self.voices=[];self.ready=threading.Event()
  self.thread=threading.Thread(target=self.run,daemon=True,name='hud-hellforge-audio');self.thread.start()
 def choose(self,k):
  b=self.bags[k]
  if not b:
   b.extend(range(len(self.buffers[k])));self.rng.shuffle(b)
   if len(b)>1 and b[-1]==self.previous.get(k):b[0],b[-1]=b[-1],b[0]
  i=b.pop();self.previous[k]=i;return self.buffers[k][i]
 def play(self,k):
  if self.closed or not self.enabled or k not in self.priority:return
  now=time.perf_counter();delay={'hover':.045,'type':.021,'erase':.10,'sweep':.16,'click':.10}.get(k,0)
  if self.local_mode:
   # Prevent overlapping duplicates of the same original menu cue.
   if k=='sweep':return
   group='tab' if k in ('navigate','fetch','launch','download') else 'press' if k in ('click','enter','lock') else k
   if now-self.shared_last.get(group,0)<(.32 if group=='tab' else .10 if group=='press' else 0):return
   self.shared_last[group]=now
  if now-self.last.get(k,0)<delay:return
  self.last[k]=now
  try:self.q.put_nowait((k,now))
  except queue.Full:pass
 def call(self,name,*args):
  rc=getattr(self.win,name)(*args)
  if rc:self.errors.append((name,int(rc)))
  return not rc
 def release(self,v,reset=False):
  h,header=v[0],v[1]
  if header is None:return
  if reset:self.call('waveOutReset',h)
  if reset or header.flags&1:
   if self.call('waveOutUnprepareHeader',h,c.byref(header),c.sizeof(header)):v[1]=None;v[2]=-1
 def run(self):
  fmt=Format(1,2,48000,192000,4,16,0)
  try:
   for i in range(6):
    h=c.c_void_p()
    if self.call('waveOutOpen',c.byref(h),0xffffffff,c.byref(fmt),0,0,0):self.voices.append([h,None,-1,i])
   self.ready.set()
   while not self.closed:
    for v in self.voices:self.release(v,not self.enabled)
    try:event=self.q.get(timeout=.007)
    except queue.Empty:continue
    if not self.enabled or self.closed:continue
    k,at=event;p=self.priority[k]
    if time.perf_counter()-at>.15:continue
    # Two lanes for hover/typing, four for main events. Never cancel major cues for micro feedback.
    pool=[v for v in self.voices if (v[3]<3)==(p<=1)]
    v=next((v for v in pool if v[1] is None),None)
    if v is None:
     candidates=[v for v in pool if v[2]<p]
     if candidates:
      v=min(candidates,key=lambda a:a[2]);self.release(v,True)
    if v is None or v[1] is not None:continue
    name,buf,n=self.choose(k);head=Header(c.cast(buf,c.c_void_p),n,0,0,0,0,None,0)
    if not self.call('waveOutPrepareHeader',v[0],c.byref(head),c.sizeof(head)):continue
    v[1]=head;v[2]=p
    ok=self.call('waveOutWrite',v[0],c.byref(head),c.sizeof(head))
    self.last_result=(k,ok,(time.perf_counter()-at)*1000,name)
    self.history.append(self.last_result)
    if len(self.history)>256:del self.history[:128]
    if not ok:self.release(v,True)
  finally:
   self.ready.set()
   for v in self.voices:
    self.release(v,True);self.call('waveOutClose',v[0])
 def close(self):
  self.closed=True;self.thread.join(timeout=1)
