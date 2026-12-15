<script>
  export let allFiles
  export let downloadExfilFile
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
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('dump_accounts')}>Accounts</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('dump_google')}>Google</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('steal_cookies')}>Cookies</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('steal_wifi')}>WiFi Creds</button>
          {#if triggerFeedback['dump_accounts'] || triggerFeedback['dump_google'] || triggerFeedback['steal_cookies'] || triggerFeedback['steal_wifi']}<span class="ok-badge">sent</span>{/if}
          <span class="info-txt ml-auto">{allFiles.filter(f=>['ACCOUNTS','GOOGLE','COOKIES','WIFI'].includes(f.tag)).length} file(s)</span>
        </div>
        {#each allFiles.filter(f=>['ACCOUNTS','GOOGLE','COOKIES','WIFI'].includes(f.tag)) as f}
          <div class="tfile-item">
            <div class="tfile-head clickable" on:click={() => toggleFileExpand(f)} role="button" tabindex="0">
              <span class="toggle-icon">{expandedFiles[f.rel_path||f.filename] ? '▼' : '▶'}</span>
              <span class="gtag" style="color:{tagColor(f.tag)};margin-right:0.5rem">{f.tag}</span>
              <span class="tfile-name">{f.filename}</span>
              <span class="tfile-meta">{fmtTs(f.ts)} · {formatBytes(f.size)}</span>
              <button class="icon-btn" on:click={() => downloadExfilFile(f.rel_path, f.filename)}>↓</button>
            </div>
            {#if expandedFiles[f.rel_path||f.filename]}
              <pre class="tfile-body recon-body">{fileContents[f.rel_path||f.filename] || '(loading…)'}</pre>
            {/if}
          </div>
        {/each}
        {#if allFiles.filter(f=>['ACCOUNTS','GOOGLE','COOKIES','WIFI'].includes(f.tag)).length === 0}
          <div class="empty-msg padded">No account data yet.</div>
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
