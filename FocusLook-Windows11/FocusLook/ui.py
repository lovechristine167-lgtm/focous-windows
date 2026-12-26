# নতুন ডিজাইন, search history/suggestion, Image on/off। built by codewithsiam
import html, json, os, re, time
from urllib.parse import parse_qs, quote, urlparse
from urllib.request import Request, urlopen
from functools import lru_cache
import player as P

CSS = """<style>
body{background:#0d1117;padding:0}
.hd{position:sticky;top:0;z-index:30;display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:8px 16px;background:#11161ef2;border-bottom:1px solid #232c3a}
.hd .nm{font-weight:800;font-size:16px}
form.sx{position:relative;display:flex;flex:1;gap:6px;min-width:200px;max-width:520px;margin:auto;padding:0;background:none;border:0}
form.sx input{flex:1;width:auto;min-width:0;padding:7px 14px;font-size:13px;border-radius:99px;background:#0d1117;border:1px solid #2d3848}
.ib,form.sx button.ib{width:34px;height:34px;padding:0;display:inline-grid;place-items:center;border-radius:10px;background:#181f2a;border:1px solid #2d3848;color:#9aa5b4}
.ib.on,.ib:hover{color:#fff;border-color:#4c8dff}.ib svg,#sg svg,.card-actions svg{width:16px;height:16px}
#sg{position:absolute;top:40px;left:0;right:40px;background:#181f2a;border:1px solid #2d3848;border-radius:14px;padding:6px 0;text-align:left;box-shadow:0 14px 34px #000a}
#sg div{display:flex;gap:10px;align-items:center;padding:7px 14px;cursor:pointer;font-size:13px}#sg div:hover,#sg div.sel{background:#242d3b}
#sg span{flex:1;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}#sg button{padding:0 6px;border:0;background:none;color:#9aa5b4}
.wrap{max-width:1180px;margin:auto;padding:4px 16px 20px}.page-title{font-size:20px;margin:14px 0 2px}.sub{margin-bottom:12px}
.grid{grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:12px}.video-card{position:relative}
.card-actions{position:absolute;top:6px;right:6px;padding:0}
.card-actions button{width:30px;height:30px;padding:0;display:grid;place-items:center;border:0;border-radius:50%;background:#000b;color:#fff}
.card-actions button:hover{background:#d9485f}
.player-wrap{max-width:min(960px,calc((100vh - 170px)*16/9));margin:10px auto 0}.video-tools{justify-content:center;margin:10px auto}
#shield.cover{display:grid;place-items:center;text-align:center}
.hero{position:relative;overflow:hidden;display:flex;align-items:center;min-height:calc(100vh - 120px);margin-top:10px;border-radius:20px;border:1px solid #232c3a;border-color:#4a2433;background:linear-gradient(120deg,#3a1020,#1c1017 55%,#10131a)}
.hero img{position:absolute;right:0;top:0;width:55%;height:100%;object-fit:cover;object-position:50% 45%;-webkit-mask-image:linear-gradient(90deg,transparent,#000 35%)}
.nobg .hero img{display:none}.hero div{position:relative;max-width:50%;padding:32px;text-align:left}
.hero h1{font-size:clamp(20px,2.4vw,30px);line-height:1.5;margin:0 0 14px}.hero p{color:#c3cede;font-size:15px;line-height:1.7;margin:0 0 10px}.hero b{color:#fff}.hero p.by{color:#f2b8c8;font-weight:700;margin-top:16px}.hero p{color:#e2d5da}.cf{background:#181f2a;color:#fff;border:1px solid #2d3848;border-radius:16px;padding:20px 24px;text-align:center}.cf::backdrop{background:#000a}.cf form{display:flex;gap:8px;justify-content:center;background:none;border:0;padding:0}.cf form button{padding:8px 18px;border-radius:99px;background:#242d3b;border:1px solid #2d3848}.cf form button[value=y]{background:#c93c54;border-color:#c93c54;color:#fff}@media(max-width:700px){.hero div{max-width:100%;background:#0d1117b3}}
footer{text-align:center;padding:10px;color:#77849a;font-size:12px}footer a{color:#8db4ff}
.video-card,.g .c{background:#151b25;border:1px solid #273143;border-radius:14px;overflow:hidden;transition:border-color .15s}
.video-card:hover,.g .c:hover{border-color:#4c8dff}.g .c b,.g .c small{padding:0 10px}.g .c b{display:block;margin-top:8px}.g .c small{display:block;padding-bottom:10px}
.thumb,.th{position:relative;aspect-ratio:16/9;overflow:hidden}.thumb img,.th img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.plc{position:absolute;right:8px;bottom:8px;z-index:2;padding:3px 9px;border-radius:7px;background:#000d;color:#fff;font-size:12px}
.card-actions{top:8px;right:8px;z-index:3}.card-actions button{width:34px;height:34px;border-radius:10px;background:#11161ee6;border:1px solid #ffffff26;color:#ff8c9b;cursor:pointer}
.card-actions button:hover{background:#d9485f;color:#fff}
dialog.cf{min-width:280px;text-align:center;box-shadow:0 20px 60px #000c}dialog.cf::backdrop{background:#0009}
dialog.cf button{margin:6px;padding:9px 20px;border-radius:10px;border:1px solid #2d3848;background:#242d3b;color:#fff;cursor:pointer}dialog.cf button[value=y]{background:#d9485f;border-color:#d9485f}
.video-tools{display:flex;flex-wrap:wrap;gap:10px;align-items:center}.video-tools button{padding:10px 18px;border-radius:99px;background:#181f2a;border:1px solid #2d3848;color:#fff;cursor:pointer}
.video-tools button:hover,.video-tools button.primary{background:#2563c9;border-color:#4c8dff}
</style>"""
JS = """<script>(()=>{
const $=s=>document.querySelector(s),post=u=>fetch(u,{method:'POST'}).then(r=>r.text());
const svg=d=>'<svg viewBox="0 0 24 24"><path d="'+d+'"/></svg>';
const IC={h:svg('M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M12 7v5l3 2'),v:svg('M8 5v14l11-7z'),s:svg('M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14M16 16l5 5')};
const ask=m=>new Promise(ok=>{const d=document.createElement('dialog');d.className='cf';d.innerHTML='<p></p><form method="dialog"><button value="">No</button><button value="y">Yes, delete</button></form>';
 d.firstChild.textContent=m;document.body.append(d);d.onclose=()=>{d.remove();ok(d.returnValue==='y')};d.showModal()});
const bg=()=>{const on=localStorage.bg!=='off';document.body.classList.toggle('nobg',!on);$('#bgb').classList.toggle('on',on)};
$('#bgb').onclick=()=>{localStorage.bg=localStorage.bg==='off'?'on':'off';bg()};bg();
for(const b of document.querySelectorAll('.card-actions button.danger')){b.innerHTML=svg('M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5M14 11v5');b.title='Remove';b.setAttribute('aria-label','Remove')}
document.addEventListener('click',async e=>{const b=e.target.closest('[data-action]');if(!b||b.dataset.action==='delete-pdf')return;
 const a=b.dataset.action;if(['unlike-channel','delete-recent','clear-recent','remove-saved'].includes(a)&&!await ask(a==='clear-recent'?'Delete all history?':'Delete this item?'))return;post('/api/'+a+'?id='+encodeURIComponent(b.dataset.id||'')).then(t=>{if(t==='ok')a==='clear-recent'?location.reload():(c=>c.animate([{opacity:1,scale:1},{opacity:0,scale:.8}],250).onfinish=()=>c.remove())(b.closest('article'))})});
const i=$('.sx input'),g=$('#sg');let n=0,sel=-1,timer;
function row(k,text,id){const r=document.createElement('div'),s=document.createElement('span');r.innerHTML=IC[k];s.textContent=text;r.append(s);
 r.go=()=>location.href=id?'/?v='+id:'/?q='+encodeURIComponent(text);r.onmousedown=e=>{e.preventDefault();r.go()};
 if(k==='h'){const x=document.createElement('button');x.type='button';x.textContent='✕';x.title='Remove';
  x.onmousedown=e=>{e.preventDefault();e.stopPropagation();ask('Delete this search?').then(y=>{i.focus();if(y)post('/api/del-search?id='+encodeURIComponent(text)).then(show)})};r.append(x)}return r}
function show(){const my=++n;fetch('/suggest?q='+encodeURIComponent(i.value)).then(r=>r.json()).then(l=>{if(my!==n||document.activeElement!==i)return;
 g.replaceChildren(...l.map(x=>row(...x)));sel=-1;
 if(!i.value&&l.length){const c=row('h','Clear all history');c.lastChild.remove();c.go=()=>ask('Delete all search history?').then(y=>{i.focus();if(y)post('/api/clear-search').then(show)});c.onmousedown=e=>{e.preventDefault();c.go()};g.append(c)}
 g.hidden=!l.length})}
i.oninput=()=>{clearTimeout(timer);timer=setTimeout(show,200)};i.onfocus=show;i.onblur=()=>g.hidden=true;
i.onkeydown=e=>{const r=g.children;if(e.key==='Escape')g.hidden=true;if(g.hidden||!r.length)return;
 if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();sel=(Math.max(sel,e.key==='ArrowUp'?0:-1)+(e.key==='ArrowDown'?1:-1)+r.length)%r.length;[...r].forEach((x,j)=>x.classList.toggle('sel',j===sel))}
 else if(e.key==='Enter'&&sel>=0){e.preventDefault();r[sel].go()}};
const pl=[...document.querySelectorAll('a[href*="playlist"]')].map(a=>[a,(decodeURIComponent(a.getAttribute('href')).match(/list=([\\w-]+)/)||[])[1]]).filter(x=>x[1]);
const next=async()=>{const x=pl.shift();if(!x)return;const box=x[0].querySelector('.thumb,.th');const t=document.createElement('span');t.className='plc';t.textContent='Counting…';(box||x[0]).append(t);
 const c=await fetch('/plinfo?id='+x[1]).then(r=>r.json()).catch(()=>({n:0}));t.textContent=c.n?c.n+' videos':'Count unavailable';
 if(box&&c.v){box.querySelector('img')?.remove();const m=new Image();m.alt='';m.src='https://i.ytimg.com/vi/'+c.v+'/mqdefault.jpg';box.prepend(m)}next()};next();next();next();
})()</script>"""

ANIM = r"""<style>
button,.ib,.tab,.tabs a{transition:translate .15s,scale .12s,box-shadow .2s,background-color .2s,border-color .2s,color .2s}
.ib:hover,.video-tools button:hover,.tabs a:hover,.tab:hover,dialog.cf button:hover{translate:0 -2px;box-shadow:0 6px 16px #4c8dff40}
button:active,.ib:active,.tabs a:active{scale:.92}.card-actions button:hover{scale:1.12}
.video-card,.g .c,.row-v,.hero{transition:translate .2s,box-shadow .2s,border-color .2s;animation:up .4s ease-out backwards}
.video-card:hover,.g .c:hover{translate:0 -4px;box-shadow:0 12px 28px #0008}
.grid>:nth-child(2),.g>:nth-child(2){animation-delay:.05s}.grid>:nth-child(3),.g>:nth-child(3){animation-delay:.1s}.grid>:nth-child(4),.g>:nth-child(4){animation-delay:.15s}.grid>:nth-child(n+5),.g>:nth-child(n+5){animation-delay:.2s}
.thumb img,.th img{transition:scale .3s}.video-card:hover img,.g .c:hover img{scale:1.06}
.wait{background:linear-gradient(100deg,#181f2a 30%,#2b3850 50%,#181f2a 70%) 0 0/300% 100%;animation:shine 1.3s linear infinite}
dialog.cf[open]{animation:pop .2s ease-out}
.busy{pointer-events:none;opacity:.8}.busy::after{content:"";display:inline-block;width:12px;height:12px;margin-left:8px;vertical-align:-2px;border:2px solid currentColor;border-right-color:transparent;border-radius:50%;animation:spin .7s linear infinite}
.card-actions .busy svg{display:none}.card-actions .busy::after{margin:0}
#ld{position:fixed;inset:0;z-index:999;display:grid;place-content:center;justify-items:center;gap:16px;background:#0d1117e6;color:#c3cede;opacity:0;visibility:hidden;transition:opacity .2s,visibility .2s}
#ld.show{opacity:1;visibility:visible;transition-delay:.15s}
.spin{width:64px;height:64px;border-radius:50%;background:conic-gradient(#4c8dff00,#4c8dff,#8b6cff);-webkit-mask:radial-gradient(farthest-side,#0000 calc(100% - 7px),#000 calc(100% - 6px));animation:spin .9s linear infinite}
.vload{position:absolute;inset:0;display:grid;place-items:center;pointer-events:none;z-index:5}.vload.off{display:none}
@keyframes up{from{opacity:0;translate:0 14px}}@keyframes pop{from{opacity:0;scale:.85}}@keyframes spin{to{rotate:360deg}}@keyframes shine{to{background-position:-300% 0}}
@media(prefers-reduced-motion:reduce){.video-card,.g .c,.row-v,.hero,dialog.cf[open],.wait{animation:none}}
</style><div id="ld" role="status"><div class="spin"></div><span>Please wait…</span></div>
<script>(()=>{
const ld=document.getElementById('ld');
addEventListener('beforeunload',()=>ld.classList.add('show'));
addEventListener('pageshow',()=>ld.classList.remove('show'));
addEventListener('keydown',e=>{if(e.key==='Escape')ld.classList.remove('show')});
let btn=null;
document.addEventListener('click',e=>{const b=e.target.closest('button,.ib,.tabs a,.tab');if(!b||b.closest('dialog'))return;btn=b;b.animate([{boxShadow:'0 0 0 0 #4c8dffaa'},{boxShadow:'0 0 0 12px #4c8dff00'}],450)},true);
const real=window.fetch.bind(window);
window.fetch=(u,o)=>{const r=real(u,o);if(btn&&o&&o.method==='POST'&&!String(u).startsWith('/progress')){const b=btn;btn=null;b.classList.add('busy');r.finally(()=>{b.classList.remove('busy');b.animate([{scale:1},{scale:1.18},{scale:1}],320)}).catch(()=>{})}return r};
for(const i of document.querySelectorAll('.thumb img,.th img'))if(!i.complete){const x=i.parentElement,end=()=>x.classList.remove('wait');x.classList.add('wait');i.addEventListener('load',end);i.addEventListener('error',end)}
const box=document.getElementById('box');
if(box){const v=document.createElement('div');v.className='vload';v.innerHTML='<div class="spin"></div>';box.append(v);const t0=Date.now();
 setInterval(()=>{let on=typeof ready!=='undefined'&&ready?p.getPlayerState()===3:Date.now()-t0<15000;if(document.getElementById('total').textContent.startsWith('Video cannot'))on=false;v.classList.toggle('off',!on);if(!(typeof ready!=='undefined'&&ready)&&Date.now()-t0>15000)document.getElementById('shield').textContent='YouTube player did not load. Check your internet and reload.'},200)}
})();</script>"""

def icon(d):
    return f'<svg viewBox="0 0 24 24"><path d="{d}"/></svg>'

def shell(body, active="home", query=""):
    body = tweak(body)
    body = body.replace("if(!confirm('Delete this saved PDF?'))return;", "")
    if active == "home" and not query:
        body = ('<section style="min-height:calc(100vh - 142px);display:grid;place-items:center;text-align:center;padding:24px">'
                '<p style="font-size:clamp(22px,3.3vw,34px);font-weight:650;color:#e8edf5">Before you quit, remember why you started.</p></section>')
    keys = [("home", "/", "Home"), ("saved", "/?view=saved", "Saved videos"), ("channels", "/?view=channels", "Liked channels"),
            ("recent", "/?view=recent", "Recent"), ("playlists", "/?view=playlists", "Playlists"), ("downloads", "/?view=downloads", "Downloads")]
    nav = [(k, h, t, P._COMPACT_ICONS[t]) for k, h, t in keys] + [("pdfs", "/?view=pdfs", "PDF Library", P._PDF_ICON)]
    links = "".join(f'<a class="ib{" on" if k == active else ""}" href="{h}" title="{t}" aria-label="{t}">{s}</a>' for k, h, t, s in nav)
    return ('<!doctype html><meta charset="utf-8"><meta name="referrer" content="strict-origin-when-cross-origin"><meta name="viewport" content="width=device-width,initial-scale=1"><title>FocusLook</title>'
            + P.STYLE + P.EXTRA + P.MEDIA_STYLE + CSS +
            '<header class="hd"><a class="nm" href="/">FocusLook</a><form class="sx" action="/">'
            f'<input name="q" value="{html.escape(query, quote=True)}" placeholder="Search or paste a video link" autocomplete="off">'
            f'<button class="ib" title="Search">{icon("M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14M16 16l5 5")}</button><div id="sg" hidden></div></form>'
            f'{links}<a class="ib" href="{CLASS_URL}" title="Class" aria-label="Class">{icon("M3 5h18v14H3zM10 9l5 3-5 3z")}</a><button class="ib" id="bgb" title="Image on/off">{icon("M4 5h16v14H4zM4 16l5-5 4 4 3-3 4 4")}</button></header>'
            f'<main class="wrap">{body}</main><footer>Built by <a href="https://codewithsiam.vercel.app">codewithsiam</a></footer>' + JS + ANIM + MORE + TIPS)

_page, _handler = P.page, P.handler

# iframe এর ভেতরে নয়, সরাসরি খুললে site এর YouTube class ঠিকমতো চলে
CLASS_URL = "https://beginnertomaster.net/"

def page(path, class_ids):
    if parse_qs(urlparse(path).query).get("view", [""])[0] == "class":
        return f'<!doctype html><meta http-equiv="refresh" content="0;url={CLASS_URL}">'
    q = parse_qs(urlparse(path).query).get("q", [""])[0].strip()
    link = re.search(r"\S*(?:youtube\.com|youtu\.be|youtube-nocookie\.com)/\S+", q)  # share করা লেখার ভেতরের link ও ধরে
    vid = P._extract_youtube_video_id(link.group(0)) if link else None
    if vid:  # নিজে paste করা link: study শব্দ না থাকলেও চলবে, তবে movie/game/adult নয়
        P.db(lambda d: d.update(links=([vid] + [x for x in d.get("links", []) if x != vid])[:200]))
        path = "/?v=" + vid
    out = _page(path, class_ids)
    args = parse_qs(urlparse(path).query)
    v = args.get("v", [""])[0] or vid or ""
    if P._safe_video_id(v) and ('id="box"' in out or 'id="local"' in out):
        d = P.db()
        try:
            liked = P.info(v)[1] in d.get("channels", {}).values()
        except Exception:
            liked = False
        out += (WATCH.replace("__V__", v).replace("__T__", str(int(d["progress"].get(v, (0, 0))[0])))
                .replace("__L__", "true" if liked else "false"))
    if args.get("view", [""])[0] == "downloads":
        out = out.replace('data-action="remove-saved"', 'data-action="delete-download"')
    return out

WATCH = """<script>(()=>{
const V='__V__',R=__T__,el=i=>document.getElementById(i);
const tools=document.querySelector('.video-tools'),wrap=document.querySelector('.player-wrap');if(tools&&wrap)wrap.before(tools);
const like=el('likeChannel'),paint=y=>{like.textContent=y?'♥ Liked channel':'♡ Like channel';like.classList.toggle('primary',y)};
if(like){paint(__L__);like.onclick=()=>fetch('/chan?v='+V,{method:'POST'}).then(r=>r.text()).then(t=>{if(t.startsWith('Could'))el('videoStatus').textContent=t;else paint(t.includes('Remove'))})}
let done=false,last=-1;
function save(){const l=el('local');let t,d;
 if(l){t=l.currentTime;d=l.duration}else{if(typeof ready==='undefined'||!ready||![0,1,2].includes(p.getPlayerState()))return;t=p.getCurrentTime();d=p.getDuration()}
 if(!done||!(d>0))return;if(t>d-10)t=0;else if(t<5)return;t=Math.floor(t);if(t===last)return;last=t;
 fetch('/progress/'+V+'?t='+t+'&d='+Math.floor(d),{method:'POST',keepalive:true})}
function resume(){if(done)return;const l=el('local');
 if(l){if(l.duration>0){if(R>5&&R<l.duration-10)l.currentTime=R;done=true}}
 else if(typeof ready!=='undefined'&&ready&&p.getPlayerState()===1){if(R>5)p.seekTo(R,true);done=true}}
setInterval(resume,300);setInterval(save,2000);addEventListener('pagehide',save);document.addEventListener('visibilitychange',save);
})();</script>"""

def plinfo(pid):
    old = P.db().get("plinfo", {}).get(pid)
    if old and time.time() - old[2] < 86400:
        return {"n": old[0], "v": old[1]}
    found = [x for x in P.run("--flat-playlist", "--print", "%(id)s", "--", "https://www.youtube.com/playlist?list=" + pid) if re.fullmatch(r"[\w-]{11}", x)]
    if found:
        P.db(lambda d: d.setdefault("plinfo", {}).update({pid: [len(found), found[0], time.time()]}))
    return {"n": len(found), "v": found[0] if found else ""}

def allowed(class_ids):
    d = P.db()
    return class_ids + d["saved"] + d.get("links", [])

def count(pid):
    """playlist এ মোট কয়টা ভিডিও (১ দিন মনে রাখে)।"""
    n, at = P.db().get("plcount", {}).get(pid, (0, 0))
    if time.time() - at > 86400:
        found = len(P.run("--flat-playlist", "--print", "%(id)s", "--", "https://www.youtube.com/playlist?list=" + pid))
        if found:
            n = found
            P.db(lambda d: d.setdefault("plcount", {}).update({pid: [found, time.time()]}))
    return n

_playlist = P.playlist_page

def playlist_page(pid):
    out, n = _playlist(pid), count(pid)
    return re.sub(r"\d+ videos total", f"{n} videos total", out, count=1) if n else out

def suggest(q):
    low = q.lower()
    out = [["h", s] for s in P.db().get("searches", []) if low in s.lower()][:4 if q else 8]
    if not q:
        return out
    try:
        with open(P.CACHE) as f:
            out += [["v", t, v] for v, (t, c, _) in json.load(f).items() if low in t.lower() and not P.blocked(t + " " + c)][:3]
    except (OSError, ValueError):
        pass
    if not P.blocked(q):
        try:
            with urlopen("https://suggestqueries.google.com/complete/search?client=firefox&ds=yt&ie=utf-8&oe=utf-8&q=" + quote(q), timeout=4) as r:
                out += [["s", s] for s in json.load(r)[1] if not P.blocked(s)][:7]
        except (OSError, ValueError):
            pass
    return out

def handler(read):
    Base = _handler(read)

    class H(Base):
        def do_GET(self):
            if not self.local():
                return self.reply("Not allowed", 403)
            u = urlparse(self.path)
            q = parse_qs(u.query).get("q", [""])[0].strip()
            if u.path == "/plcount":
                pid = parse_qs(u.query).get("id", [""])[0]
                return self.reply(str(count(pid)) if re.fullmatch(r"[\w-]+", pid) else "0")
            if u.path == "/plinfo":
                pid = parse_qs(u.query).get("id", [""])[0]
                return self.reply(json.dumps(plinfo(pid) if re.fullmatch(r"[\w-]+", pid) else {"n": 0}), content_type="application/json")
            if u.path == "/suggest":
                return self.reply(json.dumps(suggest(q)), content_type="application/json")
            if u.path == "/" and q and len(q) < 200 and not P.blocked(q):
                P.db(lambda d: d.update(searches=([q] + [x for x in d.get("searches", []) if x != q])[:30]))
            return super().do_GET()

        def do_POST(self):
            u = urlparse(self.path)
            if u.path in ("/api/del-search", "/api/clear-search"):
                if not self._origin_ok():
                    return self.reply("Not allowed", 403)
                one = parse_qs(u.query).get("id", [""])[0]
                P.db(lambda d: d.update(searches=[x for x in d.get("searches", []) if x != one] if u.path.endswith("del-search") else []))
                return self.reply("ok")
            if u.path == "/api/delete-download":
                if not self._origin_ok():
                    return self.reply("Not allowed", 403)
                one = parse_qs(u.query).get("id", [""])[0]
                if not P._safe_video_id(one):
                    return self.reply("Bad request", 400)
                try:
                    os.remove(P.OFF + one + ".mp4")
                except OSError:
                    return self.reply("Not found", 404)
                return self.reply("ok")
            return super().do_POST()
    return H

P.PLAYER = P.PLAYER.replace("onError: e => {", "onError: e => { $('shield').textContent = 'This video cannot play here (blocked by owner or Restricted Mode), error ' + e.data;", 1)
P._page_shell, P.page, P.allowed, P.playlist_page = shell, page, allowed, playlist_page


# ---- channel logo, own names, PDF from Drive / Downloads ----
import shutil
from urllib.parse import unquote
DOWN = os.path.expanduser("~/Downloads")

_card = P._channel_card
def logo_img(path, name):
    letter = html.escape((name or "?")[:1].upper())
    if not path:
        return f"<i>{letter}</i>"
    # ছবি না এলে ভাঙা আইকনের বদলে নামের প্রথম অক্ষর
    return (f'<img src="/chlogo?c={quote(path, safe="")}" alt="" data-l="{letter}" '
            'onerror="this.replaceWith(this.dataset.l)">')

@lru_cache(maxsize=100)
def logo_bytes(path):
    for again in (False, True):
        if again:  # পুরোনো link কাজ না করলে নতুন করে আনা
            P.fetch_channel.cache_clear()
        url = P.channel_info(path)[0]
        try:
            with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=10) as r:
                return r.read(2_000_000), r.headers.get_content_type()
        except (OSError, ValueError):
            pass
    raise OSError("logo not loaded")  # ব্যর্থতা cache হবে না

def channel_card(url, name):
    img = logo_img(P.channel_from(url), name)
    return re.sub(r'(<div class="channel-avatar">)[^<]*(</div>)', lambda m: m[1] + img + m[2], _card(url, name), count=1)

P.logo_html = logo_img

_pp = P.playlist_page
def named_playlist(pid):
    out, n = _pp(pid), P.db().get("playlists", {}).get(pid)
    return re.sub(r"<h2>.*?</h2>", lambda m: f"<h2>{html.escape(n)}</h2>", out, count=1) if n else out

_library = P._pdf_library
def pdf_library():
    lib, names = _library(), P.db().get("pdfnames", {})
    for k, v in lib.items():
        if k in names:
            v["title"] = names[k]
    return lib

P._channel_card, P.playlist_page, P._pdf_library = channel_card, named_playlist, pdf_library

def pdf_add(src, name):
    src, name = src.strip().strip("'\""), name.strip()[:100]
    m = re.search(r"drive\.google\.com/(?:file/d/|open\?id=|uc\?(?:\S*&)?id=)([\w-]+)", src)
    if m:
        src = "https://drive.usercontent.google.com/download?export=download&confirm=t&id=" + m[1]
    web = re.match(r"https?://", src, re.I)
    if not web:
        if src.startswith("file://"):
            src = unquote(src[7:])
        src = os.path.realpath(os.path.join(DOWN, os.path.expanduser(src)))
        if not src.startswith(os.path.realpath(os.path.expanduser("~")) + os.sep) or not src.lower().endswith(".pdf"):
            raise ValueError("Choose a .pdf file from your home folder.")
        with open(src, "rb") as f:
            if f.read(5) != b"%PDF-":
                raise ValueError("That file is not a valid PDF.")
    key = P._pdf_key(src)
    if name:
        P.db(lambda d: d.setdefault("pdfnames", {}).update({key: name}))
    if web:
        return P._pdf_save(src)
    os.makedirs(P.PDF_DIR, exist_ok=True)
    shutil.copyfile(src, os.path.join(P.PDF_DIR, key + ".pdf"))
    lib = P._pdf_library()
    lib[key] = {"file": key + ".pdf", "title": name or os.path.basename(src), "url": src, "size": os.path.getsize(src)}
    with open(P.PDF_META, "w", encoding="utf-8") as f:
        json.dump(lib, f, ensure_ascii=False)
    P.PDF_DL[key] = "✓ Saved"
    return key

def tweak(body):
    for kind in ("playlist", "pdf"):
        body = re.sub(rf'<button class="danger" data-action="delete-{kind}" data-id="([\w-]+)">',
                      lambda m: f'<button data-rename="{m[1]}" data-kind="{kind}" title="Rename" aria-label="Rename">✎</button>' + m[0], body)
    if 'id="pdfSaveForm"' in body:
        body = re.sub(r'(data-action="delete-pdf" data-id="(\w+)">Delete</button></div>)', r'\1<a class="view" href="/pdf-view/\2">View PDF</a>', body)
        try:
            files = sorted((e for e in os.scandir(DOWN) if e.name.lower().endswith(".pdf")), key=lambda e: -e.stat().st_mtime)[:100]
        except OSError:
            files = []
        options = "".join(f'<option value="{html.escape(e.path)}">{html.escape(e.name)}</option>' for e in files)
        field = ('<input id="pdfName" placeholder="PDF name" maxlength="100"><input id="pdfUrl" list="dls" required '
                 'placeholder="Google Drive link, web link, or a file in Downloads"')
        body = re.sub(r'<input id="pdfUrl" type="url" required placeholder="[^"]*"', lambda m: field, body)
        body = body.replace("body:'url='+encodeURIComponent(u.value)", "body:'url='+encodeURIComponent(u.value)+'&name='+encodeURIComponent(document.getElementById('pdfName').value)")
        body = body.replace("Only public, direct PDF file links are supported.", f'<datalist id="dls">{options}</datalist>For Google Drive, share the file as “Anyone with the link”.')
    return body

MORE = r"""<style>
.card-actions{display:flex;gap:6px}.card-actions button[data-rename]{color:#9cc0ff;font-size:17px}
.video-card .view{display:inline-block;margin:0 12px 12px;padding:7px 14px;border-radius:99px;background:#2563c9;color:#fff}
.channel-avatar{overflow:hidden;border-radius:50%}.channel-avatar img{width:100%;height:100%;object-fit:cover}
dialog.cf input,#pdfSaveForm input{box-sizing:border-box;padding:10px;border-radius:10px;border:1px solid #2d3848;background:#0d1117;color:#fff}
dialog.cf input{width:100%;margin-bottom:8px}dialog.cf button[value=s]{background:#2563c9}
</style><script>(()=>{
const askName=(title,old)=>new Promise(ok=>{const d=document.createElement('dialog');d.className='cf';
 d.innerHTML='<p></p><form method="dialog"><input maxlength="100"><button value="s">Save</button><button value="">Cancel</button></form>';
 d.firstChild.textContent=title;const i=d.querySelector('input');i.value=old;document.body.append(d);
 d.onclose=()=>{d.remove();ok(d.returnValue==='s'?i.value.trim():'')};d.showModal();i.select()});
const send=(kind,id,name)=>fetch('/api/name?kind='+kind+'&id='+id+'&name='+encodeURIComponent(name),{method:'POST'}).then(r=>r.text());
const b=document.getElementById('savePlaylist');
if(b)b.onclick=async()=>{const pid=(decodeURIComponent(location.search).match(/list=([\w-]+)/)||[])[1],h=document.querySelector('.pl h2');
 const n=await askName('Name this playlist',h?h.textContent:'');if(!n)return;
 if(await send('playlist',pid,n)==='ok'){document.getElementById('playlistStatus').textContent='✓ Playlist saved';if(h)h.textContent=n}};
for(const r of document.querySelectorAll('[data-rename]'))r.onclick=async()=>{const n=await askName('Rename',r.closest('article').querySelector('h3').textContent);
 if(n&&await send(r.dataset.kind,r.dataset.rename,n)==='ok')location.reload()};
})();</script>"""

_handler_before_names = handler
def handler(read):
    Base = _handler_before_names(read)

    class Named(Base):
        def do_GET(self):
            u = urlparse(self.path)
            if u.path != "/chlogo":
                return super().do_GET()
            if not self.local():
                return self.reply("Not allowed", 403)
            path = parse_qs(u.query).get("c", [""])[0]
            try:
                if not re.fullmatch(P.CHANNEL, path):
                    raise ValueError("bad channel")
                data, kind = logo_bytes(path)
            except (OSError, ValueError):
                return self.reply("Not found", 404)
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "max-age=86400")
            self.end_headers()
            return self.wfile.write(data)

        def do_POST(self):
            u = urlparse(self.path)
            if u.path not in ("/api/name", "/pdf-save"):
                return super().do_POST()
            if not self._origin_ok():
                return self.reply("Not allowed", 403)
            if u.path == "/api/name":
                a = {k: v[0] for k, v in parse_qs(u.query).items()}
                kind, key, name = a.get("kind"), a.get("id", ""), a.get("name", "").strip()[:100]
                group = {"playlist": "playlists", "pdf": "pdfnames"}.get(kind)
                if not group or not name or not re.fullmatch(r"[\w-]+", key):
                    return self.reply("Bad request", 400)
                P.db(lambda d: d.setdefault(group, {}).update({key: name}))
                return self.reply("ok")
            try:
                n = int(self.headers.get("Content-Length", "0"))
                if not 0 < n <= 8192:
                    return self.reply("Invalid link", 400)
                form = parse_qs(self.rfile.read(n).decode("utf-8", "replace"))
                return self.reply(pdf_add(form.get("url", [""])[0], form.get("name", [""])[0]))
            except Exception as e:
                return self.reply("Save failed: " + str(e)[:160], 400)
    return Named

TIPS = r"""<style>
#tip{position:fixed;z-index:1000;pointer-events:none;padding:5px 10px;border-radius:8px;background:#242c37;color:#fff;border:1px solid #4c8dff;font:600 12px sans-serif;white-space:nowrap;box-shadow:0 8px 20px #0009;animation:tipin .1s ease-out}
.channel-avatar i{font-style:normal}
button,.ib,.tab,.tabs a,#box button{transition:translate .08s,scale .08s,box-shadow .12s,background-color .12s,border-color .12s!important}
button:hover,.ib:hover,.tab:hover,.tabs a:hover{scale:1.08;box-shadow:0 4px 14px #4c8dff55}
button:active,.ib:active,.tab:active,.tabs a:active{scale:.9}
.ib svg{transition:rotate .12s,scale .12s}.ib:hover svg{scale:1.15;rotate:-8deg}
.video-card,.g .c,.row-v,.hero{animation-duration:.18s!important;animation-delay:0s!important;transition-duration:.1s!important}
.thumb img,.th img{transition-duration:.12s!important}
dialog.cf[open]{animation-duration:.1s}
@keyframes tipin{from{opacity:0;translate:0 4px}}
@media(prefers-reduced-motion:reduce){#tip{animation:none}button,.ib,.ib svg{transition:none!important}}
</style><script>(()=>{
let tip,on;
const hide=()=>{tip?.remove();tip=on=null};
function show(e){
  const el=e.target.closest?.('button,a.ib,a.tab,.tabs a,a.logo,.nm');
  if(el===on)return;
  hide();if(!el)return;
  if(el.title){el.dataset.tip=el.title;if(!el.ariaLabel)el.ariaLabel=el.title;el.removeAttribute('title')}
  const text=(el.dataset.tip||el.ariaLabel||el.textContent).trim();if(!text)return;
  on=el;tip=document.createElement('div');tip.id='tip';tip.textContent=text;
  (el.closest('dialog')||document.fullscreenElement||document.body).append(tip);
  const r=el.getBoundingClientRect(),w=tip.offsetWidth,h=tip.offsetHeight;
  tip.style.left=Math.max(6,Math.min(innerWidth-w-6,r.left+r.width/2-w/2))+'px';
  tip.style.top=(r.bottom+h+10<innerHeight?r.bottom+8:r.top-h-8)+'px';
}
document.addEventListener('mouseover',show);
document.addEventListener('focusin',show);
document.addEventListener('focusout',hide);
document.addEventListener('click',hide);
addEventListener('scroll',hide,true);
document.documentElement.addEventListener('mouseleave',hide);
})();</script>"""
