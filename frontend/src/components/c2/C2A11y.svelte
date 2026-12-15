<script>
  export let allFiles
  export let androidA11yNodeId
  export let androidA11yScrollDir
  export let androidA11ySwDur
  export let androidA11ySwX1
  export let androidA11ySwX2
  export let androidA11ySwY1
  export let androidA11ySwY2
  export let androidA11yTapX
  export let androidA11yTapY
  export let androidA11yText
  export let androidA11yTextId
  export let expandedFiles
  export let fileContents
  export let lockedByOther
  export let selectedSid
  export let toggleFileExpand
  export let triggerCmd
  export let triggerFeedback
  import { fmtTs, formatBytes, tagColor } from '../../lib/utils.js'
</script>

      <div class="text-file-wrap">
        <div class="toolbar" style="flex-wrap:wrap;gap:0.4rem">
          <span class="info-txt" style="font-size:0.7rem;text-transform:uppercase;letter-spacing:0.05em;opacity:0.6">Status</span>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('a11y_status')}>Status</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('a11y_prompt')}>Prompt User to Enable</button>
          {#if triggerFeedback['a11y_status'] || triggerFeedback['a11y_prompt']}<span class="ok-badge">sent</span>{/if}
          <span class="info-txt ml-auto" style="font-size:0.68rem;opacity:0.5">Requires Accessibility Service enabled in build</span>
        </div>
        <div class="toolbar" style="border-top:none;padding-top:0;flex-wrap:wrap;gap:0.4rem;margin-top:0.4rem">
          <span class="info-txt" style="font-size:0.7rem;text-transform:uppercase;letter-spacing:0.05em;opacity:0.6;width:100%">Gestures</span>
          <input class="tg-input" type="number" bind:value={androidA11yTapX} placeholder="X" style="width:80px;min-width:0" />
          <input class="tg-input" type="number" bind:value={androidA11yTapY} placeholder="Y" style="width:80px;min-width:0" />
          <button class="tbtn" disabled={!selectedSid || !androidA11yTapX || !androidA11yTapY || lockedByOther}
            on:click={() => triggerCmd('inject_tap', `${androidA11yTapX}:${androidA11yTapY}`)}>Tap</button>
          {#if triggerFeedback['inject_tap']}<span class="ok-badge">sent</span>{/if}
        </div>
        <div class="toolbar" style="border-top:none;padding-top:0;flex-wrap:wrap;gap:0.4rem">
          <input class="tg-input" type="number" bind:value={androidA11ySwX1} placeholder="X1" style="width:70px;min-width:0" />
          <input class="tg-input" type="number" bind:value={androidA11ySwY1} placeholder="Y1" style="width:70px;min-width:0" />
          <input class="tg-input" type="number" bind:value={androidA11ySwX2} placeholder="X2" style="width:70px;min-width:0" />
          <input class="tg-input" type="number" bind:value={androidA11ySwY2} placeholder="Y2" style="width:70px;min-width:0" />
          <input class="tg-input" type="number" bind:value={androidA11ySwDur} placeholder="ms" style="width:70px;min-width:0" />
          <button class="tbtn" disabled={!selectedSid || !androidA11ySwX1 || !androidA11ySwY1 || !androidA11ySwX2 || !androidA11ySwY2 || lockedByOther}
            on:click={() => triggerCmd('inject_swipe', `${androidA11ySwX1}:${androidA11ySwY1}:${androidA11ySwX2}:${androidA11ySwY2}:${androidA11ySwDur}`)}>Swipe</button>
          {#if triggerFeedback['inject_swipe']}<span class="ok-badge">sent</span>{/if}
        </div>
        <div class="toolbar" style="border-top:none;padding-top:0;flex-wrap:wrap;gap:0.4rem">
          <input class="tg-input" type="text" bind:value={androidA11yTextId} placeholder="Node ID" style="width:100px;min-width:0" />
          <input class="tg-input" type="text" bind:value={androidA11yText} placeholder="text to type" style="flex:1;min-width:120px" />
          <button class="tbtn" disabled={!selectedSid || !androidA11yTextId || !androidA11yText || lockedByOther}
            on:click={() => triggerCmd('inject_text', `${androidA11yTextId}:${androidA11yText}`)}>Type</button>
          {#if triggerFeedback['inject_text']}<span class="ok-badge">sent</span>{/if}
        </div>
        <div class="toolbar" style="flex-wrap:wrap;gap:0.4rem;margin-top:0.4rem">
          <span class="info-txt" style="font-size:0.7rem;text-transform:uppercase;letter-spacing:0.05em;opacity:0.6">Navigation</span>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('press_back')}>Back</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('press_home')}>Home</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('press_recents')}>Recents</button>
          {#if triggerFeedback['press_back'] || triggerFeedback['press_home'] || triggerFeedback['press_recents']}<span class="ok-badge">sent</span>{/if}
        </div>
        <div class="toolbar" style="flex-wrap:wrap;gap:0.4rem;margin-top:0.4rem">
          <span class="info-txt" style="font-size:0.7rem;text-transform:uppercase;letter-spacing:0.05em;opacity:0.6">Inspection</span>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('get_screen_nodes')}>Dump Nodes</button>
          {#if triggerFeedback['get_screen_nodes']}<span class="ok-badge">sent</span>{/if}
        </div>
        <div class="toolbar" style="border-top:none;padding-top:0;flex-wrap:wrap;gap:0.4rem">
          <input class="tg-input" type="text" bind:value={androidA11yNodeId} placeholder="Node ID" style="width:120px;min-width:0" />
          <button class="tbtn" disabled={!selectedSid || !androidA11yNodeId || lockedByOther}
            on:click={() => triggerCmd('click_node', androidA11yNodeId)}>Click Node</button>
          <select class="tg-input" bind:value={androidA11yScrollDir} style="width:100px">
            <option value="up">Up</option>
            <option value="down">Down</option>
            <option value="left">Left</option>
            <option value="right">Right</option>
          </select>
          <button class="tbtn" disabled={!selectedSid || lockedByOther}
            on:click={() => triggerCmd('scroll', androidA11yScrollDir)}>Scroll</button>
          {#if triggerFeedback['click_node'] || triggerFeedback['scroll']}<span class="ok-badge">sent</span>{/if}
        </div>
        {#each allFiles.filter(f=>['A11Y','SCREEN_NODES'].includes(f.tag)) as f}
          <div class="tfile-item">
            <div class="tfile-head clickable" on:click={() => toggleFileExpand(f)} role="button" tabindex="0">
              <span class="toggle-icon">{expandedFiles[f.rel_path||f.filename] ? '▼' : '▶'}</span>
              <span class="gtag" style="color:{tagColor(f.tag)};margin-right:0.5rem">{f.tag}</span>
              <span class="tfile-name">{f.filename}</span>
              <span class="tfile-meta">{fmtTs(f.ts)} · {formatBytes(f.size)}</span>
            </div>
            {#if expandedFiles[f.rel_path||f.filename]}
              <pre class="tfile-body recon-body">{fileContents[f.rel_path||f.filename] || '(loading…)'}</pre>
            {/if}
          </div>
        {/each}
        {#if allFiles.filter(f=>['A11Y','SCREEN_NODES'].includes(f.tag)).length === 0}
          <div class="empty-msg padded">No accessibility data yet.</div>
        {/if}
      </div>

<style>
  .toolbar {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.5rem 0.75rem;
    border-bottom: 1px solid var(--border);
    flex-shrink: 0;
    flex-wrap: wrap;
    background: var(--bg-2);
  }
  .gtag { font-weight:700 }
  .text-file-wrap, .audio-wrap, .exfil-wrap, .payload-wrap, .load-wrap, .files-wrap, .remote-wrap {
    flex: 1; overflow-y: auto; display: flex; flex-direction: column
  }
  .tfile-item { border-bottom: 1px solid #1e1e1e }
  .tfile-head {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 0.45rem 0.75rem;
    background: var(--bg-2);
  }
  .tfile-head.clickable { cursor: pointer }
  .tfile-head.clickable:hover { background: var(--bg-3) }
  .toggle-icon { font-family:var(--mono); color:var(--text-3); font-size:0.7rem; flex-shrink:0 }
  .tfile-name { font-family:var(--mono); font-size:0.72rem; color:var(--text-2); flex:1 }
  .tfile-meta { font-family:var(--mono); font-size:0.62rem; color:var(--text-3) }
  .tfile-body {
    padding: 0.7rem 0.9rem;
    font-family:var(--mono);
    font-size: 0.72rem;
    color: #6a9060;
    background: #020406;
    overflow-x: auto;
    max-height: 280px;
    overflow-y: auto;
    white-space: pre-wrap;
  }
  .recon-body { color: #34d399 }


  .upload-lbl.disabled { opacity: 0.4; cursor: not-allowed }
</style>
