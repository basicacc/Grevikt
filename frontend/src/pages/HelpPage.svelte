<script>
  import { onMount } from 'svelte'
  import { get } from 'svelte/store'
  import { fly, fade } from 'svelte/transition'
  import { marked } from 'marked'
  import { authUser, authToken } from '../lib/stores'

  $: isAdmin = ['admin', 'owner'].includes($authUser?.role)

  const BUILD_TS = Date.now()

  const SECTIONS = [
    { file: '01-introduction.md',      title: 'Introduction',      icon: '◈', num: '01' },
    { file: '02-quickstart.md',        title: 'Quick Start',       icon: '▶', num: '02' },
    { file: '03-gate-setup.md',        title: 'Gates',             icon: '⬢', num: '03' },
    { file: '02-building-implants.md', title: 'Building',          icon: '⬡', num: '04' },
    { file: '05-modules.md',           title: 'Modules',           icon: '⊞', num: '05' },
    { file: '04-sessions.md',          title: 'Sessions',          icon: '◉', num: '06' },
    { file: '12-exploit.md',           title: 'Exploit / MSF',     icon: '⊕', num: '07' },
    { file: '08-delivery.md',          title: 'Delivery',          icon: '▷', num: '08' },
    { file: 'relays.md',               title: 'Relays',            icon: '◆', num: '09' },
    { file: '09-opsec.md',             title: 'OpSec',             icon: '⊛', num: '10' },
    { file: 'ops.md',                  title: 'Ops',               icon: '⊙', num: '11' },
    { file: 'chat.md',                 title: 'Chat',              icon: '✉', num: '12' },
    { file: '10-command-reference.md', title: 'Commands',          icon: '⌦', num: '13' },
    { file: '11-api-reference.md',     title: 'API Reference',     icon: '⌗', num: '14' },
    { file: 'admin.md',                title: 'Admin',             icon: '⌘', num: '15', adminOnly: true },
  ]

  const HERO_CARDS = [
    { label: 'Quick Start', icon: '▶', desc: 'Up and running in 10 minutes',      idx: 1 },
    { label: 'Build',       icon: '⬡', desc: 'Compile implants for any target',   idx: 3 },
    { label: 'Sessions',    icon: '◉', desc: 'Operate live implant connections',  idx: 5 },
    { label: 'Exploit/MSF', icon: '⊕', desc: 'MSF tunnel, post-ex, loot & graph', idx: 6 },
    { label: 'Delivery',    icon: '▷', desc: 'Drop payloads to targets',          idx: 7 },
    { label: 'OpSec',       icon: '⊛', desc: 'Stay clean and undetected',         idx: 9 },
  ]

  let activeIdx = 0
  let htmlContent = ''
  let loading = false
  let contentEl
  let headings = []
  let activeHeading = ''
  let lightboxSrc = null
  let tocObserver = null
  let contentKey = 0

  // ── Markdown renderer ────────────────────────────────────────────────────────
  const renderer = new marked.Renderer()

  renderer.code = ({ text, lang }) => {
    const esc = text.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')
    return `<pre class="code-block" data-lang="${lang||''}"><code${lang?` class="lang-${lang}"`:''}>${esc}</code></pre>`
  }

  renderer.table = (token) => {
    let thead = '<thead><tr>'
    for (const cell of token.header) thead += `<th>${marked.parseInline(cell.text)}</th>`
    thead += '</tr></thead>'
    let tbody = '<tbody>'
    for (const row of token.rows) {
      tbody += '<tr>'
      for (const cell of row) tbody += `<td>${marked.parseInline(cell.text)}</td>`
      tbody += '</tr>'
    }
    tbody += '</tbody>'
    return `<div class="table-wrap"><table>${thead}${tbody}</table></div>`
  }

  renderer.image = ({ href, title, text }) => {
    if (href === 'placeholder' || href.startsWith('placeholder:')) {
      return `<div class="media-ph img-ph"><span class="ph-icon">⬜</span><span class="ph-label">${text || 'Screenshot'}</span></div>`
    }
    if (href === 'video-placeholder' || href.startsWith('video:')) {
      return `<div class="media-ph vid-ph"><span class="ph-icon">▶</span><span class="ph-label">${text || 'Video walkthrough'}</span></div>`
    }
    const base = href.startsWith('http') || href.startsWith('/') ? href : `/help/${href}`
    const src = base.startsWith('http') ? base : `${base}?_=${BUILD_TS}`
    const cap = title ? `<figcaption class="fig-cap">${title}</figcaption>` : ''
    return `<figure class="doc-figure"><img src="${src}" alt="${text||''}" class="doc-img" loading="lazy" />${cap}</figure>`
  }

  marked.setOptions({ renderer, gfm: true, breaks: false })

  // ── Section loading ──────────────────────────────────────────────────────────
  async function loadSection(idx) {
    if (idx < 0 || idx >= SECTIONS.length) return
    const sec = SECTIONS[idx]
    // Block non-admins from loading admin-only sections
    if (sec.adminOnly && !isAdmin) {
      htmlContent = '<p class="load-err">Access denied.</p>'
      activeIdx = idx
      loading = false
      return
    }
    activeIdx = idx
    loading = true
    htmlContent = ''
    headings = []
    activeHeading = ''
    contentKey++
    if (contentEl) contentEl.scrollTop = 0
    try {
      let md
      if (sec.adminOnly) {
        // Fetch from the backend's protected admin route — never from static files
        const res = await fetch('/api/admin/help')
        if (res.status === 403) throw new Error('Access denied')
        if (!res.ok) throw new Error(res.status)
        const json = await res.json()
        md = json.content
      } else {
        const res = await fetch(`/help/${sec.file}?_=${Date.now()}`)
        if (!res.ok) throw new Error(res.status)
        md = await res.text()
      }
      htmlContent = marked.parse(md)
    } catch (e) {
      htmlContent = `<p class="load-err">Failed to load: ${e.message}</p>`
    }
    loading = false
  }

  // ── DOM setup (called via Svelte action on the article element) ──────────────
  function articleAction(node) {
    setupCodeBlocks(node)
    setupImages(node)
    extractHeadings(node)
    return {
      destroy() { if (tocObserver) { tocObserver.disconnect(); tocObserver = null } }
    }
  }

  function setupCodeBlocks(node) {
    node.querySelectorAll('pre.code-block').forEach(pre => {
      if (pre.querySelector('.cb-hdr')) return
      const code = pre.querySelector('code')
      const lang = pre.dataset.lang

      const hdr = document.createElement('div')
      hdr.className = 'cb-hdr'

      if (lang) {
        const badge = document.createElement('span')
        badge.className = 'cb-lang'
        badge.textContent = lang
        hdr.appendChild(badge)
      } else {
        hdr.appendChild(document.createElement('span'))
      }

      const btn = document.createElement('button')
      btn.className = 'copy-btn'
      btn.textContent = 'copy'
      btn.addEventListener('click', () => {
        navigator.clipboard?.writeText(code.textContent).then(() => {
          btn.textContent = '✓ copied'
          btn.classList.add('copied')
          setTimeout(() => { btn.textContent = 'copy'; btn.classList.remove('copied') }, 2000)
        })
      })
      hdr.appendChild(btn)
      pre.insertBefore(hdr, pre.firstChild)
    })
  }

  function setupImages(node) {
    node.querySelectorAll('.doc-img').forEach(img => {
      img.style.cursor = 'zoom-in'
      img.addEventListener('click', () => { lightboxSrc = img.src })
    })
  }

  function extractHeadings(node) {
    headings = []
    if (tocObserver) { tocObserver.disconnect(); tocObserver = null }

    node.querySelectorAll('h2, h3').forEach((el, i) => {
      const slug = el.textContent
        .toLowerCase()
        .replace(/`[^`]*`/g, '')
        .replace(/\s+/g, '-')
        .replace(/[^\w-]/g, '')
        .substring(0, 40)
      el.id = `h${i}-${slug}`
      headings.push({ id: el.id, text: el.textContent.replace(/`[^`]*`/g,'').trim(), level: el.tagName === 'H2' ? 2 : 3 })
    })
    headings = [...headings]

    tocObserver = new IntersectionObserver(entries => {
      for (const e of entries) {
        if (e.isIntersecting) { activeHeading = e.target.id; break }
      }
    }, { root: contentEl, rootMargin: '-8% 0px -65% 0px', threshold: 0 })

    node.querySelectorAll('h2, h3').forEach(el => tocObserver.observe(el))
  }

  function scrollToHeading(id) {
    const el = document.getElementById(id)
    if (el && contentEl) {
      const top = el.offsetTop - 32
      contentEl.scrollTo({ top, behavior: 'smooth' })
    }
  }

  function onKeydown(e) {
    if (['INPUT','TEXTAREA','SELECT'].includes(e.target.tagName)) return
    if (e.key === 'ArrowLeft'  && activeIdx > 0)                  loadSection(activeIdx - 1)
    if (e.key === 'ArrowRight' && activeIdx < SECTIONS.length - 1) loadSection(activeIdx + 1)
    if (e.key === 'Escape') lightboxSrc = null
  }

  onMount(() => loadSection(0))
</script>

<svelte:window on:keydown={onKeydown} />

<div class="help-root">

  <!-- ── Sidebar ── -->
  <nav class="help-sidebar">
    <div class="sidebar-top">
      <div class="sidebar-brand">DOCS</div>
      <div class="sidebar-progress">{activeIdx + 1} / {SECTIONS.length}</div>
    </div>

    <div class="sidebar-track">
      {#each SECTIONS as s, i}
        {#if !s.adminOnly || isAdmin}
          <button
            class="nav-item"
            class:active={activeIdx === i}
            class:past={i < activeIdx}
            on:click={() => loadSection(i)}
          >
            <span class="nav-num">{s.num}</span>
            <span class="nav-title">{s.title}</span>
            {#if s.adminOnly}<span class="nav-badge">ADMIN</span>{/if}
            {#if activeIdx === i}<span class="nav-arrow">›</span>{/if}
          </button>
        {/if}
      {/each}
    </div>

    <div class="sidebar-footer">
      <button class="nav-prev" disabled={activeIdx === 0} on:click={() => loadSection(activeIdx - 1)}>← prev</button>
      <button class="nav-next" disabled={activeIdx === SECTIONS.length - 1} on:click={() => loadSection(activeIdx + 1)}>next →</button>
    </div>
  </nav>

  <!-- ── Content ── -->
  <main class="help-content" bind:this={contentEl}>
    {#if loading}
      <div class="loading-state">
        <div class="loading-bar"></div>
      </div>
    {:else}
      {#key contentKey}
        <div class="content-pane" in:fly={{ y: 12, duration: 220, delay: 30 }} out:fade={{ duration: 100 }}>

          <!-- Hero (Introduction only) -->
          {#if activeIdx === 0}
            <div class="hero">
              <div class="hero-glyph">◈</div>
              <h1 class="hero-title">GREVIKT</h1>
              <p class="hero-sub">Full-stack command-and-control framework.<br>Three-tier architecture — implants never know you.</p>
              <div class="hero-cards">
                {#each HERO_CARDS as card}
                  <button class="hero-card" on:click={() => loadSection(card.idx)}>
                    <span class="hc-icon">{card.icon}</span>
                    <span class="hc-label">{card.label}</span>
                    <span class="hc-desc">{card.desc}</span>
                  </button>
                {/each}
              </div>
            </div>
          {/if}

          <article class="help-article" class:intro={activeIdx === 0} use:articleAction>
            {@html htmlContent}
          </article>

          <!-- Section nav footer -->
          <div class="section-footer">
            {#if activeIdx > 0}
              <button class="sec-nav-btn" on:click={() => loadSection(activeIdx - 1)}>
                ← {SECTIONS[activeIdx - 1].title}
              </button>
            {:else}
              <span></span>
            {/if}
            {#if activeIdx < SECTIONS.length - 1}
              <button class="sec-nav-btn sec-nav-next" on:click={() => loadSection(activeIdx + 1)}>
                {SECTIONS[activeIdx + 1].title} →
              </button>
            {/if}
          </div>

        </div>
      {/key}
    {/if}
  </main>

  <!-- ── On this page ── -->
  {#if headings.length > 0}
    <aside class="help-toc">
      <div class="toc-label">ON THIS PAGE</div>
      <nav class="toc-list">
        {#each headings as h}
          <button
            class="toc-item"
            class:toc-h3={h.level === 3}
            class:toc-active={activeHeading === h.id}
            on:click={() => scrollToHeading(h.id)}
          >{h.text}</button>
        {/each}
      </nav>
    </aside>
  {/if}

</div>

<!-- ── Lightbox ── -->
{#if lightboxSrc}
  <!-- svelte-ignore a11y-click-events-have-key-events -->
  <!-- svelte-ignore a11y-no-static-element-interactions -->
  <div class="lightbox" on:click={() => lightboxSrc = null} in:fade={{ duration: 150 }}>
    <img src={lightboxSrc} alt="" class="lightbox-img" on:click|stopPropagation />
    <button class="lightbox-close" on:click={() => lightboxSrc = null}>✕</button>
  </div>
{/if}

<style>
  /* ── Root layout ─────────────────────────────────────────────────────────── */
  .help-root {
    display: flex;
    height: 100%;
    min-height: 0;
    background: var(--bg);
    font-family: var(--mono);
    overflow: hidden;
  }

  /* ── Sidebar ─────────────────────────────────────────────────────────────── */
  .help-sidebar {
    width: 220px;
    flex-shrink: 0;
    background: var(--bg2, #0d1117);
    border-right: 1px solid var(--border);
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }

  .sidebar-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 1rem 1.1rem 0.8rem;
    border-bottom: 1px solid var(--border);
  }
  .sidebar-brand {
    font-size: 0.62rem;
    font-weight: 700;
    letter-spacing: 0.2em;
    color: var(--accent, #6366f1);
  }
  .sidebar-progress {
    font-size: 0.6rem;
    color: var(--text-3);
    letter-spacing: 0.05em;
  }

  .sidebar-track {
    flex: 1;
    overflow-y: auto;
    padding: 0.5rem 0;
  }

  .nav-item {
    display: flex;
    align-items: center;
    gap: 0.6rem;
    width: 100%;
    text-align: left;
    padding: 0.5rem 1.1rem;
    background: none;
    border: none;
    border-left: 2px solid transparent;
    color: var(--text-3);
    font-family: var(--mono);
    font-size: 0.7rem;
    letter-spacing: 0.03em;
    cursor: pointer;
    transition: color 0.12s, background 0.12s, border-color 0.12s;
    position: relative;
  }
  .nav-item:hover {
    color: var(--text-2);
    background: rgba(255,255,255,0.03);
  }
  .nav-item.active {
    color: var(--text);
    border-left-color: var(--accent, #6366f1);
    background: rgba(99,102,241,0.08);
  }
  .nav-item.past { color: var(--text-3); opacity: 0.7; }
  .nav-num {
    font-size: 0.58rem;
    color: var(--text-3);
    opacity: 0.5;
    min-width: 1.4rem;
    letter-spacing: 0.05em;
  }
  .nav-item.active .nav-num { opacity: 0.9; color: var(--accent, #6366f1); }
  .nav-title { flex: 1; }
  .nav-arrow {
    font-size: 0.8rem;
    color: var(--accent, #6366f1);
    opacity: 0.7;
  }
  .nav-badge {
    font-size: 0.52rem;
    letter-spacing: 0.08em;
    color: #f59e0b;
    border: 1px solid rgba(245,158,11,0.35);
    border-radius: 2px;
    padding: 0.05em 0.35em;
    margin-left: auto;
  }

  .sidebar-footer {
    display: flex;
    border-top: 1px solid var(--border);
    padding: 0.5rem 0.6rem;
    gap: 0.4rem;
  }
  .nav-prev, .nav-next {
    flex: 1;
    font-family: var(--mono);
    font-size: 0.62rem;
    color: var(--text-3);
    background: none;
    border: 1px solid var(--border);
    border-radius: 3px;
    padding: 0.3rem 0.4rem;
    cursor: pointer;
    transition: color 0.12s, border-color 0.12s;
    letter-spacing: 0.03em;
  }
  .nav-prev:hover:not(:disabled), .nav-next:hover:not(:disabled) {
    color: var(--text);
    border-color: var(--accent, #6366f1);
  }
  .nav-prev:disabled, .nav-next:disabled { opacity: 0.25; cursor: default; }

  /* ── Content area ────────────────────────────────────────────────────────── */
  .help-content {
    flex: 1;
    min-width: 0;
    overflow-y: auto;
    position: relative;
  }

  .loading-state {
    padding: 3rem 3rem;
  }
  .loading-bar {
    height: 2px;
    background: linear-gradient(90deg, transparent, var(--accent, #6366f1), transparent);
    background-size: 200% 100%;
    animation: shimmer 1.2s ease-in-out infinite;
    border-radius: 2px;
  }
  @keyframes shimmer {
    0%   { background-position: -200% 0 }
    100% { background-position: 200% 0 }
  }

  .content-pane {
    padding: 0 3rem 5rem;
    max-width: 820px;
  }

  /* ── Hero ────────────────────────────────────────────────────────────────── */
  .hero {
    padding: 3rem 0 2.5rem;
    margin-bottom: 0.5rem;
    border-bottom: 1px solid var(--border);
  }
  .hero-glyph {
    font-size: 1.6rem;
    color: var(--accent, #6366f1);
    opacity: 0.7;
    margin-bottom: 0.6rem;
  }
  .hero-title {
    font-size: 2.4rem;
    font-weight: 800;
    letter-spacing: 0.12em;
    color: var(--text);
    margin: 0 0 0.5rem;
    line-height: 1;
    background: linear-gradient(135deg, var(--text) 40%, var(--accent, #6366f1));
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
  }
  .hero-sub {
    font-size: 0.8rem;
    color: var(--text-2);
    line-height: 1.7;
    margin: 0 0 2rem;
    max-width: 480px;
  }
  .hero-cards {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 0.6rem;
    max-width: 580px;
  }
  .hero-card {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 0.2rem;
    padding: 0.75rem 0.9rem;
    background: var(--bg2, #0d1117);
    border: 1px solid var(--border);
    border-radius: 6px;
    cursor: pointer;
    text-align: left;
    font-family: var(--mono);
    transition: border-color 0.15s, background 0.15s, transform 0.1s;
  }
  .hero-card:hover {
    border-color: var(--accent, #6366f1);
    background: rgba(99,102,241,0.06);
    transform: translateY(-1px);
  }
  .hc-icon {
    font-size: 0.9rem;
    color: var(--accent, #6366f1);
    margin-bottom: 0.1rem;
  }
  .hc-label {
    font-size: 0.72rem;
    font-weight: 700;
    color: var(--text);
    letter-spacing: 0.05em;
  }
  .hc-desc {
    font-size: 0.62rem;
    color: var(--text-3);
    line-height: 1.4;
  }

  /* ── Article typography ──────────────────────────────────────────────────── */
  .help-article :global(h1) {
    font-size: 1.35rem;
    font-weight: 700;
    color: var(--text);
    margin: 2.5rem 0 1.4rem;
    padding-bottom: 0.6rem;
    border-bottom: 1px solid var(--border);
    letter-spacing: 0.03em;
    scroll-margin-top: 1rem;
  }
  /* hide the redundant H1 on intro section since the hero shows it */
  .help-article.intro :global(h1:first-child) {
    display: none;
  }
  .help-article :global(h2) {
    font-size: 0.78rem;
    font-weight: 700;
    color: var(--text);
    letter-spacing: 0.12em;
    text-transform: uppercase;
    margin: 2.8rem 0 0.9rem;
    padding-bottom: 0.4rem;
    border-bottom: 1px solid var(--border);
    scroll-margin-top: 1rem;
  }
  .help-article :global(h3) {
    font-size: 0.82rem;
    font-weight: 700;
    color: var(--text);
    margin: 1.8rem 0 0.5rem;
    letter-spacing: 0.04em;
    scroll-margin-top: 1rem;
    display: flex;
    align-items: baseline;
    gap: 0.5rem;
    flex-wrap: wrap;
  }
  .help-article :global(h4) {
    font-size: 0.74rem;
    font-weight: 700;
    color: var(--text-2);
    margin: 1.4rem 0 0.4rem;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    scroll-margin-top: 1rem;
  }
  .help-article :global(p) {
    font-size: 0.82rem;
    color: var(--text-2);
    line-height: 1.75;
    margin: 0 0 0.9rem;
  }
  .help-article :global(ul),
  .help-article :global(ol) {
    font-size: 0.82rem;
    color: var(--text-2);
    line-height: 1.75;
    margin: 0 0 0.9rem;
    padding-left: 1.4rem;
  }
  .help-article :global(li) { margin-bottom: 0.3rem; }
  .help-article :global(li > ul),
  .help-article :global(li > ol) { margin: 0.25rem 0 0; }
  .help-article :global(strong) { color: var(--text); font-weight: 600; }
  .help-article :global(em) { color: var(--text-2); font-style: italic; }

  /* inline code */
  .help-article :global(code) {
    font-family: var(--mono);
    font-size: 0.76rem;
    background: rgba(255,255,255,0.07);
    color: #a5f3fc;
    padding: 0.12em 0.38em;
    border-radius: 3px;
    border: 1px solid rgba(255,255,255,0.09);
  }

  /* platform badges: code spans inside h3 get special styling */
  .help-article :global(h3 code) {
    font-size: 0.62rem;
    background: rgba(99,102,241,0.12);
    color: var(--accent, #6366f1);
    border-color: rgba(99,102,241,0.25);
    letter-spacing: 0.04em;
    padding: 0.1em 0.45em;
    font-weight: 400;
  }

  /* code blocks */
  .help-article :global(.code-block) {
    background: #0a0e14;
    border: 1px solid var(--border);
    border-radius: 7px;
    padding: 0;
    overflow: hidden;
    margin: 0.6rem 0 1.4rem;
    position: relative;
  }
  .help-article :global(.cb-hdr) {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0.4rem 0.9rem;
    background: rgba(255,255,255,0.03);
    border-bottom: 1px solid var(--border);
    min-height: 1.8rem;
  }
  .help-article :global(.cb-lang) {
    font-size: 0.58rem;
    letter-spacing: 0.1em;
    color: var(--text-3);
    text-transform: uppercase;
  }
  .help-article :global(.copy-btn) {
    font-family: var(--mono);
    font-size: 0.6rem;
    letter-spacing: 0.06em;
    color: var(--text-3);
    background: none;
    border: 1px solid transparent;
    border-radius: 3px;
    padding: 0.15rem 0.5rem;
    cursor: pointer;
    transition: color 0.12s, border-color 0.12s;
  }
  .help-article :global(.copy-btn:hover) {
    color: var(--text-2);
    border-color: var(--border);
  }
  .help-article :global(.copy-btn.copied) {
    color: #4ade80;
    border-color: rgba(74,222,128,0.3);
  }
  .help-article :global(.code-block code) {
    display: block;
    padding: 1rem 1.1rem;
    background: none;
    border: none;
    color: #c9d1d9;
    font-size: 0.77rem;
    line-height: 1.65;
    overflow-x: auto;
    white-space: pre;
  }

  /* blockquote */
  .help-article :global(blockquote) {
    border-left: 3px solid var(--accent, #6366f1);
    margin: 1.2rem 0;
    padding: 0.7rem 1.1rem;
    background: rgba(99,102,241,0.05);
    border-radius: 0 5px 5px 0;
  }
  .help-article :global(blockquote p) {
    margin: 0;
    color: var(--text-2);
    font-size: 0.8rem;
  }

  /* hr */
  .help-article :global(hr) {
    border: none;
    border-top: 1px solid var(--border);
    margin: 2.2rem 0;
  }

  /* figures / images */
  .help-article :global(.doc-figure) {
    margin: 1.2rem 0 1.6rem;
  }
  .help-article :global(.doc-img) {
    max-width: 100%;
    height: auto;
    border-radius: 8px;
    border: 1px solid var(--border);
    display: block;
    transition: border-color 0.15s, box-shadow 0.15s;
  }
  .help-article :global(.doc-img:hover) {
    border-color: var(--accent, #6366f1);
    box-shadow: 0 0 0 3px rgba(99,102,241,0.12);
  }
  .help-article :global(.fig-cap) {
    margin-top: 0.45rem;
    font-size: 0.68rem;
    color: var(--text-3);
    text-align: center;
    font-style: italic;
  }

  /* video */
  .help-article :global(video) {
    max-width: 100%;
    height: auto;
    border-radius: 8px;
    border: 1px solid var(--border);
    margin: 1rem 0;
    display: block;
    background: #000;
  }

  /* tables */
  .help-article :global(.table-wrap) {
    overflow-x: auto;
    margin: 0.6rem 0 1.4rem;
    border-radius: 7px;
    border: 1px solid var(--border);
  }
  .help-article :global(table) {
    width: 100%;
    border-collapse: collapse;
    font-size: 0.77rem;
  }
  .help-article :global(th) {
    text-align: left;
    color: var(--text-3);
    font-size: 0.62rem;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    padding: 0.55rem 1rem;
    border-bottom: 1px solid var(--border);
    background: rgba(255,255,255,0.025);
    white-space: nowrap;
  }
  .help-article :global(td) {
    padding: 0.5rem 1rem;
    color: var(--text-2);
    border-bottom: 1px solid rgba(255,255,255,0.04);
    vertical-align: top;
    line-height: 1.55;
  }
  .help-article :global(tr:last-child td) { border-bottom: none; }
  .help-article :global(tr:hover td) { background: rgba(255,255,255,0.015); }

  /* ── Section footer nav ──────────────────────────────────────────────────── */
  .section-footer {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-top: 4rem;
    padding-top: 1.5rem;
    border-top: 1px solid var(--border);
  }
  .sec-nav-btn {
    font-family: var(--mono);
    font-size: 0.7rem;
    color: var(--text-3);
    background: none;
    border: 1px solid var(--border);
    border-radius: 4px;
    padding: 0.45rem 0.9rem;
    cursor: pointer;
    letter-spacing: 0.04em;
    transition: color 0.12s, border-color 0.12s;
  }
  .sec-nav-btn:hover {
    color: var(--text);
    border-color: var(--accent, #6366f1);
  }
  .sec-nav-next { margin-left: auto; }


  /* ── Media placeholders ──────────────────────────────────────────────────── */
  .help-article :global(.media-ph) {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 0.5rem;
    border: 1px dashed rgba(255,255,255,0.15);
    border-radius: 8px;
    padding: 2rem 1rem;
    margin: 0.8rem 0 1.4rem;
    background: rgba(255,255,255,0.02);
  }
  .help-article :global(.vid-ph) {
    border-color: rgba(99,102,241,0.3);
    background: rgba(99,102,241,0.04);
  }
  .help-article :global(.ph-icon) {
    font-size: 1.6rem;
    opacity: 0.3;
  }
  .help-article :global(.vid-ph .ph-icon) {
    opacity: 0.5;
    color: var(--accent, #6366f1);
  }
  .help-article :global(.ph-label) {
    font-size: 0.68rem;
    color: var(--text-3);
    letter-spacing: 0.06em;
    text-align: center;
  }

  /* ── On this page ────────────────────────────────────────────────────────── */
  .help-toc {
    width: 188px;
    flex-shrink: 0;
    border-left: 1px solid var(--border);
    padding: 2.5rem 1rem 2rem;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 0.2rem;
  }
  .toc-label {
    font-size: 0.58rem;
    letter-spacing: 0.15em;
    color: var(--text-3);
    margin-bottom: 0.6rem;
    padding-bottom: 0.4rem;
    border-bottom: 1px solid var(--border);
  }
  .toc-list {
    display: flex;
    flex-direction: column;
    gap: 0.05rem;
  }
  .toc-item {
    text-align: left;
    background: none;
    border: none;
    font-family: var(--mono);
    font-size: 0.66rem;
    color: var(--text-3);
    padding: 0.25rem 0.4rem;
    border-radius: 3px;
    cursor: pointer;
    line-height: 1.4;
    border-left: 2px solid transparent;
    transition: color 0.1s, background 0.1s, border-color 0.1s;
  }
  .toc-item:hover { color: var(--text-2); background: rgba(255,255,255,0.03); }
  .toc-item.toc-h3 { padding-left: 1rem; font-size: 0.63rem; }
  .toc-item.toc-active {
    color: var(--accent, #6366f1);
    border-left-color: var(--accent, #6366f1);
    background: rgba(99,102,241,0.07);
  }

  /* ── Lightbox ────────────────────────────────────────────────────────────── */
  .lightbox {
    position: fixed;
    inset: 0;
    z-index: 1000;
    background: rgba(0,0,0,0.88);
    display: flex;
    align-items: center;
    justify-content: center;
    backdrop-filter: blur(4px);
    cursor: zoom-out;
  }
  .lightbox-img {
    max-width: 90vw;
    max-height: 88vh;
    object-fit: contain;
    border-radius: 8px;
    border: 1px solid var(--border);
    box-shadow: 0 20px 60px rgba(0,0,0,0.6);
    cursor: default;
  }
  .lightbox-close {
    position: fixed;
    top: 1.2rem;
    right: 1.5rem;
    background: rgba(255,255,255,0.08);
    border: 1px solid rgba(255,255,255,0.15);
    border-radius: 4px;
    color: var(--text);
    font-size: 0.85rem;
    padding: 0.3rem 0.6rem;
    cursor: pointer;
    font-family: var(--mono);
    transition: background 0.1s;
  }
  .lightbox-close:hover { background: rgba(255,255,255,0.14); }

  /* ── Responsive ──────────────────────────────────────────────────────────── */
  @media (max-width: 1100px) {
    .help-toc { display: none; }
  }
  @media (max-width: 760px) {
    .help-root { flex-direction: column; }
    .help-sidebar {
      width: 100%;
      height: auto;
      border-right: none;
      border-bottom: 1px solid var(--border);
    }
    .sidebar-track {
      display: flex;
      flex-direction: row;
      flex-wrap: nowrap;
      overflow-x: auto;
      padding: 0.3rem 0.5rem;
      gap: 0.2rem;
    }
    .nav-item {
      flex-shrink: 0;
      border-left: none;
      border-bottom: 2px solid transparent;
      padding: 0.4rem 0.7rem;
      border-radius: 4px;
    }
    .nav-item.active { border-bottom-color: var(--accent); background: rgba(99,102,241,0.1); }
    .nav-num, .nav-arrow { display: none; }
    .sidebar-footer { display: none; }
    .content-pane { padding: 0 1.2rem 4rem; }
    .hero-cards { grid-template-columns: repeat(2, 1fr); }
    .hero-title { font-size: 1.8rem; }
  }
</style>
