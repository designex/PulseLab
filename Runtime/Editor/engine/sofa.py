"""Optional Mandarin singing pass. Uses the original Bai_Shuo ZIP without extracting code.
Network structure adapted from qiuqiao/SOFA (MIT). See Source/Alignment-NOTICES.txt.
This module runs after the ASR process has exited.
"""
import sys,json,os,re,io,zipfile,hashlib,traceback
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import lyric_sync as ls
ROOT=HERE.parents[2]
SHA='3515726dd7761817cf0878eb23f9c29b58954ee68f2803529c1bac767efee5f3'
MODEL='SOFA_model_mandarin_byBaiShuo.zip'
STEP=128/44100
def announce(s,n):
    print('PL:'+json.dumps(dict(message=s,progress=n)),flush=True)

def mel_bank():
    # Area-normalized HTK triangular filters.
    edges=700*(10**np.linspace(np.log10(1+40/700),np.log10(1+16000/700),130)-1)
    hz=np.linspace(0,22050,1025)
    l=(hz-edges[:-2,None])/(edges[1:-1]-edges[:-2])[:,None]
    r=(edges[2:,None]-hz)/(edges[2:]-edges[1:-1])[:,None]
    return (np.maximum(0,np.minimum(l,r))*2/(edges[2:]-edges[:-2])[:,None]).astype('float32')

def load(path,device):
    import torch
    with path.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=SHA:raise ValueError('SOFA 模型文件校验失败')
        f.seek(0)
        with zipfile.ZipFile(f) as z:
            key='SOFA_model_mandarin_byBaiShuo/'
            lex={line.split()[0]:line.split()[1:] for line in z.read(key+'opencpop-extension.txt').decode('utf-8-sig').splitlines() if line.strip()}
            ck=io.BytesIO(z.read(key+'mandarin_1228_byBaiShuo.ckpt'))
    pack=torch.load(ck,weights_only=True,map_location='cpu')
    vocab={s:int(n) for s,n in re.findall(r'^([A-Za-z0-9]+):\s*(\d+)',pack['hyper_parameters']['vocab_text'],re.M)}
    state={k:v.to(device) for k,v in pack['state_dict'].items() if k.startswith(('backbone.','head.'))}
    return state,vocab,lex,torch.from_numpy(mel_bank()).to(device)

def forward(pack,audio):
    import soxr,torch
    import torch.nn.functional as F
    w,voc,d,bank=pack
    wav=torch.from_numpy(soxr.resample(audio,16000,44100)).to(bank.device)
    spec=torch.stft(wav,n_fft=2048,hop_length=512,win_length=1024,window=torch.hann_window(1024,device=bank.device),return_complex=True)
    y=(bank@spec.abs()).clamp(min=1e-5).log()
    y=((y-y.mean())/y.std().clamp(min=1e-6)).repeat_interleave(4,-1)[None,:,:]
    n=min(y.shape[-1],round(len(wav)/128))
    y=F.pad(y,(0,(-y.shape[-1])%2187))
    def block(x,k):
        v=F.conv1d(x,w[k+'.block.0.weight'],padding=1)
        v=F.group_norm(v,16,w[k+'.block.1.weight'],w[k+'.block.1.bias'])
        v=x+F.conv1d(F.hardswish(v),w[k+'.block.3.weight'],padding=1)
        v=F.layer_norm(v.transpose(1,2),(v.shape[1],),w[k+'.out.0.weight'],w[k+'.out.0.bias'])
        return F.hardswish(v).transpose(1,2)
    def conv(x,k,up=False):
        return (F.conv_transpose1d if up else F.conv1d)(x,w[k+'.conv.weight'],w[k+'.conv.bias'],stride=3)
    z=[block(y,'backbone.encoders.0')]
    for i in range(1,7):
        p='backbone.encoders.'+str(i)
        z.append(block(conv(z[-1],p+'.0'),p+'.1'))
    p='backbone.bottle_neck.'
    y=conv(block(conv(z[-1],p+'0'),p+'1'),p+'2',True)
    for i in range(6):
        p='backbone.decoders.'+str(i)
        y=conv(block(y+z[-1-i],p+'.0'),p+'.1',True)
    y=block(y+z[0],'backbone.decoders.6')
    return F.linear(y.transpose(1,2)[:,:n],w['head.weight'],w['head.bias'])[0]

def decode(logits,seq):
    """Viterbi path. A silence state between syllables may be skipped, phones may not."""
    import torch
    ids=np.array(seq)
    edge=((logits[:,0].sigmoid()-.1)/.8).clamp(0,1).cpu().numpy()
    edge=np.clip(edge+np.r_[0,edge[:-1]],.0001,.9999)
    active=logits[:,2:].clone()
    other=torch.ones(active.shape[-1],device=active.device,dtype=torch.bool)
    other[ids.tolist()]=False;active[:,other]=-1e8
    logp=active.log_softmax(-1).cpu().numpy()[:,ids]
    T,S=logp.shape
    if T<2*S:return None
    bt=np.zeros((T,S),np.uint8)
    best=np.full(S,-np.inf,dtype='float32');best[:2]=logp[0,:2]
    jumps=np.full((3,S),-np.inf,dtype=np.float32)
    optional=ids[1:-1]==0
    for t in range(1,T):
        stay=np.log1p(-edge[t]);step=np.log(edge[t])
        jumps[0]=best+stay
        jumps[1,1:]=best[:-1]+step
        jumps[2,2:]=np.where(optional,best[:-2]+step,-np.inf)
        bt[t]=jumps.argmax(0);best=jumps.max(0)+logp[t]
    j=S-2+int(best[-1]>best[-2])
    if not np.isfinite(best[j]):return None
    path=np.zeros(T,dtype=int)
    for i in range(T-1,-1,-1):path[i]=j;j-=int(bt[i,j])
    return path

def tune(pack,r,x,off,lo,hi):
    _,vocab,lex,_=pack
    cs=ls.chars(r['text']);py=ls.readings(''.join(t for _,t in cs))
    if not cs or len(cs)>55 or any(p not in lex or c.isascii() for p,(_,c) in zip(py,cs)):return 'skip'
    seq=[0];ranges=[]
    for syl in py:
        start=len(seq)
        seq.extend(vocab[k] for k in lex[syl])
        ranges.append((start,len(seq)));seq.append(0)
    a=max(off,lo,r['start']-.33);b=min(off+len(x)/16000,hi,r['end']+.5)
    if b-a<.28 or b-a>23:return 'skip'
    z=x[round((a-off)*16000):round((b-off)*16000)]
    if not len(z) or abs(z).max()<.001:return 'skip'
    path=decode(forward(pack,z),seq)
    if path is None:return 'reject'
    u=[]
    for (i,j),(idx,c) in zip(ranges,cs):
        at=np.flatnonzero((path>=i)&(path<j))
        if not len(at):return 'reject'
        u.append(dict(i=idx,j=idx+1,start=a+float(at[0])*STEP,end=min(b,a+float(at[-1]+1)*STEP)))
    if (abs(u[0]['start']-r['start'])>.42 or abs(u[-1]['end']-r['end'])>.65 or
        sum(item['end']-item['start']<.03 for item in u)>len(u)*.23):
        return 'reject'
    baseline={a['i']:a['start'] for a in r.get('units',[])}
    diff=[abs(t['start']-baseline[t['i']]) for t in u if t['i'] in baseline]
    if diff and np.median(diff)>.34:return 'reject'
    r.update(start=u[0]['start'],end=u[-1]['end'],units=u,method='sofa')
    ls.fix_units(r)
    return 'ok'

def run(job,root):
    import torch
    opt=json.loads((job/'job.json').read_text(encoding='utf-8-sig'))
    if not opt.get('sofa') or opt['lang']!='zh':return
    data=json.loads((job/'result.json').read_text(encoding='utf-8'))
    rows=[r for r in data['rows'] if r['start'] is not None]
    off=float((opt.get('clip') or [0])[0])
    torch.set_num_threads(max(1,min(5,(os.cpu_count() or 4)//2)))
    x=np.load(job/'sofa_input.npy',allow_pickle=False)
    announce('SOFA · 载入普通话歌声模型',96)
    pack=load(root/'SOFA'/MODEL,'cuda:0' if opt['device']=='gpu' else 'cpu')
    hits=0;rejected=0
    with torch.inference_mode():
        for i,r in enumerate(rows):
            if r.get('locked') or r.get('kind')=='extra':continue
            announce('SOFA · 校准第 %d / %d 句'%(i+1,len(rows)),96+3*i/len(rows))
            low=rows[i-1]['end'] if i else off
            high=rows[i+1]['start'] if i+1<len(rows) else off+len(x)/16000
            status=tune(pack,r,x,off,low,high)
            if status=='ok':hits+=1
            if status=='reject':
                r.update(status='review',note='SOFA 与初始定位差异较大，保留初始时间。');rejected+=1
    data.update(sofaHits=hits,sofaRejected=rejected)
    tmp=job/'temp.json'
    tmp.write_text(json.dumps(data,allow_nan=False),encoding='utf-8')
    tmp.replace(job/'result.json')

if __name__=='__main__':
    p=Path(sys.argv[1]).resolve()
    if p.parent!=ROOT/'Cache/Jobs' or Path(sys.prefix).resolve()!=(ROOT/'Runtime/Python').resolve():raise RuntimeError('请在便携目录内运行')
    try:run(p,ROOT/'Models')
    except Exception:
        traceback.print_exc()
        obj=json.loads((p/'result.json').read_text(encoding='utf-8'))
        obj['sofaError']=True
        (p/'result.json').write_text(json.dumps(obj),encoding='utf-8')
