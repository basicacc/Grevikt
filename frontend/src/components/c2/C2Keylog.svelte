<script>
  export let currentPlatform
  export let keylogFiles
  export let keylogLoading
  export let keylogMerged
  export let lockedByOther
  export let selectedSid
  export let triggerCmd
  export let triggerFeedback
  import { formatBytes, parseKeylog, renderKeys } from '../../lib/utils.js'
</script>

      <div class="keylog-wrap">
        <div class="toolbar">
          {#if currentPlatform === 'android'}
            <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('keylog_start')}>Start</button>
            <button class="tbtn audio-stop-btn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('keylog_stop')}>Stop</button>
            <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('keylog_dump')}>Dump</button>
            <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('keylog_flush')}>Flush</button>
            <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('keylog_clear')}>Clear</button>
            <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('keylog_status')}>Status</button>
            {#if triggerFeedback['keylog_start'] || triggerFeedback['keylog_stop'] || triggerFeedback['keylog_dump']}<span class="ok-badge">sent</span>{/if}
          {:else}
            <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('keylogger')}>Start</button>
            <button class="tbtn audio-stop-btn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('keylogger', 'stop')}>Stop</button>
            {#if triggerFeedback['keylogger']}<span class="ok-badge">sent</span>{/if}
          {/if}
          {#if keylogMerged}
            <button class="tbtn" on:click={() => navigator.clipboard.writeText(keylogMerged)} title="Copy all keylog text">Copy All</button>
          {/if}
          <span class="info-txt ml-auto">{keylogFiles.length} captures · {formatBytes(keylogFiles.reduce((a,f)=>a+f.size,0))}</span>
        </div>
        {#if keylogLoading}
          <div class="empty-msg padded">Loading…</div>
        {:else if !keylogMerged}
          <div class="empty-msg padded">No keylog data yet.</div>
        {:else}
          <div class="kl-viewer">
            {#each parseKeylog(keylogMerged) as seg}
              {#if seg.type === 'window'}
                <div class="kl-window">
                  <span class="kl-wtime">{seg.time}</span>
                  <span class="kl-wtitle">{seg.title}</span>
                </div>
              {:else}
                <pre class="kl-text">{@html renderKeys(seg.text)}</pre>
              {/if}
            {/each}
          </div>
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
  .keylog-wrap { flex:1; overflow-y:auto; display:flex; flex-direction:column }
  .kl-viewer { flex:1; overflow-y:auto; padding:6px 0 }
  .kl-window {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 5px 14px;
    margin: 3px 0;
    background: rgba(255,255,255,0.02);
    border-left: 3px solid var(--text-3);
  }
  .kl-wtime { font-family:var(--mono); color:var(--text-3); font-size:0.68rem; white-space:nowrap }
  .kl-wtitle { font-family:var(--mono); color:var(--text); font-size:0.78rem; font-weight:600 }
  .kl-text { margin:0; padding:3px 14px; font-size:0.85rem; line-height:1.7; color:var(--text); font-family:var(--mono); white-space:pre-wrap; word-break:break-all }
  .audio-stop-btn:not(:disabled) {
    border-color: rgba(239, 68, 68, 0.4);
    color: var(--red, #ef4444);
  }
  .audio-stop-btn:hover:not(:disabled) {
    border-color: rgba(239, 68, 68, 0.7) !important;
    color: #ef4444 !important;
    background: rgba(239, 68, 68, 0.08) !important;
  }


  .upload-lbl.disabled { opacity: 0.4; cursor: not-allowed }
</style>
