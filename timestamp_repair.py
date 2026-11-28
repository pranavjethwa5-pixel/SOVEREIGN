"""Lossless H.264 constant-rate TS timestamp repair. Refuse ambiguous timing."""
from pathlib import Path
from fractions import Fraction
from collections import Counter
import av
def scan(path):
    with av.open(str(path)) as c:
        s=c.streams.video[0];tb=s.time_base;rate=s.average_rate or s.base_rate
        if s.codec_context.name!="h264" or not rate:raise ValueError("Only diagnosed H264 CFR repair supported")
        step=Fraction(1,1)/rate/tb
        if step.denominator!=1:raise ValueError("Non-integral frame timing")
        step=int(step)
        rows=[(p.pts,p.dts,p.duration,p.is_keyframe) for p in c.demux(s) if p.size]
        return rows,step,tb
def plan(rows,step):
    # Infer DTS from adjacent valid decode timestamps; infer PTS only where the GOP has a unique empty display slot.
    fix={};starts=[i for i,x in enumerate(rows) if x[3]]
    if not starts or starts[0]!=0:raise ValueError("No initial keyframe")
    starts.append(len(rows))
    for a,b in zip(starts,starts[1:]):
        bad=[i for i in range(a,b) if rows[i][0] is None or rows[i][1] is None]
        if not bad:continue
        if len(bad)!=1:raise ValueError("Ambiguous multiple missing timestamps in GOP")
        i=bad[0];pts,dts,dur,_=rows[i];first=rows[a][0]
        if first is None:raise ValueError("Unknown keyframe time")
        end=rows[b][0] if b<len(rows) else first+(b-a)*step
        if end is None or end-first!=(b-a)*step:raise ValueError(f"Non-CFR GOP at {a}: {end-first if end is not None else None} != {(b-a)*step}")
        known=[rows[j][0] for j in range(a,b) if rows[j][0] is not None]
        slots=set(range(first,end,step));holes=slots-set(known)
        if len(known)!=len(set(known)) or not set(known)<=slots:raise ValueError("Overlapping presentation timestamps")
        if pts is None:
            if len(holes)!=1:raise ValueError("No unique presentation timestamp")
            pts=holes.pop()
        if dts is None:
            prev=rows[i-1][1] if i else None;nxt=rows[i+1][1] if i+1<len(rows) else None
            if prev is None or nxt is None or nxt-prev!=2*step:raise ValueError("Ambiguous decode timestamp")
            dts=prev+step
        if pts<dts:raise ValueError("Invalid inferred composition timestamp")
        fix[i]=(pts,dts)
    if not fix:raise ValueError("No repair required")
    return fix
def repair(src,dst):
    src=Path(src);dst=Path(dst)
    if dst.exists():raise FileExistsError(dst)
    rows,step,tb=scan(src);fix=plan(rows,step)
    print("TIMESTAMP_REPAIR",len(fix),"of",len(rows),"packets; CFR ticks",step,flush=True)
    with av.open(str(src)) as inc, av.open(str(dst),"w",format="matroska") as out:
        stream=inc.streams.video[0]
        target=out.add_stream_from_template(stream)
        count=0
        for packet in inc.demux(stream):
            if not packet.size:continue
            if count in fix:packet.pts,packet.dts=fix[count]
            packet.stream=target;out.mux(packet);count+=1
        if count!=len(rows):raise RuntimeError("Input packet count changed")
    return len(fix),len(rows)
if __name__=="__main__":
    import sys
    rows,step,tb=scan(sys.argv[1]);print("SCAN",len(rows),step,tb,flush=True)
    fixes=plan(rows,step);print("PLAN",len(fixes),"SAMPLES",list(fixes.items())[:5],flush=True)
    if len(sys.argv)>2:print(repair(sys.argv[1],sys.argv[2]))
