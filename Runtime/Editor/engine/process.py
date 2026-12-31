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

ALIGN='Qwen3-ForcedAligner-0.6B-GGUF'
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

def align_track(x,opt,root,job):
    from audio_cpp import Aligner
    gpu=opt['device']=='gpu'
    if not np.isfinite(x).all() or not RATE//4<=len(x)<=1201*RATE:raise SignalError('音频超出对齐范围。')
    peak=float(np.max(np.abs(x)))
    if peak<0.0002:raise SignalError('没有足够的人声信号。请确认音轨或尝试关闭人声分离。')
    x=x*min(6.,.91/peak)
    lang=opt['lang']
    ref=opt.get('reference',[])
    if not ref or len(ref)>1500 or sum(map(len,ref))>6500:raise SignalError('请填入歌词，每行一句，最多 1500 行、6500 字。')
    msg('audio.cpp · Qwen3 Q8_0 · '+('Vulkan' if gpu else 'CPU'),44 if opt['split'] else 6)
    try:
        engine=Aligner(root/ALIGN,job,gpu,msg)
        return sync.align(ref,x,opt,engine,LANG[lang],msg)
    except ValueError as exc:raise SignalError(str(exc)) from exc

def main(p):
    opt=json.loads((p/'job.json').read_text(encoding='utf-8-sig'))
    portable_check(p)
    root=MODELS;source=p/'source.audio'
    if sys.argv[1]=='split':
        import torch
        torch.set_num_threads(max(1,min(6,(os.cpu_count() or 4)//2)))
        separate(source,p/'vocals.npy',root,opt['device']=='gpu',opt.get('clip'))
    else:
        x=np.load(p/'vocals.npy',allow_pickle=False) if opt['split'] else slice_audio(audio(source,RATE,False),RATE,opt.get('clip'))
        if not opt.get('clip') and abs(len(x)/RATE-opt['duration'])>.6:raise SignalError('音源与主音乐时长不符，请使用未裁剪的对应版本。')
        lines=align_track(x,opt,root,p)
        (p/'result.json').write_text(json.dumps(lines,allow_nan=False,ensure_ascii=False),encoding='utf-8')

if __name__=='__main__':
    try:main(Path(sys.argv[2]))
    except Exception as exc:
        traceback.print_exc()
        if isinstance(exc,SignalError):
            txt=str(exc)
        elif sys.argv[1:2]==['split']:
            txt='人声分离失败（'+type(exc).__name__+'），尚未开始对齐。可暂时关闭「人声分离」或使用已有干声后重试。'
        else:
            txt='歌词对齐失败（'+type(exc).__name__+'），请查看日志中的详细原因。'
        if 'out of memory' in str(exc).lower():txt='显存或内存不足。请关闭其他模型，或换用较小模型。'
        print('ERR:'+txt,flush=True)
        sys.exit(1)
