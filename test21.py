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
op=E("""()=>{
 const [a,b]=lyricSpan(),g=document.createElement('canvas').getContext('2d');
 g.canvas.width=640;g.canvas.height=360;
 const data=[a,a+.25,a+.6,b-.6,b-.25,b].map(time=>{
 seek(time);g.clearRect(0,0,640,360);paintLyrics(g,640,360,s.p[8]);
 const px=g.getImageData(0,0,640,360).data;
 let sum=0;for(let i=3;i<px.length;i+=4)sum+=px[i];return sum
 });return data
}""")
print('canvas alpha',op)
assert op[0]==op[-1]==0 and 0<op[1]<op[2] and op[3]>op[4]>0
assert E("""()=>{let q=s.p[8],r=[q.showFrom,q.showUntil];q.showFrom=4;q.showUntil=4.1;
 let ok=spanOpacity(q,4.05)===1;[q.showFrom,q.showUntil]=r;return ok}""")
E('seek(5)')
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
E('remove(9)')
assert not E('songReady()')
E("readWords(new File(['[00:01]overwrite'],'a.lrc'))")
assert E('s.lyrics')==original
E("step(-1)")
assert E('songReady()')
assert not errors
print('PASS')
b.close()
