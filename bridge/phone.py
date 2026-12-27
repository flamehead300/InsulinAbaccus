"""InsulinAbaccus phone bridge. Run in Termux with Python 3.10+.

Unofficial read-only US LibreLinkUp client. No direct sensor access or dosing.
"""
import argparse
import getpass
import hashlib
import http.cookiejar
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import locale
import os
from pathlib import Path
import re
import secrets
import sqlite3
import sys
import threading
import time
from datetime import datetime, timezone
from urllib import request, error

PAGE = Path(__file__).resolve().parent.parent / 'v14' / 'InsulinAbaccus-14.html'
ORIGIN = 'https://api-us.libreview.io'
DAY = 86400000
DEMO = 'demo'
LIVE = 'live'
SESSION_ERROR = 'Account unavailable. Verify the US follower account, sharing and terms in LibreLinkUp. Restart after resolving.'
NETWORK_ERROR = 'LibreLinkUp unavailable. Check internet or service compatibility.'
DATA_ERROR = 'Unsupported or missing LibreLinkUp data. Check the official app.'


def millis():
    return time.time_ns() // 1000000


class BridgeError(Exception):
    """Only fixed, non-sensitive errors may be displayed."""


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class Follower:
    def __init__(self, version):
        self.http = request.build_opener(request.ProxyHandler({}), NoRedirect(),
                                        request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.headers = {'Accept': 'application/json', 'Content-Type': 'application/json',
                        'version': version, 'product': 'llu.android',
                        'User-Agent': 'InsulinAbaccus/14.1 (LibreLinkUp reader)'}
        self.patient = None

    def call(self, path, payload=None):
        data = json.dumps(payload).encode() if payload is not None else None
        req = request.Request(ORIGIN + '/llu/' + path, data=data, headers=self.headers)
        try:
            with self.http.open(req, timeout=20) as res:
                body = res.read(2000001)
            if len(body) > 2000000:
                raise BridgeError(DATA_ERROR)
            msg = json.loads(body)
        except error.HTTPError as exc:
            exc.close()
            if exc.code in (401, 403):
                raise BridgeError(SESSION_ERROR) from None
            if exc.code == 429:
                raise BridgeError('Rate limited. Retry later.') from None
            raise BridgeError(NETWORK_ERROR) from None
        except OSError:
            raise BridgeError(NETWORK_ERROR) from None
        except (ValueError, RecursionError):
            raise BridgeError(DATA_ERROR) from None
        if not isinstance(msg, dict) or msg.get('status') != 0:
            raise BridgeError(SESSION_ERROR)
        return msg.get('data')

    def login(self, email, password):
        data = self.call('auth/login', {'email': email, 'password': password})
        if not isinstance(data, dict) or data.get('redirect'):
            raise BridgeError(SESSION_ERROR)
        ticket = (data.get('authTicket') or {}).get('token')
        user = (data.get('user') or {}).get('id')
        if not isinstance(ticket, str) or not ticket or not isinstance(user, str) or not user:
            raise BridgeError(SESSION_ERROR)
        self.headers.update({'Authorization': 'Bearer ' + ticket,
                             'account-id': hashlib.sha256(user.encode()).hexdigest()})
        people = self.call('connections')
        if not isinstance(people, list) or len(people) != 1:
            raise BridgeError('Use a dedicated follower with exactly one accepted connection.')
        pid = people[0].get('patientId')
        if not isinstance(pid, str) or not re.fullmatch('[a-zA-Z0-9_-]{1,128}', pid):
            raise BridgeError(DATA_ERROR)
        self.patient = pid

    def read(self):
        graph = self.call('connections/' + self.patient + '/graph')
        return unpack(graph, self.patient, millis())


def unpack(graph, patient, now):
    if not isinstance(graph, dict):
        raise BridgeError(DATA_ERROR)
    connection = graph.get('connection')
    if not isinstance(connection, dict) or connection.get('patientId') != patient:
        raise BridgeError('Connection mismatch. No new readings saved.')
    history = graph.get('graphData') or []
    if not isinstance(history, list):
        raise BridgeError(DATA_ERROR)
    # Only use explicit mg/dL and UTC fields. Local Timestamp is DST-ambiguous.
    points = {}
    for item in [*history, connection.get('glucoseMeasurement')]:
        if not isinstance(item, dict):
            continue
        value = item.get('ValueInMgPerDl')
        if type(value) is not int or not 20 <= value <= 600:
            continue
        stamp = item.get('FactoryTimestamp')
        if not isinstance(stamp, str):
            continue
        try:
            when = datetime.strptime(stamp, '%m/%d/%Y %I:%M:%S %p').replace(tzinfo=timezone.utc)
        except ValueError:
            try:
                when = datetime.fromisoformat(stamp.replace('Z', '+00:00'))
                if when.tzinfo is None:
                    continue
            except ValueError:
                continue
        at = int(when.timestamp() * 1000)
        if now - 7 * DAY <= at <= now:
            if at in points and points[at] != value:
                raise BridgeError('Conflicting values for one timestamp. Verify in Libre.')
            points[at] = value
    if not points:
        raise BridgeError(DATA_ERROR)
    return points


class Archive:
    def __init__(self, path, patient):
        self.lock = threading.Lock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.status = 'Waiting for first sync'
        self.last = 0
        self.db.execute('CREATE TABLE IF NOT EXISTS owner (id TEXT PRIMARY KEY)')
        self.db.execute('CREATE TABLE IF NOT EXISTS samples (t INTEGER PRIMARY KEY, v INTEGER NOT NULL)')
        self.owner = hashlib.sha256(('ia-local-v1:' + patient).encode()).hexdigest()
        with self.db:
            self.db.execute('INSERT INTO owner SELECT ? WHERE NOT EXISTS (SELECT 1 FROM owner)', (self.owner,))
            mismatch = self.db.execute('SELECT id FROM owner').fetchall() != [(self.owner,)]
            if not mismatch:
                self.db.execute('DELETE FROM samples WHERE t<?', (millis()-7*DAY,))
        if mismatch:
            self.db.close()
            raise BridgeError('Different connection from the existing archive. Refusing to combine people.')

    def save(self, points, now):
        with self.lock, self.db:
            self.db.execute('DELETE FROM samples WHERE t<?', (now - 7 * DAY,))
            for t, value in points.items():
                old = self.db.execute('SELECT v FROM samples WHERE t=?', (t,)).fetchone()
                if old and old[0] != value:
                    raise BridgeError('Existing reading conflicts with upstream. Check Libre.')
                self.db.execute('INSERT OR IGNORE INTO samples VALUES (?,?)', (t, value))
            self.last = now
            self.status = 'Connected'

    def read(self, count):
        now = millis()
        with self.lock:
            rows = self.db.execute('SELECT t,v FROM samples WHERE t BETWEEN ? AND ? ORDER BY t DESC LIMIT ?',
                                   (now - 7 * DAY, now, count)).fetchall()
            return ([{'type': 'sgv', 'units': 'mg/dL', 'date': t, 'sgv': v} for t, v in rows],
                    self.status, self.last)


def worker(source, archive, stop):
    delay = 300
    while not stop.is_set():
        try:
            archive.save(source.read(), millis())
            delay = 300
        except Exception as exc:
            message = str(exc) if isinstance(exc, BridgeError) else 'Sync error. Verify storage and service.'
            with archive.lock:
                archive.status = message
            print(message, flush=True)
            if message == SESSION_ERROR:
                break
            delay = min(3600, 2 * delay)
        stop.wait(delay)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, body=b'', content='text/plain', headers=None):
        self.send_response(status)
        self.send_header('Content-Type', content + '; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        self.send_header('Content-Security-Policy', "default-src 'none'; connect-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        for k, v in (headers or {}).items():
            self.send_header(k, str(v))
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        s = self.server
        host = '127.0.0.1:' + str(s.server_port)
        if self.headers.get_all('Host') != [host] or self.headers.get('Origin', 'http://' + host) != 'http://' + host:
            return self.reply(403)
        if self.headers.get('Sec-Fetch-Site', '') not in ('', 'none', 'same-origin'):
            return self.reply(403)
        if self.path == '/':
            return self.reply(200, s.page, 'text/html')
        if not self.path.startswith('/api/v1/entries/sgv.json?'):
            return self.reply(404)
        if not secrets.compare_digest(self.headers.get('Authorization', '').encode(), ('Bearer '+s.secret).encode()):
            return self.reply(401)
        match = re.fullmatch(r'/api/v1/entries/sgv.json\?count=([1-9][0-9]{0,3})', self.path)
        if not match:
            return self.reply(400)
        rows, status, last = s.archive.read(min(int(match[1]), 2000))
        return self.reply(200, json.dumps(rows).encode(), 'application/json',
                          {'X-Bridge-State': status, 'X-Bridge-Checked': last,
                           'X-Bridge-Mode': s.mode, 'X-Bridge-Owner': s.archive.owner})


def server(archive, mode, port):
    page = PAGE.read_bytes()
    if b'phoneBridge' not in page:
        raise BridgeError('Use the bundled v14.1 HTML.')
    s = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    s.archive, s.page, s.mode = archive, page, mode
    s.secret = secrets.token_urlsafe(32)
    return s


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--demo', action='store_true', help='Synthetic feed on a different port. No cloud connection.')
    parser.add_argument('--version-header', default='4.16.0', help='LibreLinkUp protocol version')
    args = parser.parse_args()
    os.umask(0o077)
    locale.setlocale(locale.LC_TIME, "C")
    stop = threading.Event()
    if args.demo:
        archive = Archive(':memory:', DEMO)
        now = millis()
        archive.save({now-i*300000: int(142+28*math.sin(i/10)) for i in range(144)}, now)
        mode, port = DEMO, 17842
    else:
        if not sys.stdin.isatty() or not re.fullmatch(r'\d+\.\d+\.\d+', args.version_header):
            raise BridgeError('Use an interactive terminal and valid version.')
        print('US LibreLinkUp follower only. Verify your own single connection in LibreLinkUp first.')
        source = Follower(args.version_header)
        source.login(input('Follower email: ').strip(), getpass.getpass('Follower password (hidden): '))
        folder = Path.home()/'.insulinabaccus'
        folder.mkdir(mode=0o700, exist_ok=True)
        archive = Archive(folder/'history.sqlite', source.patient)
        mode, port = LIVE, 17841
    with server(archive, mode, port) as http:
        if not args.demo:
            threading.Thread(target=worker, args=(source, archive, stop), daemon=True).start()
        print('Open this private link on this phone only. Keep Termux running. Ctrl+C stops the bridge.')
        print(f'http://127.0.0.1:{port}/#ia-{mode}-{http.secret}', flush=True)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            stop.set()


if __name__ == '__main__':
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        pass
    except BridgeError as exc:
        sys.exit(str(exc))
    except Exception:
        sys.exit('Could not start. Check account, storage, matching HTML and whether the port is busy.')
