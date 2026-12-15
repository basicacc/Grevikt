<script>
  import { createEventDispatcher, onMount, onDestroy, tick } from 'svelte'

  const dispatch = createEventDispatcher()

  const STEPS = [
    {
      id:    'tour-settings',
      title: 'Set Up a Gate First',
      desc:  'Gates are relay binaries you deploy on any VPS or server. Implants connect to the gate — never directly to Grevikt. The gate forwards traffic to this C2 over an encrypted channel. Open Settings → Gates to build your first one.',
      place: 'below-left',
    },
    {
      id:    'tour-tab-build',
      title: 'Build Your Implant',
      desc:  'Once a gate is live, go to Build to create your payload. Choose target OS and arch, enable modules (keylogger, screenshot, miner…), pick an obfuscation loader, then download the binary.',
      place: 'below-left',
    },
    {
      id:    'tour-tab-sessions',
      title: 'Manage Sessions',
      desc:  'When an implant checks in through a gate, a session appears here in real time. Click it to interact — shell, screenshots, credentials, file browser, keylog, and more. Tags and notes let you annotate each box.',
      place: 'below-left',
    },
    {
      id:    'tour-tab-exploit',
      title: 'Exploit with Metasploit',
      desc:  'The Exploit page gives you a full Metasploit integration with no public IP required. Start an MSF tunnel through any active session — meterpreter travels inside the existing implant channel. Use the module browser, embedded msfconsole, one-click post-ex (hash dump, privesc, cred collector), and the VULNS tab to review and export db.vulns / db.creds.',
      place: 'below-left',
    },
    {
      id:    'tour-tab-exploit',
      title: 'Network Topology',
      desc:  'The NETWORK tab on the Exploit page renders your full infrastructure as a live graph — C2 at the centre, gates in a ring, implants grouped by subnet. Click a session node to tag it, start an MSF tunnel, or lateral-deploy a new implant through it. The graph refreshes every 5 seconds.',
      place: 'below-left',
    },
  ]

  let step = 0
  let prevEl = null
  let visible = false

  let tooltipLeft = 0
  let tooltipTop  = 0
  let nubLeft     = 20

  $: isLast = step === STEPS.length - 1

  function getEl(idx) {
    return document.getElementById(STEPS[idx].id)
  }

  function applyStep(idx) {
    if (prevEl) prevEl.classList.remove('tour-hl')
    const el = getEl(idx)
    if (!el) return
    el.classList.add('tour-hl')
    prevEl = el
    reposition(el, STEPS[idx].place)
  }

  function reposition(el, place) {
    const r   = el.getBoundingClientRect()
    const W   = 280
    const GAP = 12

    let left = r.left
    if (left + W > window.innerWidth - 8) left = window.innerWidth - W - 8
    if (left < 8) left = 8

    tooltipLeft = left
    tooltipTop  = r.bottom + GAP
    nubLeft     = Math.max(8, Math.min(r.left + r.width / 2 - left - 4, W - 20))
  }

  async function next() {
    if (step < STEPS.length - 1) {
      step++
      await tick()
      applyStep(step)
    } else {
      finish()
    }
  }

  function back() {
    if (step > 0) {
      step--
      applyStep(step)
    }
  }

  function finish() {
    cleanup()
    const CURRENT_TOUR_VERSION = 2
    localStorage.setItem(`grevikt_tour_v${CURRENT_TOUR_VERSION}`, '1')
    // Authenticated by the session cookie, which the browser sends.
    fetch('/api/auth/onboarding/complete', { method: 'POST' }).catch(() => {})
    dispatch('done')
  }

  function cleanup() {
    if (prevEl) { prevEl.classList.remove('tour-hl'); prevEl = null }
  }

  function onKey(e) {
    if      (e.key === 'Escape')                         finish()
    else if (e.key === 'ArrowRight' || e.key === 'Enter') next()
    else if (e.key === 'ArrowLeft')                       back()
  }

  function onResize() {
    const el = getEl(step)
    if (el) reposition(el, STEPS[step].place)
  }

  onMount(async () => {
    await tick()
    visible = true
    applyStep(0)
    document.addEventListener('keydown', onKey)
    window.addEventListener('resize', onResize)
  })

  onDestroy(() => {
    cleanup()
    document.removeEventListener('keydown', onKey)
    window.removeEventListener('resize', onResize)
  })
</script>

{#if visible}
  <div
    class="tour-backdrop"
    on:click|self={finish}
    role="presentation"
  ></div>

  <div
    class="tour-tooltip"
    style="left:{tooltipLeft}px;top:{tooltipTop}px"
    role="dialog"
    aria-modal="true"
    aria-label="Onboarding step {step + 1} of {STEPS.length}"
  >
    <div class="tt-nub" style="left:{nubLeft}px"></div>

    <div class="tt-top">
      <span class="tt-stepnum">STEP {step + 1} OF {STEPS.length}</span>
      <button class="tt-skip" on:click={finish}>Skip tour</button>
    </div>

    <div class="tt-body">
      <div class="tt-title">{STEPS[step].title}</div>
      <p   class="tt-desc">{STEPS[step].desc}</p>
    </div>

    <div class="tt-foot">
      <div class="tt-dots">
        {#each STEPS as _, i}
          <div class="tt-dot" class:cur={i === step} class:done={i < step}></div>
        {/each}
      </div>
      <div class="tt-btns">
        {#if step > 0}
          <button class="tt-btn tt-ghost" on:click={back}>← Back</button>
        {/if}
        <button class="tt-btn tt-primary" on:click={next}>
          {isLast ? 'Done' : 'Next →'}
        </button>
      </div>
    </div>
  </div>
{/if}

<style>
  /* Applied to real DOM elements via JS — needs :global */
  :global(.tour-hl) {
    outline: 2px solid var(--accent) !important;
    outline-offset: 5px !important;
    box-shadow: 0 0 0 8px rgba(168,32,32,0.1), 0 0 24px rgba(168,32,32,0.18) !important;
    border-radius: 4px;
  }

  .tour-backdrop {
    position: fixed;
    inset: 0;
    background: rgba(0, 0, 0, 0.75);
    z-index: 5; /* below topbar z-index:10, above regular content */
    cursor: default;
    animation: bd-in 0.22s ease;
  }
  @keyframes bd-in { from { opacity: 0 } to { opacity: 1 } }

  .tour-tooltip {
    position: fixed;
    z-index: 20; /* above topbar z-index:10 */
    width: 280px;
    background: var(--bg-2);
    border: 1px solid var(--border-h);
    border-top: 2px solid var(--accent);
    border-radius: 5px;
    box-shadow: 0 12px 48px rgba(0, 0, 0, 0.72);
    animation: tt-in 0.18s ease;
  }
  @keyframes tt-in { from { opacity: 0; transform: translateY(5px) } to { opacity: 1; transform: none } }

  /* Arrow nub pointing up at highlighted element */
  .tt-nub {
    position: absolute;
    top: -5px;
    width: 8px;
    height: 8px;
    background: var(--bg-2);
    border-top: 1px solid var(--accent);
    border-left: 1px solid var(--border-h);
    transform: rotate(45deg);
  }

  .tt-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0.6rem 0.85rem 0.5rem;
    border-bottom: 1px solid var(--border);
  }

  .tt-stepnum {
    font-family: var(--mono);
    font-size: 0.58rem;
    font-weight: 700;
    letter-spacing: 0.12em;
    color: var(--accent);
  }

  .tt-skip {
    font-family: var(--mono);
    font-size: 0.58rem;
    letter-spacing: 0.04em;
    color: var(--text-3);
    background: none;
    border: none;
    cursor: pointer;
    padding: 0;
    transition: color 0.12s;
  }
  .tt-skip:hover { color: var(--text-2); }

  .tt-body { padding: 0.7rem 0.85rem; }

  .tt-title {
    font-family: -apple-system, 'Segoe UI', system-ui, sans-serif;
    font-size: 0.88rem;
    font-weight: 700;
    color: var(--text);
    margin-bottom: 0.4rem;
    letter-spacing: -0.01em;
    line-height: 1.25;
  }

  .tt-desc {
    font-size: 0.75rem;
    color: var(--text-2);
    line-height: 1.55;
    margin: 0;
  }

  .tt-foot {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0.55rem 0.85rem;
    border-top: 1px solid var(--border);
  }

  .tt-dots { display: flex; gap: 4px; align-items: center; }

  .tt-dot {
    height: 3px;
    width: 16px;
    border-radius: 2px;
    background: var(--border-h);
    transition: width 0.2s, background 0.2s;
  }
  .tt-dot.cur  { background: var(--accent); width: 26px; }
  .tt-dot.done { background: var(--accent); opacity: 0.3; }

  .tt-btns { display: flex; gap: 0.35rem; }

  .tt-btn {
    font-family: var(--mono);
    font-size: 0.65rem;
    font-weight: 700;
    letter-spacing: 0.06em;
    padding: 0.32rem 0.72rem;
    border-radius: 2px;
    cursor: pointer;
    border: 1px solid transparent;
    transition: all 0.12s;
  }

  .tt-ghost {
    background: transparent;
    border-color: var(--border-h);
    color: var(--text-2);
  }
  .tt-ghost:hover { border-color: var(--text-3); color: var(--text); }

  .tt-primary {
    background: var(--accent);
    border-color: var(--accent);
    color: #fff;
  }
  .tt-primary:hover { opacity: 0.88; }
</style>
