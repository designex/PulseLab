"""PulseLab local lyric alignment. All offsets are in seconds on the original music timeline.
Character ranges [i,j) count Unicode code points. Confidence labels are review flags, not probabilities.
"""
import unicodedata as ud, json, gzip, re, math
from functools import lru_cache
from pathlib import Path
import numpy as np

@lru_cache(1)
def dictionary():
    with gzip.open(Path(__file__).with_name('mandarin.json.gz'),'rt',encoding='utf8') as f:
        return json.load(f)

def readings(s):
    tb,phr=dictionary()
    out=[];i=0
    while i<len(s):
        if s[i] not in tb:out.append(s[i]);i+=1;continue
        for j in range(min(len(s),i+6),i+1,-1):
            p=phr.get(s[i:j])
            if p:out.extend(p);i=j;break
        else:out.append(tb[s[i]]);i+=1
    return out

def chars(s):
    return [(i,v) for i,c in enumerate(s) for v in ud.normalize('NFKC',c).casefold() if v.isalnum()]

def clean(s):
    return ''.join(ch for _,ch in chars(s))

def weighted(ref,hyp,mandarin=True,seeds=None,times=None,breaks=None):
    """Global monotone DP, using a vectorized prefix maximum for insertions.
    Free choice of repeats, missing lines and substitutions. Only supported pairs are returned.
    """
    n=len(ref);m=len(hyp)
    if not n or not m:return {}
    if n>7500 or m>15000 or n*m>86000000:raise ValueError('对齐文本过长，请分段校准。')
    alphabet={v:i for i,v in enumerate(set(ref+hyp))}
    ids=np.array([alphabet[v] for v in hyp],np.int32)
    if mandarin:
        ra,rb=readings(ref),readings(hyp)
        sound={v:i for i,v in enumerate(set(ra+rb))}
        hid=np.array([sound[v] for v in rb],np.int32)
    trace=np.empty((n,m+1),dtype=np.uint8)
    ix=np.arange(m+1,dtype=np.float32)
    prev=-1.45*ix
    tr=np.array(times,np.float32) if seeds else None
    # Favor the earliest copy if a text passage is sung twice. Timing priors break ties only.
    for i,ch in enumerate(ref):
        match=np.where(ids==alphabet[ch],3.3,-2.55).astype(np.float32)
        if mandarin:match=np.where((hid==sound[ra[i]])&(match<0),2.28,match)
        if tr is not None and seeds[i] is not None:
            match=match-np.minimum(.95,abs(tr-seeds[i])*.055)
        if breaks is not None and i in breaks:match=match+.28*breaks[i]
        diag=prev[:-1]+match
        a=prev-1.42
        take=diag>=a[1:]
        a[1:]=np.maximum(a[1:],diag)
        pre=a+1.45*ix
        best=np.maximum.accumulate(pre)
        t=trace[i];t[0]=1
        t[1:]=np.where(best[:-1]>=pre[1:]-.0003,2,np.where(take,0,1))
        prev=best-1.45*ix
    i=n;j=m;out={}
    while i and j:
        back=trace[i-1,j]
        if back==2:j-=1;continue
        i-=1
        if back:continue
        j-=1
        if ref[i]==hyp[j] or (mandarin and ra[i]==rb[j]):out[i]=j
    return out

def flatten(words,limit):
    tokens=[]
    for a,b,w in sorted(words,key=lambda r:r[0]):
        if not math.isfinite(a+b) or a<0 or a>=limit:continue
        b=min(limit,max(a+.025,b))
        cs=chars(w)
        for k,(idx,ch) in enumerate(cs):
            aa=a+(b-a)*k/len(cs);bb=a+(b-a)*(k+1)/len(cs)
            tokens.append((ch,aa,bb,w[idx],k==0))
    return tokens

def units_for(text,pairs,toks):
    # Join Latin characters into words, keep CJK boundaries and their original text indices.
    cs=chars(text);out=[]
    for p,j in sorted(pairs.items()):
        i=cs[p][0];_,start,end,_,_=toks[j]
        if out and (i<out[-1]['j'] or (i==out[-1]['j'] and text[i].isascii() and text[i-1].isascii() and text[i-1].isalnum())):
            out[-1]['j']=i+1;out[-1]['end']=max(out[-1]['end'],end)
        else:out.append(dict(i=i,j=i+1,start=start,end=end))
    return out

def fix_units(r):
    if r.get('start') is None:r['units']=[];return
    r['start']=round(float(r['start']),3);r['end']=round(float(r['end']),3)
    a=r['start'];out=[]
    for u in r.get('units',[]):
        b=round(min(r['end'],float(u['end'])),3)
        c=round(max(a,float(u['start'])),3)
        if b-c<.001:continue
        out.append(dict(i=int(u['i']),j=int(u['j']),start=c,end=b));a=b
    r['units']=out

def missing(r):
    r.update(start=None,end=None,units=[],status='miss',note='没有找到可靠的演唱位置，原文保留。可在波形定位后点「定位此句」。')
    return r

def rough(ref,toks,lang,old=None,detect=True):
    lens=[len(clean(s)) for s in ref]
    a=''.join(map(clean,ref));b=''.join(w[0] for w in toks)
    offsets=np.cumsum([0]+lens)
    seeds=None;tm=None
    if old:
        seeds=[]
        for k,n in enumerate(lens):
            t=old[k].get('start')
            seeds.extend([t]*n)
        tm=[u[1] for u in toks]
    starts=np.array([1 if i==0 or tok[1]-toks[i-1][2]>.33 else 0 for i,tok in enumerate(toks)],np.float32)
    pairs=weighted(a,b,lang=='zh',seeds,tm,{i:starts for i in offsets[:-1]})
    rows=[];used=set()
    for k,s in enumerate(ref):
        r=dict(text=s,idx=k,kind='ref',status='ok',note='',units=[])
        n=lens[k];p=int(offsets[k])
        q={j:pairs[p+j] for j in range(n) if p+j in pairs}
        if len(q)<max(1,math.ceil(.39*n)) or (len(q)==1 and n>=3):
            rows.append(missing(r));continue
        # A held note is not a reason to bridge a silent instrumental break.
        groups=[[]]
        for j,v in q.items():
            if groups[-1]:
                u=groups[-1][-1][1]
                if toks[v][1]-toks[u][2]>4.3 or v-u>=max(5,n*.65):groups.append([])
            groups[-1].append((j,v))
        q=dict(max(groups,key=len))
        if len(q)<max(1,math.ceil(.39*n)):
            rows.append(missing(r));continue
        l,h=min(q.values()),max(q.values())
        r.update(start=toks[l][1],end=toks[h][2],units=units_for(s,q,toks))
        used.update(range(l,h+1))
        exact=sum(a[p+j]==b[v] for j,v in q.items())
        if len(q)<n*.82 or exact<n*.65 or len(groups)>1 or h-l+1>n*1.4 or min(q)>0 or max(q)<n-1:
            r.update(status='review',note='部分字音不符或缺失，请试听。')
        elif exact<n:r.update(status='review',note='存在同音字，已保留原始文字。')
        if old and old[k].get('start') is not None and abs(old[k]['start']-r['start'])>3:
            r.update(status='review',note='与原时间轴偏差超过 3 秒，请核对段落。')
        rows.append(r)
    return rows

def frame_map(x,rate):
    # Short-time RMS envelope and normalized autocorrelation for voiced tails.
    w=rate//100
    f=x[:len(x)//w*w].reshape(-1,w)
    rms=np.sqrt((f*f).mean(1)+1e-12)
    sm=np.convolve(rms,[.15,.2,.3,.2,.15],'same')
    bound=max(.001,min(np.percentile(sm,93)*.14,max(np.percentile(sm,16)*2,.004)))
    hot=sm>bound
    rise=np.flatnonzero(hot & ~np.r_[False,hot[:-1]])*.01
    fall=np.flatnonzero(hot & ~np.r_[hot[1:],False])*.01
    return sm,hot,rise,fall

def voiced(x,i):
    w=x[max(0,i-344):i+344]
    if len(w)<440:return False
    w=w-w.mean()
    f=np.fft.rfft(w,n=2048)
    c=np.fft.irfft(f*np.conjugate(f))
    return bool(c[0]>.001 and np.max(c[16:236])>.35*c[0])

def acoustic(rows,x,rate,enabled):
    limit=len(x)/rate
    env,hot,rise,fall=frame_map(x,rate)
    for i,r in enumerate(rows):
        if r.get('locked') or not enabled:continue
        a,b=r['start'],r['end']
        up=rise[(rise>=a-.16)&(rise<=a+.08)]
        if len(up):a=float(up[np.argmin(abs(up-a))])
        cap=rows[i+1]['start']-.012 if i+1<len(rows) else limit
        cuts=fall[(fall>=b-.09)&(fall<=min(b+.23,cap))]
        if len(cuts):b=float(cuts[np.argmin(abs(cuts-b))])
        elif cap-b>.2 and voiced(x,int(rate*b)):
            # Require continuity, not a later isolated harmony or an instrumental attack.
            last=b
            for sample in np.arange(b+.04,min(b+1.55,cap),.04):
                if sample-last>.105 or not hot[min(len(hot)-1,int(sample*100))]:break
                if voiced(x,int(sample*rate)):last=sample
            if last>b+.065:b=last
        if b-a>.065:
            r.update(start=a,end=min(b,limit))
            if r['units']:
                u=r['units']
                if u[0]['i']==0 and abs(u[0]['start']-a)<.2:u[0]['start']=a
                if not clean(r['text'][u[-1]['j']:]):u[-1]['end']=r['end']
    return [round(float(v),3) for v in rise if enabled][:4000]

def finalize(rows,limit):
    previous=None
    for r in rows:
        if r['start'] is None:continue
        if r.get('locked'):
            while previous and previous['end']>r['start'] and not previous.get('locked'):
                previous['end']=r['start']
                if previous['end']-previous['start']<.02:missing(previous)
                else:fix_units(previous)
                break
            previous=r;continue
        a=max(0,r['start']);b=min(limit,r['end'])
        if previous and a<previous['end']:
            if previous.get('locked'):a=previous['end']
            else:
                if a<previous['end']-.16:r.update(status='review',note='检测到交叠人声，请复核分界。')
                mid=max(previous['start']+.022,min((previous['end']+a)/2,b-.021))
                previous['end']=a=mid;fix_units(previous)
        if b-a<.019:missing(r);continue
        r.update(start=a,end=b);fix_units(r)
        if len(r['units'])<len(clean(r['text']))*.6 and not r['units']:
            r.update(status='review',note='仅定位到整句，请复核。')
        previous=r

def shift(r,off):
    if r['start'] is None:return
    for u in [r]+r.get('units',[]):
        for key in ['start','end']:u[key]=round(float(u[key])+off,3)

def windows(ref,x,rate,a,b,left,right):
    # Split long spans at a low-energy point near a proportional line boundary.
    # Repeated refrains can collapse onto one occurrence in a long context.
    # Keep up to two cycles together, using a quiet gap near each predicted seam.
    lines=[clean(v) for v in ref[a:b]]
    period=next((k for k in range(1,min(16,len(lines)//3)+1)
                 if len(lines)%k==0 and lines[k:]==lines[:-k] and any(lines[:k])),0)
    if period and right-left>12:
        cycles=len(lines)//period
        cuts=[left]
        for c in range(2,cycles,2):
            center=left+(right-left)*c/cycles
            pad=min(1.5,(right-left)/cycles*.22)
            start=round((center-pad)*rate)
            block=rate//20
            n=int(2*pad*rate)//block
            if n>=2:
                z=x[start:start+n*block].reshape(n,block)
                power=np.mean(z*z,axis=1)
                score=power+np.mean(power)*.15*abs(np.linspace(-1,1,n))
                center=(start+(int(np.argmin(score))+.5)*block)/rate
            cuts.append(center)
        cuts.append(right)
        for k,(u,v) in enumerate(zip(cuts,cuts[1:])):
            first=a+2*k*period
            for m,n,lo,hi,_ in windows(ref,x,rate,first,min(b,first+2*period),u,v):
                yield m,n,lo,hi,True
        return
    if right-left<=90.000001 and sum(len(v) for v in ref[a:b])<=800:
        yield a,b,left,right,False
        return
    if b-a<2:raise ValueError('单行跨度过大，请分行或锁定相邻句后重试。')
    weights=np.cumsum([max(1,len(clean(t))) for t in ref[a:b]])
    k=int(np.argmin(abs(weights[:-1]-weights[-1]/2)))
    j=a+k+1
    mid=left+(right-left)*float(weights[k]/weights[-1])
    margin=min(12.,(mid-left)*.2,(right-mid)*.2)
    if margin>.4:
        lo=round((mid-margin)*rate)
        length=rate//4
        data=x[lo:lo+int(2*margin*rate//length)*length].reshape(-1,length)
        energy=np.mean(data**2,axis=1)
        cost=energy+np.mean(energy)*.12*abs(np.linspace(-1,1,len(energy)))
        mid=(lo+(int(np.argmin(cost))+.5)*length)/rate
    for params in [(a,j,left,mid),(j,b,mid,right)]:
        for m,n,u,v,_ in windows(ref,x,rate,*params):
            yield m,n,u,v,True

def align(ref,x,opt,engine,lang,announce,rate=16000):
    limit=len(x)/rate
    off=(opt.get('clip') or [0])[0]
    guide=opt.get('guide') or [{} for _ in ref]
    if len(guide)!=len(ref):raise ValueError('歌词行数不匹配。')
    rows=[];a=0;left=0
    for b,lock in enumerate(guide+[None]):
        if lock is not None and not lock.get('locked'):continue
        right=lock['start'] if lock else limit
        if not left<=right<=limit+.001 or (lock and not right<lock['end']<=limit+.001):
            raise ValueError('请检查锁定句时间。')
        if b>a:
            for i,j,lo,hi,estimate in windows(ref,x,rate,a,b,left,right):
                announce('逐字对齐 · 第 %d–%d 行 / %d'%(i+1,j,len(ref)),48+46*i/len(ref))
                audio=x[round(lo*rate):round(hi*rate)]
                marks=[]
                text=' '.join(ref[i:j])
                if len(audio)>=rate*.15 and np.max(abs(audio))>.0002 and clean(text):
                    marks=engine.align(audio=(audio,rate),text=text,language=lang)[0]
                tokens=flatten([(lo+float(w.start_time),lo+float(w.end_time),w.text) for w in marks],hi)
                group=rough(ref[i:j],tokens,opt['lang'])
                for k,r in enumerate(group,i):
                    r.update(idx=k,section=guide[k].get('section',''),method='forced')
                    if r['start'] is not None and (estimate or r['end']-r['start']<.10 or r['end']-r['start']>max(12,len(r['text'])*2)):
                        r.update(status='review',note='分段估计或时长异常，请试听确认。')
                    rows.append(r)
        if lock:
            rows.append(dict(lock,idx=b,status='ok',kind='ref',text=ref[b],units=lock.get('units',[])))
            left=lock['end'];a=b+1
    timed=[r for r in rows if r['start'] is not None]
    onsets=acoustic(timed,x,rate,opt.get('split') or opt.get('stem'))
    finalize(rows,limit)
    for r in rows:shift(r,off)
    return dict(rows=rows,onsets=[round(v+off,3) for v in onsets])
