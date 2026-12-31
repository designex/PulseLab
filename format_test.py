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
p.set_default_timeout(2500)
E("""()=>{audioFile=new File([''],'test.wav');hasAudio=true;transcribe()}""")
for height,expected in [(900,206),(720,162)]:
 p.set_viewport_size({'width':1366,'height':height})
 print(E("[$('stref').offsetHeight,$('refFormat').offsetWidth,$('refFormat').scrollWidth]"))
 assert E("$('stref').offsetHeight")==expected
assert not E("!!$('refFile')")
original='[Verse 1]\n  春风(轻声)吹过。夜色（和声）温柔！\n\n【副歌】\n  I   love (soft) you. Stay here!\n[合唱（两遍）]春风吹过。'
p.fill('#stref',original)
p.click('#refFormat')
print(p.input_value('#stref'))
assert p.input_value('#stref')=='春风吹过。\n夜色温柔！\nI love you.\nStay here!\n春风吹过。'
p.keyboard.press('Control+z')
assert p.input_value('#stref')==original
p.fill('#stref','[Intro] (纯音乐)')
p.click('#refFormat')
assert p.input_value('#stref')=='[Intro] (纯音乐)'
assert not errors
print('format OK')
b.close();pw.stop()
