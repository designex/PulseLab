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
import io,wave
buf=io.BytesIO()
with wave.open(buf,'wb') as wav:
 wav.setparams((1,2,16000,0,'NONE',''));wav.writeframes(bytes(32000*30))
p.set_input_files('#addMusic',dict(name='test.wav',mimeType='audio/wav',buffer=buf.getvalue()))
p.wait_for_function('songReady()')
E("""()=>{setLyrics([{start:1,end:9,text:"春夏秋冬",units:[0,1,2,3].map(i=>({i,j:i+1,start:1+2*i,end:3+2*i}))},{start:9,end:16,text:"甲乙丙丁"}],false);seek(5);tracks();save()}""")
p.keyboard.press('Control+b')
print(E('s.lyrics'))
p.keyboard.press('Control+z')
print(E('s.lyrics.length'))
r=p.locator('#cues button').first
p.locator('#razor').click(timeout=2000)
print(r.bounding_box(),E('cutting'))
r.click(timeout=2000)
print(E('s.lyrics'))
p.keyboard.press('Escape')
print(E('cutting'))
def drag(side,delta):
 box=r.bounding_box(); x=box['x']+(3 if side=='left' else box['width']-3);y=box['y']+13
 p.mouse.move(x,y);p.mouse.down();p.mouse.move(x+delta,y,steps=6);p.mouse.up()
original=E('s.lyrics')
drag('right',41)
assert E('s.lyrics')==original
drag('right',-41)
a=E('s.lyrics')
assert a[1:]==original[1:] and a[0]['end']<4.1 and a[0]['units'][-1]['end']==a[0]['end']
r=p.locator('#cues button').nth(1)
drag('left',32)
b1=E('s.lyrics')
assert b1[0]==a[0] and b1[2]==a[2] and b1[1]['start']>5.6 and b1[1]['units'][0]['start']==b1[1]['start']
drag('right',-30)
b2=E('s.lyrics')
assert b2[0]==a[0] and b2[2]==a[2] and b2[1]['end']<8.5
drag('left',-120)
assert E('s.lyrics[1].start===s.lyrics[0].end') and E('s.lyrics[0]')==a[0]
p.keyboard.press('Control+z')
assert E('s.lyrics')==b2
p.keyboard.press('Control+y')
assert E('s.lyrics[1].start===s.lyrics[0].end')
r=p.locator('#cues button').first
drag('left',-20)
assert E('s.lyrics[0].start<.6&&s.lyrics[0].start===s.lyrics[0].units[0].start')
E("()=>{s.lyrics[0].locked=true;seek(2)}")
p.keyboard.press('Control+b')
assert E('s.lyrics.length===3')
E("()=>{s.lyrics[0].locked=false;seek(12);save()}")
p.keyboard.press('Control+b')
assert E('s.lyrics.length===4')
print(E('s.lyrics.map(l=>l.text)'))
E("""async()=>{const pack=take();validate(pack.data);await restore(JSON.parse(JSON.stringify(pack.data)),pack.blobs)}""")
assert E('s.lyrics.length===4&&s.lyrics[0].units.length===4')
print('restored')
E("""()=>{audioFile=new File([''],'test.wav');hasAudio=true;syncCueDraft();transcribe()}""")
print(E('[stDraft.length,weightOptions(),lyJob(false).reference,$("strun").textContent]'))
assert E('stDraft.length===4&&lyJob(false).reference.length===4')
p.locator('#stref').focus();p.keyboard.press('Control+b')
assert E('s.lyrics.length===4')
assert not errors
print('passed')
b.close();pw.stop()
