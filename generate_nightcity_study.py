"""Original UI signals derived from measured spectral and temporal characteristics, not game samples."""
import math,random,struct,wave,json,hashlib
from pathlib import Path
R=48000;TAU=math.tau
# duration, peak, low fundamental, high band center, low/high relative RMS,
# independent gate segments (start/end normalized), pitch endpoint multiplier.
S={
'hover':(.068,.095,141,8300,.68,.72,[(0,1)],.95),
'type':(.042,.15,190,7200,.44,.90,[(0,.54),(.60,1)],.86),
'erase':(.082,.19,178,6500,.65,.76,[(0,.46),(.53,1)],.78),
'enter':(.22,.30,398,7300,.64,.77,[(0,.23),(.32,.55),(.64,1)],.93),
'sweep':(.19,.23,145,8200,.70,.71,[(0,.29),(.34,.67),(.72,1)],1.24),
'navigate':(.12,.24,163,8500,.55,.83,[(0,.44),(.50,1)],.91),
'fetch':(.49,.35,108,7800,.85,.53,[(0,.24),(.30,.57),(.63,1)],1.40),
'lock':(.38,.36,335,11700,.58,.81,[(0,.19),(.28,.47),(.59,.76),(.85,1)],.94),
'launch':(.53,.36,95,6400,.88,.48,[(0,.40),(.45,.69),(.73,1)],1.34),
'download':(.33,.31,240,7400,.72,.69,[(0,.31),(.37,.64),(.71,1)],.78)}
class BPF:
 def __init__(self,hz,q):
  w=TAU*hz/R;a=math.sin(w)/(2*q);d=1+a
  self.b=a/d;self.c=2*math.cos(w)/d;self.d=-(1-a)/d
  self.x1=self.x2=self.y1=self.y2=0.
 def tick(self,x):
  y=self.b*(x-self.x2)+self.c*self.y1+self.d*self.y2
  self.x2=self.x1;self.x1=x;self.y2=self.y1;self.y1=y;return y
def make(k,v):
 dur,peak,low,high,wl,wh,regions,end=S[k];rng=random.Random(227001+list(S).index(k)*101+v)
 n=round(dur*R);lo=[];hi=[];side=[];p=0.;base=low*rng.uniform(.95,1.05)
 b1=BPF(high*rng.uniform(.92,1.08),2.6);b2=BPF(min(16700,high*1.55),3.1);b3=BPF(high,1.4)
 prev=0.;hold=0.;gr=0;counter=0;target=1.;grain=1.
 for i in range(n):
  t=i/R;u=i/max(1,n-1)
  reg=next(((a,b) for a,b in regions if a<=u<=b),None)
  env=0.;low_env=0.
  if reg:
   a,b=reg;at=(u-a)*dur;rem=(b-u)*dur
   env=math.sin(math.pi*.5*min(1,at/.0018,rem/.005))**2
   low_env=math.sin(math.pi*.5*min(1,at/.005,rem/.011))**2
  f=base*(1+(end-1)*u)+2.2*math.sin(TAU*21*t)
  p+=TAU*f/R
  # Low motor signature, clean dominant band, slight inharmonic texture.
  motor=(math.sin(p)+.15*math.sin(p*2.01)+.045*math.sin(p*3.3))*low_env
  if k in ('fetch','launch','download'):motor*=.75+.25*math.sin(TAU*17*t)**2
  if counter<=0:
   target=rng.choice((.13,.40,.82,1.,1.));counter=rng.randint(65,180)
  counter-=1;grain+=.14*(target-grain)
  white=rng.uniform(-1,1);a=b1.tick(white);b=b2.tick(white);c=b3.tick(rng.uniform(-1,1))
  # Sparse band-limited data fragments above the motor layer, no melodic chirps.
  packet=(.77*a+.23*b)*(.33+.67*grain)*env
  lo.append(motor);hi.append(packet);side.append(.12*c*env)
 def rms(a):return math.sqrt(sum(x*x for x in a)/len(a)) or 1
 lscale=wl/rms(lo);hscale=wh/rms(hi);sscale=.09/rms(side)
 L=[a*lscale+b*hscale+c*sscale for a,b,c in zip(lo,hi,side)]
 H=[a*lscale+b*hscale-c*sscale for a,b,c in zip(lo,hi,side)]
 m=max(max(map(abs,L)),max(map(abs,H))) or 1
 data=[]
 for i,(a,b) in enumerate(zip(L,H)):
  fade=min(1,i/48,(n-1-i)/96)
  data.extend((int(a/m*peak*32767*fade),int(b/m*peak*32767*fade)))
 return struct.pack('<%dh'%len(data),*data)
def main():
 root=Path(__file__).parent/'runtime'/'hud-nightcity-study-v1';root.mkdir(parents=True,exist_ok=True);manifest=[]
 for k in S:
  for v in range(8):
   p=root/f'{k}-{v:02}.wav'
   with wave.open(str(p),'wb') as w:w.setparams((2,2,R,0,'NONE','not compressed'));w.writeframes(make(k,v))
   manifest.append(dict(name=p.name,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),duration=S[k][0],peak=S[k][1]))
 (root/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8');print('REFERENCE_INFORMED_BANK',len(manifest),flush=True)
if __name__=='__main__':main()
