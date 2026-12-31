"""Bridge a PulseLab job to the pinned audio.cpp standalone alignment CLI."""
import json, os, subprocess, wave, tempfile
from pathlib import Path
from types import SimpleNamespace
import numpy as np

CLI=Path(__file__).resolve().parents[1]/'AudioCpp/audiocpp_cli.exe'
WEIGHT='qwen3-forced-aligner-0.6b-q8_0.gguf'

def parse(data,rate,count):
    if not isinstance(data,list) or not data:
        raise ValueError('audio.cpp 未返回时间戳，请检查所选片段和歌词。')
    result=[]
    for item in data:
        if not isinstance(item,dict):raise ValueError('audio.cpp 返回格式不符。')
        a,b,w=(item.get(k) for k in ('start_sample','end_sample','word'))
        if type(a)!=int or type(b)!=int or not 0<=a<=b<=count or not isinstance(w,str):
            raise ValueError('audio.cpp 时间戳无效，请缩短片段或检查引擎版本。')
        if w.strip():result.append(SimpleNamespace(text=w,start_time=a/rate,end_time=b/rate))
    if not result:raise ValueError('没有可用的逐字时间戳。')
    return result

class Aligner:
    def __init__(self,folder,job,gpu,announce,cli=CLI):
        self.cli=cli
        self.model=folder/WEIGHT
        if not self.cli.is_file():raise ValueError('缺少 audio.cpp，请完整合并更新包中的 Runtime 目录。')
        if not self.model.is_file():raise ValueError('未找到 Q8_0 GGUF，请先下载对齐模型。')
        self.job=job
        self.gpu=gpu
        self.announce=announce

    def align(self,audio,text,language):
        x,rate=audio
        if rate!=16000 or x.ndim!=1 or len(x)>90*rate:raise ValueError('对齐音频须为 16 kHz 单声道且不超过 90 秒。')
        with tempfile.TemporaryDirectory(dir=self.job) as temp:
            path=Path(temp)
            out=path/'words.json'
            with wave.open(str(path/'in.wav'),'wb') as dst:
                dst.setparams((1,2,rate,0,'NONE','not compressed'))
                dst.writeframes(np.rint(np.clip(x,-1,1)*32767).astype('<i2').tobytes())
            for backend in (('vulkan','cpu') if self.gpu else ('cpu',)):
                out.unlink(missing_ok=True)
                args=[str(self.cli),'--task','align','--family','qwen3_forced_aligner',
                      '--model',os.path.relpath(self.model,path),'--backend',backend,
                      '--threads',str(max(1,min(8,(os.cpu_count() or 4)//2))),
                      '--audio','in.wav','--text',' '+text.strip(),'--language',language,
                      '--words-out','words.json','--request-option','clamp_timestamps_to_audio=true']
                try:
                    p=subprocess.run(args,cwd=path,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                        stderr=subprocess.PIPE,timeout=600,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                    if p.returncode:
                        raise ValueError('audio.cpp '+backend+' 退出码 '+str(p.returncode)+' '+p.stderr.decode('utf8','replace')[-350:])
                    return [parse(json.loads(out.read_text(encoding='utf-8-sig')),rate,len(x))]
                except (OSError,ValueError,subprocess.TimeoutExpired) as exc:
                    if backend=='cpu':
                        if isinstance(exc,subprocess.TimeoutExpired):raise ValueError('audio.cpp 对齐超时，请缩短片段。') from None
                        raise ValueError('对齐失败，请检查 audio.cpp 组件与模型。'+str(exc)[:420]) from exc
                    self.gpu=False
                    self.announce('audio.cpp · Vulkan 未成功，改用 CPU 重试')
