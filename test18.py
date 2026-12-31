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
p.set_default_timeout(4500)
E("plReady")
E("Promise.all([11,14,15,16,17,18,19,20,21].map(plEnsure))")
print(E("Array.from(document.fonts).filter(f=>f.status!='loaded').map(f=>[f.family,f.status]).slice(-6)"))
import io,wave
buf=io.BytesIO()
with wave.open(buf,'wb') as wav:
 wav.setparams((1,2,16000,0,'NONE',''));wav.writeframes(bytes(32000*30))
p.set_input_files('#addMusic',dict(name='test.wav',mimeType='audio/wav',buffer=buf.getvalue()))
p.wait_for_function('songReady()')
E("""()=>{setLyrics(['山川与海洋','晨光漫过街道','一封信寄往夏天','星河明月','雨落在窗台','明天再见','晚风'].map((text,i)=>({text,start:i*3,end:i*3+3})),false);seek(7);tracks();save()}""")
print(E("[s.layers,s.selected,s.p[8].face,document.querySelectorAll('.plTools').length]"))
p.screenshot(path='screen.png')
p.select_option('[aria-label="歌词字体"]',label='霞鹜文楷')
p.click('.plTiles button:nth-child(2)')
p.select_option('[aria-label="显示方式"]',label='多句显示')
p.locator('input[data-field=rowCount]').fill('5')
print(E("[s.p[8].style,s.p[8].rowCount,s.p[8].face]"))
p.screenshot(path='multi.png')
assert not errors
assert E("""()=>{let a=[...document.fonts].filter(f=>f.status==='loaded');return [11,14,15,16,17,18,19,20,21].every(i=>a.some(f=>f.family==='PL'+i))}""")
print(E("""()=>{let p=s.p[8],out=[];p.shadeSpread=3;window.probe=(q)=>{t=q;let c=newCanvas();c.width=800;c.height=450;let g=c.getContext('2d');paintLyrics(g,800,450,p);let d=g.getImageData(0,0,800,450).data,hash=0;for(let i=3;i<d.length;i+=4)hash=(hash*31+d[i])|0;return hash};p.style=0;
for(let i=1;i<=12;i++){p.inFx=p.outFx=i;p.stagger=0;let a=probe(6.1),b=probe(8.9);p.stagger=45;let c=probe(6.18),d=probe(8.85);if(!a||!c||!d||!b)console.log(i,a,b,c,d);out.push([i,a,b,c,d])}
p.style=2;out.push([probe(6.5),probe(7.5)]);p.style=1;for(let i=2;i<=5;i++){p.rowCount=i;out.push([probe(6.1),probe(6.3)])}validate(take().data);return out}"""))
E("()=>{insert(6);save()}")
p.click('#openFonts')
p.click('[data-font="11"]')
p.click('#openFonts')
p.click('.plTiles button:nth-child(2)')
assert E('s.p[6].typ===11&&s.p[6].edgeSize===2')
E("()=>{insert(0);seek(7);tracks();save()}")
p.screenshot(path='layers.png')
for key in (0,6,8):
 track=f'#railTracks .track[data-id="{key}"] '
 layer=f'#layers .layer[data-k="{key}"] '
 p.click(track+'[data-action=lock]')
 assert p.locator(layer+'[data-action=delete]').is_disabled()
 p.click(layer+'[data-action=lock]')
 p.click(track+'[data-action=visibility]')
 assert E('s.p[%d].visible===false'%key)
 p.click(layer+'[data-action=visibility]')
 assert E('s.p[%d].visible===true'%key)
 p.click(track+'[data-action=delete]')
 assert not p.locator(layer.strip()).count()
 E('step(-1)')
 assert p.locator(layer.strip()).count()
assert not errors
print('test18 pass')
b.close()
pw.stop()
