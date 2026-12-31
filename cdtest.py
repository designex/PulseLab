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
print(E("[$('plugins').children.length, names[CD2],!!$('plugins').querySelector('[data-index=\"20\"]')]"))
E("""()=>{$('plugins').querySelector('[data-index="20"]').click()}""")
print(E('s.p[s.selected]'))
print(E("[$('pick-recordImage')?.textContent,$('pick-cover')?.textContent,geo(s.selected,1440,900)]"))
def preview(name):
 import base64
 data=E("""()=>{let c=newCanvas();c.width=540;c.height=350;render(c);return c.toDataURL()}""")
 Path(name+'.png').write_bytes(base64.b64decode(data.split(',')[1]))
preview('example')
p.set_default_timeout(3500)
for field,name in [('recordImage','disc'),('cover','jacket')]:
 data=E("""field=>{let c=newCanvas();c.width=192;c.height=180;let g=c.getContext('2d');g.fillStyle=field==='cover'?'#ed5041':'#144cec';g.fillRect(0,0,192,180);g.fillStyle='#fff';g.fillRect(0,40,192,19);return c.toDataURL()}""",field)
 import base64
 with p.expect_file_chooser() as fc:p.click('#pick-'+field)
 fc.value.set_files({'name':name+'.png','mimeType':'image/png','buffer':base64.b64decode(data.split(',')[1])})
 p.wait_for_function("s.p[s.selected]."+field+"!=null")
assert E('take().data.images.length===2&&library.every(mediaUsed)')
assert E("s.p[s.selected].coverSize===56")
E("""()=>{const d=take().data;delete d.state.p[s.selected].coverSize;validate(d);if(d.state.p[s.selected].coverSize!==100)throw Error('migration')}""")
E('seek(0)');preview('mid')
def resize(v):
 p.locator('#props input[data-k=coverSize]').evaluate("(el,v)=>{el.value=v;el.dispatchEvent(new Event('input'));el.dispatchEvent(new Event('change'))}",v)
resize(100);preview('full')
resize(42);preview('left')
assert E("s.p[s.selected].coverSize===42")

E('seek(1.5)');preview('spin')
p.locator('#props .tags button').filter(has_text='右侧').first.click()
assert E("s.p[s.selected].side===1")
preview('right')
from PIL import Image,ImageChops
def diff(a,b):return ImageChops.difference(Image.open(a+'.png').convert('RGB'),Image.open(b+'.png').convert('RGB')).getbbox()
assert diff('full','left')[2]<=214
assert E('s.p[s.selected].coverSize===42')
print('spin bounds',diff('left','spin'))
assert diff('left','spin')[2]<=214
assert Image.open('right.png').getpixel((180,178))[0]>200
E("""async()=>{const pack=take();validate(pack.data);await restore(JSON.parse(JSON.stringify(pack.data)),pack.blobs)}""")
preview('reopened')
assert diff('right','reopened')==None
assert E('s.p[s.selected].side===1&&s.p[s.selected].cover!==s.p[s.selected].recordImage')
E("""()=>{insert(VINYL);insert(CD2);validate(take().data);seek(10)}""")
assert E('s.layers.length===3&&s.p[s.selected].cover===null')
assert not errors
print('CD OK')
b.close();pw.stop()
