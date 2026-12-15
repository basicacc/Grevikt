<script>
  import { onMount } from 'svelte'
  import { apiJson } from '../lib/api.js'

  let open = false
  let ks = { global: { on: false, reason: 'Global' }, campaigns: {} }
  let approvals = []
  let error = ''
  let busy = false

  let host = '127.0.0.1'
  let port = 8443
  let fp = null
  let fpBusy = false

  let approvedIds = new Set()

  // Gates: the redirectors an implant can fail over through.
  let gates = []
  let gateSummary = null
  let gateBusy = false
  let hostEdit = {}
  let probeOn = true

  async function loadGates(probe = probeOn) {
    try {
      const r = await apiJson('/api/gates?probe=' + (probe ? 1 : 0))
      if (r && Array.isArray(r.gates)) {
        // Gates with an address first, then by state, so the list is usable
        // even when many gates were never configured.
        const order = { up: 0, seen: 1, quiet: 2, down: 3, unconfigured: 4 }
        gates = [...r.gates].sort((a, b) =>
          (a.host ? 0 : 1) - (b.host ? 0 : 1) ||
          (order[a.state] ?? 9) - (order[b.state] ?? 9) ||
          a.name.localeCompare(b.name))
        gateSummary = r.summary || null
      }
    } catch (e) {
      gates = []
    }
  }

  async function saveHost(g) {
    gateBusy = true
    try {
      await apiJson('/api/gates/' + g.id + '/host', {
        method: 'POST',
        body: { host: hostEdit[g.id] ?? g.host },
      })
      await loadGates(true)
    } catch (e) {
      error = e?.error || e?.message || 'Gate host failed'
    }
    gateBusy = false
  }


  async function load() {
    try {
      const s = await apiJson('/api/killswitch')
      // POST returns one switch entry; GET returns the whole status. Only keep
      // a shape the template can read.
      if (s && s.global) ks = s
      const a = await apiJson('/api/approvals')
      if (Array.isArray(a)) approvals = a
      await loadGates(false)
      error = ''
    } catch (e) {
      // A read-only account may not see these; keep the panel quiet.
      if (e?.status === 403) error = 'Not permitted for this account'
    }
  }

  onMount(() => {
    load()
    const t = setInterval(load, 15000)
    return () => clearInterval(t)
  })

  async function toggleSwitch() {
    busy = true
    error = ''
    try {
      const on = !ks.global.on
      const reason = on ? (prompt('Reason for stopping all commands?') || '') : ''
      await apiJson('/api/killswitch', { method: 'POST', body: { on, reason } })
      await load()
    } catch (e) {
      error = e?.error || e?.message || 'Switch failed'
    }
    busy = false
  }

  async function decide(id, action) {
    busy = true
    error = ''
    try {
      await apiJson(`/api/approvals/${id}/${action}`, { method: 'POST' })
      if (action === 'deny') approvals = approvals.filter(a => a.id !== id)
      else approvedIds = new Set([...approvedIds, id])
      await load()
    } catch (e) {
      error = e?.error || e?.message || 'Approval failed'
    }
    busy = false
  }

  async function fingerprint() {
    fpBusy = true
    fp = null
    try {
      fp = await apiJson(`/api/listeners/tls?host=${encodeURIComponent(host)}&port=${port}`)
    } catch (e) {
      fp = { tls: false, error: e?.error || e?.message || 'Request failed' }
    }
    fpBusy = false
  }
</script>

<div class="ops">
  <button class="ops-head" on:click={() => open = !open}>
    <span class="d" class:on={ks.global.on}></span>
    <span class="lbl">CONTROL</span>
    {#if ks.global.on}<span class="tag stop">STOPPED</span>{/if}
    {#if approvals.length > 0}<span class="tag wait">{approvals.length} to approve</span>{/if}
    <span class="chev">{open ? '▾' : '▸'}</span>
  </button>

  {#if open}
    <div class="ops-body">
      <div class="row">
        <button class="stop-btn" class:active={ks.global.on} on:click={toggleSwitch} disabled={busy}>
          {#if ks.global.on}RESUME ALL COMMANDS{:else}STOP ALL COMMANDS{/if}
        </button>
      </div>
      {#if ks.global.on}
        <div class="note">All commands are refused. Turn the switch off to resume.</div>
      {/if}

      {#if approvals.length > 0}
        <div class="sect">PENDING APPROVALS</div>
        {#each approvals as a (a.id)}
          <div class="appr">
            <div class="appr-top">
              <b>{a.cmd}</b>{#if a.arg} <span class="arg">{a.arg}</span>{/if}
            </div>
            <div class="appr-meta">{a.requester} · {a.session_id.slice(0, 18)}</div>
            <div class="appr-act">
              <button class="ok" on:click={() => decide(a.id, 'approve')} disabled={busy}>Approve</button>
              <button class="no" on:click={() => decide(a.id, 'deny')} disabled={busy}>Deny</button>
            </div>
          </div>
        {/each}
      {/if}

      <div class="sect">
        GATES
        {#if gateSummary}<span class="dim"> · {gateSummary.up} up / {gateSummary.total}</span>{/if}
        <button class="mini" on:click={() => loadGates(true)} disabled={gateBusy}>PROBE</button>
      </div>
      {#if gates.length === 0}
        <div class="note">No gates yet. Build one under Supply, then set its address here.</div>
      {:else}
        {#each gates.filter(g => g.host).concat(gates.filter(g => !g.host).slice(0, !gates.some(g => g.host) ? 6 : 0)) as g (g.id)}
          <div class="gate">
            <span class="gd" class:up={g.state === 'up'} class:seen={g.state === 'seen'}
              class:down={g.state === 'down' || g.state === 'quiet'}></span>
            <span class="gname">{g.name || g.id.slice(0, 8)}</span>
            <span class="gstate">{g.state}{#if g.latency_ms != null} · {g.latency_ms}ms{/if}</span>
            <input class="in gedit" type="text" placeholder="host[:port]"
              value={hostEdit[g.id] ?? g.host}
              on:input={(e) => hostEdit = { ...hostEdit, [g.id]: e.currentTarget.value }}
              on:keydown={(e) => e.key === 'Enter' && saveHost(g)} />
            <button class="mini" on:click={() => saveHost(g)} disabled={gateBusy}>SET</button>
          </div>
        {/each}
        {#if gates.filter(g => !g.host).length > (gates.some(g => g.host) ? 0 : 6)}
          <div class="note">
            {gates.filter(g => !g.host).length} more gates without an address — set one to use it.
          </div>
        {/if}
      {/if}

      <div class="sect">LISTENER FINGERPRINT</div>
      <div class="fpline">
        <input class="in" type="text" bind:value={host} placeholder="host" />
        <input class="in port" type="number" bind:value={port} placeholder="port" />
        <button class="fp-btn" on:click={fingerprint} disabled={fpBusy}>{fpBusy ? '…' : 'Scan'}</button>
      </div>
      {#if fp}
        {#if fp.tls}
          <div class="fp-res">
            <div><span class="k">JA4S</span> <code>{fp.ja4s}</code></div>
            <div><span class="k">TLS</span> {fp.version} · {fp.cipher}{#if fp.negotiated?.alpn} · {fp.negotiated.alpn}{/if}</div>
            {#if fp.certificate?.subject}
              <div><span class="k">CERT</span> {fp.certificate.subject}</div>
              <div class="dim">{fp.certificate.not_after}</div>
            {/if}
          </div>
        {:else}
          <div class="note bad">Not TLS: {fp.error}</div>
        {/if}
      {/if}

      {#if error}<div class="note bad">{error}</div>{/if}
    </div>
  {/if}
</div>

<style>
  .ops { border-bottom: 1px solid var(--border); }
  .ops-head {
    width: 100%; display: flex; align-items: center; gap: 0.4rem;
    background: transparent; border: 0; color: var(--text-2); cursor: pointer;
    padding: 0.4rem 0.6rem; font-family: var(--mono); font-size: 0.58rem;
    letter-spacing: 0.1em; text-align: left;
  }
  .ops-head:hover { background: var(--bg-2); }
  .d { width: 7px; height: 7px; border-radius: 50%; background: #35c46a; }
  .d.on { background: #e0483c; }
  .lbl { font-weight: 700; }
  .chev { margin-left: auto; opacity: 0.6; }
  .tag { padding: 1px 5px; border-radius: 3px; font-size: 0.52rem; }
  .tag.stop { background: #e0483c; color: #fff; }
  .tag.wait { background: #c9a227; color: #1a1a1a; }
  .ops-body { padding: 0.5rem 0.6rem 0.7rem; display: flex; flex-direction: column; gap: 0.45rem; }
  .stop-btn {
    width: 100%; padding: 0.4rem; border-radius: 4px; cursor: pointer;
    background: var(--bg-2); color: #e0483c; border: 1px solid #e0483c;
    font-family: var(--mono); font-size: 0.58rem; letter-spacing: 0.08em;
  }
  .stop-btn.active { background: #e0483c; color: #fff; }
  .note { font-size: 0.6rem; color: var(--text-3); }
  .note.bad { color: #e0483c; }
  .sect { font-family: var(--mono); font-size: 0.55rem; letter-spacing: 0.1em; color: var(--text-3); margin-top: 0.2rem; }
  .appr { border: 1px solid var(--border); border-radius: 4px; padding: 0.35rem 0.4rem; }
  .appr-top { font-size: 0.65rem; color: var(--text-1); }
  .appr-top .arg { color: var(--text-3); }
  .appr-meta { font-size: 0.55rem; color: var(--text-3); margin: 2px 0 4px; }
  .appr-act { display: flex; gap: 0.3rem; }
  .appr-act button {
    flex: 1; border-radius: 3px; cursor: pointer; font-size: 0.55rem; padding: 2px 0;
    border: 1px solid var(--border); background: var(--bg-2); color: var(--text-2);
  }
  .appr-act .ok { border-color: #35c46a; color: #35c46a; }
  .appr-act .no { border-color: #e0483c; color: #e0483c; }
  .fpline { display: flex; gap: 0.25rem; }
  .in {
    flex: 1; min-width: 0; background: var(--bg-2); border: 1px solid var(--border);
    border-radius: 3px; color: var(--text-1); font-size: 0.6rem; padding: 2px 4px;
  }
  .in.port { flex: 0 0 56px; }
  .fp-btn {
    background: var(--bg-2); border: 1px solid var(--border); border-radius: 3px;
    color: var(--text-2); font-size: 0.58rem; padding: 2px 6px; cursor: pointer;
  }
  .gate { display: flex; align-items: center; gap: 0.3rem; }
  .gd { width: 6px; height: 6px; border-radius: 50%; background: var(--text-3); flex: 0 0 6px; }
  .gd.up { background: #35c46a; }
  .gd.seen { background: #c9a227; }
  .gd.down { background: #e0483c; }
  .gname { font-size: 0.58rem; color: var(--text-2); max-width: 70px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .gstate { font-size: 0.5rem; color: var(--text-3); flex: 0 0 auto; }
  .gedit { flex: 1 1 60px; min-width: 50px; }
  .mini {
    background: var(--bg-2); border: 1px solid var(--border); border-radius: 3px;
    color: var(--text-2); font-size: 0.5rem; padding: 1px 4px; cursor: pointer;
  }
  .sect .mini { float: right; }
  .fp-res { font-size: 0.58rem; color: var(--text-2); display: flex; flex-direction: column; gap: 2px; }
  .fp-res code { font-size: 0.58rem; color: #35c46a; }
  .fp-res .k { color: var(--text-3); }
  .dim { color: var(--text-3); }
</style>
