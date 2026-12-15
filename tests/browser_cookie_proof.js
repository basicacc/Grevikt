// Browser proof for the HttpOnly-cookie session.
// Logs in through the real UI, walks every page, checks the token is NOT
// reachable from JavaScript, then reloads to prove the session survives.
const CDP_PORT = Number(process.env.CDP_PORT || 9333);
const BASE = process.env.GREVIKT_BASE_URL || 'http://127.0.0.1:8000';
const USER = process.env.GREVIKT_TEST_USER || '';
const PW = process.env.GREVIKT_TEST_PASS || '';
const SECRET = process.env.GREVIKT_TEST_TOTP_SECRET || '';
if (!USER || !PW || !SECRET) {
  console.error('Set GREVIKT_TEST_USER, GREVIKT_TEST_PASS, and GREVIKT_TEST_TOTP_SECRET');
  process.exit(2);
}

const b32 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';
function totp(secret, forTime = Date.now()) {
  // RFC 6238, SHA1, 6 digits, 30s — done in plain JS so node needs no deps.
  const crypto = require('crypto');
  const key = [];
  let bits = 0, value = 0;
  for (const c of secret.replace(/=+$/, '').toUpperCase()) {
    value = (value << 5) | b32.indexOf(c);
    bits += 5;
    if (bits >= 8) { key.push((value >>> (bits - 8)) & 0xff); bits -= 8; }
  }
  const counter = Math.floor(forTime / 1000 / 30);
  const buf = Buffer.alloc(8);
  buf.writeUInt32BE(Math.floor(counter / 2 ** 32), 0);
  buf.writeUInt32BE(counter >>> 0, 4);
  const hmac = crypto.createHmac('sha1', Buffer.from(key)).update(buf).digest();
  const off = hmac[hmac.length - 1] & 0x0f;
  const code = ((hmac.readUInt32BE(off) & 0x7fffffff) % 1e6).toString().padStart(6, '0');
  return code;
}

async function rpc(ws, id, method, params) {
  const { promise, resolve, reject } = Promise.withResolvers();
  const to = setTimeout(() => reject(new Error('timeout ' + method)), 30000);
  const h = (ev) => {
    const d = JSON.parse(typeof ev.data === 'string' ? ev.data : ev.data.toString());
    if (d.id === id) { clearTimeout(to); ws.removeEventListener('message', h); resolve(d); }
  };
  ws.addEventListener('message', h);
  ws.send(JSON.stringify({ id, method, params }));
  return promise;
}

(async () => {
  const targets = await (await fetch(`http://127.0.0.1:${CDP_PORT}/json/list`)).json();
  const page = targets.find((t) => t.type === 'page');
  const sock = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((r) => sock.addEventListener('open', r));
  let n = 1;
  const call = (m, p) => rpc(sock, n++, m, p);

  await call('Page.enable', {});
  await call('Runtime.enable', {});
  const ev = async (expr, awaitPromise = true) => {
    const r = await call('Runtime.evaluate', { expression: expr, awaitPromise, returnByValue: true });
    if (r.result?.exceptionDetails) return { error: r.result.exceptionDetails.text };
    return r.result?.result?.value;
  };
  const go = async (url, wait = 1800) => {
    await call('Page.navigate', { url });
    await new Promise((r) => setTimeout(r, wait));
  };

  const out = [];
  const mark = (ok, msg) => { out.push(`${ok ? 'PASS' : 'FAIL'} ${msg}`); };

  // --- 0. guaranteed logged-out starting point ---
  await call('Network.clearBrowserCookies', {});
  await go(`${BASE}/#/login`, 1500);
  await ev('(()=>{try{localStorage.clear();sessionStorage.clear()}catch(e){};return 1})()');
  // The SPA keeps its own auth state in memory, so a hard reload is required
  // for it to re-check with the server and find no session.
  await call('Page.reload', { ignoreCache: true });
  await new Promise((r) => setTimeout(r, 3000));
  for (let i = 0; i < 15; i++) {
    if (await ev(`!!document.getElementById('login-user')`)) break;
    await new Promise((r) => setTimeout(r, 500));
  }
  mark(await ev(`!!document.getElementById('login-user')`) === true, 'login form present');

  // --- 1. login through the real form ---
  await ev(`(async () => {
    const u = document.getElementById('login-user') || document.querySelector('input[autocomplete=username]');
    const p = document.getElementById('login-pass') || document.querySelector('input[type=password]');
    if (!u || !p) return 'no-form';
    u.value = ${JSON.stringify(USER)}; u.dispatchEvent(new Event('input', {bubbles:true}));
    p.value = ${JSON.stringify(PW)}; p.dispatchEvent(new Event('input', {bubbles:true}));
    const f = document.querySelectorAll('form')[0];
    if (!f) return 'no-form-el';
    f.requestSubmit ? f.requestSubmit() : f.dispatchEvent(new Event('submit',{bubbles:true,cancelable:true}));
    return 'clicked';
  })()`);
  for (let i = 0; i < 20; i++) {
    const ready = await ev(`!!document.getElementById('totp-code')`);
    if (ready) break;
    await new Promise((r) => setTimeout(r, 400));
  }
  const totpInfo = await ev(`JSON.stringify([...document.querySelectorAll('input')].map(i=>({id:i.id,type:i.type,im:i.inputMode,ac:i.autocomplete})))`);
  mark(/one-time-code|totp/i.test(totpInfo || ''), `TOTP step shown: ${totpInfo}`);

  // --- 2. submit the code ---
  const submitResult = await ev(`(async () => {
    const el = document.getElementById('totp-code');
    if (!el) return 'no-input';
    el.focus();
    el.value = ${JSON.stringify(totp(SECRET))};
    el.dispatchEvent(new Event('input', {bubbles:true}));
    el.dispatchEvent(new Event('change', {bubbles:true}));
    await new Promise(r => setTimeout(r, 300));
    const btn = [...document.querySelectorAll('button')].find(b => /^\s*verify\s*$/i.test(b.textContent));
    const f = document.querySelectorAll('form')[0];
    if (!f) return 'no-form-el';
    f.requestSubmit ? f.requestSubmit() : f.dispatchEvent(new Event('submit',{bubbles:true,cancelable:true}));
    return 'submitted';
  })()`);
  mark(submitResult === 'submitted', `code submitted (${submitResult})`);
  for (let i = 0; i < 25; i++) {
    const h = await ev('location.hash');
    if (h && !h.includes('login')) break;
    await new Promise((r) => setTimeout(r, 500));
  }
  const hash = await ev('location.hash');
  mark(hash && !hash.includes('login'), `logged in, hash=${hash}`);

  // --- 3. the token must be unreachable from JS ---
  const lsTok = await ev(`localStorage.getItem('grevikt_token')`);
  const lsRef = await ev(`localStorage.getItem('grevikt_refresh')`);
  mark(lsTok === null, `localStorage has no access token (got ${JSON.stringify(lsTok)})`);
  mark(lsRef === null, `localStorage has no refresh token (got ${JSON.stringify(lsRef)})`);
  const ck = await call('Network.getAllCookies', {});
  const mine = (ck.result?.cookies || []).filter((c) => /grevikt_(sid|rid)/.test(c.name));
  mark(mine.length === 2, `both session cookies stored (${mine.map(c=>c.name).join(',')})`);
  mark(mine.every((c) => c.httpOnly), 'cookies are HttpOnly');
  mark(mine.every((c) => c.sameSite === 'Strict'), 'cookies are SameSite=Strict');

  const cookieNames = await ev(`document.cookie`);
  const leak = /grevikt_(sid|rid)/.test(cookieNames || '');
  mark(!leak, `document.cookie cannot see the session cookies`);

  // --- 4. reload: session must survive on the cookie alone ---
  await go(`${BASE}/#${(hash || '#/dashboard').replace(/^#/, '')}`, 3000);
  const afterReload = await ev(`location.hash`);
  mark(afterReload && !afterReload.includes('login'), `session survived reload, hash=${afterReload}`);

  // --- 5. walk every page and count rendered content + JS errors ---
  const pages = ['dashboard/sessions', 'dashboard/build', 'dashboard/exploit', 'dashboard/ops',
                 'dashboard/badusb', 'dashboard/supply', 'dashboard/docs', 'dashboard/api',
                 'dashboard/admin', 'dashboard/settings'];
  for (const p of pages) {
    await go(`${BASE}/#/${p}`, 2200);
    const info = await ev(`(() => {
      const txt = (document.body.innerText || '');
      return { len: txt.length, hasLogin: /sign in/i.test(txt) };
    })()`);
    mark(info && info.len > 200 && !info.hasLogin, `${p} rendered (${info?.len} chars)`);
  }

  // --- 6. logout clears the cookie server-side ---
  await go(`${BASE}/#/dashboard/settings`, 2500);
  const logoutRes = await ev(`fetch('/api/auth/logout', {method:'POST', headers:{'Content-Type':'application/json'}, body:'{}'}).then(r => r.status)`);
  mark(logoutRes === 200, `logout returned ${logoutRes}`);
  const meAfter = await ev(`fetch('/api/auth/me').then(r => r.status)`);
  mark(meAfter === 401, `after logout /api/auth/me is ${meAfter}`);

  console.log(out.join('\n'));
  const fails = out.filter((l) => l.startsWith('FAIL')).length;
  console.log(`\n${out.length - fails} passed, ${fails} failed`);
  sock.close();
  process.exit(fails ? 1 : 0);
})().catch((e) => { console.error('HARNESS ERROR', e); process.exit(2); });
