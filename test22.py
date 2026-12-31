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
assert p.locator('#cues .placeholder').is_disabled()
choosers=[]
p.on('filechooser',lambda c:choosers.append(c))
E('lyricStart()')
assert not choosers
assert E("""async()=>{
 const file=new File(['[00:01]one'],'one.lrc',{type:'text/plain'});
 await importToStage([file]);pickBin([file]);await readWords(file);
 return !s.lyrics.length&&!s.layers.includes(8)
}""")
p.set_input_files('#lfile',dict(name='one.lrc',mimeType='text/plain',buffer=b'[00:01]test'))
assert not E('s.lyrics.length')
buf=io.BytesIO()
with wave.open(buf,'wb') as f:
 f.setparams((1,2,16000,0,'NONE',''));f.writeframes(bytes(32000*20))
p.set_input_files('#addMusic',dict(name='test.wav',mimeType='audio/wav',buffer=buf.getvalue()))
p.wait_for_function("hasAudio")
with p.expect_file_chooser() as fc:p.click('#cues .placeholder')
fc.value.set_files(dict(name='test.lrc',mimeType='text/plain',buffer=b'[00:02.00]first\n[00:08.00]second\n[00:18.00]third'))
p.wait_for_function('s.lyrics.length===3')
assert E('s.lyrics[2].end===22')
def trim():
 r=p.locator('#cues').bounding_box()
 b=p.locator('#cues [data-index="2"]').bounding_box()
 assert abs(b['x']+b['width']-r['x']-r['width'])<1
 x=b['x']+b['width']-2;y=b['y']+6
 p.mouse.move(x,y);p.mouse.down();p.mouse.move(x-r['width']/E('limit'),y,steps=7);p.mouse.up()
 print(E('[s.lyrics[2],pickedCue]'))
 assert abs(E('s.lyrics[2].end')-19)<.04
trim()
p.keyboard.press('Control+z')
assert E('s.lyrics[2].end===22')
p.select_option('[aria-label="显示方式"]',label='多句显示')
E("()=>{seek(19);$('zoom').value=2;tracks()}")
trim()
E("()=>{$('zoom').value=1;tracks()}")
old=E('s.lyrics')
p.click('#cues [data-index="1"]')
assert p.locator('#cues .picked').count()==1
E('seek(3)')
p.keyboard.press('Delete')
assert E('s.lyrics')==[old[0],old[2]]
assert E('s.lyricAlignment.rows.map(l=>l.text)')==['first','third']
p.keyboard.press('Delete')
assert E('s.lyrics.length===2')
p.keyboard.press('Control+z')
assert E('s.lyrics')==old
p.keyboard.press('Control+y')
assert E('s.lyrics.length===2')
p.click('#cues [data-index="0"]')
p.click('#deleteCue')
assert E('s.lyrics')==[old[2]]
p.click('#cues [data-index="0"]')
p.keyboard.press('Delete')
assert E('!s.lyrics.length&&s.layers.includes(9)')
assert p.locator('#cues .placeholder').is_enabled()
E('validate(take().data)')
p.keyboard.press('Control+z')
assert E('s.lyrics')==[old[2]]
E("()=>{setLyrics([{start:3,end:5,text:'safe'},{start:6,end:7,text:'locked',locked:true},{start:21,end:25,text:'late'}],false);tracks()}")
p.click("#cues [data-index=\"0\"]")
p.click("#cues [data-index=\"1\"]")
p.keyboard.press("Delete")
assert E("s.lyrics.length===3")
E("$('lines').lastChild.click()")
p.click("#deleteCue")
assert E("s.lyrics.length===2&&s.lyrics[1].locked")
assert not errors
print('PASS')
b.close()
