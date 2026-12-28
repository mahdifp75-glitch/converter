import os, json, hashlib, subprocess, tempfile, threading, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

T = os.environ.get('BOT_TOKEN', '')
KEY = hashlib.sha256(T.encode()).hexdigest()
lock = threading.Lock()

def tg(method, fields, file=None):
    cmd = ['curl', '-s', '-m', '60', f'https://api.telegram.org/bot{T}/{method}']
    for k, v in fields.items():
        cmd += ['--form-string', f'{k}={v}']
    if file:
        cmd += ['-F', f'f=@{file};type=video/webm']
    return json.loads(subprocess.check_output(cmd))

def convert(src, out):
    for rate in ('500k', '250k', '120k'):
        subprocess.run(['ffmpeg', '-y', '-i', src, '-t', '2.9', '-an',
            '-vf', 'fps=30,scale=512:512:force_original_aspect_ratio=decrease:force_divisible_by=2',
            '-c:v', 'libvpx-vp9', '-b:v', rate, '-maxrate', rate, '-bufsize', rate,
            '-pix_fmt', 'yuv420p', '-deadline', 'realtime', '-cpu-used', '6', out],
            check=True, capture_output=True, timeout=600)
        if os.path.getsize(out) <= 256 * 1024:
            return
    raise Exception('فایل خیلی سنگین است')

def job(d):
    uid = d['uid']
    with lock:
        try:
            path = tg('getFile', {'file_id': d['file_id']})['result']['file_path']
            with tempfile.TemporaryDirectory() as tmp:
                src, out = tmp + '/in', tmp + '/s.webm'
                urllib.request.urlretrieve(f'https://api.telegram.org/file/bot{T}/{path}', src)
                convert(src, out)
                st = {'sticker': 'attach://f', 'format': 'video', 'emoji_list': ['⭐']}
                add = lambda: tg('addStickerToSet', {'user_id': uid, 'name': d['name'], 'sticker': json.dumps(st)}, out)
                r = add()
                if not r['ok']:
                    r = tg('createNewStickerSet', {'user_id': uid, 'name': d['name'], 'title': d['title'], 'stickers': json.dumps([st])}, out)
                msg = 'استیکر متحرک اضافه شد ✅\n' + d['link'] if r['ok'] else 'خطا: ' + r['description']
        except Exception as e:
            msg = 'تبدیل انجام نشد. یک ویدئوی کوتاه‌تر و کم‌حجم‌تر امتحان کن.'
            print(type(e).__name__)
        b = lambda t, d: {'text': t, 'callback_data': d}
        menu = {'inline_keyboard': [[b('✅ اتمام', 'f'), b('📦 پک‌های من', 'l'), b('🗑 حذف پک', 'dl')]]}
        tg('sendMessage', {'chat_id': uid, 'text': msg, 'reply_markup': json.dumps(menu)})

class H(BaseHTTPRequestHandler):
    def reply(self, code):
        self.send_response(code)
        self.end_headers()
        self.wfile.write(b'ok')
    def do_GET(self):
        self.reply(200)
    def do_POST(self):
        if not T or self.headers.get('x-key') != KEY:
            return self.reply(403)
        d = json.loads(self.rfile.read(int(self.headers['content-length'])))
        threading.Thread(target=job, args=(d,)).start()
        self.reply(200)

ThreadingHTTPServer(('0.0.0.0', int(os.environ.get('PORT', 10000))), H).serve_forever()
