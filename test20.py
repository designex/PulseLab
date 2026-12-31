from playwright.sync_api import sync_playwright
from pathlib import Path
import os,io,wave
pw=sync_playwright().start()
b=pw.chromium.launch(executable_path=os.getenv("CHROME"),args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu'])
p=b.new_page(viewport={'width':1440,'height':900})
errors=[]
p.on('pageerror',lambda e:(errors.append(e),print(e.stack[:400])))
p.goto(Path('Runtime/Editor/app/index.html').resolve().as_uri())
p.wait_for_timeout(800)
E=p.evaluate
p.set_default_timeout(4500)
assert p.locator('#topProjects svg').is_visible()
buf=io.BytesIO()
with wave.open(buf,'wb') as f:
 f.setparams((1,2,16000,0,'NONE',''));f.writeframes(bytes(32000*20))
p.set_input_files('#addMusic',dict(name='test.wav',mimeType='audio/wav',buffer=buf.getvalue()))
p.wait_for_function("hasAudio")
with p.expect_file_chooser() as fc:p.click('#cues .placeholder')
fc.value.set_files(dict(name='test.lrc',mimeType='text/plain',buffer=b'[00:02.00]first\n[00:08.00]second\n[00:13.00]third'))
p.wait_for_function('s.lyrics.length===3')
def white():
 assert p.locator('.plPicker select option:checked').inner_text()=='基础纯色'
 assert p.locator('.plTiles button[aria-pressed=true]').inner_text()=='纯白'
white()
p.select_option('[aria-label="显示方式"]',label='多句显示')
original=E('s.lyrics')
print(original,E('[dur,limit,offset]'))
def drag(which,dx):
 el=p.locator('.windowGrip').nth(which)
 r=el.bounding_box();x=r['x']+7;y=r['y']+6
 p.mouse.move(x,y);p.mouse.down();p.mouse.move(x+dx,y,steps=6);p.mouse.up()
w=p.locator('#cues').bounding_box()['width']
drag(0,w*.15);drag(1,-w*.2)
print(E('[lyricSpan(),editingCue]'))
p.screenshot(path='range.png')
assert E("Math.abs(lyricSpan()[0]-3)<.1&&Math.abs(lyricSpan()[1]-16)<.1")
assert E('s.lyrics')==original
assert E('()=>[1,2.5,4,10,15,18].map(v=>{seek(v);return currentLine()})')==[-1,-1,0,1,2,-1]
E('validate(take().data)')
E('step(-1)')
assert E('lyricSpan()[1]===dur')
E('step(1)')
assert E('lyricSpan()[1]<17')
p.select_option('[aria-label="显示方式"]',label='单句显示')
assert E('()=>{seek(2.5);return currentLine()}')==0
p.select_option('[aria-label="显示方式"]',label='多句显示')
assert E('currentLine()')==-1
p.click('.lySpan button:has-text("按歌词")')
assert E('lyricSpan()[0]===2')
p.click('.lySpan button:has-text("全曲")')
assert E('lyricSpan()[0]===0&&lyricSpan()[1]===dur')
p.select_option('.plPicker select',label='电影百搭')
p.click('.plTiles button:has-text("柔黄")')
E('insert(6)')
white()
assert E("s.p[8].ink==='#FFE066'")
assert not errors
print('PASS')
b.close()
