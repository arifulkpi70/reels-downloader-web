import glob
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import urllib.parse

import requests as http_requests
from flask import Flask, Response, jsonify, render_template_string, request, send_from_directory
import yt_dlp

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
COUNTER_FILE = os.path.join(BASE_DIR, "counter.json")
_lock = threading.Lock()

app = Flask(__name__)


# The download counter lives in a permanent external counter store
# (Abacus) because Render's free filesystem is wiped on every deploy,
# which kept resetting the local counter file to zero. The local file
# remains only as a fallback cache if the store is unreachable.
_COUNTER_API = "https://abacus.jasoncameron.dev"
_COUNTER_NS = "akash-reels-downloader"
_COUNTER_KEY = "downloads"


def _counter_remote(action):
    r = http_requests.get(
        f"{_COUNTER_API}/{action}/{_COUNTER_NS}/{_COUNTER_KEY}", timeout=4
    )
    r.raise_for_status()
    return int(r.json().get("value", 0))


def _read_local_counter():
    try:
        with open(COUNTER_FILE, "r", encoding="utf-8") as f:
            return int(json.load(f).get("count", 0))
    except Exception:
        return 0


def _save_local_counter(count):
    try:
        with open(COUNTER_FILE, "w", encoding="utf-8") as f:
            json.dump({"count": count}, f)
    except Exception:
        pass


def read_counter():
    try:
        count = _counter_remote("get")
        _save_local_counter(count)
        return count
    except Exception:
        return _read_local_counter()


def bump_counter():
    with _lock:
        try:
            count = _counter_remote("hit")
            _save_local_counter(count)
            return count
        except Exception:
            count = _read_local_counter() + 1
            _save_local_counter(count)
            return count


def bn(num):
    """Convert a number to Bengali numerals with thousand separators."""
    s = f"{int(num):,}"
    return s.translate(str.maketrans("0123456789,", "০১২৩৪৫৬৭৮৯,"))


PAGE = """<!DOCTYPE html>
<html lang="bn">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>রিলস ডাউনলোডার — মোঃ আরিফুল ইসলাম আকাশ</title>
<link rel="icon" type="image/svg+xml" href="/static/logo.svg">
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+Bengali:wght@400;600;800&display=swap" rel="stylesheet">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: 'Noto Sans Bengali', sans-serif; background: #f2f4fb; color: #1c2333; }
  header { background: linear-gradient(135deg, #2563eb, #7c3aed); color: #fff; padding: 28px 16px 22px; text-align: center; }
  header h1 { font-size: 28px; font-weight: 800; }
  .logo { width: 46px; height: 46px; border-radius: 11px; vertical-align: -11px; margin-right: 8px; box-shadow: 0 2px 8px rgba(0,0,0,.25); }
  header p { opacity: .92; margin-top: 6px; font-size: 15px; }
  .counter { display: inline-block; margin-top: 14px; background: rgba(255,255,255,.18); border: 1px solid rgba(255,255,255,.35);
             padding: 8px 18px; border-radius: 999px; font-weight: 600; font-size: 15px; }
  .wrap { max-width: 1020px; margin: 0 auto; padding: 18px 14px 34px; display: grid; grid-template-columns: 1fr; gap: 16px; }
  @media (min-width: 860px) { .wrap { grid-template-columns: 1.5fr 1fr; align-items: start; } }
  .card { background: #fff; border-radius: 16px; padding: 20px; box-shadow: 0 4px 18px rgba(30,41,82,.08); }
  .row { display: flex; gap: 8px; }
  input[type=text] { flex: 1; min-width: 0; padding: 13px 14px; border: 2px solid #dbe1f2; border-radius: 12px; font-size: 16px; font-family: inherit; }
  button { border: 0; border-radius: 12px; padding: 13px 18px; font-size: 16px; font-weight: 700; cursor: pointer; font-family: inherit; }
  .paste { background: #eef2ff; color: #3730a3; }
  .clear { background: #fee2e2; color: #991b1b; }
  #clearBtn { display: none; }
  #clearBtn.show { display: block; }
  .go { width: 100%; margin-top: 12px; background: linear-gradient(135deg, #2563eb, #7c3aed); color: #fff; font-size: 18px; }
  .go:disabled { opacity: .55; }
  .hint { margin-top: 10px; font-size: 13.5px; color: #5b6478; text-align: center; }
  #status { margin-top: 14px; font-size: 15px; text-align: center; min-height: 22px; }
  #result { margin-top: 8px; }
  #result img.thumb { width: 100%; border-radius: 12px; }
  #result select { width: 100%; margin-top: 12px; padding: 13px 14px; border: 2px solid #dbe1f2; border-radius: 12px; font-size: 16px; font-family: inherit; background: #fff; }
  #result h3 { margin: 12px 0 4px; font-size: 17px; }
  .badge { display: inline-block; background: #e7f8ee; color: #137a3f; font-size: 13px; font-weight: 700; padding: 4px 10px; border-radius: 999px; margin-bottom: 10px; }
  a.dl { display: block; text-decoration: none; text-align: center; background: #16a34a; color: #fff; font-weight: 700;
         padding: 12px; border-radius: 12px; margin-top: 8px; font-size: 16px; }
  a.dl.alt { background: #0ea5e9; }
  .creator { text-align: center; }
  .creator img { width: 150px; height: 150px; object-fit: cover; border-radius: 50%; border: 4px solid #7c3aed; }
  .creator h2 { margin-top: 12px; font-size: 20px; }
  .creator p { color: #5b6478; margin-top: 4px; font-size: 15px; }
  .credit { margin-top: 12px; font-weight: 700; color: #3730a3; }
  footer { text-align: center; color: #8a93a8; font-size: 13px; padding: 0 12px 26px; }
</style>
</head>
<body>
<header>
  <h1><img class="logo" src="/static/logo.svg" alt="রিলস ডাউনলোডার লোগো">রিলস ডাউনলোডার</h1>
  <p>Facebook · Instagram · YouTube · TikTok — লিংক বসালেই ওয়াটারমার্ক ছাড়া ডাউনলোড</p>
  <div class="counter">মোট ডাউনলোড: <span id="count">{{ count_bn }}</span>টি ভিডিও ডাউনলোড হয়েছে</div>
</header>
<div class="wrap">
  <div class="card">
    <div class="row">
      <input type="text" id="url" placeholder="এখানে ভিডিওর লিংক বসাও...">
      <button class="paste" id="pasteBtn">পেস্ট</button>
      <button class="clear" id="clearBtn">মুছো</button>
    </div>
    <button class="go" id="goBtn">⬇️ ডাউনলোড অপশন দেখো</button>
    <div class="hint">ভিডিওটি পাবলিক হতে হবে। ডাউনলোড হবে ওয়াটারমার্ক ছাড়া আসল ফাইল।</div>
    <div id="status"></div>
    <div id="result"></div>
  </div>
  <div class="card creator">
    <h2>মোঃ আরিফুল ইসলাম আকাশ</h2>
    <p>Diploma in Mechanical Technology — Diploma Engineer</p>
    <p>কুষ্টিয়া, বাংলাদেশ</p>
    <div class="credit">ওয়েবসাইটটি তৈরি করেছেন মোঃ আরিফুল ইসলাম আকাশ</div>
  </div>
</div>
<footer>রিলস ডাউনলোডার — সবার জন্য উন্মুক্ত<br>ওয়েবসাইটটি তৈরি করেছেন মোঃ আরিফুল ইসলাম আকাশ</footer>
<script>
const bn = n => Number(n).toLocaleString('en-IN').replace(/[0-9]/g, d => '০১২৩৪৫৬৭৮৯'[d]);
const statusEl = document.getElementById('status');
const resultEl = document.getElementById('result');
const urlInp = document.getElementById('url');
const clearBtnEl = document.getElementById('clearBtn');
function syncClearBtn() { clearBtnEl.classList.toggle('show', urlInp.value.length > 0); }
urlInp.addEventListener('input', syncClearBtn);
document.getElementById('pasteBtn').onclick = async () => {
  try { urlInp.value = await navigator.clipboard.readText(); } catch(e) {}
  syncClearBtn();
};
clearBtnEl.onclick = () => {
  urlInp.value = '';
  resultEl.innerHTML = '';
  statusEl.textContent = '';
  syncClearBtn();
  urlInp.focus();
};
syncClearBtn();
document.getElementById('goBtn').onclick = async () => {
  const url = document.getElementById('url').value.trim();
  if (!url) { statusEl.textContent = 'আগে লিংক বসাও।'; return; }
  const btn = document.getElementById('goBtn');
  btn.disabled = true; resultEl.innerHTML = '';
  statusEl.textContent = 'ভিডিও খোঁজা হচ্ছে... একটু অপেক্ষা করো।';
  try {
    const r = await fetch('/api/resolve', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({url}) });
    const data = await r.json();
    if (!data.ok) { statusEl.textContent = 'দুঃখিত, ভিডিওটা পাওয়া যায়নি। লিংকটা ঠিক আছে তো? ভিডিওটা পাবলিক কিনা দেখো।'; btn.disabled = false; return; }
    statusEl.textContent = '';
    window._opts = data.options;
    window._pageUrl = url;
    let html = '';
    if (data.thumbnail) html += '<img class="thumb" src="' + data.thumbnail + '">';
    html += '<select id="qsel">' + data.options.map((o, i) => '<option value="' + i + '">' + o.label + '</option>').join('') + '</select>';
    html += '<button class="go" id="dlBtn">⬇️ ডাউনলোড</button>';
    resultEl.innerHTML = html;
    document.getElementById('dlBtn').onclick = () => {
      const o = window._opts[document.getElementById('qsel').value];
      const name = o.audio ? 'reels-audio.mp3' : 'reels-video.mp4';
      const a = document.createElement('a');
      if (o.fid && (window._pageUrl || '').includes('tiktok')) {
        // TikTok's CDN blocks direct fetching, so the server downloads
        // this one with yt-dlp itself and then hands over the file.
        a.href = '/api/tt-download?page=' + encodeURIComponent(window._pageUrl) + '&fid=' + encodeURIComponent(o.fid) + '&name=' + name;
      } else {
        a.href = '/api/download?url=' + encodeURIComponent(o.url) + '&name=' + name + '&h=' + encodeURIComponent(JSON.stringify(o.headers || {}));
      }
      a.download = name;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(refreshCount, 2000);
    };
  } catch(e) { statusEl.textContent = 'সমস্যা হয়েছে, আবার চেষ্টা করো।'; }
  btn.disabled = false;
};
async function refreshCount() {
  try {
    const r = await fetch('/api/count');
    const d = await r.json();
    document.getElementById('count').textContent = bn(d.count);
  } catch(e) {}
}
</script>
</body>
</html>
"""


@app.route("/")
def home():
    return render_template_string(PAGE, count_bn=bn(read_counter()))


@app.route("/static/<path:name>")
def static_files(name):
    return send_from_directory(os.path.join(BASE_DIR, "static"), name)


def pick_options(info):
    formats = info.get("formats") or []
    videos = []
    audios = []
    for f in formats:
        url = f.get("url")
        if not url:
            continue
        fid = (f.get("format_id") or "").lower()
        raw_v = f.get("vcodec")
        raw_a = f.get("acodec")
        # Skip watermarked variants when the id/url hints at a watermark.
        wm = "wmplay" in fid or "watermark" in url.lower()
        # Facebook's hd/sd formats carry no codec metadata but are full
        # muxed mp4 files (video + sound together).
        muxed_unknown = raw_v is None and raw_a is None and (f.get("ext") == "mp4")
        if (raw_v and raw_v != "none" and raw_a and raw_a != "none") or muxed_unknown:
            height = f.get("height") or (720 if fid == "hd" else 360 if fid == "sd" else 0)
            videos.append((height, wm, f))
        elif (not raw_v or raw_v == "none") and raw_a and raw_a != "none":
            audios.append((f.get("abr") or 0, wm, f))
    # Prefer non-watermarked, then highest quality.
    videos.sort(key=lambda t: (t[1], -t[0]))
    audios.sort(key=lambda t: (t[1], -t[0]))

    options = []
    seen_heights = set()
    for height, wm, f in videos:
        if height in seen_heights and height != 0:
            continue
        seen_heights.add(height)
        fid = (f.get("format_id") or "").lower()
        if fid == "hd":
            label = "HD কোয়ালিটি"
        elif fid == "sd":
            label = "SD কোয়ালিটি"
        elif height:
            label = f"{bn(height)}p কোয়ালিটি"
        else:
            label = "ভিডিও কোয়ালিটি"
        options.append({"label": label, "url": f["url"], "audio": False,
                        "fid": f.get("format_id") or "",
                        "headers": f.get("http_headers") or {}})
        if len(options) >= 3:
            break
    if not options and info.get("url"):
        options.append({"label": "ভিডিও কোয়ালিটি",
                        "url": info["url"], "audio": False,
                        "fid": info.get("format_id") or "",
                        "headers": info.get("http_headers") or {}})
    if audios:
        options.append({"label": "শুধু অডিও (MP3)",
                        "url": audios[0][2]["url"], "audio": True,
                        "fid": audios[0][2].get("format_id") or "",
                        "headers": audios[0][2].get("http_headers") or {}})
    return options


@app.route("/api/resolve", methods=["POST"])
def resolve():
    data = request.get_json(silent=True) or {}
    url = (data.get("url") or "").strip()
    if not url:
        return jsonify({"ok": False, "error": "no_url"})
    try:
        ydl_opts = {"quiet": True, "no_warnings": True, "noplaylist": True}
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
        options = pick_options(info)
        if not options:
            return jsonify({"ok": False, "error": "no_formats"})
        return jsonify({
            "ok": True,
            "title": info.get("title") or "",
            "thumbnail": info.get("thumbnail") or "",
            "options": options,
        })
    except Exception:
        return jsonify({"ok": False, "error": "resolve_failed"})


@app.route("/api/download")
def api_download():
    """Stream the file through this server with an attachment header,
    so one click downloads it directly instead of playing it."""
    url = request.args.get("url", "")
    name = request.args.get("name", "reels-video.mp4")
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name) or "reels-video.mp4"
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower()
    allowed = ("fbcdn.net", "cdninstagram.com", "googlevideo.com",
               "tiktokcdn.com", "tiktokcdn-us.com", "muscdn.com",
               ".tiktok.com", "tiktokv.com", "tiktokcdn-eu.com",
               "snapcdn.app", "akamaized.net")
    if parsed.scheme != "https" or not any(host.endswith(a) for a in allowed):
        return jsonify({"ok": False, "error": "bad_url"}), 400
    # TikTok's CDN rejects the file unless the fetch carries the same
    # headers yt-dlp used when resolving (its User-Agent + Referer), so
    # the page passes those headers along with the download link.
    fetch_headers = {"User-Agent": "Mozilla/5.0 (Linux; Android 13) "
                                   "AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36"}
    try:
        extra = json.loads(request.args.get("h") or "{}")
        if isinstance(extra, dict):
            for k, v in extra.items():
                if isinstance(k, str) and isinstance(v, str):
                    fetch_headers[k] = v
    except Exception:
        pass
    try:
        r = http_requests.get(url, headers=fetch_headers,
                              stream=True, timeout=30)
        r.raise_for_status()
    except Exception:
        return jsonify({"ok": False, "error": "fetch_failed"}), 502
    bump_counter()

    def gen():
        try:
            for chunk in r.iter_content(chunk_size=65536):
                if chunk:
                    yield chunk
        finally:
            r.close()

    resp = Response(gen(), content_type=r.headers.get(
        "Content-Type", "application/octet-stream"))
    resp.headers["Content-Disposition"] = f'attachment; filename="{name}"'
    if r.headers.get("Content-Length"):
        resp.headers["Content-Length"] = r.headers["Content-Length"]
    return resp


@app.route("/api/tt-download")
def tt_download():
    """TikTok only: TikTok's CDN (Akamai) refuses a plain proxied fetch
    of the resolved file URL, so download it here with yt-dlp itself
    (browser impersonation + the extractor's own session) and then
    serve the finished file as an attachment."""
    page = (request.args.get("page") or "").strip()
    fid = (request.args.get("fid") or "").strip()
    name = request.args.get("name", "reels-video.mp4")
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name) or "reels-video.mp4"
    host = (urllib.parse.urlparse(page).hostname or "").lower()
    if not (host == "tiktok.com" or host.endswith(".tiktok.com")):
        return jsonify({"ok": False, "error": "bad_page"}), 400
    if not re.fullmatch(r"[A-Za-z0-9_+\-.]+", fid or ""):
        fid = "best"
    tmpdir = tempfile.mkdtemp(prefix="ttdl-")
    outtmpl = os.path.join(tmpdir, "video.%(ext)s")
    base_cmd = [sys.executable, "-m", "yt_dlp", "--no-playlist",
                "--no-warnings", "-f", fid + "/best", "-o", outtmpl]
    try:
        proc = subprocess.run(base_cmd + ["--impersonate", "chrome", page],
                              capture_output=True, timeout=240)
        files = [p for p in glob.glob(os.path.join(tmpdir, "video.*"))
                 if not p.endswith(".part")]
        if proc.returncode != 0 or not files:
            proc = subprocess.run(base_cmd + [page],
                                  capture_output=True, timeout=240)
            files = [p for p in glob.glob(os.path.join(tmpdir, "video.*"))
                     if not p.endswith(".part")]
        if not files:
            return jsonify({"ok": False, "error": "tt_failed"}), 502
    except Exception:
        return jsonify({"ok": False, "error": "tt_failed"}), 502
    path = max(files, key=os.path.getsize)
    bump_counter()

    def gen():
        try:
            with open(path, "rb") as fh:
                while True:
                    chunk = fh.read(65536)
                    if not chunk:
                        break
                    yield chunk
        finally:
            try:
                os.remove(path)
                os.rmdir(tmpdir)
            except Exception:
                pass

    resp = Response(gen(), content_type="video/mp4")
    resp.headers["Content-Disposition"] = f'attachment; filename="{name}"'
    resp.headers["Content-Length"] = str(os.path.getsize(path))
    return resp


@app.route("/api/count", methods=["POST"])
def count_post():
    return jsonify({"count": bump_counter()})


@app.route("/api/count", methods=["GET"])
def count_get():
    return jsonify({"count": read_counter()})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")))
