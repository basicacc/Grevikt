<script>
  import { onMount, onDestroy } from 'svelte'
  import { api } from '../lib/api.js'

  let targetOs = 'windows'
  let board = 'leonardo'
  let payloadUrl = ''
  let trustToken = ''
  let delayBefore = 1000
  let delayBetween = 100
  let method = 'curl'
  let generating = false
  let result = null
  let error = null
  let copied = false
  let encoded = false

  let payloadSource = 'custom'
  let builds = []
  let selectedBuild = ''
  let githubToken = ''
  let hosting = false

  $: if (targetOs === 'windows') {
    if (method === 'wget') method = 'curl'
  } else {
    if (!['curl', 'wget'].includes(method)) method = 'curl'
  }

  async function fetchBuilds() {
    try {
      const res = await api('/api/badusb/builds')
      const data = await res.json()
      builds = data.builds || []
    } catch {}
  }

  async function hostPayload(hostMethod) {
    if (!selectedBuild) { error = 'Select a build first'; return }
    hosting = true
    error = null
    try {
      const res = await api('/api/badusb/host', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          build_id: selectedBuild,
          host_method: hostMethod,
          github_token: githubToken,
        })
      })
      const data = await res.json()
      if (data.status === 'ok') {
        payloadUrl = data.url
        encoded = data.encoded || false
        if (data.target_os) targetOs = data.target_os
      } else {
        error = data.error || 'Hosting failed'
      }
    } catch (e) {
      error = e.message
    } finally {
      hosting = false
    }
  }

  function useLureUrl() {
    const b = builds.find(x => x.build_id === selectedBuild)
    if (b && b.lure_token) {
      payloadUrl = `${location.origin}/dl/${b.lure_token}`
      encoded = false
      if (b.target_os) targetOs = b.target_os
    } else {
      error = 'Selected build has no lure URL'
    }
  }

  async function generate() {
    if (!payloadUrl) { error = 'Payload URL required'; return }
    generating = true
    error = null
    result = null
    try {
      const res = await api('/api/badusb/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          target_os: targetOs,
          payload_url: payloadUrl,
          trust_token: trustToken,
          board,
          delay_before: delayBefore,
          delay_between: delayBetween,
          method,
          encoded,
        })
      })
      const data = await res.json()
      if (data.status === 'ok') {
        result = data
      } else {
        error = data.error || 'Generation failed'
      }
    } catch (e) {
      error = e.message
    } finally {
      generating = false
    }
  }

  function copySketch() {
    if (!result) return
    navigator.clipboard.writeText(result.sketch)
    copied = true
    setTimeout(() => copied = false, 2000)
  }

  function downloadSketch() {
    if (!result) return
    const blob = new Blob([result.sketch], { type: 'text/plain' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = result.filename
    a.click()
    URL.revokeObjectURL(url)
  }

  function downloadTrustAgent() {
    if (!result || !result.trust_agent) return
    const blob = new Blob([result.trust_agent], { type: 'text/x-python' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'trust_agent.py'
    a.click()
    URL.revokeObjectURL(url)
  }

  onMount(() => { fetchBuilds() })
  onDestroy(() => {
    window.removeEventListener('mousemove', onBadResizeMove)
    window.removeEventListener('mouseup', stopBadResize)
  })

  // ── Panel resize ────────────────────────────────────────────────────
  let badLeftW = parseInt(localStorage.getItem('grvkt_bad_lw') || '380')
  let badResizing = false, badStartX = 0, badStartW = 0
  function startBadResize(e) {
    badResizing = true; badStartX = e.clientX; badStartW = badLeftW
    document.body.style.cursor = 'col-resize'; document.body.style.userSelect = 'none'
    window.addEventListener('mousemove', onBadResizeMove)
    window.addEventListener('mouseup', stopBadResize)
  }
  function onBadResizeMove(e) {
    if (!badResizing) return
    badLeftW = Math.max(260, Math.min(600, badStartW + (e.clientX - badStartX)))
  }
  function stopBadResize() {
    badResizing = false
    document.body.style.cursor = ''; document.body.style.userSelect = ''
    localStorage.setItem('grvkt_bad_lw', badLeftW)
    window.removeEventListener('mousemove', onBadResizeMove)
    window.removeEventListener('mouseup', stopBadResize)
  }
</script>

<div class="badusb-page">
  <div class="config-panel" style="width:{badLeftW}px; min-width:{badLeftW}px; max-width:{badLeftW}px">
    <div class="section-head">
      <span class="section-title">BADUSB PAYLOAD GENERATOR</span>
    </div>

    <div class="form-grid">
      <div class="tg-row">
        <span class="tg-label">TARGET</span>
        <select class="tg-select" bind:value={targetOs}>
          <option value="windows">Windows</option>
          <option value="linux">Linux</option>
        </select>
      </div>

      <div class="tg-row">
        <span class="tg-label">BOARD</span>
        <select class="tg-select" bind:value={board}>
          <option value="leonardo">Arduino Leonardo / Pro Micro</option>
          <option value="digispark">DigiSpark ATtiny85</option>
          <option value="ducky">USB Rubber Ducky (DuckyScript)</option>
        </select>
      </div>

      <div class="tg-row">
        <span class="tg-label">METHOD</span>
        <select class="tg-select" bind:value={method}>
          {#if targetOs === 'windows'}
            <option value="curl">curl (cmd.exe)</option>
            <option value="bitsadmin">bitsadmin (cmd.exe)</option>
            <option value="certutil">certutil (cmd.exe)</option>
            <option value="mshta">mshta (LOLBin)</option>
            <option value="powershell">PowerShell (IWR)</option>
          {:else}
            <option value="curl">curl</option>
            <option value="wget">wget</option>
          {/if}
        </select>
      </div>

      <div class="tg-row">
        <span class="tg-label">SOURCE</span>
        <select class="tg-select" bind:value={payloadSource}>
          <option value="custom">Custom URL</option>
          <option value="build">From Build</option>
        </select>
      </div>

      {#if payloadSource === 'custom'}
      <div class="tg-row">
        <span class="tg-label">URL</span>
        <input type="text" class="tg-input" bind:value={payloadUrl}
               placeholder="https://yourserver/dl/token or gist raw URL" />
      </div>
      {:else}
      <div class="tg-row">
        <span class="tg-label">BUILD</span>
        <select class="tg-select" bind:value={selectedBuild}>
          <option value="">-- select --</option>
          {#each builds as b}
            <option value={b.build_id}>{b.short_id} | {b.target_os} | {b.capabilities?.join('+') || 'base'} -- {(b.binary_size/1024).toFixed(1)}KB | {b.built_at}</option>
          {/each}
        </select>
      </div>
      <div class="host-btns">
        <button class="tbtn" on:click={() => hostPayload('paste.rs')} disabled={!selectedBuild || hosting}>
          {hosting ? '...' : 'PASTE.RS'}
        </button>
        <button class="tbtn" on:click={() => hostPayload('0x0.st')} disabled={!selectedBuild || hosting}>
          {hosting ? '...' : '0X0.ST'}
        </button>
        <button class="tbtn" on:click={() => hostPayload('github')} disabled={!selectedBuild || hosting || !githubToken}>
          GIST
        </button>
        <input type="text" class="gh-token" bind:value={githubToken} placeholder="GH PAT" />
      </div>
      {#if payloadUrl}
        <div class="tg-note">URL: {payloadUrl} {encoded ? '(b64)' : '(raw)'}</div>
      {/if}
      {/if}

      {#if board !== 'ducky'}
      <div class="tg-row">
        <span class="tg-label">TRUST</span>
        <input type="text" class="tg-input" bind:value={trustToken}
               placeholder="Token to skip on your PC (optional)" />
      </div>
      {/if}

      <div class="tg-row">
        <span class="tg-label">DELAY MS</span>
        <div class="delay-inputs">
          <input type="number" bind:value={delayBefore} min="100" max="10000" />
          <span class="delay-hint">before</span>
          <input type="number" bind:value={delayBetween} min="50" max="2000" />
          <span class="delay-hint">between keys</span>
        </div>
      </div>
    </div>

    <button class="build-btn" on:click={generate} disabled={generating}>
      {generating ? 'GENERATING...' : 'GENERATE SKETCH'}
    </button>

    {#if error}
      <div class="err-msg">{error}</div>
    {/if}

    {#if trustToken && board !== 'ducky'}
    <div class="trust-agent-box">
      <div class="section-head">
        <span class="section-title">LOCAL TRUST AGENT</span>
      </div>
      <p class="trust-desc">
        The trust agent runs on YOUR machine where the BadUSB will be plugged in.
        It monitors for new USB serial devices and sends the trust token automatically,
        so the BadUSB skips your PC.
      </p>
      <div class="trust-steps">
        <p>1. Generate a sketch with a trust token set above</p>
        <p>2. Download the trust_agent.py script</p>
        <p>3. Install pyserial: <code>pip install pyserial</code></p>
        <p>4. Run: <code>python trust_agent.py</code></p>
        <p>5. Keep it running while you plug in the BadUSB to test</p>
      </div>
      {#if result && result.trust_agent}
        <button class="tbtn" on:click={downloadTrustAgent}>DOWNLOAD TRUST AGENT</button>
      {:else}
        <div class="trust-hint">Generate a sketch first to get the trust agent script.</div>
      {/if}
    </div>
    {/if}

  </div>

  <div class="bad-drag-handle" class:dragging={badResizing} on:mousedown={startBadResize} role="separator" aria-orientation="vertical" title="Drag to resize"></div>

  <div class="output-panel">
    <div class="section-head">
      <span class="section-title">
        {#if result}
          {result.filename}
        {:else}
          OUTPUT
        {/if}
      </span>
      {#if result}
        <button class="tbtn ml-auto" on:click={copySketch}>
          {copied ? 'COPIED' : 'COPY'}
        </button>
        <button class="tbtn" on:click={downloadSketch}>DOWNLOAD</button>
      {/if}
    </div>

    <div class="code-area">
      {#if result}
        <pre class="sketch-code">{result.sketch}</pre>
      {:else}
        <p class="empty-msg padded">Configure and generate to see output here.</p>
      {/if}
    </div>
  </div>
</div>

<style>
  .badusb-page {
    display: flex;
    height: 100%;
    overflow: hidden;
  }

  .config-panel {
    width: 380px;
    min-width: 260px;
    flex-shrink: 0;
    background: var(--bg-2);
    border-right: none;
    padding: 1.2rem;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 0.8rem;
  }

  .bad-drag-handle {
    width: 5px;
    background: var(--border);
    cursor: col-resize;
    flex-shrink: 0;
    position: relative;
    transition: background 0.15s;
  }
  .bad-drag-handle::after { content: ''; position: absolute; inset: 0 -4px; }
  .bad-drag-handle:hover, .bad-drag-handle.dragging { background: var(--accent); }

  .output-panel {
    flex: 1;
    min-width: 0;
    background: var(--bg);
    padding: 1.2rem;
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }

  .form-grid {
    display: flex;
    flex-direction: column;
    gap: 0.5rem;
    margin-bottom: 0.8rem;
  }

  .delay-inputs {
    display: flex;
    align-items: center;
    gap: 0.4rem;
    flex: 1;
  }
  .delay-inputs input {
    width: 70px;
    flex: none;
  }
  .delay-hint {
    font-family: var(--mono);
    font-size: 0.65rem;
    color: var(--text-3);
  }

  .host-btns {
    display: flex;
    gap: 0.3rem;
    align-items: center;
    flex-wrap: wrap;
  }
  .gh-token {
    width: 80px !important;
    flex: none !important;
    font-size: 0.7rem !important;
  }

  .err-msg {
    font-family: var(--mono);
    font-size: 0.75rem;
    color: var(--red);
    padding: 0.4rem 0.7rem;
    background: rgba(192, 64, 64, 0.08);
    border: 1px solid rgba(192, 64, 64, 0.3);
    border-radius: 5px;
  }


  .trust-agent-box {
    background: var(--bg-3);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 0.7rem;
  }
  .trust-desc {
    font-family: var(--mono);
    font-size: 0.65rem;
    color: var(--text-2);
    line-height: 1.5;
    margin-bottom: 0.5rem;
  }
  .trust-steps {
    margin: 0.4rem 0 0.6rem;
    padding: 0.4rem 0.6rem;
    background: var(--bg);
    border: 1px solid var(--border);
    border-radius: 4px;
  }
  .trust-steps p {
    font-family: var(--mono);
    font-size: 0.62rem;
    color: var(--text-2);
    padding: 0.1rem 0;
  }
  .trust-steps code {
    color: var(--text);
    background: var(--bg-3);
    padding: 0.1rem 0.3rem;
    border-radius: 3px;
    font-size: 0.6rem;
  }
  .trust-hint {
    font-family: var(--mono);
    font-size: 0.62rem;
    color: var(--text-3);
    margin-top: 0.3rem;
  }

  .code-area {
    flex: 1;
    overflow: auto;
    background: var(--bg-2);
    border: 1px solid var(--border);
    border-radius: 6px;
    margin-top: 0.5rem;
  }

  .sketch-code {
    font-family: var(--mono);
    font-size: 0.75rem;
    color: var(--text);
    padding: 1rem;
    margin: 0;
    white-space: pre;
    line-height: 1.5;
  }
</style>
