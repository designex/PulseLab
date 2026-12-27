"""PulseLab 0.0.9 / single local Python child. Only public files in the bundled catalog can be requested."""
import os, sys, re, time, json, shutil, hashlib, tempfile, subprocess, traceback
import urllib.request as request
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from importlib import metadata
from pathlib import Path
HOME=Path(__file__).resolve().parents[3]
MODELS=HOME/'Models'
CFG=HOME/'Config'
CATALOG=Path(__file__).resolve().parents[1]/'app/models.json'
LABELS=dict(ms='ModelScope',mirror='HF-Mirror',hf='Hugging Face',openai='OpenAI',github='GitHub')
ALLOWED=('modelscope.cn','hf-mirror.com','huggingface.co','openaipublic.azureedge.net','github.com')
STAGE='检查本机目录'
MIB=1024**2

class Issue(Exception):pass

def emit(message,progress=0,phase='prepare',**extra):
    record=dict(message=message,phase=phase,progress=round(max(0,min(100,progress)),2),**extra)
    print('PL:'+json.dumps(record,ensure_ascii=True),flush=True)
def log(s):
    print('[setup] '+str(s),file=sys.stderr,flush=True)
def stage(name):
    global STAGE
    STAGE=name
    log(name)
    emit(name)
def fail_text(exc):
    message=str(exc)
    code=getattr(exc,'winerror',None)
    if isinstance(exc,Issue):return message
    if isinstance(exc,HTTPError):return 'HTTP %s'%exc.code
    if isinstance(exc,URLError):return fail_text(exc.reason)
    if code==10060 or isinstance(exc,TimeoutError) or 'timed out' in message.lower():return '连接超时'+('（WinError 10060）' if '10060' in message else '')
    if 'CERTIFICATE_VERIFY_FAILED' in message:return '证书验证未通过，请检查系统日期与 HTTPS 代理'
    if code==112 or getattr(exc,'errno',None)==28:return '程序所在盘可用空间不足，请先释放空间'
    if code in [5,32] or isinstance(exc,PermissionError):return '文件被占用或无写入权限，请关闭占用程序并检查目录权限'
    if '11001' in message or 'getaddrinfo' in message:return '域名解析失败，请检查 DNS 和代理'
    if isinstance(exc,ModuleNotFoundError):return '缺少 Python 组件 '+str(exc.name)
    if '126' in message and 'DLL' in message:return '无法载入 DLL，请检查 VC++ x64 运行库与显卡驱动'
    return re.sub(r'https?://\S+','[URL]',message.replace('\r',' ').replace('\n',' '))[:185] or type(exc).__name__
def inside(p,base):
    if not p.resolve().is_relative_to(base) or p.is_symlink():
        raise Issue('文件指向便携目录外部，请使用普通文件夹。')
    return p
def portable_check(job):
    if Path(sys.prefix).resolve()!=(HOME/'Runtime/Python').resolve():
        raise Issue('请使用随包提供的 Python。')
    if job.resolve().parent!=HOME/'Cache/Jobs':raise Issue('临时任务位置错误。')
    for path in (MODELS,CFG,HOME/'Cache/Temp',HOME/'Runtime/Python/Lib/site-packages'):
        inside(path,HOME)
        path.mkdir(exist_ok=True,parents=True)
    tempfile.tempdir=str(HOME/'Cache/Temp')
def sources(group,hub):
    if hub=='local':return []
    if group['id']=='sofa':return ['github']
    if group['id']=='bs':return ['hf','mirror'] if hub=='hf' else ['mirror','hf']
    if group['id'] in ('small','large-v3'):return ['openai']
    return {'ms':['ms','mirror','hf'],'mirror':['mirror','ms','hf'],'hf':['hf','mirror','ms']}[hub]
def plan(opt):
    hub=opt.get('hub','ms')
    if hub not in ('ms','mirror','hf','local'):raise Issue('请选择有效的模型来源。')
    groups=['asr','align'] if opt['model']=='qwen' else [opt['model']]
    if opt.get('split'):groups.append('bs')
    if opt.get('sofa'):groups.append('sofa')
    registry={m['id']:m for m in json.loads(CATALOG.read_text(encoding='utf-8-sig'))}
    for code in groups:
        if code not in registry:raise Issue('模型不在清单内。')
        g=registry[code]
        folder=inside(MODELS/g['folder'],MODELS)
        folder.mkdir(exist_ok=True,parents=True)
        for f in g['files']:
            dest=inside(folder/f['name'],MODELS)
            item=dict(f,model=g['title'],code=code,dest=dest,partial=inside(dest.with_name(dest.name+'.part'),MODELS))
            item['urls']=[(k,g['links'][k]+f['remote']) for k in sources(g,hub)]
            for key,url in item['urls']:
                parts=urlsplit(url)
                if parts.scheme!='https' or parts.netloc not in ALLOWED or parts.query:raise Issue('下载地址无效。')
            yield item

def percent(done,total):
    if done>=total:return 100
    return int(10000*max(done,0)/max(total,1))/100
def stamp(path,item):
    st=path.stat()
    return [item['sha256'],st.st_size,st.st_mtime_ns,st.st_ctime_ns]
def report_hash(path,item):
    hashobj=hashlib.sha256()
    last=0
    with path.open('rb') as f:
        while block:=f.read(4*MIB):
            hashobj.update(block)
            now=time.monotonic()
            if now-last>=.23 or f.tell()==item['size']:
                emit('校验文件 · '+item['model']+' / '+path.name,percent(f.tell(),item['size']),'verify',file=path.name,done=f.tell(),total=item['size'])
                last=now
    return hashobj.hexdigest()
def verified(path,item,cache,strict=False):
    if not path.is_file() or path.stat().st_size!=item['size']:return False
    key=str(path.relative_to(MODELS))
    mark=stamp(path,item)
    if not strict and cache.get(key)==mark:return True
    if report_hash(path,item)!=item['sha256'] or stamp(path,item)!=mark:return False
    cache[key]=mark
    return True
def save_cache(cache):
    dest=inside(CFG/'weights-v5.json',CFG)
    temp=inside(CFG/'weights-v5.tmp',CFG)
    temp.write_text(json.dumps(cache),encoding='utf-8')
    temp.replace(dest)

def transfer(item,key,url,position,count,base,total):
    part=item['partial'];size=item['size']
    if part.exists() and part.stat().st_size>size:raise Issue('断点文件过大，请检查 '+part.name)
    offset=part.stat().st_size if part.is_file() else 0
    def status(n,rate):
        emit(item['model']+' · '+item['remote'],percent(base+n,total),'download',
             source=LABELS[key],file=item['remote'],model=item['model'],number=position,count=count,
             done=base+n,total=total,current=n,size=size,speed=int(rate),filePercent=percent(n,size))
    status(offset,0)
    if offset<size:
        headers={'User-Agent':'PulseLab/0.0.9','Accept-Encoding':'identity'}
        if offset:headers['Range']='bytes=%d-'%offset
        with request.urlopen(request.Request(url,headers=headers),timeout=42) as res:
            if urlsplit(res.geturl()).scheme!='https':raise Issue('下载连接不是 HTTPS')
            code=res.status
            if code==206:
                rg=re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)',res.headers.get('Content-Range',''))
                if not rg or int(rg[1])!=offset or int(rg[3])!=size or int(rg[2])>=size:
                    raise Issue('续传的文件区间不匹配')
            elif code==200:
                offset=0  # Server ignored Range. Never append a second full file.
            else:raise Issue('HTTP %d'%code)
            if res.headers.get('Content-Type','').lower().startswith('text/html'):raise Issue('下载地址返回了网页')
            length=int(res.headers.get('Content-Length') or 0)
            if length and code==200 and length!=size:raise Issue('下载大小不匹配，预期 %d 字节，收到 %d 字节'%(size,length))
            t0=last=time.monotonic();n=offset
            with part.open('ab' if offset else 'wb') as f:
                while n<size:
                    block=res.read(min(256*1024,size-n))
                    if not block:break
                    f.write(block);n+=len(block)
                    now=time.monotonic()
                    if now-last>.22 or n==size:
                        status(n,(n-offset)/max(.05,now-t0));last=now
                if n!=size:raise Issue('连接中断，已保留下载进度')
    if report_hash(part,item)!=item['sha256']:
        # Only remove an incomplete file made by this downloader; keep user files untouched.
        part.unlink()
        raise Issue('SHA-256 校验失败，已舍弃本次临时文件')
    dest=item['dest']
    if dest.exists():
        old=inside(dest.with_name(dest.name+'.old-'+str(time.time_ns())),MODELS)
        dest.rename(old)
        try:part.replace(dest)
        except Exception:
            old.rename(dest);raise
        log('原文件已保留为 '+old.name)
    else:part.replace(dest)
    if item['code']=='bs':
        stale=inside(MODELS/'bs-lean.onnx',MODELS)
        if stale.exists():stale.rename(stale.with_name('bs-lean.old-'+str(time.time_ns())+'.onnx'))
    status(size,0)


def ensure_models(opt):
    stage('检查本地模型与断点文件')
    try:cache=json.loads(inside(CFG/'weights-v5.json',CFG).read_text(encoding='utf-8'))
    except (OSError,ValueError):cache={}
    if not isinstance(cache,dict):cache={}
    todo=[];items=list(plan(opt))
    for item in items:
        dest=item['dest']
        if item['code']=='bs' and not dest.exists():
            alias=inside(MODELS/item['remote'],MODELS)
            if verified(alias,item,cache):
                log('复用人声分离原文件 '+alias.name)
                continue
        if verified(dest,item,cache):continue
        todo.append(item)
    save_cache(cache)
    if not todo:
        emit('本地模型已就绪，已复用 %d 个文件'%len(items),100,'ready')
        return
    if opt.get('hub')=='local':
        names=[str(it['dest'].relative_to(MODELS)) for it in todo]
        raise Issue('本地模型缺失或校验未通过，共 %d 项。请打开「手动安装」检查 Models 下的 %s。'%(len(names),'、'.join(names[:2])))
    total=sum(it['size'] for it in todo);base=0
    need=sum(max(0,it['size']-(it['partial'].stat().st_size if it['partial'].is_file() else 0)) for it in todo)
    if shutil.disk_usage(MODELS).free < need+16*MIB:raise Issue('模型目录空间不足。剩余下载需 %.2f GB，请清理程序所在盘。'%(need/1e9))
    for position,item in enumerate(todo,1):
        attempts=item['urls']*2 if len(item['urls'])==1 else list(item['urls'])
        if len(attempts)>1 and item['code']=='bs':attempts.append(item['urls'][0])
        errors=[]
        for j,(key,url) in enumerate(attempts):
            reason=None
            stage('下载 '+item['model']+' · '+LABELS[key]+' · '+item['remote'])
            try:
                transfer(item,key,url,position,len(todo),base,total)
            except (TimeoutError,ConnectionError,URLError,Issue) as exc:
                reason=fail_text(exc)
            except OSError as exc:
                if exc.errno in (2,5,13,28,30) or getattr(exc,'winerror',0) in (5,32,112):raise
                reason=fail_text(exc)
            except Exception as exc:
                if exc.__class__.__module__!='http.client':raise
                reason=fail_text(exc)
            if reason is None:
                cache[str(item['dest'].relative_to(MODELS))]=stamp(item['dest'],item)
                save_cache(cache)
                base+=item['size']
                break
            line=LABELS[key]+' '+reason
            log(line)
            if line not in errors:errors.append(line)
            if j+1<len(attempts):
                emit(line+'，即将重试 '+LABELS[attempts[j+1][0]],0,'retry')
                time.sleep(.7)
        else:
            note='也可暂时关闭「人声分离」后再识别。' if item['code']=='bs' else '请切换来源或按「手动安装」补齐文件。'
            if item['code']=='sofa':note='可关闭「SOFA 精校」继续使用基础对齐。'
            raise Issue(item['remote']+' 下载失败。'+' / '.join(errors)+'。请将正确的文件放到 Models/'+item['dest'].relative_to(MODELS).as_posix()+'。'+note)
    emit('模型下载完成，已通过完整性校验',100,'ready')

def ver(name):
    try:return metadata.version(name)
    except metadata.PackageNotFoundError:return ''
def pip(*spec,index=None):
    raw=tuple(int(i) for i in ver('pip').split('.')[:2])>=(25,1)
    opts=['--index-url',index] if index else []
    args=[sys.executable,'-I','-B','-X','utf8','-u','-m','pip','--isolated','install','--no-cache-dir','--no-user','--no-compile','--no-warn-script-location','--disable-pip-version-check','--timeout','80','--retries','2','--progress-bar','raw' if raw else 'off',*opts,*spec]
    errors=[];name='';last=0
    with subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace') as p:
        for line in p.stdout:
            line=line.strip()
            prog=re.match(r'Progress (\d+) of (\d+)',line)
            if prog:
                now=time.monotonic()
                a,b=int(prog[1]),int(prog[2])
                if b and (now-last>.25 or a==b):
                    emit('下载依赖 · '+name,percent(a,b),'package',done=a,total=b,file=name)
                    last=now
                continue
            if line.startswith(('Collecting ','Downloading ','Installing collected packages','Building wheel for')):
                name=line.split()[1].split('/')[-1].split('?')[0][:60]
                emit(('安装依赖' if line.startswith('Installing') else '准备依赖 · '+name))
            if line and not line.startswith('Requirement already satisfied'):
                detail=re.sub(r'https?://([^/\s@]+@)?([^/\s]+)\S*',r'\2',line)
                log(detail[:650])
                if 'ERROR:' in line or 'Error:' in line:errors.append(detail[:180])
        if p.wait():
            desc=(errors or ['pip 返回代码 '+str(p.returncode)])[-1]
            tip='请检查到 download.pytorch.org 的网络连接。' if index else '请检查 PyPI 网络和便携目录空间。'
            raise Issue('安装依赖失败。'+desc+'。'+tip+'切换模型来源不会改变 Python 依赖来源。')
def dependencies(cfg):
    model=cfg['model']
    if model=='movie':
        stage('安装本机 MP4 编码组件')
        binaries=Path(sys.prefix)/'Lib/site-packages/imageio_ffmpeg/binaries'
        if not any(binaries.glob('ffmpeg*.exe')):pip('--force-reinstall','imageio-ffmpeg==0.6.0')
        if not any(binaries.glob('ffmpeg*.exe')):raise Issue('编码组件缺失')
        return
    gpu=cfg.get('device')=='gpu'
    split=cfg.get('split',False)
    tv=ver('torch')
    cuda=gpu or '+cu128' in tv or (CFG/'cuda.ready').exists()
    tag='cu128' if cuda else 'cpu'
    stage('检查本地运行依赖')
    if not ver('numpy') or not tv or not ver('wheel') or not ver('setuptools'):
        stage('安装 Python 基础组件')
        pip('setuptools<81','wheel','numpy==1.26.4','pip>=25.1,<26.1')
    if any(ver(n)!=v+'+'+tag for n,v in [('torch','2.8.0'),('torchaudio','2.8.0'),('torchvision','0.23.0')]):
        stage('安装 PyTorch · '+tag)
        pip('torch==2.8.0+'+tag,'torchaudio==2.8.0+'+tag,'torchvision==0.23.0+'+tag,index='https://download.pytorch.org/whl/'+tag)
    if cuda:(CFG/'cuda.ready').touch()
    required=['numpy','av','soxr','numba']
    installs=['numpy==1.26.4','setuptools<81','av>=13,<18','soxr','numba>=0.61,<0.64']
    if model!='qwen':
        required+=['openai-whisper','tiktoken']
        installs+=['openai-whisper==20250625','tiktoken>=0.8.0']
    if model=='qwen' or (CFG/'qwen.ready').exists():
        required+=['qwen-asr','qwen-omni-utils','huggingface-hub','transformers','nagisa']
        installs+=['qwen-asr==0.0.6','huggingface-hub>=0.34,<1.0','qwen-omni-utils==0.0.9']
    if split:
        required+=['onnx','onnxruntime-gpu']
        installs+=['onnxruntime-gpu==1.24.4','onnx==1.19.1']
    if not all(map(ver,required)):
        stage('安装音频解码与推理组件')
        pip(*installs)
    stage('检查推理组件 · '+('GPU' if gpu else 'CPU'))
    import torch,av,soxr
    if model!='qwen':import whisper
    else:
        from qwen_asr import Qwen3ASRModel
        (CFG/'qwen.ready').touch()
    if split:import onnxruntime,onnx
    if gpu and not torch.cuda.is_available():raise Issue('CUDA 不可用。请更新 NVIDIA 驱动或选择 CPU，已下载模型仍可复用。')
def prepare(job):
    portable_check(job)
    cfg=json.loads((job/'job.json').read_text(encoding='utf-8-sig'))
    if cfg['model']!='movie':
        ensure_models(cfg)
        if cfg.get('onlyModels') or cfg.get('reuse'):return
    dependencies(cfg)

if __name__=='__main__':
    try:prepare(Path(sys.argv[1]))
    except Exception as exc:
        msg=STAGE+' · '+fail_text(exc)
        log(msg)
        log(' > '.join(f.name+'@'+str(f.lineno) for f in traceback.extract_tb(exc.__traceback__)))
        print('ERR:'+msg,flush=True)
        sys.exit(1)
