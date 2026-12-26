# অ্যাপের ভেতরের ভিডিও পেজ: শুধু পড়ার ভিডিও, নিজের বাটন
import html, json, re, subprocess
from functools import lru_cache
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, quote, unquote, urlparse
from urllib.request import Request, urlopen

ADULT = re.compile(r"\b(porn\w*|xxx|xnxx|xvideos|xhamster|sexy?|nudes?|naked|hentai|onlyfans|brazzers|blue ?films?|chuda ?chudi|18\s*\+|hot (girl|video|scene)s?|item song|choti)(?!\w)"
                   r"|পর্ন|সেক্স|চটি|নগ্ন|যৌন ভিডিও|চোদাচুদি", re.I)
FUN = re.compile(r"\b(movies?|films?|cinema|web ?series|natok|drama|trailer|games?|gaming|gameplay|gamer|free ?fire|pubg|minecraft|gta|songs?|funny|prank|roast|vlogs?|shorts)\b"
                 r"|(?<![\u0980-\u09FF])(?:মুভি|সিনেমা|নাটক|গেম|গান|ফানি|প্র্যাঙ্ক|ভ্লগ)", re.I)
STUDY = re.compile(r"\b(course|tutorial|lecture|class|lesson|chapter|learn\w*|study|explained|exam|admission|hsc|ssc|bcs|ielts|"
                   r"python|java(script)?|programming|coding|html|css|sql|linux|algorithms?|data structures?|computer|ict|"
                   r"react\.?js|node\.?js|machine learning|deep learning|data science|artificial intelligence|web development|github|ubuntu|math\w*|algebra|geometry|calculus|physics|chemistry|biology|science|english|grammar|vocabulary|bangla|history|economics|accounting)\b"
                   r"|ক্লাস|অধ্যায়|টিউটোরিয়াল|কোর্স|লেকচার|গণিত|পদার্থ|রসায়ন|জীববিজ্ঞান|বিজ্ঞান|ব্যাকরণ|ইংরেজি|প্রোগ্রামিং|শিখ|ভর্তি পরীক্ষা|শিক্ষা|পড়াশোনা|c\+\+", re.I)
TEACHER = re.compile(r"\b(school|academy|education|institute|university)\b|স্কুল|একাডেমি", re.I)  # শুধু চ্যানেলের নামে

def blocked_word(text):
    if re.search(r"HSC|SSC|এইচএসসি|এসএসসি", text, re.I):
        text = text.replace("নাটক", "")  # বাংলা সিলেবাসের নাটক পড়ার ভিডিও
    m = ADULT.search(text) or FUN.search(text)
    return m.group(0) if m else ""

def blocked(text):
    return bool(blocked_word(text))

def is_study(title, channel=""):
    both = title + " " + channel
    return not blocked(both) and bool(STUDY.search(both) or TEACHER.search(channel))

def views(n):
    if not n.isdigit():
        return ""
    n = int(n)
    for size, unit, following in ((10**9, "B", None), (10**6, "M", "B"), (10**3, "K", "M")):
        if n >= size:
            x = n / size
            text = f"{x:.1f}".rstrip("0").rstrip(".") if x < 10 else f"{int(x)}"
            return f"{text}{unit} views"
    return f"{n} views"

def videos_from(url):
    fields = ("id", "duration", "view_count", "channel_id", "channel,uploader,playlist_channel", "title")
    try:
        out = subprocess.run(["yt-dlp", "--flat-playlist", "--playlist-end", "100", "--print",
                              "\t".join(f"%({f})s" for f in fields), "--", url],
                             capture_output=True, text=True, timeout=150).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    rows = []
    for line in out.splitlines():
        r = line.split("\t", 5)
        if len(r) == 6 and r[1].replace(".", "").isdigit() and float(r[1]) > 180:  # Shorts বাদ
            rows.append(r)
    return rows

@lru_cache(maxsize=500)
def info(v):
    url = quote(f"https://www.youtube.com/watch?v={v}", safe="")
    with urlopen(f"https://www.youtube.com/oembed?format=json&url={url}", timeout=15) as r:
        d = json.load(r)
    return d.get("title", ""), d.get("author_name", ""), channel_path(d.get("author_url", ""))

CHANNEL = r"@[^/?#\s\"<>]+|channel/UC[\w-]{22}"

def channel_path(url):
    m = re.match(f"/({CHANNEL})", unquote(urlparse(url).path))
    return m[1] if m else ""

@lru_cache(maxsize=200)
def fetch_channel(path):
    url = "https://www.youtube.com/" + quote(path, safe="@/")
    logo = title = ""
    try:
        req = Request(url, headers={"User-Agent": "Mozilla/5.0", "Cookie": "SOCS=CAI"})
        with urlopen(req, timeout=10) as r:
            page_html = r.read(3_000_000).decode("utf-8", "replace")
        def meta(name):
            m = re.search(f'<meta property="og:{name}" content="([^"]*)"', page_html)
            return html.unescape(m[1]) if m else ""
        logo, title = meta("image"), meta("title")
    except (OSError, ValueError):
        pass
    if not LOGO_URL.match(logo):
        logo, other = ytdlp_channel(url)
        title = title or other
    if not logo:
        raise OSError("no channel logo")  # ব্যর্থতা cache হবে না, পরে আবার চেষ্টা
    return logo, title

LOGO_URL = re.compile(r"https://yt3\.(ggpht|googleusercontent)\.com/")

def ytdlp_channel(url):
    try:
        data = json.loads(subprocess.run([YTDLP, "--flat-playlist", "--playlist-items", "0", "-J", "--", url],
                                         capture_output=True, text=True, timeout=40).stdout)
        thumbs = [t for t in data.get("thumbnails") or [] if LOGO_URL.match(t.get("url", ""))]
        best = [t for t in thumbs if str(t.get("id", "")).startswith("avatar")] \
            or [t for t in thumbs if t.get("width") and t.get("width") == t.get("height")]
        return (best[-1]["url"] if best else ""), data.get("channel") or ""
    except (OSError, ValueError, AttributeError, subprocess.TimeoutExpired):
        return "", ""

def channel_info(path):
    try:
        return fetch_channel(path) if path else ("", "")
    except (OSError, ValueError):
        return "", ""  # ব্যর্থ হলে cache হয় না

def logo_html(path, name):
    logo = channel_info(path)[0]
    return (f'<img src="{html.escape(logo)}" alt="">' if logo
            else f"<i>{html.escape(name[:1].upper() or '?')}</i>")

def channel_from(q):
    m = re.fullmatch(r"(?:https?://)?(?:www\.|m\.)?(?:youtube\.com/)?(@[\w.\-]+|channel/UC[\w-]{22})(?:/.*)?", q.strip())
    return m[1] if m else ""

def cards(rows, channel=""):
    out = []
    for i, sec, n, cid, name, title in rows:
        name = channel or ("" if name == "NA" else name)
        if not re.fullmatch(r"[\w-]{11}", i) or not is_study(title, name):
            continue
        link = (f'<a class="ch" href="/?c={cid}">{html.escape(name)}</a>'
                if re.fullmatch(r"UC[\w-]{22}", cid) and name else "")
        out.append(f'<div class="c"><a href="/?v={i}"><img src="https://i.ytimg.com/vi/{i}/mqdefault.jpg" loading="lazy" alt="">'
                   f'<b>{html.escape(title)}</b></a>{link}<small>{mins(sec)} · {views(n)}</small></div>')
    return f'<div class="g">{"".join(out)}</div>' if out else "<p>No study videos found. Try a subject name, such as “python course”.</p>"

STYLE = """<style>
body{margin:0;background:#0f141c;color:#fff;font-family:Inter,sans-serif;text-align:center}
a{color:#fff;text-decoration:none}
input,button,select{font:600 15px Inter,sans-serif;color:#fff;background:#181f2a;border:1px solid #2d3848;border-radius:9999px;padding:10px 16px}
button{cursor:pointer}button:hover{border-color:#4c8dff}:focus-visible{outline:2px solid #4c8dff}
form{margin:20px}form input{width:min(520px,60vw)}
.g{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:20px;max-width:1200px;margin:auto;padding:12px;text-align:left}
.c{display:flex;flex-direction:column;gap:8px;background:#181f2a;border:1px solid #232c3a;border-radius:12px;overflow:hidden;padding-bottom:12px}
.c:hover{border-color:#4c8dff}.c img{width:100%;aspect-ratio:16/9;object-fit:cover}.c b{display:block;padding:8px 12px 0}
.c small,.ch{padding:0 12px;color:#8b98ab;font-size:14px}.ch:hover{color:#4c8dff}
#box{position:relative;max-width:960px;aspect-ratio:16/9;margin:auto;background:#000;text-align:left;overflow:hidden;user-select:none}
#box.wide{max-width:calc((100vh - 20px)*16/9)}
#screen{position:absolute;inset:0;overflow:hidden}
#screen iframe{position:absolute;left:0;top:-80px;width:100%;height:calc(100% + 160px);border:0;pointer-events:none}
#box.subs #screen iframe{top:0;height:100%}
#screen{background:#000}
#box:fullscreen{max-width:none;aspect-ratio:auto}
#box:fullscreen #screen{inset:auto;top:50%;left:50%;transform:translate(-50%,-50%);width:min(100vw,177.78vh);aspect-ratio:16/9}
#shield{position:absolute;inset:0;pointer-events:none;cursor:default}#shield.cover{background:#000}
#top,#bottom,#big{transition:opacity .25s}
#box.idle .logo,#box.idle #top,#box.idle #bottom,#box.idle #big{opacity:0;pointer-events:none}#box.idle #shield{cursor:none}
#top{position:absolute;inset:0 0 auto;display:flex;gap:12px;align-items:center;padding:14px 20px 44px;background:linear-gradient(#000d,transparent);pointer-events:none}
.logo{display:block;flex:none;width:44px;height:44px;border-radius:50%;overflow:hidden;pointer-events:auto}
.logo img,.logo i{width:100%;height:100%;object-fit:cover}
.logo i{background:#0b84d8;display:grid;place-items:center;font-style:normal;font-weight:700}
.head{display:flex;gap:14px;justify-content:center;align-items:center}
#bottom{position:absolute;inset:auto 0 0;padding:44px 14px 10px;background:linear-gradient(transparent,#000e)}
.row{display:flex;gap:10px;align-items:center}.row span{font-size:13px;font-weight:700}.gap{flex:1}
#box input[type=range]{appearance:none;-webkit-appearance:none;height:6px;padding:0;border:0;cursor:pointer;background:linear-gradient(90deg,#ff5a3c var(--p,0%),#444 var(--p,0%))}
#box input[type=range]::-webkit-slider-thumb{-webkit-appearance:none;width:14px;height:14px;border-radius:50%;background:#ff5a3c}
#box input[type=range]::-moz-range-thumb{width:14px;height:14px;border:0;border-radius:50%;background:#ff5a3c}
#seek{flex:1}#vol{width:80px;--p:100%}
#box .b{position:relative;display:grid;place-items:center;width:38px;height:38px;padding:0;background:none;border:1px solid transparent;border-radius:8px}
#box .b[data-tip]:hover::after,#box .b[data-tip]:focus-visible::after{content:attr(data-tip);position:absolute;z-index:20;left:50%;bottom:calc(100% + 9px);transform:translateX(-50%);white-space:nowrap;padding:6px 9px;border-radius:6px;background:#080b10;color:#fff;border:1px solid #465164;font:500 12px Inter,sans-serif;box-shadow:0 3px 12px #0009;pointer-events:none}
#box .b[data-tip]:hover::before,#box .b[data-tip]:focus-visible::before{content:"";position:absolute;z-index:20;left:50%;bottom:calc(100% + 3px);transform:translateX(-50%);border:6px solid transparent;border-top-color:#465164;pointer-events:none}
#box .b:hover{background:#fff2}#box .boxed{border-color:#fff4;background:#0006}
#play{color:#d7ff3f}#box .b.active{color:#ff5a3c}
svg{width:24px;height:24px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
svg .f{fill:currentColor;stroke:none}svg text{fill:currentColor;stroke:none;font:700 7px sans-serif;text-anchor:middle}
.alt,.on .main{display:none}.on .alt{display:block}
#box #big{position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);width:56px;height:56px;border-radius:50%;background:#0007;border:0}
#menu{position:absolute;right:56px;bottom:56px;background:#181f2af2;border-radius:10px;padding:8px;display:flex;flex-direction:column;gap:4px}
#menu[hidden]{display:none}#menu button{padding:6px 18px;border:0}#menu button.active{background:#2f6fe4}
</style>"""

def icon(body, cls=""):
    return f'<svg class="{cls}" viewBox="0 0 24 24" aria-hidden="true">{body}</svg>'

def btn(i, name, body, cls=""):
    return f'<button class="b {cls}" id="{i}" data-tip="{html.escape(name, quote=True)}" aria-label="{html.escape(name, quote=True)}">{body}</button>'

PLAY = icon('<path class="f" d="M7 5v14l12-7z"/>', "main") + icon('<path class="f" d="M7 5h4v14H7zM14 5h4v14h-4z"/>', "alt")
SPEAKER = '<path class="f" d="M3 9v6h4l5 4V5L7 9z"/>'
SOUND = icon(SPEAKER + '<path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a8 8 0 0 1 0 11"/>', "main") + icon(SPEAKER + '<path d="M16 9l6 6M22 9l-6 6"/>', "alt")
BACK = icon('<path d="M12 5a8 8 0 1 1-8 8M14 2l-3 3 3 3"/><text x="12" y="15.5">10</text>')
FWD = icon('<path d="M12 5a8 8 0 1 0 8 8M10 2l3 3-3 3"/><text x="12" y="15.5">10</text>')
CC = icon('<rect x="2" y="5" width="20" height="14" rx="3"/><text x="12" y="14.5">CC</text>')
GEAR = icon('<circle cx="12" cy="12" r="4"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3M6 6l2 2M16 16l2 2M18 6l-2 2M8 16l-2 2"/>')
WIDE = icon('<rect x="8" y="4" width="12" height="12" rx="2"/><path d="M4 8v12h12"/>')
FULL = icon('<path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/>', "main") + icon('<path d="M9 4v5H4M20 9h-5V4M15 20v-5h5M4 15h5v5"/>', "alt")

PLAYER = f"""
<div id="box">
 <div id="screen"><iframe id="yt" allow="autoplay; encrypted-media" referrerpolicy="strict-origin-when-cross-origin"
   src="https://www.youtube.com/embed/VIDEO?enablejsapi=1&controls=0&disablekb=1&fs=1&rel=0&playsinline=1&origin=http%3A%2F%2F127.0.0.1%3A8765" allowfullscreen></iframe></div>
 <div id="shield" class="cover"></div>
 <div id="top">__LOGO__</div>
 {btn("big", "Play or pause", PLAY)}
 <div id="bottom">
  <div class="row"><span id="now">0:00</span><input id="seek" type="range" min="0" max="1000" value="0" aria-label="Seek"><span id="total">0:00</span></div>
  <div class="row">{btn("play", "Play or pause", PLAY)}{btn("back", "Back 10 seconds", BACK)}{btn("fwd", "Forward 10 seconds", FWD)}{btn("mute", "Mute", SOUND)}
   <input id="vol" type="range" min="0" max="100" value="100" aria-label="Volume"><span class="gap"></span>
   {btn("cc", "Captions", CC, "boxed")}{btn("gear", "Speed", GEAR, "boxed")}{btn("wide", "Wide view", WIDE, "boxed")}{btn("full", "Full screen", FULL, "boxed")}</div>
 </div>
 <div id="menu" hidden></div>
</div>
""" + """<script>
const $ = id => document.getElementById(id);
let p, ready = false, cc = false, dragging = false, playing = false, timer;
const two = n => String(Math.floor(n)).padStart(2, '0');
const clock = s => s >= 3600 ? Math.floor(s / 3600) + ':' + two(s % 3600 / 60) + ':' + two(s % 60) : Math.floor(s / 60) + ':' + two(s % 60);
const fill = (el, part) => el.style.setProperty('--p', part * 100 + '%');
function wake() {
  $('box').classList.remove('idle');
  clearTimeout(timer);
  timer = setTimeout(() => { if (playing && $('menu').hidden) $('box').classList.add('idle'); }, 2500);
}
function onYouTubeIframeAPIReady() {
  p = new YT.Player('yt', {events: {
    onReady: () => { ready = true; $('shield').classList.remove('cover'); $('total').textContent = 'Ready'; },
    onStateChange: e => {
      playing = e.data === YT.PlayerState.PLAYING;
      $('play').classList.toggle('on', playing);
      $('big').classList.toggle('on', playing);
      $('shield').classList.toggle('cover', e.data === YT.PlayerState.ENDED);
      wake();
    },
    onError: e => { $('total').textContent = 'Video cannot be embedded'; $('now').textContent = 'Try another study video'; $('shield').classList.add('cover'); }
  }});
}
const act = f => () => { if (ready) f(); };
const toggle = act(() => p.getPlayerState() === 1 ? p.pauseVideo() : p.playVideo());
const jump = d => act(() => p.seekTo(Math.max(0, p.getCurrentTime() + d), true));
const full = () => document.fullscreenElement ? document.exitFullscreen() : $('box').requestFullscreen();
$('play').onclick = $('big').onclick = $('screen').onclick = toggle;
$('back').onclick = jump(-10);
$('fwd').onclick = jump(10);
$('full').onclick = full;
document.onfullscreenchange = () => $('full').classList.toggle('on', !!document.fullscreenElement);
$('wide').onclick = () => $('wide').classList.toggle('active', $('box').classList.toggle('wide'));
$('mute').onclick = act(() => { const m = p.isMuted(); m ? p.unMute() : p.mute(); $('mute').classList.toggle('on', !m); });
$('vol').oninput = () => { fill($('vol'), $('vol').value / 100); act(() => { p.unMute(); p.setVolume(+$('vol').value); $('mute').classList.remove('on'); })(); };
$('cc').onclick = act(() => { cc = !cc; $('cc').classList.toggle('active', cc); $('box').classList.toggle('subs', cc); cc ? (p.loadModule('captions'), p.setOption('captions', 'track', {languageCode: 'en'})) : p.unloadModule('captions'); });
for (const r of [0.75, 1, 1.25, 1.5, 2]) {
  const b = document.createElement('button');
  b.textContent = r + 'x';
  if (r === 1) b.className = 'active';
  b.onclick = act(() => { p.setPlaybackRate(r); for (const x of $('menu').children) x.className = x === b ? 'active' : ''; $('menu').hidden = true; });
  $('menu').append(b);
}
$('gear').onclick = () => { $('menu').hidden = !$('menu').hidden; wake(); };
$('seek').oninput = () => { dragging = true; fill($('seek'), $('seek').value / 1000); };
$('seek').onchange = act(() => { p.seekTo(p.getDuration() * $('seek').value / 1000, true); dragging = false; });
$('box').onmousemove = $('box').onclick = wake;
document.addEventListener('keydown', e => {
  if (e.target.tagName === 'INPUT' || (e.target.tagName === 'BUTTON' && e.key === ' ')) return;
  const k = {' ': toggle, k: toggle, ArrowLeft: jump(-10), ArrowRight: jump(10), f: full}[e.key];
  if (k) { e.preventDefault(); k(); wake(); }
});
setInterval(act(() => {
  const d = p.getDuration() || 0, t = p.getCurrentTime() || 0;
  if (!dragging) { $('seek').value = d ? t / d * 1000 : 0; fill($('seek'), d ? t / d : 0); }
  $('now').textContent = clock(t);
  $('total').textContent = clock(d);
}), 500);
</script>
<script src="https://www.youtube.com/iframe_api"></script>
"""

def watch(v, class_ids):
    try:
        title, channel, path = info(v)
    except (OSError, ValueError):
        return "<p>Could not check this video. Check your internet. It may also be private or have embedding turned off.</p>"
    # নিজের ক্লাস লিংকেও মুভি/গেম/অ্যাডাল্ট চলবে না
    word = blocked_word(title + " " + channel)
    if word:
        return f"<p>Blocked by the study filter: the title or channel name contains “{html.escape(word)}”.</p>"
    if not (v in class_ids or is_study(title, channel)):
        return "<p>This is not a study video, so it will not play.</p>"
    logo = logo_html(path, channel)
    if path:
        logo = f'<a class="logo" href="/?c={quote(path)}" title="Open channel" aria-label="Open channel">{logo}</a>'
    else:
        logo = f'<span class="logo">{logo}</span>'
    return PLAYER.replace("VIDEO", v).replace("__LOGO__", logo)

def channel_page(path):
    name = channel_info(path)[1]
    head = "" if not name or blocked(name) else f'<div class="head"><span class="logo">{logo_html(path, name)}</span><h2>{html.escape(name)}</h2></div>'
    return head + cards(videos_from(f"https://www.youtube.com/{quote(path, safe='@/')}/videos"))

def page(path, class_ids):
    args = parse_qs(urlparse(path).query)
    q, v, c = (args.get(k, [""])[0] for k in ("q", "v", "c"))
    body = (f'<form action="/"><input name="q" value="{html.escape(q)}" placeholder="Search a subject, or paste a channel link or @name">'
            ' <button>Search</button></form>')
    if re.fullmatch(r"[\w-]{11}", v):
        body += watch(v, class_ids)
    elif re.fullmatch(r"UC[\w-]{22}", c):
        body += channel_page("channel/" + c)
    elif re.fullmatch(CHANNEL, c):
        body += channel_page(c)
    elif q and blocked(q):
        body += "<p>This search is blocked. Search for a study topic.</p>"
    elif q:
        found = channel_from(q)
        body += channel_page(found) if found else cards(videos_from(f"ytsearch100:{q}"))
    else:
        body += "<h3>My classes</h3>" + "".join(f'<p><a href="/?v={i}">Class video {n}</a></p>' for n, i in enumerate(class_ids, 1))
    return '<!doctype html><meta charset="utf-8"><title>FocusLook</title>' + STYLE + body

def handler(read):
    class Player(BaseHTTPRequestHandler):
        def do_GET(self):
            data = page(self.path, read("videos").split()).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(data)
    return Player

# ---- ড্যাশবোর্ড, প্লেলিস্ট, নোট, অফলাইন (ইউজার হিসেবে চলে, root নয়) ----
import os, threading
HOME = os.path.expanduser("~/.local/share/focuslock/")
OFF, CACHE = HOME + "offline/", HOME + "info3.json"
_online_info, _online_watch, _online_page = info, watch, page

def info(v):
    try:
        with open(CACHE) as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {}
    if v not in data:
        data[v] = _online_info(v)
        os.makedirs(HOME, exist_ok=True)
        with open(CACHE, "w") as f:
            json.dump(data, f)
    return tuple(data[v])

NOTES = '<div style="max-width:960px;margin:12px auto"></div>'  # tools এখানে বসে

def watch(v, class_ids):
    if os.path.exists(OFF + v + ".mp4"):
        return f'<video id="local" controls src="/file/{v}" style="width:100%;max-width:960px"></video>' + NOTES.replace("__V__", v)
    body = _online_watch(v, class_ids)
    if 'id="box"' not in body:
        return body
    return body + NOTES.replace("__V__", v)

DB, LOCK, DL = HOME + "state.json", threading.Lock(), {}
VIDEO_LINK = re.compile(r"(?:youtu\.be/|youtube\.com/(?:watch\?\S*?v=|live/|shorts/|embed/))([\w-]{11})")

def db(change=None):
    with LOCK:
        try:
            with open(DB) as f:
                d = json.load(f)
        except (OSError, ValueError):
            d = {}
        d.setdefault("saved", []), d.setdefault("progress", {})
        if change:
            change(d)
            os.makedirs(HOME, exist_ok=True)
            with open(DB + ".tmp", "w") as f:
                json.dump(d, f)
            os.replace(DB + ".tmp", DB)
        return d

def item(v, title=None):
    if title is None:
        try:
            title = info(v)[0]
        except (OSError, ValueError):
            title = v
    t, d = db()["progress"].get(v, (0, 0))
    bar = f'<u style="width:{min(100, t * 100 // d)}%"></u>' if d else ""
    return (f'<a href="/?v={v}"><div><img src="https://i.ytimg.com/vi/{v}/mqdefault.jpg" alt="">{bar}</div>'
            f'<span>{html.escape(title)}<br><small>{mins(length(v))}</small></span></a>')

@lru_cache(maxsize=50)
def channel_rows(author_url):
    rows = videos_from(author_url + "/videos")
    if not rows:
        raise ValueError("empty")
    return rows

def side(v):
    try:
        url = quote(f"https://www.youtube.com/watch?v={v}", safe="")
        with urlopen(f"https://www.youtube.com/oembed?format=json&url={url}", timeout=15) as r:
            d = json.load(r)
        author = d.get("author_url", "")
        if not author.startswith("https://www.youtube.com/"):
            raise ValueError("channel")
        secs = {r[0]: int(float(r[1])) for r in channel_rows(author)}
        db(lambda d: d.setdefault("dur", {}).update(secs))
        out = [item(i, title) for i, *_, title in channel_rows(author)
               if i != v and re.fullmatch(r"[\w-]{11}", i) and is_study(title, d.get("author_name", ""))]
    except (OSError, ValueError):
        return "Could not load channel videos"
    return "".join(out) or "No other study videos"

SIDE = """<style>
.wp{display:flex;gap:16px;align-items:flex-start;padding:0 12px;text-align:left}
.wp main{flex:1;min-width:0;text-align:center}
#side{flex:0 0 300px;max-height:90vh;overflow-y:auto}
#side nav button{font-size:12px;padding:7px 10px}#side nav button.on{border-color:#4c8dff}
#side a{display:flex;gap:8px;margin:10px 0;font-size:13px}#side a div{flex:0 0 130px}
#side img{width:100%;aspect-ratio:16/9;object-fit:cover;border-radius:8px}#side u{display:block;height:3px;background:#4c8dff}
#box.cc:not(.idle) #screen{bottom:96px}
@media(max-width:900px){.wp{flex-direction:column-reverse;align-items:stretch}#side{flex:none}}
</style><div class="wp"><aside id="side"><nav><button class="on">Channel</button> <button>Saved</button> <button>Offline</button></nav>
<section id="ch">Loading…</section><section hidden>__SAVED__</section><section hidden>__OFF__</section></aside><main>__BODY__</main></div>
<script>(() => {
const b = [...document.querySelectorAll('#side nav button')], s = document.querySelectorAll('#side section');
b.forEach((x, i) => x.onclick = () => b.forEach((y, j) => { y.classList.toggle('on', i === j); s[j].hidden = i !== j; }));
const c = document.getElementById('ch');
if ('__V__') fetch('/side/__V__').then(r => r.text()).then(t => c.innerHTML = t).catch(() => c.textContent = 'Offline');
else c.textContent = 'Watch a video to see its channel';
})();</script>"""

TOOLS = """<p class="bar"><button id="keep">__KEEP__</button> <button id="dl">⬇ Download</button> <button id="savech">Save Channel</button></p>
<p class="bar"><span id="ag"></span> <span id="tm"></span> <span id="st"></span></p>
<script>(() => {
const V = '__V__', R = __T__, el = id => document.getElementById(id);
const post = u => fetch(u, {method: 'POST', keepalive: true}).then(r => r.text());
const fmt = s => Math.floor(s / 60) + ':' + String(Math.floor(s % 60)).padStart(2, '0');
el('keep').onclick = () => post('/keep/' + V).then(t => el('keep').textContent = t);
el('savech').onclick = () => post('/chan?v=' + V).then(t => el('savech').textContent = t);
el('dl').onclick = () => post('/save/' + V).then(t => { el('st').textContent = t;
  if (!t.startsWith('Downloading')) return;
  const timer = setInterval(() => fetch('/status/' + V).then(r => r.text()).then(x => { el('st').textContent = x; if (!x.startsWith('Downloading')) clearInterval(timer); }), 3000); });
fetch('/age/' + V).then(r => r.text()).then(x => el('ag').textContent = x);
let done = false, last = 0;
if (R > 5) el('tm').textContent = 'Resume from ' + fmt(R);
function save() {
  const l = el('local');
  if (l ? !done : (typeof ready === 'undefined' || !ready || ![1, 2].includes(p.getPlayerState()))) return;
  const t = l ? l.currentTime : p.getCurrentTime(), d = l ? l.duration : p.getDuration();
  if (!(d > 0) || t < 5 || Math.abs(t - last) < 2) return;
  last = t;
  post(`/progress/${V}?t=${t | 0}&d=${d | 0}`).then(x => { if (x === 'ok') el('tm').textContent = '✓ Time saved at ' + fmt(t); });
}
setInterval(() => {
  const l = el('local');
  if (l && !done && l.duration > 0) { done = true; if (R > 5 && R < l.duration - 10) l.currentTime = R; }
  save();
}, 3000);
addEventListener('pagehide', save);
document.addEventListener('visibilitychange', save);
})();</script>"""

def allowed(class_ids):
    return class_ids + db()["saved"]

def page(path, class_ids):
    q = parse_qs(urlparse(path).query).get("q", [""])[0]
    link = VIDEO_LINK.search(q)
    if link:
        path = "/?v=" + link[1]
    head = '<!doctype html><meta charset="utf-8"><title>FocusLook</title>' + STYLE + \
        '<form action="/"><input name="q" placeholder="Video link, channel, playlist or topic"> <button>Search</button></form>'
    m = re.search(r"youtube\.com/playlist\?\S*list=([\w-]+)", q)
    v = parse_qs(urlparse(path).query).get("v", [""])[0]
    last = db().get("last", "")
    if m:
        body = "<h3>Playlist series</h3>" + cards(videos_from("https://www.youtube.com/playlist?list=" + m[1]))
    elif re.fullmatch(r"[\w-]{11}", v):
        body = watch(v, allowed(class_ids))
        if 'id="box"' in body or 'id="local"' in body:
            db(lambda d: d.update(last=v))
            last = v
            tools = (TOOLS.replace("__KEEP__", "Remove from Saved" if v in db()["saved"] else "Save Video")
                     .replace("__T__", str(int(db()["progress"].get(v, (0, 0))[0]))).replace("__V__", v))
            t, d = db()["progress"].get(v, (0, 0))
            body = body.replace("playsinline=1&", f"playsinline=1&start={t if 5 < t < d - 10 else 0}&", 1)
            mark = '<div style="max-width:960px;margin:12px auto'
            body = body.replace(mark, tools + mark, 1)
    elif urlparse(path).query:
        return _online_page(path, class_ids)
    else:
        body = '<h3>My classes</h3><div class="g">' + "".join(tile(x, n) for n, x in enumerate(class_ids, 1)) + "</div>"
    offline = [f[:-4] for f in os.listdir(OFF) if re.fullmatch(r"[\w-]{11}\.mp4", f)] if os.path.isdir(OFF) else []
    side_html = (SIDE.replace("__V__", last).replace("__SAVED__", "".join(map(item, db()["saved"])) or "Nothing saved")
                 .replace("__OFF__", "".join(map(item, offline)) or "No downloads"))
    return head + side_html.replace("__BODY__", body)

def tile(v, n):
    try:
        title, channel = info(v)
    except (OSError, ValueError):
        title, channel = f"Class video {n}", ""
    return (f'<div class="c"><a href="/?v={v}"><img src="https://i.ytimg.com/vi/{v}/mqdefault.jpg" alt="">'
            f'<b>{html.escape(title)}</b></a><small>{html.escape(channel)}</small></div>')

def download(v):
    os.makedirs(OFF, exist_ok=True)
    try:
        r = subprocess.run(["yt-dlp", "--no-playlist", "-S", "res:720,ext:mp4:m4a", "-f", "bv*+ba/b", "--merge-output-format", "mp4",
                            "--remux-video", "mp4", "-o", OFF + "%(id)s.%(ext)s", "--", "https://youtu.be/" + v],
                           capture_output=True, text=True)
        errors = [x for x in r.stderr.splitlines() if x.startswith("ERROR")]
    except OSError as e:
        errors = [str(e)]
    DL[v] = "✓ Downloaded" if os.path.exists(OFF + v + ".mp4") else "Download failed: " + (errors[-1][:250] if errors else "unknown error")

def handler(read):
    class Player(BaseHTTPRequestHandler):
        def local(self):  # বাইরের ওয়েবসাইট থেকে অনুরোধ আটকায়
            return self.headers.get("Host") == "127.0.0.1:8765"

        def reply(self, text, code=200):
            data = text.encode()
            self.send_response(code)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            u = urlparse(self.path)
            if u.path == "/chan" and self.local() and self.headers.get("Origin") == "http://127.0.0.1:8765":
                return self.reply(toggle_channel({k: v[0] for k, v in parse_qs(u.query).items()}))
            m = re.fullmatch(r"/(save|keep|progress)/([\w-]{11})", u.path)
            if not (m and self.local() and self.headers.get("Origin") == "http://127.0.0.1:8765"):
                return self.reply("Not allowed", 403)
            act, v = m[1], m[2]
            if act == "progress":
                q = parse_qs(u.query)
                try:
                    pos = [int(q["t"][0]), int(q["d"][0])]
                except (KeyError, ValueError):
                    return self.reply("Bad request", 400)
                db(lambda d: d["progress"].update({v: pos}))
                return self.reply("ok")
            if act == "keep" and v in db()["saved"]:
                db(lambda d: d["saved"].remove(v))
                return self.reply("Save Video")
            ok = 'id="box"' in _online_watch(v, allowed(read("videos").split()))
            if not ok:
                return self.reply("Not allowed", 403)
            if act == "keep":
                db(lambda d: d["saved"].append(v))
                return self.reply("Remove from Saved")
            if not DL.get(v, "").startswith("Downloading"):
                DL[v] = "Downloading…"
                threading.Thread(target=download, args=(v,), daemon=True).start()
            self.reply("Downloading…")

        def do_GET(self):
            if not self.local():
                return self.reply("Not allowed", 403)
            g = re.fullmatch(r"/age/([\w-]{11})", self.path)
            if g:
                if not age(g[1]):
                    fetch_length(g[1])
                return self.reply(meta(g[1]))
            st = re.fullmatch(r"/status/([\w-]{11})", self.path)
            if st:
                return self.reply(DL.get(st[1], ""))
            s = re.fullmatch(r"/side/([\w-]{11})", self.path)
            if s:
                return self.reply(side(s[1]))
            m = re.fullmatch(r"/file/([\w-]{11})", self.path)
            if not m:
                return self.reply(page(self.path, read("videos").split()))
            try:
                size = os.path.getsize(OFF + m[1] + ".mp4")
                r = re.match(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
                a = int(r[1]) if r else 0
                b = min(int(r[2]), size - 1) if r and r[2] else size - 1
                self.send_response(206 if r else 200)
                for k, val in (("Content-Type", "video/mp4"), ("Accept-Ranges", "bytes"),
                               ("Content-Range", f"bytes {a}-{b}/{size}"), ("Content-Length", str(b - a + 1))):
                    self.send_header(k, val)
                self.end_headers()
                with open(OFF + m[1] + ".mp4", "rb") as f:
                    f.seek(a)
                    left = b - a + 1
                    while left > 0 and (chunk := f.read(min(left, 1 << 16))):
                        self.wfile.write(chunk)
                        left -= len(chunk)
            except OSError:
                pass
    return Player

# ---- হোম পেজ, চ্যানেল, Facebook লিংক ----
from urllib.parse import unquote
FB = re.compile(r"https?://(?:www\.|m\.|web\.)?(?:facebook\.com|fb\.watch)/[^\s\"'<>]+")
PENDING = set()
EXTRA = """<style>.home{max-width:1200px;margin:auto;text-align:left}.home h3{margin:28px 12px 4px}.home>p,.home>nav{margin:8px 12px}
.home nav a,.tab{display:inline-block;padding:8px 16px;margin:0 6px 6px 0;background:#181f2a;border:1px solid #2d3848;border-radius:99px}
.c u{display:block;height:3px;background:#4c8dff}</style>"""

def run(*args):
    try:
        return subprocess.run(["yt-dlp", *args], capture_output=True, text=True, timeout=120).stdout.strip().splitlines()
    except (OSError, subprocess.TimeoutExpired):
        return []

def mins(sec):
    return f"{max(1, round(float(sec) / 60))} min" if str(sec) not in ("0", "NA", "None") else "…"

def fetch_length(v):
    out = run("--print", "duration", "--", "https://youtu.be/" + v)
    if out and out[0].replace(".", "").isdigit():
        db(lambda d: d.setdefault("dur", {}).update({v: int(float(out[0]))}))

def length(v):
    d = db()
    sec = d.get("dur", {}).get(v) or d["progress"].get(v, (0, 0))[1]
    if not sec and v not in PENDING:
        PENDING.add(v)
        threading.Thread(target=fetch_length, args=(v,), daemon=True).start()
    return sec

def card(v):
    try:
        title = info(v)[0]
    except (OSError, ValueError):
        title = v
    t, d = db()["progress"].get(v, (0, 0))
    bar = f'<u style="width:{min(100, t * 100 // d)}%"></u>' if d else ""
    resume = f"▶ Resume at {t // 60}:{t % 60:02}" if t > 5 else "Not started"
    return (f'<div class="c"><a href="/?v={v}"><div class="th"><img src="https://i.ytimg.com/vi/{v}/mqdefault.jpg" alt="">'
            f'<em>{mins(length(v))}</em>{bar}</div><b>{html.escape(title)}</b></a><small>{resume}</small></div>')

def section(key, name, items):
    return f'<h3 id="{key}">{name}</h3><div class="g">{items}</div>' if items else ""

def home(class_ids):
    d = db()
    cont = [v for v, (t, total) in d["progress"].items() if 5 < t < total - 10][::-1][:8]
    off = [f[:-4] for f in os.listdir(OFF) if re.fullmatch(r"[\w-]{11}\.mp4", f)] if os.path.isdir(OFF) else []
    chans = "".join(f'<div class="c"><a href="/?ch={quote(u, safe="")}"><b>{html.escape(n)}</b></a><small>Videos and playlists</small></div>'
                    for u, n in d.get("channels", {}).items())
    body = (section("cont", "Continue watching", "".join(map(card, cont)))
            + section("saved", "Saved videos", "".join(map(card, d["saved"])))
            + section("off", "Downloaded", "".join(map(card, off)))
            + section("chan", "Saved channels", chans)
            + section("class", "My classes", "".join(map(card, class_ids))))
    empty = '<div class="empty"><b>No videos yet</b><br>Search a topic or paste a YouTube / Facebook link above. Saved videos, downloads and channels will show here.</div>'
    return f'<div class="home">{body or empty}</div>'

def channel_url(q):
    path = channel_from(q)
    return f"https://www.youtube.com/{path}/videos" if path else None

def channel_page(url, tab=None):
    base = channel_url(unquote(url))
    if not base:
        return "<p>This is not a channel link.</p>"
    root = base[:-7]
    saved = db().get("channels", {})
    name = saved.get(root) or channel_info(channel_from(root))[1] or root.rsplit("/", 1)[-1]
    u = quote(root, safe="")
    top = (f'<h3>{html.escape(name)}</h3><p><button onclick="fetch(\'/chan?u={u}\',{{method:\'POST\'}}).then(r=>r.text()).then(t=>this.textContent=t)">'
           f'{"Remove Channel" if root in saved else "Save Channel"}</button> <a class="tab" href="/?ch={u}">Videos</a> <a class="tab" href="/?ch={u}&tab=playlists">Playlists</a></p>')
    if tab != "playlists":
        return top + cards(videos_from(base))
    rows = [r.split("\t", 1) for r in run("--flat-playlist", "--playlist-end", "60", "--print", "%(id)s\t%(title)s", "--", root + "/playlists")]
    out = "".join(f'<div class="c"><a href="/?q=youtube.com/playlist%3Flist%3D{r[0]}"><b>{html.escape(r[1])}</b></a><small>Playlist</small></div>'
                  for r in rows if len(r) == 2 and re.fullmatch(r"[\w-]+", r[0]) and not blocked(r[1]))
    return top + (f'<div class="g">{out}</div>' if out else "<p>No study playlists found.</p>")

def toggle_channel(a):
    try:
        if "v" in a:
            link = quote("https://www.youtube.com/watch?v=" + a["v"], safe="")
            with urlopen(f"https://www.youtube.com/oembed?format=json&url={link}", timeout=15) as r:
                data = json.load(r)
            url, name = data["author_url"], data["author_name"]
        else:
            url = a["u"]
            name = url.rsplit("/", 1)[-1]
        root = channel_url(unquote(url))[:-7]
    except (OSError, ValueError, KeyError, TypeError):
        return "Could not save channel"
    if root in db().get("channels", {}):
        db(lambda d: d["channels"].pop(root))
        return "Save Channel"
    db(lambda d: d.setdefault("channels", {}).update({root: name}))
    return "Remove Channel"

def facebook(url):
    out = run("-f", "hd/sd/b[ext=mp4]/b", "--print", "title", "--print", "urls", "--", url)
    if len(out) < 2 or not out[-1].startswith("https://"):
        return "<p>Could not load this Facebook video. It may be private.</p>"
    if blocked(" ".join(out[:-1])):
        return "<p>This is not a study video, so it will not play.</p>"
    key = json.dumps("fb:" + url).replace("<", "\\u003c")
    return (f'<video id="f" controls autoplay src="{html.escape(out[-1])}" style="width:100%;max-width:960px"></video>'
            f"<script>const f=document.getElementById('f'),k={key};f.onloadedmetadata=()=>f.currentTime=+localStorage[k]||0;"
            "f.ontimeupdate=()=>localStorage[k]=f.currentTime;</script>")

_watch_page = page

def page(path, class_ids):
    a = {k: v[0] for k, v in parse_qs(urlparse(path).query).items()}
    q = a.get("q", "").strip()
    if not a:
        body = home(class_ids)
    elif "ch" in a:
        body = channel_page(a["ch"], a.get("tab"))
    elif FB.fullmatch(q):
        body = facebook(q)
    elif channel_url(q):
        body = channel_page(q, None)
    else:
        return _watch_page(path, class_ids)
    return ('<!doctype html><meta charset="utf-8"><title>FocusLook</title>' + STYLE + EXTRA +
            '<form action="/"><a class="tab" href="/">Home</a> <input name="q" placeholder="Video link, channel, playlist or topic"> <button>Search</button></form>' + body)

STYLE += """<style>
body{background:#0f141c;font-family:Inter,system-ui,sans-serif;padding-bottom:40px}
form{display:flex;justify-content:center;gap:10px;align-items:center;margin:0;padding:16px;background:#131a24;border-bottom:1px solid #232c3a}
form input{width:min(620px,60vw);padding:13px 22px;background:#0f141c}form button{background:#2f6fe4;border-color:#2f6fe4;padding:13px 26px}
.tab{padding:10px 18px;border:1px solid #2d3848;border-radius:99px;background:#181f2a}
.home h3{font-size:20px;margin:32px 12px 4px;padding-left:12px;border-left:4px solid #4c8dff}
.g{grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:18px;margin:12px auto}
.c{border-radius:16px;transition:transform .15s,border-color .15s}.c:hover{transform:translateY(-3px)}
.c b{font-size:15px;line-height:1.4;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;margin:10px 12px 0;padding:0}
.th{position:relative}.th img{display:block}
.th em{position:absolute;right:8px;bottom:8px;background:#000c;border-radius:6px;padding:2px 8px;font:600 12px sans-serif}
.th u{position:absolute;left:0;bottom:0;height:4px;background:#4c8dff}
.empty{max-width:560px;margin:80px auto;text-align:center;padding:40px;border:1px dashed #2d3848;border-radius:18px;color:#8b98ab;line-height:1.8}
.bar{display:flex;gap:10px;justify-content:center;flex-wrap:wrap;margin:12px;color:#8b98ab;font-size:14px}
#dl{background:#2f6fe4;border-color:#2f6fe4}
.wp{margin-top:16px}#box,#local{border-radius:16px}
#side{background:#181f2a;border:1px solid #232c3a;border-radius:16px;padding:12px;flex-basis:330px}
#side a{padding:6px;border-radius:10px;margin:4px 0}#side a:hover{background:#232c3a}#side nav{display:flex;gap:6px}#side nav button{flex:1}
</style>"""

# ---- আপলোডের বয়স, প্লেলিস্ট, ডাউনলোড ----
import time
YTDLP = "/usr/local/bin/yt-dlp" if os.path.exists("/usr/local/bin/yt-dlp") else "yt-dlp"
PLT = {}

def remember(found):
    def change(d):
        for v, sec, ts in found:
            for key, value in (("dur", sec), ("up", ts)):
                if value.replace(".", "").isdigit():
                    d.setdefault(key, {})[v] = int(float(value))
    db(change)

def videos_from(url):
    fields = ("timestamp", "playlist_title", "id", "duration", "view_count", "channel_id", "channel,uploader,playlist_channel", "title")
    try:
        out = subprocess.run([YTDLP, "--flat-playlist", "--playlist-end", "100", "--extractor-args", "youtubetab:approximate_date",
                              "--print", "\t".join(f"%({f})s" for f in fields), "--", url], capture_output=True, text=True, timeout=150).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    rows, found = [], []
    for line in out.splitlines():
        p = line.split("\t", 7)
        if len(p) == 8 and p[3].replace(".", "").isdigit() and float(p[3]) > 180:
            PLT[url] = p[1]
            rows.append(p[2:])
            found.append((p[2], p[3], p[0]))
    remember(found)
    return rows

def age(v):
    ts = db().get("up", {}).get(v)
    if not ts:
        return ""
    days = int((time.time() - ts) // 86400)
    for size, unit in ((365, "year"), (30, "month"), (1, "day")):
        if days >= size:
            n = days // size
            return f"{n} {unit}{'s' if n > 1 else ''} ago"
    return "today"

def meta(v):
    return " · ".join(x for x in (mins(db().get("dur", {}).get(v, 0)), age(v)) if x != "…" and x)

def fetch_length(v):
    out = run("--print", "%(duration)s\t%(timestamp,release_timestamp)s", "--", "https://youtu.be/" + v)
    if out and "\t" in out[0]:
        remember([(v, *out[0].split("\t", 1))])

def length(v):
    d = db()
    if (v not in d.get("dur", {}) or v not in d.get("up", {})) and v not in PENDING:
        PENDING.add(v)
        threading.Thread(target=fetch_length, args=(v,), daemon=True).start()
    return d.get("dur", {}).get(v) or d["progress"].get(v, (0, 0))[1]

def thumb(v):
    t, d = db()["progress"].get(v, (0, 0))
    bar = f'<u style="width:{min(100, t * 100 // d)}%"></u>' if d else ""
    return f'<div class="th"><img src="https://i.ytimg.com/vi/{v}/mqdefault.jpg" loading="lazy" alt=""><em>{mins(length(v)) if v not in db().get("dur", {}) else mins(db()["dur"][v])}</em>{bar}</div>'

def card(v):
    try:
        title = info(v)[0]
    except (OSError, ValueError):
        title = v
    t = db()["progress"].get(v, (0, 0))[0]
    resume = f" · ▶ {t // 60}:{t % 60:02}" if t > 5 else ""
    return f'<div class="c"><a href="/?v={v}">{thumb(v)}<b>{html.escape(title)}</b></a><small>{age(v)}{resume}</small></div>'

def study_rows(rows, channel=""):
    return [r for r in rows if re.fullmatch(r"[\w-]{11}", r[0]) and is_study(r[5], channel or ("" if r[4] == "NA" else r[4]))]

def cards(rows, channel=""):
    out = "".join(f'<div class="c"><a href="/?v={r[0]}">{thumb(r[0])}<b>{html.escape(r[5])}</b></a>'
                  f'<small>{" · ".join(x for x in (views(r[2]), age(r[0])) if x)}</small></div>' for r in study_rows(rows, channel))
    return f'<div class="g">{out}</div>' if out else "<p>No study videos found.</p>"

def playlist_page(pid):
    url = "https://www.youtube.com/playlist?list=" + pid
    rows = videos_from(url)
    good = study_rows(rows)
    items = "".join(f'<a class="row-v" href="/?v={r[0]}"><i>{n}</i>{thumb(r[0])}<span><b>{html.escape(r[5])}</b>'
                    f'<small>{html.escape("" if r[4] == "NA" else r[4])} · {age(r[0])}</small></span></a>' for n, r in enumerate(good, 1))
    hidden = f" · {len(rows) - len(good)} hidden by study filter" if len(rows) > len(good) else ""
    title = PLT.get(url, "Playlist")
    title = "Playlist" if title == "NA" or blocked(title) else title
    return f'<div class="pl"><h2>{html.escape(title)}</h2><p>{len(good)} videos{hidden}</p>{items}</div>'

_channel_videos = channel_page

def channel_page(url, tab=None):
    top = _channel_videos(url, "videos" if tab != "playlists" else "none-yet") if tab != "playlists" else ""
    base = channel_url(unquote(url))
    if tab != "playlists" or not base:
        return top or "<p>This is not a channel link.</p>"
    root = base[:-7]
    u = quote(root, safe="")
    out = ""
    for line in run("--flat-playlist", "--playlist-end", "60", "--print", "%(id)s\t%(thumbnails.-1.url)s\t%(title)s", "--", root + "/playlists"):
        p = line.split("\t", 2)
        if len(p) == 3 and re.fullmatch(r"[\w-]+", p[0]) and not blocked(p[2]):
            img = f'<img src="{html.escape(p[1])}" alt="">' if p[1].startswith("https://i.ytimg.com/") else ""
            out += (f'<div class="c"><a href="/?q=youtube.com/playlist%3Flist%3D{p[0]}"><div class="th stack">{img}<em>▶ Playlist</em></div>'
                    f'<b>{html.escape(p[2])}</b></a></div>')
    head = f'<h3>{html.escape(root.rsplit("/", 1)[-1])}</h3><p><a class="tab" href="/?ch={u}">Videos</a> <a class="tab" href="/?ch={u}&tab=playlists">Playlists</a></p>'
    return head + (f'<div class="g">{out}</div>' if out else "<p>No study playlists found.</p>")

def download(v):
    os.makedirs(OFF, exist_ok=True)
    error = "unknown error"
    for fmt in (["-S", "res:720,ext:mp4:m4a", "-f", "bv*+ba/b", "--merge-output-format", "mp4"], ["-f", "18/b[ext=mp4]"]):
        try:
            p = subprocess.Popen([YTDLP, "--no-playlist", "--newline", *fmt, "-o", OFF + "%(id)s.%(ext)s", "--", "https://youtu.be/" + v],
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
            for line in p.stdout:
                m = re.search(r"\[download\]\s+([\d.]+)%", line)
                if m:
                    DL[v] = f"Downloading… {m[1]}%"
                elif line.startswith("ERROR"):
                    error = line.strip()[:250]
            p.wait()
        except OSError as e:
            error = str(e)
        if os.path.exists(OFF + v + ".mp4"):
            DL[v] = "✓ Downloaded"
            return
    DL[v] = "Download failed: " + error

_before_playlist = page

def page(path, class_ids):
    q = parse_qs(urlparse(path).query).get("q", [""])[0]
    m = re.search(r"youtube\.com/playlist\?\S*list=([\w-]+)", q)
    if not m:
        return _before_playlist(path, class_ids)
    return ('<!doctype html><meta charset="utf-8"><title>FocusLook</title>' + STYLE + EXTRA +
            '<form action="/"><a class="tab" href="/">Home</a> <input name="q" placeholder="Video link, channel, playlist or topic"> <button>Search</button></form>' + playlist_page(m[1]))

STYLE += """<style>.stack{aspect-ratio:16/9;background:linear-gradient(135deg,#24385c,#181f2a)}.stack img{width:100%;height:100%;object-fit:cover}
.pl{max-width:900px;margin:auto;text-align:left;padding:0 12px}.row-v{display:flex;gap:14px;align-items:center;padding:10px;margin:8px 0;background:#181f2a;border:1px solid #232c3a;border-radius:14px}
.row-v:hover{border-color:#4c8dff}.row-v i{width:28px;text-align:center;color:#8b98ab;font-style:normal}.row-v .th{flex:0 0 190px}.row-v img{width:100%;border-radius:10px}
.row-v span b,.row-v span small{display:block;margin:4px 0}.row-v small{color:#8b98ab}</style>"""


def _extract_youtube_video_id(value):
    """Accept common YouTube watch, short, live, embed and mobile URLs."""
    try:
        raw = value.strip().rstrip(".,);]")
        candidate = raw if "://" in raw else "https://" + raw
        u = urlsplit(candidate)
        host = (u.hostname or "").lower()
        if host not in {"youtube.com", "www.youtube.com", "m.youtube.com",
                        "music.youtube.com", "youtu.be", "www.youtu.be",
                        "youtube-nocookie.com", "www.youtube-nocookie.com"}:
            return None
        if host.endswith("youtu.be"):
            vid = u.path.strip("/").split("/", 1)[0]
        else:
            vid = parse_qs(u.query).get("v", [""])[0]
            if not vid:
                m = re.match(r"/(?:shorts|embed|live|v)/([\w-]{11})(?:/|$)", u.path)
                vid = m.group(1) if m else ""
        return vid if _safe_video_id(vid) else None
    except (ValueError, TypeError):
        return None


# ---- FocusLook Media UI refresh (2026-12) ----
# Keep FocusLook's study-content filter and local-only HTTP boundary.
from urllib.parse import urlsplit

# Display duration as hours + minutes (seconds omitted by design).
def mins(sec):
    try:
        n = max(0, int(round(float(sec))))
    except (TypeError, ValueError):
        return "…"
    if n <= 0:
        return "…"
    h, m = divmod(n // 60, 60)
    return f"{h} hr {m} min" if h else f"{m} min"

MEDIA_STYLE = r"""
<style>
:root{color-scheme:dark;--bg:#101318;--panel:#171c23;--panel2:#1d242e;--line:#2a323e;--muted:#9aa5b4;--text:#f2f4f7;--accent:#8db4ff;--accent2:#d6e4ff;--danger:#e18b8b}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:14px/1.5 Inter,system-ui,-apple-system,sans-serif;text-align:left;padding-bottom:50px}
a{color:inherit;text-decoration:none}button,input{font:inherit}button{cursor:pointer;color:var(--text);background:var(--panel2);border:1px solid var(--line);border-radius:10px;padding:9px 13px;transition:.16s ease}button:hover{border-color:#607da8;background:#242d39}button.primary,.search button{background:#dce8fa;color:#172233;border-color:#dce8fa;font-weight:700}button.danger{color:#f0aaaa}button:focus-visible,a:focus-visible,input:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.shell{max-width:1380px;margin:auto;padding:0 24px}.topbar{position:sticky;top:0;z-index:20;background:#101318ed;backdrop-filter:blur(18px);border-bottom:1px solid var(--line)}.top-inner{max-width:1380px;margin:auto;padding:13px 24px;display:flex;gap:18px;align-items:center}.brand{display:flex;gap:10px;align-items:center;font-size:18px;font-weight:800;letter-spacing:-.5px;white-space:nowrap}.brand img{width:34px;height:34px;object-fit:contain}.brand-mark{width:34px;height:34px;border-radius:11px;background:#dce8fa;color:#172233;display:grid;place-items:center;font-weight:900}.search{display:flex;gap:8px;max-width:700px;flex:1;margin:auto}.search input{min-width:0;flex:1;background:#171c23;border:1px solid var(--line);border-radius:11px;padding:11px 15px;color:var(--text)}.search input::placeholder{color:#7f8997}.top-actions{display:flex;gap:8px;align-items:center}.home-link{display:inline-flex;align-items:center;gap:7px;padding:9px 13px;border:1px solid var(--line);border-radius:10px;background:#171c23;white-space:nowrap}.nav{display:flex;gap:7px;overflow-x:auto;padding:13px 0 15px;scrollbar-width:thin}.nav a{white-space:nowrap;padding:8px 12px;border:1px solid transparent;border-radius:9px;color:var(--muted)}.nav a:hover,.nav a.active{background:#1b222c;border-color:var(--line);color:var(--text)}.nav .count{color:#8795a7;font-size:11px;margin-left:5px}.page-title{font-size:25px;letter-spacing:-.7px;margin:26px 0 5px}.sub{color:var(--muted);margin:0 0 18px}.section-head{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:28px 0 12px}.section-head h2{font-size:17px;margin:0;letter-spacing:-.2px}.section-head a{color:var(--accent);font-size:13px}.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:17px}.video-card{min-width:0;background:var(--panel);border:1px solid var(--line);border-radius:13px;overflow:hidden;transition:transform .16s,border-color .16s}.video-card:hover{transform:translateY(-2px);border-color:#53647b}.thumb{position:relative;aspect-ratio:16/9;background:#202833;overflow:hidden}.thumb img{width:100%;height:100%;object-fit:cover;display:block}.duration{position:absolute;right:8px;bottom:8px;background:#090c10e8;border-radius:5px;padding:3px 6px;font-size:11px;color:white}.video-card h3{font-size:13px;line-height:1.45;margin:10px 11px 4px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;min-height:38px}.video-meta{color:var(--muted);font-size:11px;padding:0 11px 11px}.card-actions{display:flex;gap:6px;padding:0 10px 10px}.card-actions button{font-size:11px;padding:6px 9px}.empty{padding:48px 20px;text-align:center;border:1px dashed #3a4553;border-radius:14px;color:var(--muted);margin:25px 0}.empty b{display:block;color:var(--text);font-size:16px;margin-bottom:5px}.channel-head,.playlist-head{display:flex;gap:14px;align-items:center;margin:25px 0 15px}.channel-avatar{width:54px;height:54px;border-radius:50%;background:#293544;display:grid;place-items:center;font-size:20px;font-weight:800;overflow:hidden}.channel-avatar img{width:100%;height:100%;object-fit:cover}.channel-head h1,.playlist-head h1{font-size:22px;margin:0}.channel-head p,.playlist-head p{margin:3px 0;color:var(--muted)}.tabs{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0 20px}.tabs a{padding:8px 12px;border:1px solid var(--line);border-radius:9px;color:var(--muted)}.tabs a.active{color:var(--text);background:var(--panel2)}.video-tools{display:flex;gap:8px;flex-wrap:wrap;align-items:center;max-width:1000px;margin:14px auto 18px}.video-tools .status{color:var(--muted);font-size:12px;flex-basis:100%;min-height:18px}.player-wrap{max-width:1000px;margin:0 auto}.player-wrap #box,.player-wrap video{width:100%;max-width:none;border-radius:14px;overflow:hidden}.player-wrap video{aspect-ratio:16/9;background:#000}.player-wrap #box{border:1px solid var(--line)}.playlist-list{display:flex;flex-direction:column;gap:9px;max-width:920px}.playlist-row{display:flex;gap:12px;align-items:center;padding:10px;background:var(--panel);border:1px solid var(--line);border-radius:12px}.playlist-row .thumb{width:170px;flex:none;border-radius:8px}.playlist-row .row-title{font-weight:650}.playlist-row small{display:block;color:var(--muted);margin-top:4px}.playlist-count{font-size:12px;color:var(--muted);padding:4px 9px;border:1px solid var(--line);border-radius:20px}
@media(max-width:760px){.shell{padding:0 14px}.top-inner{padding:10px 14px;gap:9px;flex-wrap:wrap}.brand{font-size:16px}.brand-mark{width:30px;height:30px}.search{order:3;flex-basis:100%;max-width:none}.top-actions{margin-left:auto}.nav{padding:9px 0}.grid{grid-template-columns:repeat(auto-fill,minmax(165px,1fr));gap:10px}.video-card h3{font-size:12px}.playlist-row .thumb{width:115px}.page-title{font-size:22px}}
</style>
"""


def _safe_video_id(v):
    return bool(re.fullmatch(r"[\w-]{11}", v or ""))


def _record_recent(v):
    if not _safe_video_id(v):
        return
    def change(d):
        recent = [x for x in d.setdefault("recent", []) if x != v]
        recent.insert(0, v)
        d["recent"] = recent[:80]
    db(change)


def _video_card(v, removable=False, recent=False):
    if not _safe_video_id(v):
        return ""
    try:
        title, channel, _path = info(v)
    except Exception:
        title, channel = v, ""
    duration = mins(length(v))
    actions = ""
    if removable:
        action = "delete-recent" if recent else "remove-saved"
        actions = f'<div class="card-actions"><button class="danger" data-action="{action}" data-id="{v}">Remove</button></div>'
    return (f'<article class="video-card"><a href="/?v={v}"><div class="thumb"><img src="https://i.ytimg.com/vi/{v}/mqdefault.jpg" loading="lazy" alt="">'
            f'<span class="duration">{html.escape(duration)}</span></div><h3>{html.escape(title)}</h3></a>'
            f'<div class="video-meta">{html.escape(channel)}</div>{actions}</article>')


def _channel_card(url, name):
    u = quote(url, safe="")
    clean = html.escape(name or url)
    return (f'<article class="video-card"><a href="/?ch={u}"><div style="padding:20px;display:flex;gap:12px;align-items:center">'
            f'<div class="channel-avatar">{html.escape((name or "?")[:1].upper())}</div><div><b>{clean}</b><div class="video-meta" style="padding:3px 0 0">Saved channel</div></div></div></a>'
            f'<div class="card-actions"><button class="danger" data-action="unlike-channel" data-id="{html.escape(url, quote=True)}">Remove</button></div></article>')


def _playlist_card(pid, title):
    return (f'<article class="video-card"><a href="/?q={quote("https://www.youtube.com/playlist?list=" + pid, safe="")}">'
            f'<div class="thumb" style="display:grid;place-items:center;color:#b8c9e3;font-size:34px">▤</div>'
            f'<h3>{html.escape(title or "Saved playlist")}</h3></a><div class="video-meta">YouTube playlist</div>'
            f'<div class="card-actions"><button class="danger" data-action="delete-playlist" data-id="{pid}">Remove</button></div></article>')


def _section(title, content, link=""):
    if not content:
        return ""
    extra = f'<a href="{link}">See all</a>' if link else ""
    return f'<div class="section-head"><h2>{title}</h2>{extra}</div><div class="grid">{content}</div>'


def _page_shell(body, active="home", query=""):
    d = db()
    counts = {
        "saved": len(d.get("saved", [])),
        "channels": len(d.get("channels", {})),
        "recent": len(d.get("recent", [])),
        "playlists": len(d.get("playlists", {})),
        "downloads": len([x for x in os.listdir(OFF) if re.fullmatch(r"[\w-]{11}\.mp4", x)]) if os.path.isdir(OFF) else 0,
    }
    nav = [("home", "Home", "/"), ("saved", "Saved videos", "/?view=saved"),
           ("channels", "Liked channels", "/?view=channels"), ("recent", "Recent", "/?view=recent"),
           ("playlists", "Playlists", "/?view=playlists"), ("downloads", "Downloads", "/?view=downloads")]
    nav_parts = []
    for key, label, href in nav:
        count = f'<span class="count">{counts[key]}</span>' if key in counts else ""
        cls = "active" if active == key else ""
        nav_parts.append(f'<a class="{cls}" href="{href}">{label}{count}</a>')
    nav_html = "".join(nav_parts)
    safe_q = html.escape(query, quote=True)
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta name="color-scheme" content="dark"><title>FocusLook</title>' + STYLE + EXTRA + MEDIA_STYLE + '</head><body>'
            '<header class="topbar"><div class="top-inner"><a class="brand" href="/"><span class="brand-mark">F</span><span>FocusLook</span></a>'
            f'<form class="search" action="/" method="get"><input name="q" value="{safe_q}" placeholder="Search lessons or paste a video link" autocomplete="off">'
            '<button class="primary" type="submit">Search</button></form><div class="top-actions"><a class="home-link" href="/">⌂ <span>Home</span></a></div></div>'
            f'<div class="shell"><nav class="nav">{nav_html}</nav></div></header><main class="shell">{body}</main>'
            '''<script>
const send=async(action,id)=>{const r=await fetch(`/api/${action}?id=${encodeURIComponent(id||"")}`,{method:"POST"});return r.text()};
document.addEventListener("click",async e=>{const b=e.target.closest("[data-action]");if(!b)return;const old=b.textContent;b.disabled=true;b.textContent="Working…";try{const t=await send(b.dataset.action,b.dataset.id);if(t==="ok"){if(b.dataset.action==="clear-recent"){location.reload();return;}b.closest("article")?.remove();}else{b.textContent=t||old;b.disabled=false;}}catch(_){b.textContent=old;b.disabled=false;}});
</script></body></html>''')


def page(path, class_ids):
    args = parse_qs(urlparse(path).query)
    q = args.get("q", [""])[0].strip()
    view = args.get("view", [""])[0]
    v = args.get("v", [""])[0]
    ch = args.get("ch", [""])[0]
    d = db()

    # Video detail: preserve FocusLook's study filter, record recent viewing.
    if _safe_video_id(v):
        body = watch(v, allowed(class_ids))
        if 'id="box"' in body or 'id="local"' in body:
            _record_recent(v)
            d = db()
            saved = v in d.get("saved", [])
            try:
                _title, _channel, _path = info(v)
            except Exception:
                _channel, _path = "", ""
            tools_html = ('<div class="video-tools">'
                          f'<button class="{"primary" if saved else ""}" id="saveVideo">{"✓ Saved" if saved else "＋ Save video"}</button>'
                          '<button id="likeChannel">♡ Like channel</button><button id="downloadVideo">↓ Download</button>'
                          '<span class="playlist-count">Saved to your library</span><div class="status" id="videoStatus"></div></div>'
                          '<script>(()=>{const post=(u)=>fetch(u,{method:"POST"}).then(r=>r.text());'
                          f'const v="{v}";const s=document.getElementById("saveVideo");s.onclick=()=>post("/keep/"+v).then(t=>{{s.textContent=t.includes("Remove")?"✓ Saved":"＋ Save video";s.classList.toggle("primary",t.includes("Remove"));}});'
                          'document.getElementById("likeChannel").onclick=()=>post("/chan?v="+v).then(t=>document.getElementById("videoStatus").textContent=t);'
                          'document.getElementById("downloadVideo").onclick=()=>post("/save/"+v).then(t=>{const s=document.getElementById("videoStatus");s.textContent=t; if(t.startsWith("Downloading")){const timer=setInterval(()=>fetch("/status/"+v).then(r=>r.text()).then(x=>{s.textContent=x;if(!x.startsWith("Downloading"))clearInterval(timer)}),2500)}});})();</script>')
            body = '<div class="player-wrap">' + body + '</div>' + tools_html
        else:
            body = '<div class="empty"><b>This video cannot be played here</b>' + body + '</div>'
        return _page_shell(body, "watch", q)  # "home" দিলে ভিডিওর জায়গায় quote বসে যায়

    # Channel page.
    if ch:
        base = channel_url(unquote(ch))
        if not base:
            body = '<div class="empty"><b>Channel not found</b>Paste a valid YouTube channel URL or @handle.</div>'
        else:
            root = base[:-7]
            name = d.get("channels", {}).get(root) or channel_info(channel_from(root))[1] or root.rsplit("/", 1)[-1]
            saved = root in d.get("channels", {})
            body = (f'<div class="channel-head"><div class="channel-avatar">{logo_html(channel_from(root), name)}</div><div><h1>{html.escape(name)}</h1>'
                    '<p>Channel library</p></div></div>'
                    f'<div class="tabs"><button id="toggleChannel">{"♥ Liked" if saved else "♡ Like channel"}</button>'
                    f'<a href="/?ch={quote(root, safe="")}">Videos</a><a href="/?ch={quote(root, safe="")}&tab=playlists">Playlists</a></div>'
                    + (channel_page(root, args.get("tab", [""])[0])))
            body += ('<script>document.getElementById("toggleChannel")?.addEventListener("click",()=>fetch("/chan?u=' + quote(root, safe="") + '",{method:"POST"}).then(r=>r.text()).then(t=>document.getElementById("toggleChannel").textContent=t.includes("Remove")?"♥ Liked":"♡ Like channel"));</script>')
        return _page_shell(body, "channels", q)

    # Search: links first, then channel, playlist, topic.
    if q:
        if blocked(q):
            body = '<div class="empty"><b>Search blocked</b>FocusLook is designed to keep browsing study-focused.</div>'
            return _page_shell(body, "home", q)
        if FB.fullmatch(q):
            body = '<h1 class="page-title">Video</h1><div class="player-wrap">' + facebook(q) + '</div>'
            return _page_shell(body, "home", q)
        video_id = _extract_youtube_video_id(q)
        if video_id:
            return page('/?v=' + video_id, class_ids)
        if re.search(r"youtube\.com/playlist\?\S*list=([\w-]+)", q):
            pid = re.search(r"youtube\.com/playlist\?\S*list=([\w-]+)", q)[1]
            body = playlist_page(pid)
            save_btn = f'<div class="video-tools"><button id="savePlaylist">＋ Save playlist</button><span id="playlistStatus" class="status"></span></div>'
            body = save_btn + body + f'<script>document.getElementById("savePlaylist").onclick=()=>fetch("/api/save-playlist?id={pid}",{{method:"POST"}}).then(r=>r.text()).then(t=>document.getElementById("playlistStatus").textContent=t);</script>'
            return _page_shell(body, "playlists", q)
        cpath = channel_from(q)
        if cpath:
            return page('/?ch=' + quote(cpath, safe=""), class_ids)
        # Public direct media URLs can be played by the browser; streaming/provider pages need their own embed support.
        if re.match(r"https://", q, re.I) and re.search(r"\.(?:mp4|webm|ogg)(?:$|\?)", q, re.I):
            src = html.escape(q, quote=True)
            body = f'<h1 class="page-title">Video link</h1><div class="player-wrap"><video controls autoplay playsinline src="{src}"></video></div>'
            return _page_shell(body, "home", q)
        results = cards(videos_from(f"ytsearch40:{q}"))
        body = f'<h1 class="page-title">Search results</h1><p class="sub">Results for “{html.escape(q)}”</p>{results}'
        return _page_shell(body, "home", q)

    # Library pages.
    if view == "saved":
        content = "".join(_video_card(x, True) for x in d.get("saved", []))
        body = '<h1 class="page-title">Saved videos</h1><p class="sub">Videos you saved for later.</p>' + (f'<div class="grid">{content}</div>' if content else '<div class="empty"><b>No saved videos yet</b>Use “Save video” while watching.</div>')
    elif view == "recent":
        content = "".join(_video_card(x, True, True) for x in d.get("recent", []))
        clear = '<div class="video-tools"><button class="danger" data-action="clear-recent">Clear recent history</button></div>' if content else ""
        body = '<h1 class="page-title">Recent videos</h1><p class="sub">Your recently watched videos. Remove one item or clear the list.</p>' + clear + (f'<div class="grid">{content}</div>' if content else '<div class="empty"><b>No recent videos</b>Videos you open will appear here.</div>')
    elif view == "channels":
        content = "".join(_channel_card(u, n) for u, n in d.get("channels", {}).items())
        body = '<h1 class="page-title">Liked channels</h1><p class="sub">Channels you want to follow.</p>' + (f'<div class="grid">{content}</div>' if content else '<div class="empty"><b>No liked channels yet</b>Open a video and choose “Like channel”.</div>')
    elif view == "playlists":
        content = "".join(_playlist_card(pid, name) for pid, name in d.get("playlists", {}).items())
        body = '<h1 class="page-title">Saved playlists</h1><p class="sub">Your bookmarked YouTube playlists.</p>' + (f'<div class="grid">{content}</div>' if content else '<div class="empty"><b>No saved playlists yet</b>Open a public playlist and choose “Save playlist”.</div>')
    elif view == "downloads":
        offline = [f[:-4] for f in os.listdir(OFF) if re.fullmatch(r"[\w-]{11}\.mp4", f)] if os.path.isdir(OFF) else []
        content = "".join(_video_card(x, True) for x in offline)
        body = '<h1 class="page-title">Downloads</h1><p class="sub">Available offline videos.</p>' + (f'<div class="grid">{content}</div>' if content else '<div class="empty"><b>No downloads yet</b>Use Download on a supported public video.</div>')
    else:
        recent = "".join(_video_card(x) for x in d.get("recent", [])[:8])
        saved = "".join(_video_card(x) for x in d.get("saved", [])[:8])
        channels = "".join(_channel_card(u, n) for u, n in list(d.get("channels", {}).items())[:4])
        body = ('<h1 class="page-title">Your study library</h1><p class="sub">Find lessons, keep useful videos, and continue where you left off.</p>'
                + _section("Continue watching", "".join(_video_card(v) for v, (t, total) in d.get("progress", {}).items() if total and 5 < t < total - 10))
                + _section("Recent videos", recent, "/?view=recent")
                + _section("Saved videos", saved, "/?view=saved")
                + _section("Liked channels", channels, "/?view=channels"))
        if not (recent or saved or channels):
            body += '<div class="empty"><b>Your library is ready</b>Search for a study topic or paste a supported video link above. Save videos and channels to find them here later.</div>'
    return _page_shell(body, view or "home", q)


def download(v):
    """Download a public video only when yt-dlp exposes an ordinary downloadable stream."""
    os.makedirs(OFF, exist_ok=True)
    error = "No permitted MP4 download was exposed by the source."
    try:
        cmd = [YTDLP, "--no-playlist", "--newline", "--no-warnings", "-f", "bv*+ba/b[ext=mp4]/b[ext=mp4]",
               "--merge-output-format", "mp4", "--remux-video", "mp4", "-o", OFF + "%(id)s.%(ext)s",
               "--", "https://www.youtube.com/watch?v=" + v]
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        for line in p.stdout:
            m = re.search(r"\[download\]\s+([\d.]+)%", line)
            if m:
                DL[v] = f"Downloading… {m[1]}%"
            elif "ERROR:" in line:
                error = line.strip()[:220]
        code = p.wait()
        if code == 0 and os.path.exists(OFF + v + ".mp4"):
            DL[v] = "✓ Downloaded"
            return
        if code == 0:
            error = "The source did not produce an MP4 file."
    except OSError as e:
        error = str(e)[:220]
    DL[v] = "Download failed: " + error


def handler(read):
    class Player(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def local(self):
            return self.headers.get("Host") == "127.0.0.1:8765"

        def reply(self, text, code=200, content_type="text/plain; charset=utf-8"):
            data = text.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)

        def _origin_ok(self):
            return self.local() and self.headers.get("Origin") == "http://127.0.0.1:8765"

        def do_POST(self):
            u = urlparse(self.path)
            if not self._origin_ok():
                return self.reply("Not allowed", 403)
            if u.path == "/chan":
                return self.reply(toggle_channel({k: v[0] for k, v in parse_qs(u.query).items()}))
            m = re.fullmatch(r"/(save|keep|progress)/([\w-]{11})", u.path)
            if m:
                act, vid = m.groups()
                if act == "progress":
                    q = parse_qs(u.query)
                    try:
                        pos = [max(0, int(q["t"][0])), max(0, int(q["d"][0]))]
                    except (KeyError, ValueError):
                        return self.reply("Bad request", 400)
                    db(lambda d: d["progress"].update({vid: pos}))
                    return self.reply("ok")
                if act == "keep":
                    saved = db().get("saved", [])
                    if vid in saved:
                        db(lambda d: d["saved"].remove(vid))
                        return self.reply("Save video")
                    db(lambda d: d["saved"].append(vid))
                    return self.reply("Remove from Saved")
                if not DL.get(vid, "").startswith("Downloading") and not os.path.exists(OFF + vid + ".mp4"):
                    DL[vid] = "Downloading…"
                    threading.Thread(target=download, args=(vid,), daemon=True).start()
                return self.reply("✓ Downloaded" if os.path.exists(OFF + vid + ".mp4") else DL.get(vid, "Downloading…"))

            if u.path.startswith("/api/"):
                action = u.path.rsplit("/", 1)[-1]
                ident = parse_qs(u.query).get("id", [""])[0]
                if action == "delete-recent" and _safe_video_id(ident):
                    db(lambda d: d.update(recent=[x for x in d.get("recent", []) if x != ident]))
                    return self.reply("ok")
                if action == "clear-recent":
                    db(lambda d: d.update(recent=[]))
                    return self.reply("ok")
                if action == "remove-saved" and _safe_video_id(ident):
                    db(lambda d: d.update(saved=[x for x in d.get("saved", []) if x != ident]))
                    return self.reply("ok")
                if action == "unlike-channel":
                    db(lambda d: d.setdefault("channels", {}).pop(ident, None))
                    return self.reply("ok")
                if action == "delete-playlist":
                    db(lambda d: d.setdefault("playlists", {}).pop(ident, None))
                    return self.reply("ok")
                if action == "save-playlist" and re.fullmatch(r"[\w-]+", ident):
                    url = "https://www.youtube.com/playlist?list=" + ident
                    title = PLT.get(url, "Saved playlist")
                    if title == "NA" or blocked(title):
                        title = "Saved playlist"
                    db(lambda d: d.setdefault("playlists", {}).update({ident: title}))
                    return self.reply("✓ Playlist saved")
            return self.reply("Not found", 404)

        def do_GET(self):
            if not self.local():
                return self.reply("Not allowed", 403)
            m = re.fullmatch(r"/status/([\w-]{11})", self.path)
            if m:
                return self.reply(DL.get(m[1], ""))
            m = re.fullmatch(r"/age/([\w-]{11})", self.path)
            if m:
                if not age(m[1]):
                    fetch_length(m[1])
                return self.reply(meta(m[1]))
            m = re.fullmatch(r"/file/([\w-]{11})", self.path)
            if m:
                filename = OFF + m[1] + ".mp4"
                try:
                    size = os.path.getsize(filename)
                    r = re.match(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
                    start = int(r[1]) if r else 0
                    end = min(int(r[2]), size - 1) if r and r[2] else size - 1
                    if start >= size or end < start:
                        return self.reply("Range not satisfiable", 416)
                    self.send_response(206 if r else 200)
                    self.send_header("Content-Type", "video/mp4")
                    self.send_header("Accept-Ranges", "bytes")
                    if r:
                        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                    self.send_header("Content-Length", str(end - start + 1))
                    self.end_headers()
                    with open(filename, "rb") as f:
                        f.seek(start)
                        remaining = end - start + 1
                        while remaining:
                            chunk = f.read(min(65536, remaining))
                            if not chunk:
                                break
                            self.wfile.write(chunk)
                            remaining -= len(chunk)
                except OSError:
                    return self.reply("File not found", 404)
                return
            return self.reply(page(self.path, read("videos").split()), content_type="text/html; charset=utf-8")

    return Player

# Show the complete playlist size as well as the number of study videos available.
def playlist_page(pid):
    url = "https://www.youtube.com/playlist?list=" + pid
    rows = videos_from(url)
    good = study_rows(rows)
    items = "".join(
        f'<a class="playlist-row" href="/?v={r[0]}"><i>{n}</i>{thumb(r[0])}'
        f'<span><b class="row-title">{html.escape(r[5])}</b>'
        f'<small>{html.escape("" if r[4] == "NA" else r[4])} · {age(r[0])}</small></span></a>'
        for n, r in enumerate(good, 1)
    )
    hidden = len(rows) - len(good)
    title = PLT.get(url, "Playlist")
    title = "Playlist" if title == "NA" or blocked(title) else title
    count_line = f'{len(rows)} videos total · {len(good)} study videos available'
    if hidden:
        count_line += f' · {hidden} hidden by FocusLook filter'
    return (f'<div class="playlist-head"><div><h1>{html.escape(title)}</h1>'
            f'<p>{count_line}</p></div></div><div class="playlist-list">{items}</div>')


# ---- Free offline library: direct, publicly downloadable media files only ----
# This deliberately does not extract streams from YouTube/Facebook pages or bypass
# login, DRM, paywalls, or platform download restrictions.
import hashlib, ipaddress, mimetypes, socket, urllib.error
from urllib.request import HTTPRedirectHandler, build_opener
from urllib.parse import unquote as _url_unquote

DIRECT_DIR = os.path.join(OFF, "direct")
DIRECT_META = os.path.join(DIRECT_DIR, "library.json")
DIRECT_DL = {}
DIRECT_LOCK = threading.Lock()
DIRECT_EXTS = {".mp4", ".webm", ".ogg", ".ogv", ".mov", ".m4v"}
DIRECT_MAX_BYTES = 4 * 1024 * 1024 * 1024


def _direct_key(url):
    return hashlib.sha256(url.encode("utf-8")).hexdigest()[:24]


def _public_media_url(url):
    try:
        u = urlsplit(url)
        if u.scheme not in ("http", "https") or not u.hostname or u.username or u.password:
            return False
        host = u.hostname.encode("idna").decode("ascii")
        if host.lower() in {"localhost", "localhost.localdomain"}:
            return False
        addresses = socket.getaddrinfo(host, u.port or (443 if u.scheme == "https" else 80), type=socket.SOCK_STREAM)
        return bool(addresses) and all(ipaddress.ip_address(x[4][0]).is_global for x in addresses)
    except (ValueError, OSError, UnicodeError):
        return False


class _PublicRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _public_media_url(newurl):
            raise urllib.error.URLError("Redirect to a non-public address was blocked")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _direct_library():
    try:
        with open(DIRECT_META, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _direct_save(url):
    key = _direct_key(url)
    with DIRECT_LOCK:
        if DIRECT_DL.get(key, "").startswith("Downloading"):
            return key
        DIRECT_DL[key] = "Downloading… 0%"
    def worker():
        os.makedirs(DIRECT_DIR, exist_ok=True)
        part = os.path.join(DIRECT_DIR, key + ".part")
        try:
            if not _public_media_url(url):
                raise ValueError("Only public HTTP(S) video-file links are supported.")
            opener = build_opener(_PublicRedirect())
            req = Request(url, headers={"User-Agent": "FocusLook/1.0", "Accept": "video/*,application/octet-stream;q=0.8"})
            with opener.open(req, timeout=25) as response:
                final_url = response.geturl()
                if not _public_media_url(final_url):
                    raise ValueError("The download source redirected to a blocked address.")
                ctype = response.headers.get_content_type().lower()
                path_ext = os.path.splitext(urlsplit(final_url).path)[1].lower()
                ext = path_ext if path_ext in DIRECT_EXTS else mimetypes.guess_extension(ctype) or ""
                if ext == ".mp4v": ext = ".mp4"
                if ext not in DIRECT_EXTS or not (ctype.startswith("video/") or ctype == "application/octet-stream"):
                    raise ValueError("This link did not return a supported video file (MP4, WebM, OGG, MOV).")
                total = int(response.headers.get("Content-Length") or 0)
                if total > DIRECT_MAX_BYTES:
                    raise ValueError("Video is larger than the 4 GB offline limit.")
                title = _url_unquote(os.path.basename(urlsplit(final_url).path)) or ("Offline video" + ext)
                title = title[:120]
                done = 0
                with open(part, "wb") as out:
                    while True:
                        chunk = response.read(1024 * 1024)
                        if not chunk: break
                        done += len(chunk)
                        if done > DIRECT_MAX_BYTES:
                            raise ValueError("Video exceeded the 4 GB offline limit.")
                        out.write(chunk)
                        pct = int(done * 100 / total) if total else 0
                        DIRECT_DL[key] = f"Downloading… {pct}%" if total else f"Downloading… {done // (1024*1024)} MB"
                if done == 0:
                    raise ValueError("The video file was empty.")
            final_name = key + ext
            os.replace(part, os.path.join(DIRECT_DIR, final_name))
            library = _direct_library()
            library[key] = {"file": final_name, "title": title, "url": url, "size": done, "type": ctype}
            with open(DIRECT_META + ".tmp", "w", encoding="utf-8") as f:
                json.dump(library, f, ensure_ascii=False, indent=2)
            os.replace(DIRECT_META + ".tmp", DIRECT_META)
            DIRECT_DL[key] = "✓ Saved for offline playback"
        except Exception as e:
            try: os.remove(part)
            except OSError: pass
            DIRECT_DL[key] = "Download failed: " + str(e)[:220]
    threading.Thread(target=worker, daemon=True).start()
    return key


def _direct_mime(filename):
    return mimetypes.guess_type(filename)[0] or "application/octet-stream"


_previous_page_for_direct = page

def page(path, class_ids):
    parsed = urlparse(path)
    args = parse_qs(parsed.query)
    query = args.get("q", [""])[0].strip()
    if parsed.path == "/direct-play/" + (args.get("id", [""])[0]):
        pass
    if parsed.path.startswith("/direct-play/"):
        key = parsed.path.rsplit("/", 1)[-1]
        meta = _direct_library().get(key)
        if not re.fullmatch(r"[a-f0-9]{24}", key) or not meta:
            return _page_shell('<div class="empty"><b>Offline video not found</b></div>', "downloads")
        title = html.escape(meta.get("title", "Offline video"))
        player = f'<h1 class="page-title">{title}</h1><p class="sub">Available offline on this device.</p><div class="player-wrap"><video controls autoplay playsinline src="/direct-file/{key}" style="width:100%;border-radius:14px;background:#000"></video></div>'
        return _page_shell(player, "downloads")
    if args.get("view", [""])[0] == "downloads":
        library = _direct_library()
        direct_cards = []
        for key, meta in library.items():
            title = html.escape(meta.get("title", "Offline video"))
            size = int(meta.get("size", 0))
            size_text = f"{size / (1024*1024):.1f} MB"
            direct_cards.append(f'<article class="video-card"><a href="/direct-play/{key}"><div class="thumb" style="display:grid;place-items:center;color:#b8c9e3;font-size:38px">▶</div><h3>{title}</h3></a><div class="video-meta">{size_text} · Offline</div><div class="card-actions"><button class="danger" data-action="delete-direct" data-id="{key}">Delete</button></div></article>')
        base = _previous_page_for_direct(path, class_ids)
        if direct_cards:
            block = '<div class="section-head"><h2>Direct video files</h2></div><div class="grid">' + ''.join(direct_cards) + '</div>'
            base = base.replace('</main>', block + '</main>')
        return base
    if query and re.match(r"^https?://", query, re.I) and re.search(r"\.(?:mp4|webm|ogg|ogv|mov|m4v)(?:$|[?#])", query, re.I):
        key = _direct_key(query)
        meta = _direct_library().get(key)
        status = DIRECT_DL.get(key, "")
        if meta:
            content = f'<video controls playsinline src="/direct-file/{key}" style="width:100%;max-width:960px;border-radius:14px;background:#000"></video><p class="sub">Already saved for offline playback.</p>'
        else:
            content = '<video controls playsinline preload="metadata" src="' + html.escape(query, quote=True) + '" style="width:100%;max-width:960px;border-radius:14px;background:#000"></video>'
        status_html = html.escape(status)
        body = (f'<h1 class="page-title">Direct video</h1><p class="sub">Public video-file link</p><div class="player-wrap">{content}</div>'
                f'<div class="video-tools"><button class="primary" id="directDownload">↓ Save for offline</button><span id="directStatus" class="status">{status_html}</span></div>'
                f'<script>(()=>{{const key="{key}",url={json.dumps(query)};const b=document.getElementById("directDownload"),s=document.getElementById("directStatus");b.onclick=()=>{{b.disabled=true;s.textContent="Starting…";fetch("/direct-save",{{method:"POST",headers:{{"Content-Type":"application/x-www-form-urlencoded"}},body:"url="+encodeURIComponent(url)}}).then(r=>r.text()).then(k=>{{const timer=setInterval(()=>fetch("/direct-status/"+k).then(r=>r.text()).then(t=>{{s.textContent=t;if(!t.startsWith("Downloading")){{clearInterval(timer);b.disabled=false;}}}}),1200);}}).catch(e=>{{s.textContent="Download failed";b.disabled=false;}});}};}})();</script>')
        return _page_shell(body, "home", query)
    return _previous_page_for_direct(path, class_ids)


_previous_handler_for_direct = handler

def handler(read):
    Base = _previous_handler_for_direct(read)
    class OfflinePlayer(Base):
        def do_POST(self):
            u = urlparse(self.path)
            if not self._origin_ok():
                return self.reply("Not allowed", 403)
            # YouTube page extraction is intentionally not used for offline downloads.
            if re.fullmatch(r"/save/[\w-]{11}", u.path):
                return self.reply("YouTube does not expose a permitted video-file download here. Use a creator-provided direct MP4/WebM link, or the platform's official offline feature.")
            if u.path == "/direct-save":
                try:
                    n = int(self.headers.get("Content-Length", "0"))
                    if n <= 0 or n > 8192: return self.reply("Invalid URL", 400)
                    form = parse_qs(self.rfile.read(n).decode("utf-8", "replace"))
                    url = form.get("url", [""])[0]
                    if not re.match(r"^https?://", url, re.I): return self.reply("Only HTTP(S) URLs are supported", 400)
                    return self.reply(_direct_save(url))
                except Exception as e:
                    return self.reply("Download failed: " + str(e)[:180], 400)
            if u.path.startswith("/api/") and u.path.rsplit("/", 1)[-1] == "delete-direct":
                key = parse_qs(u.query).get("id", [""])[0]
                meta = _direct_library()
                item = meta.get(key) if re.fullmatch(r"[a-f0-9]{24}", key) else None
                if not item: return self.reply("not found", 404)
                try: os.remove(os.path.join(DIRECT_DIR, item["file"]))
                except OSError: pass
                meta.pop(key, None)
                with open(DIRECT_META + ".tmp", "w", encoding="utf-8") as f: json.dump(meta, f, ensure_ascii=False, indent=2)
                os.replace(DIRECT_META + ".tmp", DIRECT_META)
                return self.reply("ok")
            return super().do_POST()

        def do_GET(self):
            if not self.local(): return self.reply("Not allowed", 403)
            m = re.fullmatch(r"/direct-status/([a-f0-9]{24})", self.path)
            if m: return self.reply(DIRECT_DL.get(m[1], ""))
            m = re.fullmatch(r"/direct-file/([a-f0-9]{24})", self.path)
            if m:
                meta = _direct_library().get(m[1])
                if not meta: return self.reply("File not found", 404)
                filename = os.path.join(DIRECT_DIR, meta.get("file", ""))
                try:
                    size = os.path.getsize(filename)
                    r = re.match(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
                    start = int(r[1]) if r else 0
                    end = min(int(r[2]), size - 1) if r and r[2] else size - 1
                    if start >= size or end < start: return self.reply("Range not satisfiable", 416)
                    self.send_response(206 if r else 200)
                    self.send_header("Content-Type", _direct_mime(filename))
                    self.send_header("Accept-Ranges", "bytes")
                    self.send_header("Content-Length", str(end-start+1))
                    if r: self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                    self.end_headers()
                    with open(filename, "rb") as f:
                        f.seek(start); remaining = end-start+1
                        while remaining:
                            chunk=f.read(min(65536, remaining))
                            if not chunk: break
                            self.wfile.write(chunk); remaining-=len(chunk)
                except OSError: return self.reply("File not found", 404)
                return
            return super().do_GET()
    return OfflinePlayer


# Include direct-file downloads in the Downloads navigation badge.
_base_shell_direct = _page_shell
def _page_shell(body, active="home", query=""):
    rendered = _base_shell_direct(body, active, query)
    try:
        count = len(_direct_library())
        old = len([x for x in os.listdir(OFF) if re.fullmatch(r"[\w-]{11}\.mp4", x)]) if os.path.isdir(OFF) else 0
        rendered = re.sub(r'(Downloads<span class="count">)\d+(</span>)', rf'\g<1>{old + count}\g<2>', rendered, count=1)
    except Exception:
        pass
    return rendered

# ---- Final compact interface: icon-only navigation + focused home ----
# UI-only changes. The existing guard.py, extension rules, study filters,
# download permissions, and lock enforcement are intentionally untouched.
_BASE_COMPACT_SHELL = _page_shell
_COMPACT_ICONS = {
    "Home": '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1z"/></svg>',
    "Saved videos": '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3h12a1 1 0 0 1 1 1v17l-7-4-7 4V4a1 1 0 0 1 1-1z"/></svg>',
    "Liked channels": '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20.8 8.8c0 5.1-8.8 10.2-8.8 10.2S3.2 13.9 3.2 8.8A4.5 4.5 0 0 1 12 6.5a4.5 4.5 0 0 1 8.8 2.3Z"/></svg>',
    "Recent": '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>',
    "Playlists": '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h11M4 11h11M4 16h7M18 14l4 2.5-4 2.5z"/></svg>',
    "Downloads": '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v12m-5-5 5 5 5-5M4 19v2h16v-2"/></svg>',
}
_COMPACT_CSS = r'''<style>
/* Compact, quiet UI: icon controls keep full accessible names and hover tooltips. */
.top-inner{max-width:1240px;padding:9px 18px;gap:12px}
.shell{max-width:1240px;padding:0 18px}
.brand{font-size:16px;gap:8px}.brand-mark{width:30px;height:30px;border-radius:9px}
.search{max-width:620px;gap:6px}.search input{padding:9px 13px;border-radius:9px;font-size:13px}
.search button,.home-link{width:38px;height:38px;min-width:38px;padding:0;display:inline-flex;align-items:center;justify-content:center;border-radius:10px;font-size:0}
.search button svg,.home-link svg,.nav a svg{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.home-link{color:var(--text)}.home-link span{display:none}
.nav{justify-content:center;flex-wrap:wrap;overflow:visible;gap:8px;padding:8px 0 10px}
.nav a{width:40px;height:38px;padding:0;display:inline-flex;align-items:center;justify-content:center;border:1px solid var(--line);border-radius:10px;background:#151a21;color:var(--muted);position:relative}
.nav a:hover,.nav a.active{background:#222b37;border-color:#56677f;color:var(--text)}
.nav a .count{position:absolute;right:-5px;top:-6px;min-width:16px;height:16px;padding:0 4px;display:grid;place-items:center;border-radius:99px;background:#dce8fa;color:#172233;font-size:9px;font-weight:800;margin:0;border:1px solid #101318}
.nav .sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
.nav a[title]:hover:after,.home-link[title]:hover:after,.search button[title]:hover:after{content:attr(title);position:absolute;z-index:60;top:calc(100% + 9px);left:50%;transform:translateX(-50%);white-space:nowrap;padding:5px 8px;border:1px solid var(--line);border-radius:7px;background:#242c37;color:#f2f4f7;font-size:11px;font-weight:600;box-shadow:0 8px 24px #0008;pointer-events:none}
.search button{position:relative}.home-link{position:relative}
.home-quote{min-height:calc(100vh - 142px);display:grid;place-items:center;text-align:center;padding:24px 12px}
.home-quote-inner{max-width:620px}.home-quote .mark{width:34px;height:3px;margin:0 auto 22px;background:#dce8fa;border-radius:5px;opacity:.9}
.home-quote p{margin:0;color:#e8edf5;font-size:clamp(22px,3.3vw,34px);font-weight:650;letter-spacing:-1.1px;line-height:1.28}
.video-tools button,.card-actions button{border-radius:9px}
@media(max-width:760px){.top-inner{padding:8px 12px;gap:8px}.shell{padding:0 12px}.search{order:initial;flex:1;max-width:none}.search input{padding:9px 10px}.nav{justify-content:space-between}.home-quote{min-height:calc(100vh - 150px)}}
</style>'''

def _page_shell(body, active="home", query=""):
    # Empty landing page contains only the requested sentence. Search results
    # remain visible because they have a non-empty query.
    if active == "home" and not query:
        body = '<section class="home-quote"><div class="home-quote-inner"><div class="mark"></div><p>Before you quit, remember why you started.</p></div></section>'
    rendered = _BASE_COMPACT_SHELL(body, active, query)
    rendered = rendered.replace('</head>', _COMPACT_CSS + '</head>', 1)
    # Replace text navigation with compact SVG icon buttons; title is the tooltip.
    for name, icon in _COMPACT_ICONS.items():
        pattern = re.compile(r'(<a class="[^"]*" href="[^"]*">)' + re.escape(name) + r'((?:<span class="count">.*?</span>)?</a>)')
        rendered = pattern.sub(lambda m, n=name, svg=icon: m.group(1)[:-1] + f' title="{html.escape(n, quote=True)}" aria-label="{html.escape(n, quote=True)}">' + svg + f'<span class="sr-only">{html.escape(n)}</span>' + m.group(2), rendered, count=1)
    rendered = re.sub(r'<span class="count">.*?</span>', '', rendered)
    rendered = rendered.replace('⌂ <span>Home</span>', '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1z"/></svg>')
    rendered = rendered.replace('<a class="home-link" href="/">', '<a class="home-link" href="/" title="Home" aria-label="Home">')
    rendered = rendered.replace('<button class="primary" type="submit">Search</button>', '<button class="primary" type="submit" title="Search" aria-label="Search"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.8" cy="10.8" r="6.8"/><path d="m16 16 5 5"/></svg></button>')
    return rendered

# ---- Offline PDF library: public direct PDF URLs only ----
# Saves directly downloadable PDFs locally for offline reading.
PDF_DIR = os.path.join(HOME, 'pdfs')
PDF_META = os.path.join(PDF_DIR, 'library.json')
PDF_DL = {}
PDF_LOCK = threading.Lock()
PDF_MAX_BYTES = 100 * 1024 * 1024


def _pdf_key(url):
    return hashlib.sha256(url.encode('utf-8')).hexdigest()[:24]


def _pdf_library():
    try:
        with open(PDF_META, encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _pdf_save(url):
    key = _pdf_key(url)
    with PDF_LOCK:
        if PDF_DL.get(key, '').startswith('Downloading'):
            return key
        PDF_DL[key] = 'Downloading… 0%'

    def worker():
        os.makedirs(PDF_DIR, exist_ok=True)
        part = os.path.join(PDF_DIR, key + '.part')
        try:
            if not _public_media_url(url):
                raise ValueError('Only public HTTP(S) PDF links are supported.')
            opener = build_opener(_PublicRedirect())
            req = Request(url, headers={'User-Agent': 'FocusLook/1.0', 'Accept': 'application/pdf,application/octet-stream;q=0.8'})
            with opener.open(req, timeout=30) as response:
                final_url = response.geturl()
                if not _public_media_url(final_url):
                    raise ValueError('Redirect to a non-public address was blocked.')
                total = int(response.headers.get('Content-Length') or 0)
                if total > PDF_MAX_BYTES:
                    raise ValueError('PDF is larger than the 100 MB offline limit.')
                done, first = 0, b''
                with open(part, 'wb') as out:
                    while True:
                        chunk = response.read(256 * 1024)
                        if not chunk:
                            break
                        if len(first) < 5:
                            first += chunk[:5-len(first)]
                        done += len(chunk)
                        if done > PDF_MAX_BYTES:
                            raise ValueError('PDF exceeded the 100 MB offline limit.')
                        out.write(chunk)
                        pct = int(done * 100 / total) if total else 0
                        PDF_DL[key] = f'Downloading… {pct}%' if total else f'Downloading… {done // (1024*1024)} MB'
                if done == 0 or first != b'%PDF-':
                    raise ValueError('This link did not return a valid PDF file.')
                title = _url_unquote(os.path.basename(urlsplit(final_url).path)) or 'Saved document.pdf'
                if not title.lower().endswith('.pdf'):
                    title += '.pdf'
                title = title[:140]
            final_name = key + '.pdf'
            os.replace(part, os.path.join(PDF_DIR, final_name))
            library = _pdf_library()
            library[key] = {'file': final_name, 'title': title, 'url': url, 'size': done}
            with open(PDF_META + '.tmp', 'w', encoding='utf-8') as f:
                json.dump(library, f, ensure_ascii=False, indent=2)
            os.replace(PDF_META + '.tmp', PDF_META)
            PDF_DL[key] = '✓ Saved for offline reading'
        except Exception as e:
            try:
                os.remove(part)
            except OSError:
                pass
            PDF_DL[key] = 'Save failed: ' + str(e)[:200]

    threading.Thread(target=worker, daemon=True).start()
    return key


def _pdf_custom_page(path):
    parsed = urlparse(path)
    args = parse_qs(parsed.query)
    if parsed.path.startswith('/pdf-view/'):
        key = parsed.path.rsplit('/', 1)[-1]
        meta = _pdf_library().get(key)
        if not re.fullmatch(r'[a-f0-9]{24}', key) or not meta:
            return _page_shell('<div class="empty"><b>PDF not found</b></div>', 'pdfs')
        title = html.escape(meta.get('title', 'Saved PDF'))
        body = (f'<h1 class="page-title">{title}</h1><p class="sub">Saved on this device · available offline</p>'
                f'<iframe src="/pdf-file/{key}" title="{title}" style="width:100%;height:78vh;border:1px solid var(--line);border-radius:12px;background:#fff"></iframe>')
        return _page_shell(body, 'pdfs')
    if args.get('view', [''])[0] == 'pdfs':
        cards = []
        for key, meta in _pdf_library().items():
            title = html.escape(meta.get('title', 'Saved PDF'))
            size = int(meta.get('size', 0))
            cards.append(
                f'<article class="video-card"><a href="/pdf-view/{key}">'
                f'<div class="thumb" style="display:grid;place-items:center;color:#dce8fa;font-size:38px">PDF</div>'
                f'<h3>{title}</h3></a><div class="video-meta">{size/(1024*1024):.1f} MB · Offline</div>'
                f'<div class="card-actions"><button class="danger" data-action="delete-pdf" data-id="{key}">Delete</button></div></article>')
        form = '''<form id="pdfSaveForm" class="video-tools" style="max-width:1000px;margin:16px auto">
          <input id="pdfUrl" type="url" required placeholder="Paste a direct PDF link (https://…/document.pdf)" style="flex:1;min-width:240px">
          <button class="primary" type="submit">Save PDF</button><span id="pdfStatus" class="status"></span>
        </form>
        <p class="sub">Only public, direct PDF file links are supported. Maximum size: 100 MB. Saved PDFs stay on this device for offline reading.</p>
        <script>
        (()=>{const f=document.getElementById('pdfSaveForm'),u=document.getElementById('pdfUrl'),s=document.getElementById('pdfStatus');
        f.addEventListener('submit',e=>{e.preventDefault();const b=f.querySelector('button');b.disabled=true;s.textContent='Starting…';
        fetch('/pdf-save',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'url='+encodeURIComponent(u.value)})
        .then(r=>r.text()).then(k=>{if(!/^[a-f0-9]{24}$/.test(k)){s.textContent=k;b.disabled=false;return;}
        const t=setInterval(()=>fetch('/pdf-status/'+k).then(r=>r.text()).then(v=>{s.textContent=v;if(!v.startsWith('Downloading')){clearInterval(t);b.disabled=false;if(v.startsWith('✓'))setTimeout(()=>location.reload(),700);}}),1000);
        }).catch(()=>{s.textContent='Could not start saving.';b.disabled=false;});});
        document.querySelectorAll('[data-action="delete-pdf"]').forEach(b=>b.addEventListener('click',()=>{if(!confirm('Delete this saved PDF?'))return;
        fetch('/api/delete-pdf?id='+encodeURIComponent(b.dataset.id),{method:'POST'}).then(r=>r.text()).then(()=>location.reload());}));})();
        </script>'''
        body = ('<h1 class="page-title">PDF Library</h1><p class="sub">Save documents from a link and read them later without internet.</p>'
                + form + ('<div class="grid">' + ''.join(cards) + '</div>' if cards else '<div class="empty"><b>No saved PDFs yet</b>Paste a direct PDF link above to save your first document.</div>'))
        return _page_shell(body, 'pdfs')
    return None


_pdf_original_page = page
def page(path, class_ids):
    custom = _pdf_custom_page(path)
    if custom is not None:
        return custom
    return _pdf_original_page(path, class_ids)


_pdf_original_handler = handler
def handler(read):
    Base = _pdf_original_handler(read)

    class PDFPlayer(Base):
        def do_POST(self):
            u = urlparse(self.path)
            if not self._origin_ok():
                return self.reply('Not allowed', 403)
            if u.path == '/pdf-save':
                try:
                    n = int(self.headers.get('Content-Length', '0'))
                    if n <= 0 or n > 8192:
                        return self.reply('Invalid URL', 400)
                    form = parse_qs(self.rfile.read(n).decode('utf-8', 'replace'))
                    url = form.get('url', [''])[0].strip()
                    if not re.match(r'^https?://', url, re.I):
                        return self.reply('Only HTTP(S) PDF links are supported.', 400)
                    return self.reply(_pdf_save(url))
                except Exception as e:
                    return self.reply('Save failed: ' + str(e)[:160], 400)
            if u.path.startswith('/api/') and u.path.rsplit('/', 1)[-1] == 'delete-pdf':
                key = parse_qs(u.query).get('id', [''])[0]
                library = _pdf_library()
                item = library.get(key) if re.fullmatch(r'[a-f0-9]{24}', key) else None
                if not item:
                    return self.reply('not found', 404)
                try:
                    os.remove(os.path.join(PDF_DIR, item['file']))
                except OSError:
                    pass
                library.pop(key, None)
                os.makedirs(PDF_DIR, exist_ok=True)
                with open(PDF_META + '.tmp', 'w', encoding='utf-8') as f:
                    json.dump(library, f, ensure_ascii=False, indent=2)
                os.replace(PDF_META + '.tmp', PDF_META)
                return self.reply('ok')
            return super().do_POST()

        def do_GET(self):
            if not self.local():
                return self.reply('Not allowed', 403)
            m = re.fullmatch(r'/pdf-status/([a-f0-9]{24})', self.path)
            if m:
                return self.reply(PDF_DL.get(m[1], ''))
            m = re.fullmatch(r'/pdf-file/([a-f0-9]{24})', self.path)
            if m:
                meta = _pdf_library().get(m[1])
                if not meta:
                    return self.reply('PDF not found', 404)
                filename = os.path.join(PDF_DIR, meta.get('file', ''))
                try:
                    size = os.path.getsize(filename)
                    r = re.match(r'bytes=(\d+)-(\d*)', self.headers.get('Range', ''))
                    start = int(r[1]) if r else 0
                    end = min(int(r[2]), size - 1) if r and r[2] else size - 1
                    if start >= size or end < start:
                        return self.reply('Range not satisfiable', 416)
                    self.send_response(206 if r else 200)
                    self.send_header('Content-Type', 'application/pdf')
                    self.send_header('Content-Disposition', 'inline; filename="document.pdf"')
                    self.send_header('Accept-Ranges', 'bytes')
                    self.send_header('Content-Length', str(end - start + 1))
                    if r:
                        self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
                    self.end_headers()
                    with open(filename, 'rb') as f:
                        f.seek(start)
                        remaining = end - start + 1
                        while remaining:
                            chunk = f.read(min(65536, remaining))
                            if not chunk:
                                break
                            self.wfile.write(chunk)
                            remaining -= len(chunk)
                except OSError:
                    return self.reply('PDF file not found', 404)
                return
            return super().do_GET()

    return PDFPlayer


# Add a compact icon-only PDF Library shortcut to the existing navigation.
_pdf_previous_shell = _page_shell
_PDF_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 2h8l4 4v16H6z"/><path d="M14 2v5h5M8 12h8M8 16h8"/></svg>'
def _page_shell(body, active='home', query=''):
    rendered = _pdf_previous_shell(body, active, query)
    link = '<a class="nav-link" href="/?view=pdfs">PDF Library</a>'
    if 'href="/?view=pdfs"' not in rendered:
        rendered = rendered.replace('</nav>', link + '</nav>', 1)
    rendered = rendered.replace(link,
        '<a class="nav-link' + (' active' if active == 'pdfs' else '') + '" href="/?view=pdfs" title="PDF Library" aria-label="PDF Library">' + _PDF_ICON + '<span class="sr-only">PDF Library</span></a>')
    return rendered
