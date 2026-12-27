"""Lower the peak attention allocation by processing independent frequency bands in groups."""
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
import sys,onnx
from onnx import helper as H
def optimize(root):
    src=root/'bs.onnx'
    if not src.is_file():src=root/'bs_roformer_ep317.onnx'
    dst=root/'bs-lean.onnx'
    if dst.is_file() and dst.stat().st_size>600_000_000 and dst.stat().st_mtime_ns>=src.stat().st_mtime_ns:return
    m=onnx.load(src)
    g=m.graph
    shapes={v.name:list(d.dim_value for d in v.type.tensor_type.shape.dim) for v in g.value_info}
    nodes=[];skip=0;count=0
    for i,n in enumerate(g.node):
        if skip:skip-=1;continue
        if n.op_type!='MatMul' or shapes.get(n.output[0])!=[62,8,801,801] or g.node[i+1].op_type!='Softmax':
            nodes.append(n);continue
        b,c=g.node[i+1],g.node[i+2]
        assert c.op_type=='MatMul' and b.output[0]==c.input[0] and n.output[0]==b.input[0]
        prefix='pl_slice_%d_'%i
        splits=[4]*15+[2]
        g.initializer.append(H.make_tensor(prefix+'sizes',onnx.TensorProto.INT64,[len(splits)],splits))
        for x,a in zip('qkv',[*n.input,c.input[1]]):
            nodes.append(H.make_node('Split',[a,prefix+'sizes'],[prefix+x+str(k) for k in range(len(splits))],axis=0))
        outputs=[]
        for j in range(len(splits)):
            q,k,v,t,u,y=[prefix+s+str(j) for s in 'qkvtuy']
            nodes.extend((H.make_node('MatMul',[q,k],[t]),H.make_node('Softmax',[t],[u],axis=-1),H.make_node('MatMul',[u,v],[y])))
            outputs.append(y)
        nodes.append(H.make_node('Concat',outputs,list(c.output),axis=0))
        count+=1;skip=2
    assert count==12
    # Some published graphs serialize Squeeze before the Split supplying its inputs.
    # Visit the producer first, preserving the existing order for independent nodes.
    producers={name:i for i,n in enumerate(nodes) for name in n.output if name}
    ordered=[]
    done=set()
    pending=set()
    def visit(i):
        if i in done:return
        if i in pending:raise ValueError('模型中存在循环依赖')
        pending.add(i)
        for name in nodes[i].input:
            if name in producers:visit(producers[name])
        pending.remove(i);done.add(i);ordered.append(nodes[i])
    for i in range(len(nodes)):visit(i)
    del g.node[:];g.node.extend(ordered)
    del g.value_info[:]
    temp=root/'bs-lean.part'
    onnx.save(m,str(temp))
    temp.replace(dst)
if __name__=='__main__':
    portable_check()
    try:optimize(MODELS)
    except Exception as exc:
        print('ERR:人声分离模型转换失败。请检查模型目录、剩余空间和运行依赖，或暂时关闭人声分离。'+str(exc).split('\n')[0][:130],flush=True)
        sys.exit(1)
