"""Local audio inference. This file runs once per stage, releasing RAM and GPU on exit."""
import os, sys, traceback, json, re, unicodedata, math

from pathlib import Path
# Do not accept a target directory supplied by project JSON.
HOME = Path(__file__).resolve().parents[3]
MODELS = HOME / 'Models'
CONFIG = HOME / 'Config'
def portable_check(job=None):
    if Path(sys.prefix).resolve() != (HOME/'Runtime/Python').resolve():
        raise RuntimeError('请通过便携目录下的 PulseLab.exe 运行。')
    for folder in (MODELS,CONFIG,HOME/'Cache/Temp',HOME/'Runtime/Python/Lib/site-packages'):
        if not folder.resolve().is_relative_to(HOME):
            raise RuntimeError('目录链接超出便携目录范围。')
    if job is not None and job.resolve().parent != HOME/'Cache/Jobs':
        raise RuntimeError('工作目录无效。')
    import tempfile
    tempfile.tempdir=str(HOME/'Cache/Temp')
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',GRADIO_ANALYTICS_ENABLED='False',HF_HUB_DISABLE_TELEMETRY='1',TOKENIZERS_PARALLELISM='false')
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import lyric_sync as sync
RATE=16000
LANG=dict(zh='Chinese',en='English',ja='Japanese',ko='Korean',fr='French',de='German',es='Spanish',yue='Cantonese')
ASR='Qwen3-ASR-1.7B'
ALIGN='Qwen3-ForcedAligner-0.6B'
class SignalError(Exception):pass
def msg(t,p=0):
    print('PL:'+json.dumps(dict(message=t,progress=p),ensure_ascii=True),flush=True)

def audio(path,rate,stereo):
    import av
    # Decode compressed audio without transcoding it in the editor or touching the original.
    pieces=[]
    with av.open(str(path)) as source:
        stream=source.streams.audio[0]
        res=av.AudioResampler(format='fltp',layout='stereo' if stereo else 'mono',rate=rate)
        total=0
        for frame in source.decode(stream):
            for out in res.resample(frame):
                total+=out.samples
                if total>rate*1201:raise SignalError('请选用 20 分钟以内的曲目。')
                pieces.append(out.to_ndarray())
        for out in res.resample(None):pieces.append(out.to_ndarray())
    if not pieces:raise SignalError('无法解码音频，请转成 WAV 或 MP3。')
    x=np.concatenate(pieces,axis=1)
    return x if stereo else x[0]

def slice_audio(x,rate,clip):
    """Select the requested interval along the time axis for mono or stereo audio."""
    if not clip:return x
    a,b=map(float,clip)
    if not(0<=a and .24<=b-a<=90 and b<=x.shape[-1]/rate+.61):raise SignalError('重对齐时间范围无效。')
    return x[...,round(a*rate):round(b*rate)]

def separate(src,dst,root,gpu,clip=None):
    import torch
    import onnxruntime as ort
    import soxr
    if gpu and not torch.cuda.is_available():raise SignalError('CUDA 不可用。请检查 NVIDIA 驱动，或改用 CPU。')
    msg('加载 BS-RoFormer 人声分离模型',6)
    if gpu and hasattr(ort,'preload_dlls'):ort.preload_dlls()
    opt=ort.SessionOptions()
    opt.enable_cpu_mem_arena=False;opt.enable_mem_pattern=False
    opt.intra_op_num_threads=max(1,min(4,(os.cpu_count() or 4)//2))
    opt.graph_optimization_level=ort.GraphOptimizationLevel.ORT_ENABLE_EXTENDED
    providers=[('CUDAExecutionProvider',{'arena_extend_strategy':'kSameAsRequested'}),'CPUExecutionProvider'] if gpu else ['CPUExecutionProvider']
    sess=ort.InferenceSession(str(root/'bs-lean.onnx'),sess_options=opt,providers=providers)
    if gpu and sess.get_providers()[0]!='CUDAExecutionProvider':
        raise SignalError('人声分离引擎未能加载 CUDA，请切换到 CPU 或检查 CUDA 驱动。')
    sess.disable_fallback()
    x=slice_audio(audio(src,44100,True),44100,clip)
    length=x.shape[1]
    if length<11025:raise SignalError('音频太短。')
    # 8 second stereo frames, 50% overlap, 0.8 second fades, reflected context.
    hop=176400;win=hop*2;fade=35280
    pad=fade; extra=max(0,win-length-2*pad) if length+2*pad<=win else (-(length+2*pad))%hop
    x=np.pad(x,((0,0),(pad,pad+extra)),mode='reflect')
    hann_weights=torch.hann_window(2048,periodic=True)
    weight=np.ones(win,dtype=np.float32)
    weight[:fade]=np.linspace(0.,1.,fade)
    weight[-fade:]=weight[:fade][::-1]
    num=np.zeros(x.shape[1],dtype=np.float32); den=np.zeros_like(num)
    steps=range(0,x.shape[1]-win+1,hop)
    with torch.inference_mode():
        for i,idx in enumerate(steps):
            msg('分离人声 · %d / %d'%(i+1,len(steps)),8+34*i/len(steps))
            ft=torch.stft(torch.from_numpy(x[:,idx:idx+win]),2048,441,window=hann_weights,center=True,pad_mode='reflect',return_complex=True)
            block=torch.view_as_real(ft).permute(2,1,0,3).contiguous().view(1,801,4100).numpy()
            mask=sess.run(['output'],{'input':block})[0].reshape(1025,2,801,2)
            pred=ft*torch.view_as_complex(torch.from_numpy(mask)).permute(1,0,2)
            stem=torch.istft(pred,2048,441,window=hann_weights,center=True,length=win).mean(0).numpy()
            num[idx:idx+win]+=weight*stem
            den[idx:idx+win]+=weight
    y=num[pad:pad+length]/np.maximum(den[pad:pad+length],1e-6)
    if not np.isfinite(y).all():raise SignalError('人声分离输出异常，请尝试 CPU 模式。')
    np.save(dst,soxr.resample(y,44100,16000))
    msg('人声分离完成，正在释放模型',43)

def audio_windows(x):
    # Choose low-energy cuts instead of a fixed split in the middle of a word.
    a = 0
    while len(x)-a > 110 * RATE:
        first = a + 79*RATE
        w = x[first:first+16*RATE].reshape(-1, RATE//10)
        levels = np.mean(w*w,axis=1)
        idx = int(np.argmin(np.convolve(levels, [1.,2.,1.],mode='valid')))+1
        b = first+idx*(RATE//10)+RATE//20
        yield a,b
        a=b
    yield a,len(x)

def clean(s):
    return ''.join(c for c in unicodedata.normalize('NFKC',s).casefold() if c.isalnum())

def combine(a,b):
    return a+(' ' if a and b and a[-1].isascii() and b[0].isascii() and b[0].isalnum() else '')+b

def to_lines(words, limit):
    rows=[]
    for start,end,w in words:
        if not w.strip():continue
        if rows:
            r=rows[-1]
            s=combine(r['text'],w)
            if (start-r['end'] < .51 and end-r['start']<=6.4 and
                len(s) <= (43 if s.isascii() else 17) and not re.search(r'[。！？.!?]$',r['text'])):
                r.update(text=s,end=max(r['end'],end))
                continue
        rows.append(dict(text=w,start=start,end=end))
    return tidy(rows,limit)

def tidy(rows,limit):
    ans=[]
    for r in rows:
        start=max(0,round(float(r['start']),3))
        if start>=limit or not r['text'].strip():continue
        end=min(limit,max(start+.1,round(float(r['end']),3)))
        if ans and start<=ans[-1]['start']+.04:
            ans[-1].update(end=max(end,ans[-1]['end']),text=combine(ans[-1]['text'],r['text']))
        else:ans.append(dict(start=start,end=end,text=r['text'].strip()))
    for j,r in enumerate(ans):
        next_start=ans[j+1]['start'] if j+1<len(ans) else limit
        r['end']=round(min(next_start,r['end']+.24),3)
    return ans

def recognize(x,opt,root):
    import torch
    gpu=opt['device']=='gpu'
    if gpu and not torch.cuda.is_available():raise SignalError('未检测到可用的 CUDA 显卡。请更新显卡驱动或切换 CPU。')
    if not np.isfinite(x).all() or not RATE//4<=len(x)<=1201*RATE:raise SignalError('音频超出识别范围。')
    peak=float(np.max(np.abs(x)))
    if peak<0.0002:raise SignalError('没有足够的人声信号。请确认音轨或尝试关闭人声分离。')
    x=x*min(6.,.91/peak)
    lang=opt['lang']
    device='cuda:0' if gpu else 'cpu'
    ref=opt.get('reference',[])
    duration=len(x)/RATE
    model=opt['model']
    start_pct=44 if opt['split'] else 6
    msg('载入 '+('Qwen3-ASR 与对齐模型' if model=='qwen' else 'Whisper '+model),start_pct)
    if model=='qwen':
        from qwen_asr import Qwen3ASRModel
        use_bf=gpu and torch.cuda.is_bf16_supported()
        if not gpu and getattr(torch.cpu,'_is_avx512_bf16_supported',lambda:False)():use_bf=True
        kw=dict(device_map=device,dtype=torch.bfloat16 if use_bf else (torch.float16 if gpu else torch.float32))
        pipe=Qwen3ASRModel.from_pretrained(str(root/ASR),max_inference_batch_size=1,max_new_tokens=2048,
              forced_aligner=str(root/ALIGN),forced_aligner_kwargs=kw.copy(),**kw)
    else:
        import whisper
        if model not in ('small','large-v3'):raise SignalError('无效的模型。')
        if not (root/(model+'.pt')).is_file():raise SignalError('Whisper 权重未找到。')
        pipe=whisper.load_model(model,download_root=str(root),device=device)
    wins=list(audio_windows(x))
    words=[]
    for num,(a,b) in enumerate(wins):
        msg('识别与标记时间 · %s / %s'%(num+1,len(wins)),start_pct+5+(82-start_pct)*num/len(wins))
        if float(np.max(np.abs(x[a:b])))<0.0002:continue
        if model=='qwen':
            r=pipe.transcribe(audio=(x[a:b],RATE),language=LANG[lang],return_time_stamps=True)[0]
            marks=[(w.start_time,w.end_time,w.text) for w in (r.time_stamps or [])]
        else:
            r=pipe.transcribe(x[a:b],language=lang,task='transcribe',fp16=gpu,word_timestamps=True,verbose=None,
                     condition_on_previous_text=False,temperature=0.,beam_size=5,hallucination_silence_threshold=2.)
            marks=[]
            for seg in r.get('segments',[]):
                if seg.get('no_speech_prob',0)>.72 and seg.get('avg_logprob',0)<-.85:continue
                marks.extend((w['start'],w['end'],w['word']) for w in seg.get('words',[]))
                if not seg.get('words'):marks.append((seg['start'],seg['end'],seg['text']))
        for i,j,w in marks:
            t=max(a/RATE,a/RATE+float(i));end=min(b/RATE,a/RATE+float(j))
            if w.strip() and t<b/RATE and end>=t:words.append((t,end,w.strip()))
    words.sort(key=lambda a:a[0])
    msg('匹配原文与实际演唱',84)
    if not ref:
        if not words:raise SignalError('没有识别到有效人声，请检查演唱语言或尝试使用已有干声。')
        ref=[l['text'] for l in to_lines(words,duration)]
        opt=dict(opt,extras=False,guide=[])
    if not ref or len(ref)>3000:raise SignalError('歌词行数超出范围，请分段处理。')
    try:
        result=sync.align(ref,words,x,opt,pipe.forced_aligner if model=='qwen' and opt.get('reference') else None,LANG[lang],msg)
    except ValueError as exc:raise SignalError(str(exc)) from exc
    if opt.get('sofa') and opt.get('lang')=='zh':
        np.save(Path(sys.argv[2])/'sofa_input.npy',x,allow_pickle=False)
    msg('核对时间与未匹配句',96)
    return result

def main(p):
    opt=json.loads((p/'job.json').read_text(encoding='utf-8-sig'))
    portable_check(p)
    root=MODELS;source=p/'source.audio'
    import torch
    torch.set_num_threads(max(1,min(6,(os.cpu_count() or 4)//2)))
    if sys.argv[1]=='split':
        separate(source,p/'vocals.npy',root,opt['device']=='gpu',opt.get('clip'))
    else:
        x=np.load(p/'vocals.npy',allow_pickle=False) if opt['split'] else slice_audio(audio(source,RATE,False),RATE,opt.get('clip'))
        if not opt.get('clip') and abs(len(x)/RATE-opt['duration'])>.6:raise SignalError('音源与主音乐时长不符，请使用未裁剪的对应版本。')
        lines=recognize(x,opt,root)
        (p/'result.json').write_text(json.dumps(lines,allow_nan=False,ensure_ascii=False),encoding='utf-8')

if __name__=='__main__':
    try:main(Path(sys.argv[2]))
    except Exception as exc:
        traceback.print_exc()
        if isinstance(exc,SignalError):
            txt=str(exc)
        elif sys.argv[1:2]==['split']:
            txt='人声分离失败（'+type(exc).__name__+'），尚未开始识别。可暂时关闭「人声分离」或使用已有干声后重试。'
        else:
            txt='歌词识别或对齐失败（'+type(exc).__name__+'），请查看日志中的详细原因。'
        if 'out of memory' in str(exc).lower():txt='显存或内存不足。请关闭其他模型，或换用较小模型。'
        print('ERR:'+txt,flush=True)
        sys.exit(1)
