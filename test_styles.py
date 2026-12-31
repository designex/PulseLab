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
p.set_default_timeout(9000)
import io,wave
buf=io.BytesIO()
with wave.open(buf,'wb') as wav:
 wav.setparams((1,2,16000,0,'NONE',''));wav.writeframes(bytes(32000*30))
p.set_input_files('#addMusic',dict(name='test.wav',mimeType='audio/wav',buffer=buf.getvalue()))
p.wait_for_function('songReady()')
E("""()=>{setLyrics(['夏天的风','月亮在窗前','枝头的鸟','遥远的山','树下的光','夜幕降临'].map((text,i)=>({text,start:i*4+2,end:i*4+3})),false);seek(4);save()}""")
E('plReady')
print(E("""()=>{let tests=0;
 for(let cat=0;cat<5;cat++){
  let c=document.querySelector('.plPicker select');c.selectedIndex=cat;c.onchange();
  plSets[cat][1].forEach(([name,a,b,z=2],i)=>{
   document.querySelectorAll('.plTiles button')[i].click();
   let p=s.p[8];if(p.ink!=='#'+a||p.edgeInk!=='#'+b||p.edgeSize!==z)throw Error(name);tests++;
  })
 }return tests}"""))
p.select_option('[aria-label="显示方式"]',label='多句显示')
print(E("""()=>{let p=s.p[8],c=newCanvas();c.width=640;c.height=360;
let ctx=c.getContext('2d');function frame(v){t=v;ctx.clearRect(0,0,c.width,c.height);paintLyrics(ctx,640,360,p);return c.toDataURL()}
let blank=frame(1);if(blank!==frame(4)||blank!==frame(5.99)||blank===frame(7))throw Error('gap');
for(let time of [0,4,7,9,20,28]){frame(time);if(!ctx.getImageData(0,0,640,360).data.some(x=>x))throw Error('empty')}
let z=frame(8);p.lineHeight=210;if(frame(8)===z)throw Error('line height');
p.style=2;frame(4);if(ctx.getImageData(0,0,640,360).data.some(x=>x))throw Error('word');
p.style=1;let q=take().data;validate(q);return q.state.p[8].lineHeight}"""))
p.click('.plSave')
p.fill('.plDialog input','test')
p.click('.plOK')
p.reload()
p.wait_for_function('plStyles().length===1')
assert E('plStyles()[0].fill==="#E50914"')
assert not errors
print('14 presets, cross-session, before, gap, after, layout pass')
b.close()
