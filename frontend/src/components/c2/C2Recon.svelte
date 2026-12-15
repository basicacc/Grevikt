<script>
  export let currentPlatform
  export let expandedFiles
  export let fileContents
  export let lockedByOther
  export let reconFiles
  export let selectedSid
  export let toggleFileExpand
  export let triggerCmd
  export let triggerFeedback
  import { fmtTs, formatBytes } from '../../lib/utils.js'
</script>

      <div class="text-file-wrap">
        <div class="toolbar" style="flex-wrap:wrap;gap:0.4rem">
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('recon')}>Run Recon</button>
          {#if currentPlatform === 'android'}
            <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('contacts')}>Contacts</button>
            <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('wifi')}>WiFi</button>
            <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('browser')}>Browser</button>
          {/if}
          {#if triggerFeedback['recon'] || triggerFeedback['contacts'] || triggerFeedback['wifi'] || triggerFeedback['browser']}<span class="ok-badge">sent</span>{/if}
        </div>
        {#if reconFiles.length === 0}
          <div class="empty-msg padded">No recon data yet.</div>
        {:else}
          {#each reconFiles as f}
            <div class="tfile-item">
              <div class="tfile-head clickable" on:click={() => toggleFileExpand(f)} role="button" tabindex="0">
                <span class="toggle-icon">{expandedFiles[f.rel_path||f.filename] ? '▼' : '▶'}</span>
                <span class="tfile-name">{f.filename}</span>
                <span class="tfile-meta">{fmtTs(f.ts)} · {formatBytes(f.size)}</span>
              </div>
              {#if expandedFiles[f.rel_path||f.filename]}
                <pre class="tfile-body recon-body">{fileContents[f.rel_path||f.filename] || '(loading…)'}</pre>
              {/if}
            </div>
          {/each}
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
