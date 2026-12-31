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
E('()=>{engineState();weightState()}')
assert E("weightOptions().hub==='mirror'&&$('stdevice').textContent.includes('Vulkan')&&$('stdevice').textContent.includes('CUDA')")
E("$('stsplit').click()")
assert E("!weightOptions().split&&$('hubTip').textContent.includes('1.14')&&!$('stdevice').textContent.includes('CUDA')")
E("$('cpuChoice').click()")
assert E("weightOptions().device==='cpu'")
assert not errors
b.close()
pw.stop()
