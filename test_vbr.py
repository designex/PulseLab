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
E("()=>{insert(CD2);openExport();$('width').value=1920;$('height').value=1080;$('quality').value='16';rate(30);estimate()}")
print(E('vxConfig()'))
assert E('vxConfig().bitrate===8&&vxConfig().peakMbps===12')
p.fill('#vxPeak','6')
assert E("$('confirm').disabled")
p.fill('#vxPeak','13')
assert E("!$('confirm').disabled")
E("()=>{vxSaveOptions(vxConfig());$('export').close();openExport()}")
assert E("vxConfig().peakMbps===13")
p.select_option('#vxMode','legacy')
assert E("vxConfig().bitrate===16")
E("()=>{$('export').close();s.videoOutput={bitrate:17,quality:'custom'};openExport()}")
assert E("vxConfig().rateMode==='legacy'&&vxConfig().bitrate===17")
assert not errors
print('UI passed',flush=True)
b.close()
