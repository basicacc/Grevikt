<script>
  export let allFiles
  export let androidMsgTarget
  export let androidSimMsg
  export let androidSimSubId
  export let androidSimTo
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
          <span class="info-txt" style="font-size:0.7rem;text-transform:uppercase;letter-spacing:0.05em;opacity:0.6">Messenger Intercept</span>
        </div>
        <div class="toolbar" style="border-top:none;padding-top:0;gap:0.4rem;flex-wrap:wrap">
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('msg_enable')}>Enable</button>
          <button class="tbtn audio-stop-btn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('msg_disable')}>Disable</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('msg_status')}>Status</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('msg_dump')}>Dump</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('msg_flush')}>Flush</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('msg_clear')}>Clear</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('msg_targets')}>List Targets</button>
          {#if triggerFeedback['msg_enable'] || triggerFeedback['msg_dump'] || triggerFeedback['msg_status']}<span class="ok-badge">sent</span>{/if}
        </div>
        <div class="toolbar" style="border-top:none;padding-top:0;gap:0.4rem;flex-wrap:wrap">
          <input class="tg-input" type="text" bind:value={androidMsgTarget} placeholder="package name (e.g. com.whatsapp)" style="flex:1;max-width:320px" />
          <button class="tbtn" disabled={!selectedSid || !androidMsgTarget.trim() || lockedByOther} on:click={() => { triggerCmd('msg_add_target', androidMsgTarget.trim()); androidMsgTarget='' }}>Add Target</button>
          <button class="tbtn" disabled={!selectedSid || !androidMsgTarget.trim() || lockedByOther} on:click={() => { triggerCmd('msg_remove_target', androidMsgTarget.trim()); androidMsgTarget='' }}>Remove</button>
        </div>
        <div class="cfg-hint" style="padding:0.4rem 0.75rem">Intercepts notification text from target apps via NotificationListenerService.</div>
        <div class="toolbar" style="flex-wrap:wrap;gap:0.4rem;margin-top:0.5rem">
          <span class="info-txt" style="font-size:0.7rem;text-transform:uppercase;letter-spacing:0.05em;opacity:0.6">SIM Info</span>
        </div>
        <div class="toolbar" style="border-top:none;padding-top:0;gap:0.4rem;flex-wrap:wrap">
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('sim_enum')}>Enumerate</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('sim_list')}>List</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('sim_count')}>Count</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('sim_defaults')}>Defaults</button>
          {#if triggerFeedback['sim_enum'] || triggerFeedback['sim_list']}<span class="ok-badge">sent</span>{/if}
        </div>
        <div class="toolbar" style="border-top:none;padding-top:0;gap:0.4rem;flex-wrap:wrap">
          <input class="tg-input" type="text" bind:value={androidSimSubId} placeholder="SubID" style="width:80px;min-width:0" />
          <input class="tg-input" type="text" bind:value={androidSimTo} placeholder="number" style="width:140px;min-width:0" />
          <input class="tg-input" type="text" bind:value={androidSimMsg} placeholder="message" style="flex:1;min-width:120px" />
          <button class="tbtn" disabled={!selectedSid || !androidSimSubId.trim() || !androidSimTo.trim() || !androidSimMsg.trim() || lockedByOther}
            on:click={() => { triggerCmd('sim_send', `${androidSimSubId.trim()}|${androidSimTo.trim()}|${androidSimMsg.trim()}`); androidSimSubId=''; androidSimTo=''; androidSimMsg='' }}>
            Send via SIM
          </button>
          {#if triggerFeedback['sim_send']}<span class="ok-badge">sent</span>{/if}
        </div>
        {#each allFiles.filter(f=>['MSG_DUMP','MSG_TARGETS','SIM'].includes(f.tag)) as f}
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
        {#if allFiles.filter(f=>['MSG_DUMP','MSG_TARGETS','SIM'].includes(f.tag)).length === 0}
          <div class="empty-msg padded">No messenger data yet. Enable interception and add target packages.</div>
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
