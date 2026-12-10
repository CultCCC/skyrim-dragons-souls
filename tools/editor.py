# -*- coding: utf-8 -*-
"""Local editor for the SDS site and patch notes.

  python tools/editor.py      -> opens http://127.0.0.1:8813/ in the browser

Only listens on 127.0.0.1. Every save keeps a copy of the old file in backups/.
"""
import datetime, json, os, re, shutil, subprocess, sys, threading, webbrowser
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, unquote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build  # noqa: E402

ROOT = build.ROOT
SITE_SRC = os.path.join(ROOT, 'index.html')
MEDIA = build.MEDIA_SRC
SITE_MEDIA = os.path.join(ROOT, 'media')
BACKUPS = os.path.join(ROOT, 'backups')
PORT = 8813
EDITOR_DIR = os.path.join(ROOT, 'tools', 'editor')

TYPES = {'.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
         '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.gif': 'image/gif',
         '.svg': 'image/svg+xml', '.webm': 'video/webm', '.mp4': 'video/mp4', '.ico': 'image/x-icon'}
MEDIA_EXT = ('.webp', '.png', '.jpg', '.jpeg', '.gif', '.webm', '.mp4')
SITE_START = '<header class="top">'
SITE_END = '\n<script>'


def backup(path):
    if not os.path.isfile(path):
        return
    os.makedirs(BACKUPS, exist_ok=True)
    stamp = datetime.datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
    base, ext = os.path.splitext(os.path.basename(path))
    shutil.copy2(path, os.path.join(BACKUPS, f'{base}_{stamp}{ext}'))
    # keep the last 40 backups
    files = sorted(os.listdir(BACKUPS))
    for f in files[:-40]:
        try:
            os.remove(os.path.join(BACKUPS, f))
        except OSError:
            pass


def split_site():
    s = open(SITE_SRC, encoding='utf-8').read()
    a = s.index(SITE_START)
    b = s.rindex(SITE_END)
    return s[:a], s[a:b], s[b:]


def safe_name(name):
    name = os.path.basename(unquote(name)).strip()
    stem, ext = os.path.splitext(name)
    stem = re.sub(r'[^\w\-]+', '_', stem, flags=re.U).strip('_') or 'media'
    return stem, ext.lower()


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype='text/plain; charset=utf-8'):
        if isinstance(body, str):
            body = body.encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def file(self, path):
        if not os.path.isfile(path):
            return self.send(404, 'not found')
        ext = os.path.splitext(path)[1].lower()
        self.send(200, open(path, 'rb').read(), TYPES.get(ext, 'application/octet-stream'))

    def body(self):
        n = int(self.headers.get('Content-Length') or 0)
        return self.rfile.read(n)

    def same_origin(self):
        o = self.headers.get('Origin')
        return o in (None, f'http://127.0.0.1:{PORT}', f'http://localhost:{PORT}')

    # ---------- GET ----------
    def do_GET(self):
        u = urlparse(self.path)
        p = unquote(u.path)
        if p in ('/', '/index.html'):
            return self.file(os.path.join(EDITOR_DIR, 'hub.html'))
        if p == '/pn':
            return self.file(os.path.join(EDITOR_DIR, 'patchnotes.html'))
        if p == '/site':
            head, region, tail = split_site()
            ed = open(os.path.join(EDITOR_DIR, 'site_edit.html'), encoding='utf-8').read()
            page = ('<!doctype html><html lang="ru"><head><meta charset="utf-8">'
                    '<meta name="viewport" content="width=device-width,initial-scale=1">'
                    '<style>body{margin:0}img{max-width:100%}[hidden]{display:none!important}</style>'
                    + head + '</head><body>\n<!--EDIT-START-->' + region + '<!--EDIT-END-->' + tail + ed + '</body></html>')
            return self.send(200, page, TYPES['.html'])
        if p == '/editor.js' or p == '/editor.css':
            return self.file(os.path.join(EDITOR_DIR, p[1:]))
        if p == '/logo.webp':
            return self.file(os.path.join(ROOT, 'logo.webp'))
        if p.startswith('/pn-base/media/') or p.startswith('/media/'):
            folder = MEDIA if p.startswith('/pn-base/') else SITE_MEDIA
            rel = p.split('/media/', 1)[1]
            full = os.path.normpath(os.path.join(folder, rel))
            if not full.startswith(os.path.normpath(folder) + os.sep):
                return self.send(403, 'forbidden')
            return self.file(full)
        if p == '/api/md':
            return self.send(200, open(build.CHANGELOG_MD, encoding='utf-8').read())
        if p == '/api/media':
            files = []
            if os.path.isdir(MEDIA):
                for f in sorted(os.listdir(MEDIA)):
                    if f.lower().endswith(MEDIA_EXT):
                        files.append({'name': f, 'size': os.path.getsize(os.path.join(MEDIA, f))})
            return self.send(200, json.dumps(files), 'application/json')
        return self.send(404, 'not found')

    # ---------- POST ----------
    def do_POST(self):
        if not self.same_origin():
            return self.send(403, 'forbidden')
        u = urlparse(self.path)
        p = u.path
        try:
            if p == '/api/render':
                md = self.body().decode('utf-8')
                page, ver, toc, missing = build.patchnotes_page(md)
                page = page.replace('<head>', '<head><base href="/pn-base/">', 1)
                return self.send(200, page, TYPES['.html'])
            if p == '/api/md':
                md = self.body().decode('utf-8')
                backup(build.CHANGELOG_MD)
                with open(build.CHANGELOG_MD, 'w', encoding='utf-8', newline='\n') as f:
                    f.write(md)
                return self.send(200, 'ok')
            if p == '/api/site':
                region = self.body().decode('utf-8')
                if SITE_START not in region[:200]:
                    return self.send(400, 'unexpected page content, not saved')
                head, _, tail = split_site()
                backup(SITE_SRC)
                with open(SITE_SRC, 'w', encoding='utf-8', newline='\n') as f:
                    f.write(head + region + tail)
                return self.send(200, 'ok')
            if p == '/api/upload':
                q = parse_qs(u.query)
                stem, ext = safe_name(q.get('name', ['file'])[0])
                if ext not in MEDIA_EXT:
                    return self.send(400, 'Можно: ' + ', '.join(MEDIA_EXT))
                data = self.body()
                if len(data) > 95 * 1024 * 1024:
                    return self.send(400, 'Файл больше 95 МБ: GitHub его не примет')
                folder = SITE_MEDIA if q.get('target', [''])[0] == 'site' else MEDIA
                os.makedirs(folder, exist_ok=True)
                name, n = stem + ext, 2
                while os.path.exists(os.path.join(folder, name)):
                    name = f'{stem}_{n}{ext}'; n += 1
                with open(os.path.join(folder, name), 'wb') as f:
                    f.write(data)
                return self.send(200, json.dumps({'name': name, 'path': 'media/' + name, 'size': len(data)}), 'application/json')
            if p == '/api/publish':
                opts = json.loads(self.body() or b'{}')
                cmd = ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                       os.path.join(ROOT, 'tools', 'publish.ps1')]
                if opts.get('patchnotes'):
                    cmd.append('-Patchnotes')
                r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=600)
                out = (r.stdout or '') + (r.stderr or '')
                return self.send(200 if r.returncode == 0 else 500, out.strip() or 'done')
        except Exception as e:  # report to the page instead of a silent failure
            return self.send(500, f'{type(e).__name__}: {e}')
        return self.send(404, 'not found')


def main():
    srv = ThreadingHTTPServer(('127.0.0.1', PORT), H)
    url = f'http://127.0.0.1:{PORT}/'
    print('SDS editor:', url, '(close this window to stop)')
    if '--no-browser' not in sys.argv:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
