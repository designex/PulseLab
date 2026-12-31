from playwright.sync_api import sync_playwright
from pathlib import Path
pw=sync_playwright().start()
b=pw.chromium.launch(headless=True)
p=b.new_page(viewport={'width':1440,'height':900})
errors=[]
p.set_default_timeout(3000)
p.on('pageerror',lambda e:(errors.append(e),print(e.stack[:400])))
p.goto(Path('Runtime/Editor/app/index.html').resolve().as_uri())
p.wait_for_timeout(900)
E=p.evaluate
print(E('[dur,limit,s.layers,s.lyrics.length,!!document.querySelector("#razor"),document.querySelectorAll("style").length]'))
import wave
with wave.open('sample.wav','wb') as w:
 w.setparams((1,2,8000,0,'NONE','NONE'));w.writeframes(bytes(16000*15))
p.set_input_files('#addMusic','sample.wav')
p.wait_for_function('hasAudio&&dur===15',timeout=4000)
p.set_input_files('#lfile',{'name':'sample.lrc','mimeType':'text/plain','buffer':'[00:01.000]<00:01.000>东<00:02.000>南<00:03.000>西<00:06.000>北<00:08.000>\n[00:08.000]春夏秋冬'.encode()})
p.wait_for_function('s.lyrics.length===2',timeout=3000)
E("()=>{shiftBy(.5);seek(3.5)}")
p.keyboard.press('Control+b')
print(E('s.lyrics'))
assert E('s.lyrics[1].text==="东南西北"&&s.lyrics[1].units[0].i===0&&s.lyricAlignment.rows[1].start===3.5')
p.keyboard.press('Control+z');assert E('s.lyrics.length===2')
p.keyboard.press('Control+y');assert E('s.lyrics.length===3')
with p.expect_download(timeout=5000) as d:E('downloadProject()')
d.value.save_as('sample.pulse')
p.set_input_files('#readProject','sample.pulse')
p.wait_for_timeout(600)
E('transcribe()')
print(E('stDraft.map(lyEnhanced)'))
assert E('stDraft.length===3&&stDraft[0].units.length===4&&stDraft[1].units[3].end===8.5')
p.on('dialog',lambda dlg:dlg.accept())
with p.expect_download(timeout=5000) as d:p.select_option('#lyExport','elrc')
d.value.save_as('check.lrc')
print(Path('check.lrc').read_text())
assert '<00:03.500>东' in Path('check.lrc').read_text()
assert not errors
b.close();pw.stop()
