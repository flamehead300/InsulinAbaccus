from playwright.sync_api import sync_playwright
import csv,io,json
from pathlib import Path
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=__import__('os').getenv('CHROME_BIN'))
 p=b.new_page(viewport={'width':360,'height':800},offline=True)
 p.set_default_timeout(5500)
 errors=[]
 p.on('pageerror',lambda err:errors.append(str(err)))
 p.goto(Path(__file__).resolve().with_name("InsulinAbaccus-14.html").as_uri())
 decision=[True]
 p.on('dialog',lambda d:d.accept() if decision[0] else d.dismiss())
 ev=p.evaluate
 def save(**kw):
  for k,v in kw.items():p.fill('#'+k,v)
  p.click('#save')
 def rows():return ev('entries')
 assert not errors,errors
 assert ev("fictional(false).every(p=>Number.isFinite(p[1])) && fictional(true).length===9")
 for btn in ['quiet','active']:
  p.get_by_role('button',name='Review',exact=True).click()
  p.click('#'+btn)
  assert 'NaN' not in p.inner_text('#fiction')
 assert not rows()
 ev("""()=>{
 const n=Date.now();
 window.fetch=async(url,opts)=>{
 window.requestInfo=[url.origin,url.pathname,url.searchParams.has('token'),opts.credentials,opts.redirect];
 return {ok:true,json:async()=>[...Array.from({length:160},(_,i)=>({sgv:100+i,date:n-(160-i)*300000})),{sgv:100,date:n-160*300000},{sgv:73},{sgv:120,date:n+1e7},{date:n,sgv:9},{date:n,sgv:130,units:'mmol/L'}]}}
 }""")
 p.get_by_role('button',name='Sync',exact=True).click()
 p.fill('#host','http://fake.invalid')
 p.click('#connect')
 assert not rows()
 p.fill('#host','https://fake.invalid');p.fill('#token','synthetic-only')
 p.click('#connect');p.wait_for_function('entries.length===160')
 assert ev('requestInfo')==['https://fake.invalid','/api/v1/entries/sgv.json',True,'omit','error']
 p.click('#refresh')
 assert len(rows())==160 and ev("!localStorage.getItem(key).includes('synthetic-only') && !$('cgm').value")
 assert ev("analyze(entries,Date.now(),30).metrics[0].mae===0")
 assert ev("analyze(entries,Date.now(),30).metrics[0].baseline===6")
 assert ev("analyze(entries,Date.now(),30).metrics.every(m=>Number.isFinite(m.modelMAE)&&m.n>0)")
 assert ev("(()=>{try{fictional.modelError({glucose:100,t:Date.now()},{glucose:150,t:Date.now()+30*minute},30);return false}catch{return true}})()")
 assert ev("analyze(entries.slice(0,3),Date.now(),30).metrics[0].n===0")
 assert ev("""()=>{const x=entries[100].timestamp,r={timestamp:x,activity:'Physical work',reason:'Correction',humalog:2};
 const a=analyze([r,...entries],Date.now(),30);
 return a.matched===1&&[...a.work.values()][0][0]===24&&[...a.responses.values()][0][0]===-48&&
 !analyze([r,{timestamp:entries[102].timestamp,carbs:30},...entries],Date.now(),30).matched&&
 !analyze([r,{timestamp:entries[102].timestamp,humalog:1},...entries],Date.now(),30).matched}""")
 assert ev("""()=>{let x=entries[0];return c4_buildFusedSeries([x,{timestamp:x.timestamp,fingerstick:75}])[0].glucose===75}""")
 ev("refreshStatus()")
 p.click('text=History')
 p.click('text=Review')
 p.get_by_role('button',name='Sync',exact=True).click();p.click('#disconnect')
 assert ev("!client&&!$('token').value")
 ev("window.temp=JSON.stringify({version:14,entries})")
 p.click('#clearNS')
 assert not rows()
 ev('merge(temp)');assert len(rows())==160
 p.click('#clearNS')
 ev("""()=>{window.fetch=async()=>({ok:true,json:async()=>[{date:Date.now()-3600000,sgv:125}]})}""")
 p.click('#connect');p.wait_for_function("document.querySelector('#readout').textContent.includes('STALE')")
 p.click('#disconnect');p.click('#clearNS');p.click('.tab')
 assert not rows()
 save()
 assert not rows()
 for x in ['-2','0','5abc','1e3','Infinity','0.0001','5,2']:
  save(humalog=x)
  assert not rows(),x
 save(humalog='',cgm='65',carbs='15')
 assert rows()[0]['humalog']==None
 decision[0]=False
 save(humalog='2.1')
 assert len(rows())==1
 decision[0]=True
 save()
 save(lantus='12',humalog='0.2',notes='=1+1')
 assert len(rows())==2
 save(lantus='')
 save(lantus='12')
 assert ev('pearson([[0,5],[1,4],[2,3],[3,2],[4,1]])===-1 && pearson([])===null')
 assert ev("total(entries,'humalog')")=='2.3 U across 2 entries'
 assert ev("total(entries,'lantus')")=='12 U across 1 entries'
 assert "'=1+1" in ev('exportCSV()')
 p.reload()
 assert len(rows())==4
 head=ev('CSV_COLUMNS')
 line=dict(timestamp='2025-03-03T12:30:00.000Z',cgm='156',insulinDose='17',notes='hello, "world"\n<script>alert(1)</script>')
 out=io.StringIO()
 w=csv.DictWriter(out,fieldnames=head);w.writeheader();w.writerow(line);w.writerow(line)
 ev('merge',out.getvalue())
 assert len(rows())==5 and rows()[-1]['notes']==line['notes']
 assert ev("total(entries,'humalog')")=='2.3 U across 2 entries'
 ev('merge',out.getvalue())
 assert len(rows())==5
 backup=ev('JSON.stringify({version:12,entries})')
 ev("localStorage.clear()");p.reload();ev('merge',backup)
 assert len(rows())==5
 ev('merge',backup)
 for text in ['bad row',out.getvalue()+'xx',backup.replace('2025-', '2099-')]:
  try:ev('merge',text)
  except Exception:continue
  raise AssertionError
 for width in [320,360,412,900]:
  p.set_viewport_size(dict(width=width,height=800))
  for tab in ['Log','History','Backup','Sensors','Review','Sync']:
   p.get_by_role('button',name=tab,exact=True).click()
   assert ev('document.documentElement.scrollWidth<=window.innerWidth'),width
 p.click('.tab');ev("localStorage.setItem(key,'bad')");save(cgm='90');assert ev("localStorage.getItem(key)")=='bad'
 p.reload();save(cgm='99');assert ev("localStorage.getItem(key)")=='bad'
 assert not errors,errors
 print('Passed offline browser checks')
