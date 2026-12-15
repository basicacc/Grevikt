<script>
  export let deletePayload
  export let lockedByOther
  export let payloadFiles
  export let payloadUploadMsg
  export let payloadUploading
  export let selectedPayload
  export let selectedSid
  export let triggerCmd
  export let triggerFeedback
  export let uploadPayload
  import { api, mediaUrl } from '../../lib/api.js'
  import { fmtTs, formatBytes } from '../../lib/utils.js'
</script>

      <div class="payload-wrap">
        <div class="toolbar">
          <select class="load-type-select" bind:value={selectedPayload}>
            <option value="">Select payload</option>
            {#each payloadFiles as p}
              <option value={p.filename}>{p.filename} ({formatBytes(p.size)})</option>
            {/each}
          </select>
          <button class="tbtn" disabled={!selectedSid || !selectedPayload || lockedByOther}
            on:click={() => triggerCmd('download_exec', selectedPayload)}>Download &amp; Execute</button>
          {#if triggerFeedback['download_exec']}<span class="ok-badge">sent</span>{/if}
          <label class="tbtn upload-lbl" class:disabled={payloadUploading}>
            {payloadUploading ? 'Uploading...' : 'Upload Payload'}
            <input type="file" style="display:none" disabled={payloadUploading} on:change={uploadPayload} />
          </label>
          {#if payloadUploadMsg}<span class="ok-badge">{payloadUploadMsg}</span>{/if}
        </div>
        <div class="payload-hint">Upload a payload, select it, then click Download &amp; Execute. The implant fetches it through the gate.</div>
        <div class="file-table">
          {#each payloadFiles as p}
            <div class="file-row">
              <span class="file-name">{p.filename}</span>
              <span class="file-size">{formatBytes(p.size)}</span>
              <span class="file-ts">{fmtTs(p.ts)}</span>
              <a class="icon-btn" href={mediaUrl(`/api/payload/${encodeURIComponent(p.filename)}`)} download={p.filename}>↓</a>
              <button class="del-btn-sm" on:click={() => deletePayload(p.filename)}>✕</button>
            </div>
          {/each}
          {#if payloadFiles.length === 0}
            <div class="empty-msg padded">No payloads uploaded.</div>
          {/if}
        </div>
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
  .file-table { flex:1; overflow-y:auto }
  .file-row {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 5px 10px;
    border-bottom: 1px solid #1e1e1e;
  }
  .file-row:hover { background: var(--bg-2) }
  .file-name { font-family:var(--mono); font-size:0.72rem; color:var(--text-2); flex:1; min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap }
  .file-size { font-family:var(--mono); font-size:0.62rem; color:var(--text-3); width:60px; text-align:right; flex-shrink:0 }
  .file-ts   { font-family:var(--mono); font-size:0.62rem; color:var(--text-3); width:130px; text-align:right; flex-shrink:0 }
  .payload-hint {
    padding: 0.4rem 0.75rem;
    font-family: var(--mono);
    font-size: 0.68rem;
    color: var(--text-3);
    border-bottom: 1px solid #1e1e1e;
  }
  .upload-lbl { cursor: pointer }
  .upload-lbl.disabled { opacity: 0.4; cursor: not-allowed }
  .load-type-select { background: #1a1a1a !important; border: 1px solid #333 !important; color: var(--text-1) !important; padding: 0.3rem 0.5rem !important; font-family: var(--mono) !important; font-size: 0.75rem !important; border-radius: 3px !important; }

</style>
