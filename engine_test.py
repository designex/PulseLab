import sys
from types import SimpleNamespace
sys.path.insert(0,'Runtime/Editor/engine')
import lyric_sync as ly,setup,numpy as np
class Fake:
 def align(self,audio,text,language):
  x,hz=audio;dur=len(x)/hz
  assert dur<=90
  u=ly.clean(text)
  return [[SimpleNamespace(text=c,start_time=(i+.2)*dur/len(u),end_time=(i+.8)*dur/len(u)) for i,c in enumerate(u)]]
def run(lines,d=9,**kw):
 r=ly.align(lines,np.ones(d*16000,np.float32),dict(lang='zh',**kw),Fake(),'Chinese',lambda *_:None)['rows']
 assert [a['text'] for a in r]==lines and all(a['units'] or a.get('locked') for a in r)
 assert all(u['end']<=v['start'] for u,v in zip(r,r[1:]))
 return r
assert run(['上','下','左'],guide=[{},dict(locked=True,start=3,end=5),{}])[1]['start']==3
assert run(['星空'],clip=[30,39])[0]['start']>=30
run(['山川','大海']*12,610)
for split in (True,False):
 plan=list(setup.plan(dict(model='qwen',split=split)))
 print(set(i['code'] for i in plan),sum(i['size'] for i in plan))
