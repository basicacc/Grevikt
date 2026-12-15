<script>
  export let browseFs
  export let currentPlatform
  export let deleteAllSessionExfil
  export let deleteExfilFile
  export let deleteSessionRecord
  export let downloadExfilFile
  export let fsBrowseUp
  export let fsDeleteEntry
  export let fsEntries
  export let fsGetFile
  export let fsHistory
  export let fsLoading
  export let fsPath
  export let fsPathInput
  export let fsPushDest
  export let fsPushFile
  export let fsPushResults
  export let fsPushing
  export let fsReadResults
  export let lockedByOther
  export let pushFile
  export let selectedSid
  export let triggerFeedback
  import { fmtTs, formatBytes } from '../../lib/utils.js'
</script>

      <div class="sysinfo-wrap">
        <div class="toolbar">
          {#if fsHistory.length > 0}
            <button class="tbtn" on:click={fsBrowseUp}>Back</button>
          {/if}
          <input class="patch-input si-filter" style="flex:1" type="text" bind:value={fsPathInput}
            placeholder={fsPath || (currentPlatform === 'linux' ? '/home' : 'C:\\Users')}
            on:keydown={e => e.key === 'Enter' && browseFs(fsPathInput.trim() || fsPath)}>
          <button class="tbtn" disabled={!selectedSid || lockedByOther || fsLoading}
            on:click={() => browseFs(fsPathInput.trim() || fsPath)}>
            {fsLoading ? 'Fetching…' : 'Browse'}
          </button>
          {#if triggerFeedback['fs']}<span class="ok-badge">sent</span>{/if}
        </div>
        {#if selectedSid}
          <div class="fs-push-bar">
            <label class="tbtn" style="cursor:pointer;padding:2px 8px;font-size:0.65rem">
              {fsPushFile ? fsPushFile.name : 'Choose file…'}
              <input type="file" style="display:none" on:change={e => fsPushFile = e.target.files[0]}>
            </label>
            <input class="patch-input" style="flex:1;min-width:80px" type="text" bind:value={fsPushDest}
              placeholder="Destination path on target"
              on:keydown={e => e.key === 'Enter' && pushFile()}>
            <button class="tbtn" disabled={!fsPushFile || !fsPushDest.trim() || fsPushing || lockedByOther}
              on:click={pushFile}>{fsPushing ? 'Pushing…' : 'PUSH'}</button>
          </div>
        {/if}
        {#if fsPath}
          {@const _sep = fsPath.includes('/') ? '/' : '\\'}
          {@const _parts = fsPath.split(_sep)}
          <div class="fs-breadcrumb">
            {#each _parts as part, i}
              {#if i > 0}<span class="fs-crumb-sep">{_sep}</span>{/if}
              <button class="fs-crumb-seg" on:click={() => {
                const target = _parts.slice(0, i + 1).join(_sep) || _sep
                browseFs(target)
              }}>{part || _sep}</button>
            {/each}
          </div>
        {/if}
        {#if !selectedSid}
          <div class="empty-msg padded">Select a session first.</div>
        {:else if fsLoading}
          <div class="empty-msg padded">Waiting for implant response…</div>
        {:else if fsEntries.length === 0}
          <div class="empty-msg padded">Enter a path and click Browse.</div>
        {:else}
          <div class="si-table-wrap">
            <table class="si-table">
              <thead><tr><th>Name</th><th>Type</th><th>Size</th><th>Modified</th><th></th></tr></thead>
              <tbody>
                {#each fsEntries as e (e.n)}
                {@const sep = fsPath.includes('/') ? '/' : '\\'}
                {@const fullPath = (fsPath ? fsPath.replace(/[\/\\]$/, '') + sep : '') + e.n}
                <tr>
                  <td class="si-name"
                    style={e.t === 'd' ? 'cursor:pointer;color:var(--text)' : ''}
                    on:click={() => e.t === 'd' && browseFs(fullPath)}>
                    {e.n}
                  </td>
                  <td class="si-mono si-dim">{e.t === 'd' ? 'dir' : 'file'}</td>
                  <td class="si-mono si-dim">{e.t === 'f' ? formatBytes(e.sz || 0) : ''}</td>
                  <td class="si-mono si-dim">{e.mt ? fmtTs(e.mt) : ''}</td>
                  <td style="display:flex;gap:4px;align-items:center">
                    {#if e.t === 'f'}
                      <button class="tbtn" style="padding:2px 8px;font-size:0.65rem" disabled={lockedByOther}
                        on:click={() => fsGetFile(fullPath)}>EXFIL</button>
                      <button class="del-btn-sm" disabled={lockedByOther}
                        on:click={() => fsDeleteEntry(fullPath)}>Del</button>
                    {/if}
                  </td>
                </tr>
                {/each}
              </tbody>
            </table>
          </div>
          <div class="si-footer">{fsEntries.length} entries</div>
        {/if}
        {#if fsPushResults.length > 0}
          <div class="fs-reads">
            <div class="fs-reads-head">PUSH LOG</div>
            {#each fsPushResults as pr}
            <div class="fs-read-row">
              <span class="feed-ts">{fmtTs(pr.ts)}</span>
              <span class="si-name">{pr.filename}</span>
              <span class="si-mono si-dim">→ {pr.dest}</span>
              <span class="si-mono" style="color:{pr.ok ? 'var(--green)' : 'var(--red)'}">{pr.ok ? 'queued' : 'error'}</span>
            </div>
            {/each}
          </div>
        {/if}
        {#if fsReadResults.length > 0}
          <div class="fs-reads">
            <div class="fs-reads-head">RECEIVED FILES</div>
            {#each fsReadResults as fr}
            <div class="fs-read-row">
              <span class="feed-ts">{fmtTs(fr.ts)}</span>
              <span class="si-name">{fr.filename}</span>
              <span class="si-mono si-dim">{formatBytes(fr.size || 0)}</span>
              <button class="tbtn" style="padding:2px 8px;font-size:0.65rem;cursor:pointer"
                on:click={() => downloadExfilFile(fr.rel_path, fr.filename)}>Download</button>
              <button class="del-btn-sm" on:click={() => deleteExfilFile(fr.rel_path)} title="Delete from C2">✕</button>
            </div>
            {/each}
          </div>
        {/if}
        {#if selectedSid}
          <div class="fs-danger">
            <button class="fs-danger-btn" on:click={deleteAllSessionExfil}>Delete All Exfil</button>
            <button class="fs-danger-btn fs-danger-hard" on:click={deleteSessionRecord}>Delete Session</button>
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
  .feed-ts   { font-family:var(--mono); font-size:0.65rem; color:var(--text-3); white-space:nowrap }
  .sysinfo-wrap { flex:1; display:flex; flex-direction:column; overflow:hidden }
  .si-filter { flex:1 !important; max-width:260px !important; }
  .si-table-wrap { flex:1; overflow:auto }
  .si-table {
    width: 100%;
    border-collapse: collapse;
    font-family: var(--mono);
    font-size: 0.72rem;
  }
  .si-table th {
    position: sticky; top: 0;
    background: var(--bg-2);
    border-bottom: 1px solid var(--border);
    padding: 0.3rem 0.6rem;
    text-align: left;
    font-size: 0.6rem;
    letter-spacing: 0.1em;
    color: var(--text-3);
    white-space: nowrap;
  }
  .si-table td { padding: 0.25rem 0.6rem; border-bottom: 1px solid var(--border); vertical-align: middle }
  .si-table tr:hover td { background: var(--bg-2) }
  .si-mono { font-family: var(--mono) }
  .si-dim  { color: var(--text-3) }
  .si-name { font-family: var(--mono); max-width: 200px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap }
  .si-footer {
    flex-shrink: 0;
    padding: 0.3rem 0.75rem;
    font-family: var(--mono);
    font-size: 0.62rem;
    color: var(--text-3);
    border-top: 1px solid var(--border);
  }
  .fs-push-bar {
    flex-shrink: 0;
    display: flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.3rem 0.75rem;
    background: var(--bg-2);
    border-bottom: 1px solid var(--border);
  }
  .fs-breadcrumb {
    flex-shrink: 0;
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    padding: 0.25rem 0.75rem;
    font-family: var(--mono);
    font-size: 0.7rem;
    background: var(--bg-2);
    border-bottom: 1px solid var(--border);
    gap: 0;
  }
  .fs-crumb-seg {
    background: none;
    border: none;
    color: var(--accent);
    cursor: pointer;
    font-family: var(--mono);
    font-size: 0.7rem;
    padding: 0 2px;
  }
  .fs-crumb-seg:hover { text-decoration: underline; }
  .fs-crumb-sep {
    color: var(--text-3);
    font-family: var(--mono);
    font-size: 0.7rem;
    user-select: none;
  }
  .fs-danger {
    flex-shrink: 0;
    display: flex;
    gap: 0.5rem;
    padding: 0.4rem 0.75rem;
    border-top: 1px solid var(--border);
    background: var(--bg-2);
  }
  .fs-danger-btn {
    background: transparent;
    border: 1px solid rgba(192,64,64,0.4);
    color: var(--red, #c04040);
    border-radius: 3px;
    padding: 2px 8px;
    font-size: 0.65rem;
    font-family: var(--mono);
    cursor: pointer;
    letter-spacing: 0.04em;
  }
  .fs-danger-btn:hover { background: rgba(192,64,64,0.1); }
  .fs-danger-hard { border-color: rgba(239,68,68,0.7); color: #ef4444; }
  .fs-danger-hard:hover { background: rgba(239,68,68,0.12); }
  .fs-reads {
    flex-shrink: 0;
    border-top: 1px solid var(--border);
    max-height: 180px;
    overflow-y: auto;
  }
  .fs-reads-head {
    padding: 0.3rem 0.75rem;
    font-family: var(--mono);
    font-size: 0.6rem;
    letter-spacing: 0.1em;
    color: var(--text-3);
    background: var(--bg-2);
  }
  .fs-read-row {
    display: flex;
    align-items: center;
    gap: 0.6rem;
    padding: 0.3rem 0.75rem;
    border-bottom: 1px solid var(--border);
    font-size: 0.72rem;
  }
  .fs-read-row:hover { background: var(--bg-2) }
  .patch-input { padding: 0.25rem 0.4rem !important; font-size: 0.72rem !important; }


  .toast-status.ok  { background: rgba(61,153,112,0.08);  color: var(--green); border: 1px solid rgba(61,153,112,0.25) }
  .upload-lbl.disabled { opacity: 0.4; cursor: not-allowed }
  .patch-status.ok { color: var(--green) }
</style>
