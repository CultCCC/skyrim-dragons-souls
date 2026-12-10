# -*- coding: utf-8 -*-
"""Build the SDS site for GitHub Pages into ../docs.

  python tools/build.py                 # site + patch notes
  python tools/build.py --no-patchnotes # site only

Sources:
  index.html                     landing page (artifact format, no <html>/<head>)
  logo.webp
  patchnotes/media/*             GIF / WebP / PNG / JPG / WebM / MP4 for the patch notes
  CHANGELOG (see CHANGELOG_MD)   the patch notes in Markdown

Media in the changelog:   ![Подпись](media/file.webp)   on its own line.
Video (.webm/.mp4) plays muted on loop. Lines with [ДОПОЛНИТЬ] are shown as «в работе».
Blockquotes that contain [ДОПОЛНИТЬ] are author notes and are skipped.
"""
import html, os, re, shutil, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'docs')
CHANGELOG_MD = os.path.join(os.path.dirname(ROOT), 'SDS_0.6_Beta_Changelog.md')
MEDIA_SRC = os.path.join(ROOT, 'patchnotes', 'media')

WEAPONS = {  # bold name at list start -> HUD colour token
    'Копьё': 'spear', 'Секира': 'battleaxe', 'Катана': 'katana', 'Кинжал': 'dagger',
    'UGS': 'ugs', 'Булава': 'mace', 'Топор': 'axe', 'Рапира': 'rapier',
    'Меч': 'sword', 'Двуручный меч': 'greatsword', 'Боевой молот': 'warhammer',
}
VIDEO = ('.webm', '.mp4')

HEAD = '''<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#0e0c0a">
<link rel="icon" href="{prefix}logo.webp">
<style>:root{{padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}}body{{margin:0}}img{{max-width:100%}}[hidden]{{display:none!important}}</style>
'''


def slug(s, used):
    s = re.sub(r'<[^>]+>', '', s).lower()
    s = re.sub(r'[^\w]+', '-', s, flags=re.U).strip('-') or 'section'
    base, i = s, 2
    while s in used:
        s = f'{base}-{i}'; i += 1
    used.add(s)
    return s


def inline(t):
    t = html.escape(t, quote=False)
    t = re.sub(r'`([^`]+)`', r'<code>\1</code>', t)
    t = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', t)
    t = re.sub(r'(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])', r'<em>\1</em>', t)
    t = re.sub(r'!\[([^\]]*)\]\(([^)\s]+)\)', lambda m: (
        f'<video class="inl" src="{m.group(2)}" autoplay muted loop playsinline aria-label="{m.group(1)}"></video>'
        if m.group(2).lower().endswith(VIDEO) else
        f'<img class="inl" src="{m.group(2)}" alt="{m.group(1)}" loading="lazy">'), t)
    t = re.sub(r'\[([^\]]+)\]\((https?://[^)\s]+)\)', r'<a href="\2" target="_blank" rel="noopener">\1</a>', t)
    t = t.replace('[ДОПОЛНИТЬ]', '<span class="todo">в работе</span>')
    return t


def media(alt, src):
    alt_e = html.escape(alt)
    src_e = html.escape(src)
    if src.lower().endswith(VIDEO):
        el = f'<video src="{src_e}" autoplay muted loop playsinline preload="metadata" aria-label="{alt_e}"></video>'
    else:
        el = f'<img src="{src_e}" alt="{alt_e}" loading="lazy" decoding="async">'
    cap = f'<figcaption>{inline(alt)}</figcaption>' if alt else ''
    return f'<figure class="media reveal">{el}{cap}</figure>'


def render_md(md):
    """Small Markdown subset: #/##/### headings, nested - lists, > quotes, ---, images, paragraphs."""
    lines = md.replace('\r\n', '\n').split('\n')
    out, toc, used, missing = [], [], set(), []
    i, title = 0, ''
    section_open = False
    para = []
    stack = []  # list indents

    def flush_para():
        if para:
            out.append('<p class="reveal">' + inline(' '.join(para)) + '</p>')
            para.clear()

    def close_lists(to=-1):
        while stack and stack[-1] > to:
            stack.pop(); out.append('</li></ul>')

    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        img = re.fullmatch(r'!\[([^\]]*)\]\(([^)\s]+)\)', s)
        m_li = re.match(r'^(\s*)[-*] (.*)$', ln)
        if not s:
            flush_para(); i += 1
            # a blank line inside a list keeps the list only if the next line is indented
            nxt = lines[i] if i < len(lines) else ''
            if stack and not (nxt.startswith('  ') or re.match(r'^\s*[-*] ', nxt)):
                close_lists()
            continue
        if s.startswith('>'):
            block = []
            while i < len(lines) and lines[i].strip().startswith('>'):
                block.append(lines[i].strip()[1:].strip()); i += 1
            txt = ' '.join(block)
            if '[ДОПОЛНИТЬ]' in txt:
                continue
            flush_para(); close_lists()
            out.append('<blockquote class="reveal">' + inline(txt) + '</blockquote>')
            continue
        if s.startswith('|') and i + 1 < len(lines) and re.fullmatch(r'\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?', lines[i + 1].strip()):
            flush_para(); close_lists()

            def cells(row):
                row = row.strip()
                if row.startswith('|'):
                    row = row[1:]
                if row.endswith('|'):
                    row = row[:-1]
                return [c.strip() for c in row.split('|')]
            head = cells(s); i += 2
            rows = []
            while i < len(lines) and lines[i].strip().startswith('|'):
                rows.append(cells(lines[i])); i += 1
            t = ['<div class="tbl reveal"><table><thead><tr>']
            t += [f'<th>{inline(c)}</th>' for c in head]
            t.append('</tr></thead><tbody>')
            for r in rows:
                r = (r + [''] * len(head))[:len(head)]
                t.append('<tr>' + ''.join(f'<td>{inline(c)}</td>' for c in r) + '</tr>')
            t.append('</tbody></table></div>')
            out.append(''.join(t))
            continue
        if s == '---':
            flush_para(); close_lists(); i += 1; continue
        h = re.match(r'^(#{1,4}) (.*)$', s)
        if h:
            flush_para(); close_lists()
            lvl, txt = len(h.group(1)), h.group(2)
            if lvl == 1:
                title = txt
            elif lvl == 2:
                if section_open:
                    out.append('</section>')
                sid = slug(txt, used)
                toc.append((sid, inline(txt)))
                out.append(f'<section class="pn" id="{sid}"><h2 class="reveal">{inline(txt)}</h2>')
                section_open = True
            else:
                sid = slug(txt, used)
                tag = 'h3' if lvl == 3 else 'h4'
                out.append(f'<{tag} class="reveal" id="{sid}">{inline(txt)}</{tag}>')
            i += 1; continue
        if img and not m_li:
            flush_para(); close_lists()
            out.append(media(img.group(1), img.group(2))); i += 1; continue
        if m_li:
            flush_para()
            ind, body = len(m_li.group(1)), m_li.group(2)
            if stack and ind == stack[-1]:
                out.append('</li>')
            elif stack and ind < stack[-1]:
                close_lists(ind)
                if stack and ind == stack[-1]:
                    out.append('</li>')
                else:
                    stack.append(ind); out.append('<ul>')
            else:
                stack.append(ind); out.append('<ul class="reveal">' if len(stack) == 1 else '<ul>')
            cls = ''
            wm = re.match(r'\*\*([^*:]+?):?\*\*', body)
            if wm and wm.group(1).strip(' .') in WEAPONS:
                cls = f' class="wpn" style="--c:var(--w-{WEAPONS[wm.group(1).strip(" .")]})"'
            if '[ДОПОЛНИТЬ]' in body:
                missing.append(re.sub(r'\*', '', body))
            im = re.fullmatch(r'!\[([^\]]*)\]\(([^)\s]+)\)', body.strip())
            out.append(f'<li{cls}>' + (media(im.group(1), im.group(2)) if im else inline(body)))
            i += 1; continue
        # continuation text inside a list item (indented, not a new bullet)
        if stack and ln.startswith('  '):
            if img:
                out.append(media(img.group(1), img.group(2)))
            else:
                out.append('<p class="cont">' + inline(s) + '</p>')
            i += 1; continue
        if '[ДОПОЛНИТЬ]' in s:
            missing.append(s)
        close_lists()
        para.append(s); i += 1
    flush_para(); close_lists()
    if section_open:
        out.append('</section>')
    return title, toc, '\n'.join(out), missing


PN_CSS = r'''
:root{--ink:#0e0c0a;--ash:#18140f;--ash-2:#221c15;--bone:#eadfc8;--muted:#a39580;--gold:#cfa868;--gold-dim:#8a6e43;--ember:#e2843f;--line:rgba(207,168,104,.22);
--w-spear:#5c9cf0;--w-battleaxe:#e0483c;--w-katana:#b3202d;--w-dagger:#6fd3ff;--w-ugs:#e8c15a;--w-mace:#a9bccf;--w-axe:#f0a23a;--w-rapier:#b07ef0;--w-sword:#cfa868;--w-greatsword:#cfa868;--w-warhammer:#cfa868;
--f-display:"Forum","Cormorant Garamond",Georgia,serif;--f-body:"Alegreya Sans","Segoe UI",system-ui,sans-serif;--f-mono:"IBM Plex Mono",Consolas,monospace;color-scheme:dark}
*{box-sizing:border-box}html{scroll-behavior:smooth}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
body{background:var(--ink);color:var(--bone);font-family:var(--f-body);font-size:18px;line-height:1.6;-webkit-font-smoothing:antialiased}
a{color:var(--gold);text-underline-offset:3px}
a:focus-visible{outline:2px solid var(--ember);outline-offset:3px}
h1,h2,h3{font-family:var(--f-display);font-weight:400;text-wrap:balance;margin:0}
.wrap{max-width:1180px;margin:0 auto;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px))}
body::before{content:"";position:fixed;inset:0 0 auto;height:env(safe-area-inset-top,0px);z-index:10;background:rgba(14,12,10,.92)}
header.top{position:sticky;top:env(safe-area-inset-top,0px);z-index:9;background:rgba(14,12,10,.86);backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px);border-bottom:1px solid var(--line)}
header.top .wrap{display:flex;align-items:center;gap:20px;padding-block:10px}
.mark{font-family:var(--f-display);font-size:22px;color:var(--bone);text-decoration:none;letter-spacing:.14em}
.mark b{color:var(--gold);font-weight:400}
header.top .back{margin-left:auto;color:var(--muted);text-decoration:none;font-size:15px}
header.top .back:hover{color:var(--bone)}
.hero{position:relative;overflow:hidden;border-bottom:1px solid var(--line);background:radial-gradient(ellipse 55% 80% at 50% 100%,rgba(226,132,63,.22),transparent 70%),var(--ink)}
#embers{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}
.hero .wrap{position:relative;padding-block:56px 48px;display:flex;flex-direction:column;gap:14px;align-items:flex-start}
.hero .k{font-family:var(--f-mono);font-size:13px;letter-spacing:.18em;text-transform:uppercase;color:var(--ember)}
.hero h1{font-size:clamp(40px,7vw,76px);line-height:1}
.hero .meta{display:flex;flex-wrap:wrap;gap:8px 28px;font-family:var(--f-mono);font-size:14px;color:var(--muted);letter-spacing:.04em}
.hero .meta strong{color:var(--gold);font-weight:500}
.layout{display:grid;grid-template-columns:220px minmax(0,1fr);gap:56px;padding-block:48px 80px}
@media (max-width:900px){.layout{grid-template-columns:1fr;gap:24px}}
nav.toc{position:sticky;top:calc(env(safe-area-inset-top,0px) + 76px);align-self:start;display:flex;flex-direction:column;gap:2px;border-left:1px solid var(--line)}
nav.toc a{color:var(--muted);text-decoration:none;font-size:15.5px;padding:5px 0 5px 16px;margin-left:-1px;border-left:2px solid transparent;transition:color .2s,border-color .2s}
nav.toc a:hover{color:var(--bone)}
nav.toc a.on{color:var(--bone);border-left-color:var(--ember)}
@media (max-width:900px){nav.toc{position:static;flex-direction:row;flex-wrap:wrap;gap:6px;border-left:0}nav.toc a{border:1px solid var(--line);padding:4px 10px;margin:0;font-size:14px}nav.toc a.on{border-color:var(--ember)}}
article{min-width:0;max-width:780px}
section.pn{padding-bottom:40px;margin-bottom:40px;border-bottom:1px solid var(--line);scroll-margin-top:80px}
section.pn:last-child{border-bottom:0}
section.pn h2{font-size:clamp(30px,4vw,44px);line-height:1.1;margin-bottom:22px;display:flex;align-items:center;gap:16px}
section.pn h2::before{content:"";width:10px;height:10px;flex:none;transform:rotate(45deg);background:var(--ember);box-shadow:0 0 12px var(--ember)}
h3{font-size:26px;color:var(--gold);margin:34px 0 12px;scroll-margin-top:80px}
h4{font-family:var(--f-display);font-weight:400;font-size:21px;color:var(--bone);margin:26px 0 10px;scroll-margin-top:80px}
article p{margin:0 0 14px;color:var(--bone)}
article p.cont{color:var(--muted);margin:8px 0 0}
article ul{margin:0 0 16px;padding-left:22px}
article ul ul{margin:6px 0 4px}
article li{margin:6px 0;color:var(--bone)}
article li::marker{color:var(--gold-dim)}
article ul ul li{color:#d4c8b0;font-size:17px}
article strong{color:#f5ecd9;font-weight:700}
article code{font-family:var(--f-mono);font-size:.84em;color:var(--gold);background:var(--ash);padding:1px 5px;border:1px solid var(--line)}
li.wpn{list-style:none;margin-left:-22px;padding:10px 0 10px 16px;border-left:3px solid var(--c)}
li.wpn>strong:first-child{color:var(--c)}
.todo{font-family:var(--f-mono);font-size:12px;letter-spacing:.1em;text-transform:uppercase;color:var(--muted);border:1px dashed var(--gold-dim);padding:1px 7px;white-space:nowrap}
blockquote{margin:0 0 16px;padding:12px 18px;border-left:3px solid var(--gold);background:var(--ash);color:var(--bone)}
figure.media{margin:18px 0 22px;border:1px solid var(--line);background:var(--ash);padding:6px}
figure.media img,figure.media video{display:block;width:100%;height:auto;max-width:100%}
figure.media figcaption{font-size:15px;color:var(--muted);padding:8px 6px 4px;font-style:italic}
.tbl{overflow-x:auto;margin:16px 0 22px;border:1px solid var(--line)}
.tbl table{border-collapse:collapse;width:100%;font-size:16.5px}
.tbl th,.tbl td{text-align:left;padding:10px 14px;border-bottom:1px solid var(--line);vertical-align:top}
.tbl th{font-family:var(--f-mono);font-size:12px;letter-spacing:.1em;text-transform:uppercase;color:var(--gold);font-weight:500;background:var(--ash)}
.tbl tr:last-child td{border-bottom:0}
.tbl td{color:var(--bone);font-variant-numeric:tabular-nums}
img.inl,video.inl{display:block;max-width:100%;height:auto;margin:6px 0;border:1px solid var(--line)}
.tbl td{width:33.3%}
.tbl tr:has(> td > img.inl:only-child) td{width:auto}
.tbl tr:has(> td > img.inl:only-child) td:first-child{width:96px}
.tbl tr:has(> td > img.inl:only-child) td:nth-child(2){width:24%}
.tbl td img.inl{width:72px;max-width:72px;border:0;background:transparent;margin:0 0 8px}
.end{margin-top:24px;padding:20px 22px;border:1px solid var(--ember);background:linear-gradient(90deg,rgba(226,132,63,.12),transparent 70%);font-family:var(--f-display);font-size:24px}
footer{border-top:1px solid var(--line);padding-block:32px 48px;color:var(--muted);font-size:14px}
footer .wrap{display:flex;flex-wrap:wrap;gap:12px 32px;justify-content:space-between}
.reveal{transition:opacity .6s ease,transform .6s ease}
.js .reveal.pre{opacity:0;transform:translateY(14px)}
@media (prefers-reduced-motion:reduce){.reveal{transition:none}.js .reveal.pre{opacity:1;transform:none}}
'''

PN_JS = r'''
(function(){
  document.documentElement.classList.add('js');
  // reveal: only blocks that start below the fold get hidden, then fade in
  var els=[].slice.call(document.querySelectorAll('.reveal'));
  if('IntersectionObserver' in window){
    var vh=window.innerHeight;
    var io=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting){e.target.classList.remove('pre');io.unobserve(e.target)}})},{rootMargin:'0px 0px -8% 0px'});
    els.forEach(function(el){if(el.getBoundingClientRect().top>vh){el.classList.add('pre');io.observe(el)}});
    // TOC highlight
    var links={};document.querySelectorAll('nav.toc a').forEach(function(a){links[a.getAttribute('href').slice(1)]=a});
    var so=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting){for(var k in links)links[k].classList.remove('on');var a=links[e.target.id];if(a)a.classList.add('on')}})},{rootMargin:'-30% 0px -60% 0px'});
    document.querySelectorAll('section.pn').forEach(function(s){so.observe(s)});
  }
  // embers
  var c=document.getElementById('embers');if(!c)return;var x=c.getContext('2d'),dpr=Math.min(2,window.devicePixelRatio||1),W=0,H=0,P=[];
  var still=window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  function spawn(p,init){p.x=Math.random()*W;p.y=init?Math.random()*H:H+10;p.r=.6+Math.random()*1.6;p.vy=.2+Math.random()*.6;p.vx=(Math.random()-.5)*.3;p.a=.3+Math.random()*.7;p.ph=Math.random()*6.28;return p}
  function size(){var r=c.getBoundingClientRect(),was=W;W=r.width;H=r.height;c.width=W*dpr;c.height=H*dpr;x.setTransform(dpr,0,0,dpr,0,0);if(!was&&W)P.forEach(function(p){spawn(p,true)})}
  size();for(var i=0;i<45;i++)P.push(spawn({},true));
  function draw(t){x.clearRect(0,0,W,H);for(var i=0;i<P.length;i++){var p=P[i];if(!still){p.y-=p.vy;p.x+=p.vx+Math.sin(t/900+p.ph)*.25;if(p.y<-10)spawn(p,false)}
    var fl=.6+.4*Math.sin(t/300+p.ph*3),g=x.createRadialGradient(p.x,p.y,0,p.x,p.y,p.r*5);
    g.addColorStop(0,'rgba(255,190,110,'+(p.a*fl)+')');g.addColorStop(.35,'rgba(226,132,63,'+(p.a*fl*.5)+')');g.addColorStop(1,'rgba(226,132,63,0)');
    x.fillStyle=g;x.beginPath();x.arc(p.x,p.y,p.r*5,0,6.283);x.fill()}
    if(!still)requestAnimationFrame(draw)}
  window.addEventListener('resize',size);requestAnimationFrame(draw);
})();
'''

FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
         '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Forum&family=Alegreya+Sans:ital,wght@0,400;0,500;0,700;1,400&family=IBM+Plex+Mono:wght@400;500&display=swap">')


def patchnotes_page(md):
    """Return (html, version, toc, missing) for a changelog markdown string."""
    title, toc, body, missing = render_md(md)
    m_date = re.search(r'\*\*Дата выхода:\*\*\s*([^\n]+)', md)
    date = m_date.group(1).strip() if m_date else ''
    # drop the date/status lines from the body (they go to the hero)
    body = re.sub(r'<p class="reveal"><strong>Дата выхода:</strong>.*?</p>', '', body, flags=re.S)
    ver = re.sub(r'^.*?—\s*', '', title) or title
    body = body.replace('<p class="reveal"><strong>Для обновления требуется новая игра.</strong></p>',
                        '<div class="end reveal">Для обновления требуется новая игра.</div>')
    toc_html = '\n'.join(f'<a href="#{sid}">{t}</a>' for sid, t in toc)
    page = (HEAD.format(lang='ru', prefix='../') +
            f'<title>Патчноуты {html.escape(ver)} · Skyrim Dragons Souls</title>\n'
            f'<meta name="description" content="Что нового в Skyrim Dragons Souls {html.escape(ver)}">\n'
            + FONTS + '<style>' + PN_CSS + '</style>\n</head>\n<body>\n'
            '<header class="top"><div class="wrap"><a class="mark" href="../">S<b>·</b>D<b>·</b>S</a>'
            '<a class="back" href="../">← На сайт</a></div></header>\n'
            '<div class="hero"><canvas id="embers" aria-hidden="true"></canvas><div class="wrap">'
            '<span class="k">Патчноуты</span>'
            f'<h1>{inline(ver)}</h1>'
            f'<div class="meta">{"<span>Дата выхода <strong>" + inline(date) + "</strong></span>" if date else ""}'
            '<span>Skyrim Dragons Souls</span></div></div></div>\n'
            f'<div class="wrap layout"><nav class="toc" aria-label="Разделы">{toc_html}</nav>'
            f'<article>{body}</article></div>\n'
            '<footer><div class="wrap"><span>Skyrim Dragons Souls — фанатская сборка модов.</span>'
            '<span><a href="https://discord.gg/3CnkuDwNAS" target="_blank" rel="noopener">Discord</a> · '
            '<a href="https://boosty.to/cultskyrim" target="_blank" rel="noopener">Boosty</a></span></div></footer>\n'
            '<script>' + PN_JS + '</script>\n</body>\n</html>\n')
    return page, ver, toc, missing


def build_patchnotes():
    md = open(CHANGELOG_MD, encoding='utf-8').read()
    page, ver, toc, missing = patchnotes_page(md)
    d = os.path.join(OUT, 'patchnotes')
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, 'index.html'), 'w', encoding='utf-8').write(page)
    # media
    refs = set(re.findall(r'\]\((media/[^)\s]+)\)', md))
    if os.path.isdir(MEDIA_SRC):
        shutil.copytree(MEDIA_SRC, os.path.join(d, 'media'), dirs_exist_ok=True)
    lost = [r for r in refs if not os.path.isfile(os.path.join(ROOT, 'patchnotes', r))]
    big = []
    if os.path.isdir(MEDIA_SRC):
        for f in os.listdir(MEDIA_SRC):
            sz = os.path.getsize(os.path.join(MEDIA_SRC, f))
            if sz > 95 * 1024 * 1024:
                big.append(f'{f} ({sz // 1048576} МБ)')
    return ver, len(toc), missing, lost, big


def build_site(with_pn):
    src = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    src = src.replace('<meta name="claude:viewport-fit-sides" content="cover">\n', '')
    if with_pn:
        link = '      <a href="patchnotes/"><span class="ru">Патчноуты</span><span class="en">Patch notes</span></a>\n'
        src = src.replace('    </nav>', link + '    </nav>', 1)
        btn = ('      <a class="btn ghost" href="patchnotes/"><span class="ru">Патчноуты 0.6</span>'
               '<span class="en">0.6 patch notes</span></a>\n')
        src = src.replace('      <a class="btn ghost" href="#install">', btn + '      <a class="btn ghost" href="#install">', 1)
    page = (HEAD.format(lang='ru', prefix='') +
            '<meta name="description" content="Skyrim Dragons Souls — сборка модов для Skyrim SE: боссы в стиле Dark Souls и Elden Ring, новая боевая система.">\n'
            '<meta property="og:title" content="Skyrim Dragons Souls">\n'
            '<meta property="og:image" content="logo.webp">\n'
            '</head>\n<body>\n' + src + '\n</body>\n</html>\n')
    open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8').write(page)
    shutil.copy2(os.path.join(ROOT, 'logo.webp'), os.path.join(OUT, 'logo.webp'))
    site_media = os.path.join(ROOT, 'media')
    if os.path.isdir(site_media):
        shutil.copytree(site_media, os.path.join(OUT, 'media'), dirs_exist_ok=True)


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    with_pn = '--no-patchnotes' not in sys.argv
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    open(os.path.join(OUT, '.nojekyll'), 'w').close()
    build_site(with_pn)
    print('site: docs/index.html')
    if with_pn:
        ver, n, missing, lost, big = build_patchnotes()
        print(f'patch notes {ver}: {n} sections -> docs/patchnotes/index.html')
        if missing:
            print(f'  [ДОПОЛНИТЬ] left: {len(missing)}')
            for m in missing:
                print('   -', m[:90])
        if lost:
            print('  MISSING media files:', ', '.join(lost))
        if big:
            print('  TOO BIG for GitHub (>95 MB):', ', '.join(big))
    else:
        print('patch notes skipped')


if __name__ == '__main__':
    main()
