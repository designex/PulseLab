from playwright.sync_api import sync_playwright
from pathlib import Path
pw=sync_playwright().start()
b=pw.chromium.launch(headless=True)
p=b.new_page(viewport={'width':1440,'height':900})
errors=[]
p.on('pageerror',lambda e:(errors.append(e),print(e.stack[:400])))
p.goto(Path('Runtime/Editor/app/index.html').resolve().as_uri())
p.wait_for_timeout(900)
E=p.evaluate
import base64
p.set_default_timeout(3000)
def check(kind):
 E("kind=>{insert(kind);seek(0);save()}",kind)
 assert E("!s.p[s.selected].followLight")
 assert E("""()=>{let pack=take().data;delete pack.state.p[s.selected].followLight;validate(pack);return pack.state.p[s.selected].followLight===false}""")
 def sample(t):
  return E("""tm=>{let p=s.p[s.selected],c=newCanvas();c.width=800;c.height=600;let g=c.getContext('2d');paint(g,800,600,p.id,p,false);const a=cdLayout(800,600,p),x=p.id===VINYL?400:400+a.disc,r=p.id===VINYL?vinylR(800,600):a.r;
  const v=[];for(let i=0;i<120;i++){let rad=2.3+i*.014;v.push(g.getImageData(x+.83*r*cos(rad),300+.83*r*sin(rad),1,1).data[0])}return v}""",t)
 def snap(t):
  E('t0=>seek(t0)',t);return sample(t)
 a=snap(0);b=snap(1.25)
 assert a==b
 p.locator("#props [data-switch-key=followLight]").click()
 assert E("s.p[s.selected].followLight===true")
 c=snap(1.25)
 assert max(abs(i-j) for i,j in zip(a,c))>60
 assert snap(0)==a and snap(1.25)==c
 p.locator("#props [data-switch-key=reverse]").click()
 assert snap(4.75)==c
 E("""async()=>{const pack=take();validate(pack.data);await restore(JSON.parse(JSON.stringify(pack.data)),pack.blobs)}""")
 assert E('s.p[s.selected].followLight') and snap(4.75)==c
 print(kind,'fixed/rotating/reverse/reload OK')
check(11)
check(12)
assert not errors
b.close();pw.stop()
