"""Offline tests for the read-only bridge, using synthetic fixtures only."""
import http.client
import io
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock
import phone as p


def record(v, t):
    return {'FactoryTimestamp': t, 'ValueInMgPerDl': v}


class Protocol(unittest.TestCase):
    def test_graph(self):
        graph = {'connection': {'patientId': 'A', 'glucoseMeasurement': record(123,'1/2/2025 12:05:00 AM')},
                 'graphData': [record(121, '1/2/2025 12:00:00 AM'),record(121,'2025-01-02T00:00:00Z'),
                               {'Timestamp':'1/2/2025 12:03:00 AM','Value':6.5},
                               record(222,'1/2/2025 1:00:00 PM'), record(6000,'1/2/2025 12:01:00 AM')]}
        self.assertEqual(p.unpack(graph,'A',1735776400000),{1735776000000:121,1735776300000:123})
        with self.assertRaises(p.BridgeError):
            p.unpack(graph,'B',1735776400000)
        graph['graphData'].append(record(130,'1/2/2025 12:00:00 AM'))
        with self.assertRaises(p.BridgeError):
            p.unpack(graph,'A',1735776400000)

    def test_session(self):
        client=p.Follower('4.16.0')
        fake=Mock()
        client.http=fake
        def reply(data):
            return io.BytesIO(json.dumps({'status':0,'data':data}).encode())
        login={'authTicket':{'token':'test'},'user':{'id':'synthetic'}}
        fake.open.side_effect=[reply(login),reply([{'patientId':'A'},{'patientId':'B'}])]
        with self.assertRaises(p.BridgeError):
            client.login('example','test')
        fake.open.side_effect=[reply(login),reply([{'patientId':'A'}]),reply({
          'connection':{'patientId':'A','glucoseMeasurement':record(99,'1/2/2025 12:00:00 AM')}})]
        client.login('example','test')
        with unittest.mock.patch.object(p,'millis',return_value=1735776400000):
            self.assertEqual(client.read(),{1735776000000:99})
        req=fake.open.call_args.args[0]
        self.assertEqual(req.full_url,'https://api-us.libreview.io/llu/connections/A/graph')
        self.assertEqual(req.get_header('Authorization'),'Bearer test')

    def test_storage(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'test.sqlite'
            a=p.Archive(path,'A')
            t=p.millis()
            a.save({t:109}, t)
            a.save({t:109}, t)
            with self.assertRaises(p.BridgeError):
                a.save({t-1:80,t:122},t)
            self.assertEqual(len(a.read(5)[0]),1)
            a.db.close()
            a=p.Archive(path,'A')
            self.assertEqual(a.read(1)[0][0]['mgDl'],109)
            a.db.close()
            with self.assertRaises(p.BridgeError):
                p.Archive(path,'B')


class Loopback(unittest.TestCase):
    def start(self,mode,port):
        a=p.Archive(':memory:','fake')
        self.addCleanup(a.db.close)
        now=p.millis()
        a.save({now-60000:101,now-300000:102},now)
        s=p.server(a,mode,port)
        threading.Thread(target=s.serve_forever,daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        return s

    def test_access(self):
        s=self.start(p.LIVE,0)
        self.assertEqual(s.server_address[0],'127.0.0.1')
        def get(headers,method='GET',path='/bridge/glucose?count=1'):
            conn=http.client.HTTPConnection(*s.server_address,timeout=3)
            conn.request(method,path,headers=headers)
            res=conn.getresponse()
            body=res.read()
            conn.close()
            self.assertIsNone(res.getheader('Access-Control-Allow-Origin'))
            return res.status,body
        auth={'Authorization':'Bearer '+s.secret}
        self.assertEqual(get(auth,path='/api/v1/entries/sgv.json?count=1')[0],404)
        self.assertEqual(get({})[0],401)
        self.assertEqual(get(auth|{'Host':'example.invalid'})[0],403)
        self.assertEqual(get(auth|{'Origin':'https://example.invalid'})[0],403)
        self.assertEqual(get(auth,'POST')[0],501)
        self.assertEqual(get(auth,path='/phone.py')[0],404)
        self.assertNotIn(s.secret.encode(),get({},path='/')[1])
        self.assertEqual(json.loads(get(auth)[1])[0]['mgDl'],101)

    @unittest.skipUnless(os.getenv('TEST_BROWSER'),'set TEST_BROWSER=1 to include Chromium')
    def test_browser(self):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.getenv('CHROME_BIN'))
            for mode,port in [('demo',17842),('live',17841)]:
                server=self.start(mode,port)
                page=browser.new_page(viewport={'width':360,'height':800})
                errors=[]
                page.on('pageerror',lambda e:errors.append(str(e)))
                url=f'http://127.0.0.1:{port}/'
                page.goto(url+'#ia-'+mode+'-'+server.secret)
                page.wait_for_timeout(400)
                self.assertFalse(errors,errors)
                self.assertEqual(page.url,url)
                self.assertEqual(page.evaluate('entries.length'),2,page.inner_text('body')[:500])
                self.assertTrue(page.evaluate('entries.every(r=>!r.humalog&&!r.lantus)'))
                self.assertFalse(page.evaluate("JSON.stringify(localStorage)").find(server.secret)>=0)
                self.assertEqual(page.is_disabled('#save'),mode=='demo')
                if mode=='demo':
                    self.assertEqual(page.evaluate('localStorage.length'),0)
                page.get_by_role('button',name='Sync',exact=True).click()
                page.click('#refresh')
                page.wait_for_function('!client.busy')
                self.assertEqual(page.evaluate('entries.length'),2)
                page.click('#disconnect')
                page.reload()
                self.assertTrue(page.evaluate('!client&&!bridgeKey'))
                page.close()
            browser.close()


if __name__=='__main__':
    unittest.main()
