import os
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse, HTMLResponse, Response

router = APIRouter()

SHOWCASE_DIR = Path(__file__).parent.parent.parent / "showcase_media"

LANDING_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Grevikt</title>
<style>
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
html{
  background:#0a0a0a;
  color:#e5e5e5;
  font-family:'Courier New',Courier,monospace;
  scroll-behavior:smooth;
}
body{min-height:100vh;overflow-x:hidden}
a{text-decoration:none;color:inherit}

/* ── NAV ── */
nav{
  position:fixed;top:0;left:0;right:0;z-index:100;
  display:flex;align-items:center;justify-content:space-between;
  padding:0 2.5rem;height:44px;
  background:#0a0a0a;
  border-bottom:1px solid #282828;
}
.nav-logo{font-size:0.82rem;font-weight:700;letter-spacing:0.26em;color:#e5e5e5}
.nav-login{
  background:transparent;
  border:1px solid #a82020;
  color:#a82020;
  font-family:'Courier New',Courier,monospace;
  font-size:0.7rem;
  letter-spacing:0.14em;
  padding:0.26rem 0.9rem;
  cursor:pointer;
  transition:background 0.15s,color 0.15s;
  display:inline-block;
}
.nav-login:hover{background:#a82020;color:#e5e5e5}

/* ── HERO ── */
.hero{padding:96px 2.5rem 5rem;max-width:900px}
.hero-prompt{font-size:0.68rem;color:#383838;margin-bottom:0.4rem}
.hero-wordmark{
  font-size:clamp(3rem,10vw,6.5rem);
  font-weight:700;
  letter-spacing:0.1em;
  line-height:1;
  color:#e5e5e5;
  margin-bottom:0.45rem;
  display:flex;align-items:center;
}
.cursor{
  display:inline-block;
  width:0.5em;height:0.85em;
  background:#a82020;
  margin-left:0.08em;
  animation:blink 1.1s step-end infinite;
}
@keyframes blink{0%,100%{opacity:1}50%{opacity:0}}

.hero-saying{
  font-size:0.78rem;
  color:#484848;
  margin-bottom:2.5rem;
  font-style:italic;
  letter-spacing:0.01em;
}
.hero-saying::before{content:'// ';color:#282828;font-style:normal}

.hero-cta{
  display:inline-block;
  border:1px solid #a82020;
  color:#a82020;
  font-family:'Courier New',Courier,monospace;
  font-size:0.78rem;
  letter-spacing:0.18em;
  padding:0.6rem 2.2rem;
  background:transparent;
  cursor:pointer;
  transition:background 0.15s,color 0.15s;
}
.hero-cta:hover{background:#a82020;color:#e5e5e5}

/* ── DIVIDER ── */
.rule{border:none;border-top:1px solid #282828;margin:0 2.5rem}

/* ── SECTION LABEL ── */
.sec-label{
  padding:2.5rem 2.5rem 1.25rem;
  font-size:0.64rem;
  color:#484848;
  letter-spacing:0.22em;
  text-transform:uppercase;
}
.sec-label::before{content:'> '}

/* ── VIDEO STACK ── */
.vid-stack{
  padding:0 2.5rem 6rem;
  display:flex;flex-direction:column;gap:1rem;
  max-width:860px;
}
.vid{border:1px solid #282828}
.vid-header{
  background:#0d0d0d;
  border-bottom:1px solid #282828;
  padding:0.36rem 0.9rem;
  font-size:0.67rem;
  display:flex;justify-content:space-between;align-items:center;
  color:#484848;
}
.vid-status-ok{color:#a82020;letter-spacing:0.06em}
.vid-status-pending{color:#383838;letter-spacing:0.06em}
.vid-frame{
  aspect-ratio:16/9;
  background:#080808;
  position:relative;
  overflow:hidden;
}
.vid-frame video{width:100%;height:100%;object-fit:cover;display:block}
.vid-placeholder{
  position:absolute;inset:0;
  display:flex;align-items:center;justify-content:center;
}
.vid-placeholder.hidden{display:none}
.ph-txt{
  font-size:0.67rem;color:#282828;
  letter-spacing:0.1em;text-align:center;line-height:2.2;
}
.ph-bar{color:#383838}
.vid-footer{
  border-top:1px solid #141414;
  padding:0.52rem 0.9rem;
  font-size:0.68rem;color:#484848;
}

/* ── PRICING ── */
.pricing-wrap{
  padding:0 2.5rem 5rem;
  max-width:860px;
}
.pricing-table{
  width:100%;
  border-collapse:collapse;
  font-size:0.68rem;
  font-family:'Courier New',Courier,monospace;
}
.pricing-table th{
  padding:0.55rem 1rem;
  border-bottom:1px solid #282828;
  color:#484848;
  font-weight:400;
  letter-spacing:0.12em;
  text-align:center;
}
.pricing-table th:first-child{text-align:left;letter-spacing:0.08em}
.pricing-table th.col-rec{color:#a82020;border-bottom-color:#a82020}
.pricing-table td{
  padding:0.55rem 1rem;
  border-bottom:1px solid #141414;
  color:#484848;
  text-align:center;
}
.pricing-table td:first-child{text-align:left;color:#e5e5e5;letter-spacing:0.04em}
.pricing-table td.dim{color:#282828}
.pricing-table td.col-rec{background:#0d0a0a}
.pricing-table td.price{color:#e5e5e5}
.pricing-table td.price-rec{color:#a82020}
.pricing-table tr.platform-all td:first-child{color:#a82020}
.pricing-sub{
  margin-top:0.9rem;
  font-size:0.62rem;
  color:#383838;
  letter-spacing:0.06em;
  font-family:'Courier New',Courier,monospace;
}

/* ── FOOTER ── */
footer{
  border-top:1px solid #282828;
  padding:1.4rem 2.5rem;
  font-size:0.67rem;color:#383838;
  display:flex;justify-content:space-between;align-items:center;
  flex-wrap:wrap;gap:0.8rem;
}
footer a{color:#383838;transition:color 0.15s}
footer a:hover{color:#e5e5e5}
.footer-contact{display:flex;align-items:center;gap:1.4rem;flex-wrap:wrap}
.footer-pay{color:#484848}
.footer-pay .xmr{color:#f97316}
.footer-pay .btc{color:#f7931a}
.footer-sep{color:#282828}
.footer-ch span{color:#e5e5e5}
</style>
</head>
<body>

<nav>
  <span class="nav-logo">GREVIKT</span>
  <a class="nav-login" href="/#/login">[ LOGIN ]</a>
</nav>

<div class="hero">
  <div class="hero-prompt">operator@grevikt:~$</div>
  <div class="hero-wordmark">GREVIKT<span class="cursor"></span></div>
  <div class="hero-saying">the unjust satisfies itself — we just return the grievance.</div>
  <a class="hero-cta" href="/#/login">ACCESS PANEL</a>
</div>

<hr class="rule">
<div class="sec-label">RECORDINGS</div>

<div class="vid-stack" id="vid-stack"></div>

<hr class="rule">
<div class="sec-label">PRICING</div>

<div class="pricing-wrap">
  <table class="pricing-table">
    <thead>
      <tr>
        <th>PLATFORM</th>
        <th>STARTER<br><span style="font-size:0.58rem;color:#282828">20 builds / 10 sessions</span></th>
        <th class="col-rec">BASIC<br><span style="font-size:0.58rem;color:#5a1515">75 builds / 30 sessions</span></th>
        <th>PRO<br><span style="font-size:0.58rem;color:#282828">300 builds / 150 sessions</span></th>
        <th>ELITE<br><span style="font-size:0.58rem;color:#282828">2000 builds / 500 sessions</span></th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td>Windows</td>
        <td class="price">$79<span style="color:#383838">/mo</span></td>
        <td class="price-rec col-rec">$149<span style="color:#5a1515">/mo</span></td>
        <td class="price">$279<span style="color:#383838">/mo</span></td>
        <td class="price">$499<span style="color:#383838">/mo</span></td>
      </tr>
      <tr>
        <td>Linux</td>
        <td class="price">$49<span style="color:#383838">/mo</span></td>
        <td class="price-rec col-rec">$99<span style="color:#5a1515">/mo</span></td>
        <td class="price">$189<span style="color:#383838">/mo</span></td>
        <td class="price">$349<span style="color:#383838">/mo</span></td>
      </tr>
      <tr>
        <td>Android</td>
        <td class="price">$79<span style="color:#383838">/mo</span></td>
        <td class="price-rec col-rec">$149<span style="color:#5a1515">/mo</span></td>
        <td class="price">$279<span style="color:#383838">/mo</span></td>
        <td class="price">$499<span style="color:#383838">/mo</span></td>
      </tr>
      <tr>
        <td>Win + Linux</td>
        <td class="price">$99<span style="color:#383838">/mo</span></td>
        <td class="price-rec col-rec">$189<span style="color:#5a1515">/mo</span></td>
        <td class="price">$349<span style="color:#383838">/mo</span></td>
        <td class="price">$629<span style="color:#383838">/mo</span></td>
      </tr>
      <tr>
        <td>Win + Android</td>
        <td class="price">$129<span style="color:#383838">/mo</span></td>
        <td class="price-rec col-rec">$249<span style="color:#5a1515">/mo</span></td>
        <td class="price">$459<span style="color:#383838">/mo</span></td>
        <td class="price">$829<span style="color:#383838">/mo</span></td>
      </tr>
      <tr>
        <td>Linux + Android</td>
        <td class="price">$109<span style="color:#383838">/mo</span></td>
        <td class="price-rec col-rec">$209<span style="color:#5a1515">/mo</span></td>
        <td class="price">$389<span style="color:#383838">/mo</span></td>
        <td class="price">$699<span style="color:#383838">/mo</span></td>
      </tr>
      <tr class="platform-all">
        <td>All Platforms</td>
        <td class="price-rec">$149<span style="color:#5a1515">/mo</span></td>
        <td class="price-rec col-rec">$289<span style="color:#5a1515">/mo</span></td>
        <td class="price-rec">$539<span style="color:#5a1515">/mo</span></td>
        <td class="price-rec">$969<span style="color:#5a1515">/mo</span></td>
      </tr>
    </tbody>
  </table>
  <div class="pricing-sub">// annual billing &minus;20% &nbsp;&nbsp; crypto only &nbsp;&nbsp; contact to purchase</div>
</div>

<footer>
  <span>Grevikt</span>
  <div class="footer-contact">
    <span class="footer-pay">We accept <span class="xmr">Monero</span> and <span class="btc">Bitcoin</span></span>
    <span class="footer-sep">/</span>
    <span class="footer-ch">Discord: <span>grevikt</span></span>
    <span class="footer-sep">/</span>
    <span class="footer-ch">Telegram: <span>@greviktsomeone</span></span>
  </div>
  <a href="/#/login">Operator login</a>
</footer>

<script>
const VIDS = [
  { file:'demo-overview.mp4',  desc:'Platform Overview — full walkthrough of sessions, modules, and exfil' },
  { file:'demo-build.mp4',     desc:'Building an Implant — modules, PE Crypter, LLVM obfuscation' },
  { file:'demo-session.mp4',   desc:'Live Session — interactive shell, screenshots, and creds on a Windows target' },
  { file:'demo-stealth.mp4',   desc:'AV Bypass — PE Crypter before/after VirusTotal results' },
  { file:'demo-relay.mp4',     desc:'Discord Relay — session check-in and screenshot pushed live' },
];

function card(v, hasVideo) {
  const url = '/landing/media/' + v.file;
  return `<div class="vid">
  <div class="vid-header">
    <span>${v.file}</span>
    ${hasVideo
      ? '<span class="vid-status-ok">● AVAILABLE</span>'
      : '<span class="vid-status-pending">● PENDING</span>'}
  </div>
  <div class="vid-frame">
    ${hasVideo
      ? `<video src="${url}" controls preload="metadata" playsinline></video>`
      : `<div class="vid-placeholder"><div class="ph-txt">RECORDING IN PROGRESS<br><span class="ph-bar">████████░░░░░░░░░░░░░░</span></div></div>`}
  </div>
  <div class="vid-footer">${v.desc}</div>
</div>`;
}

async function init() {
  const stack = document.getElementById('vid-stack');
  const results = await Promise.all(
    VIDS.map(v => fetch('/landing/media/'+v.file,{method:'HEAD'}).then(r=>r.ok).catch(()=>false))
  );
  stack.innerHTML = VIDS.map((v,i) => card(v, results[i])).join('');
}
init();
</script>
</body>
</html>
"""


@router.get("/landing", response_class=HTMLResponse)
async def landing_page():
    return HTMLResponse(content=LANDING_HTML)


@router.get("/demo", response_class=HTMLResponse)
async def landing_page_legacy():
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/landing", status_code=301)


@router.get("/landing/media/{filename}")
async def showcase_media(filename: str):
    if ".." in filename or "/" in filename or "\\" in filename:
        return Response(status_code=400)
    path = SHOWCASE_DIR / filename
    if not path.exists():
        return Response(status_code=404)
    ext = path.suffix.lower()
    media_types = {".mp4": "video/mp4", ".webm": "video/webm", ".jpg": "image/jpeg",
                   ".jpeg": "image/jpeg", ".png": "image/png"}
    mt = media_types.get(ext, "application/octet-stream")
    return FileResponse(str(path), media_type=mt)
