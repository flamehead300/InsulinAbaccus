from playwright.sync_api import sync_playwright
import csv,io,json
from pathlib import Path
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=__import__('os').getenv('CHROME_BIN'))
 p=b.new_page(viewport={'width':360,'height':800},offline=True)
 p.set_default_timeout(5500)
 errors=[]
 p.on('pageerror',lambda err:errors.append(str(err)))
 p.add_init_script("""window.DeviceMotionEvent=class{};
 Object.defineProperty(navigator,'bluetooth',{value:{requestDevice:async()=>{let d=new EventTarget();d.gatt={connected:true,disconnect(){this.connected=false},connect:async()=>({getPrimaryService:async()=>({getCharacteristic:async()=>{
 let c=new EventTarget();c.startNotifications=async()=>{for(let x of [74,72,73,71,76]){c.value=new DataView(new Uint8Array([6,x]).buffer);c.dispatchEvent(new Event('characteristicvaluechanged'))}};return c}})})};return d}}});
 Object.defineProperty(navigator,'mediaDevices',{value:{getUserMedia:async()=>{throw Error('denied')}}});""")
 p.goto(Path(__file__).resolve().with_name("InsulinAbaccus-14.html").as_uri())
 e=p.evaluate
 p.click('text=Sensors')
 assert e('typeof pulse')=='function',errors
 for bpm in [55,72,99,136,165]:
  assert e("rate=>pulse(Array.from({length:451},(_,i)=>[i*1000/30,80+2*Math.sin(i*2*Math.PI*rate/1800)]))",bpm)==bpm
 assert e("pulse(Array.from({length:451},(_,i)=>[i*1000/30,80]))")==None
 assert e("decode(new DataView(new Uint8Array([4,75]).buffer))")==None
 assert e("decode(new DataView(new Uint8Array([7,10,1]).buffer))")==266
 assert e("decode(new DataView(new Uint8Array([1,10]).buffer))")==None
 p.click('#camera');assert e('!session&&!draft')
 p.click('#bluetooth');assert e('draft.hr===73 && entries.length===0')
 p.click('#record');assert e("entries[0].sensor==='bluetooth'&&!entries[0].humalog")
 p.click('#motion')
 e("""()=>{window.fake=setInterval(()=>{let a=new Event('devicemotion');a.acceleration={x:0,y:2,z:0};dispatchEvent(a)},40)}""")
 p.wait_for_timeout(6200)
 p.click('#stop');e('clearInterval(fake)');print(e('draft'));p.click('#record')
 assert e("entries.length===2&&entries[0].sensor==='motion'&&entries[0].hr==null")
 p.reload();assert e("entries.length===2&&exportCSV().includes('bluetooth')")
 p.click('text=Sensors');p.click('#motion');p.click('.tab');assert e('!session&&!draft')
 assert not errors,errors
 print('passed')
