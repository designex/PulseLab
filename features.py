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
print(E('[dur,limit,s.layers,s.lyrics.length,!!document.querySelector("#razor"),document.querySelectorAll("style").length]'))
p.set_default_timeout(3000)
import io,wave
buf=io.BytesIO()
with wave.open(buf,'wb') as wav:
 wav.setparams((1,2,16000,0,'NONE',''));wav.writeframes(bytes(32000*30))
p.set_input_files('#addMusic',dict(name='test.wav',mimeType='audio/wav',buffer=buf.getvalue()))
p.wait_for_function('songReady()')
E("""()=>{setLyrics([{start:4,end:8,text:"我爱中国",units:[0,1,2,3].map(i=>({i,j:i+1,start:4+i,end:5+i}))},{start:15,end:20,text:"啊"}],false);seek(4.5);tracks();save()}""")
p.keyboard.press('Control+b')
assert E('s.lyrics.length===3&&s.lyrics.slice(0,2).every(l=>l.text==="我爱中国"&&l.units.length===4&&l.units[3].end===l.end)')
p.click('#razor');p.locator('#cues button').last.click();p.keyboard.press('Escape')
assert E('s.lyrics.length===4&&s.lyrics.slice(-2).every(l=>l.text==="啊")')
p.keyboard.press('Control+z');p.keyboard.press('Control+z')
E('()=>{seek(6);tracks()}')
row=p.locator('#cues');row.hover()
p.keyboard.down('Control');p.mouse.wheel(0,-100);p.wait_for_timeout(200)
print('zoom',E('[limit,offset,t]'))
assert E('limit===15&&t===6')
p.mouse.wheel(0,100);p.keyboard.up('Control');p.wait_for_timeout(200)
assert E('limit===30')
p.click('#headSnap')
def drag(left,desired):
 box=row.bounding_box();r=p.locator('#cues button').first.bounding_box()
 x=r['x']+(3 if left else r['width']/2);y=r['y']+12
 p.mouse.move(x,y);p.mouse.down();p.mouse.move(x+(desired-E('s.lyrics[0].start'))*box['width']/30,y,steps=6)
 print('snapped',E('[s.lyrics[0].start,t,$("head").classList.contains("snapped")]'))
 p.mouse.up()
drag(False,5.9)
assert E('s.lyrics[0].start===6&&s.lyrics[0].end===10&&t===6')
E('seek(7)');drag(True,7.11)
assert E('s.lyrics[0].start===7&&s.lyrics[0].end===10')
p.click('#headSnap');E('seek(6)');drag(False,5.9)
assert E('s.lyrics[0].start!==6')
for kind in [11,12]:
 E('k=>insert(k)',kind)
 for field,num in [('whiteRing',2),('blackRing',8)]:
  p.locator('#props input[data-k='+field+']').evaluate("(el,n)=>{el.value=n;el.dispatchEvent(new Event('input'));el.dispatchEvent(new Event('change'))}",num)
 p.click('[data-switch-key=centerDot]')
 assert E('s.p[s.selected].centerDot===false&&s.p[s.selected].whiteRing===2&&s.p[s.selected].blackRing===8')
 E("""async()=>{let pack=take();validate(pack.data);await restore(JSON.parse(JSON.stringify(pack.data)),pack.blobs)}""")
 assert E('s.p[s.selected].centerDot===false&&s.p[s.selected].blackRing===8')
 E("""()=>{let pack=take().data;let x=pack.state.p[s.selected];delete x.centerDot;delete x.whiteRing;delete x.blackRing;validate(pack);if(x.blackRing!==3.3)throw Error('migration')}""")
assert not errors
print('PASS')
b.close();pw.stop()
