<script>
  export let archivesLoaded
  export let archivingNow
  export let downloadArchive
  export let exfilArchives
  export let loadArchives
  export let triggerArchiveNow
  import { formatBytes } from '../../lib/utils.js'
</script>

      <div class="exfil-wrap">
        <div class="toolbar">
          <span class="section-title">R2 ARCHIVES</span>
          <button class="tbtn ml-auto" disabled={archivingNow} on:click={triggerArchiveNow}>
            {archivingNow ? 'Starting…' : 'Archive Now'}
          </button>
          <button class="tbtn" on:click={loadArchives}>Refresh</button>
        </div>
        {#if !archivesLoaded}
          <div class="empty-msg padded">Click Refresh to load archives.</div>
        {:else if exfilArchives.length === 0}
          <div class="empty-msg padded">No archives yet. Archives are created automatically when your exfil threshold is reached, or manually via Archive Now.</div>
        {:else}
          {#each exfilArchives as a}
            {@const expired = a.expires_at < Date.now()/1000}
            <div class="exfil-item" style="opacity:{expired ? 0.5 : 1}">
              <div class="exfil-row">
                <span class="ext-badge">ZIP</span>
                <div class="exfil-info">
                  <span class="exfil-name">{a.file_count} files · {formatBytes(a.size_bytes)}</span>
                  <span class="exfil-path">{new Date(a.created_at * 1000).toLocaleString()}</span>
                </div>
                <div class="exfil-actions">
                  {#if expired}
                    <span class="info-txt" style="font-size:0.7rem;color:var(--danger,#e55)">Expired</span>
                  {:else}
                    <span class="info-txt" style="font-size:0.7rem;opacity:0.6">Expires {new Date(a.expires_at * 1000).toLocaleDateString()}</span>
                    <button class="tbtn" on:click={() => downloadArchive(a)}>Download</button>
                  {/if}
                </div>
              </div>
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
  .exfil-item { border-bottom: 1px solid #1e1e1e }
  .exfil-row { display:flex; align-items:center; gap:8px; padding:0.45rem 0.75rem }
  .exfil-row:hover { background: var(--bg-2) }
  .ext-badge {
    background: var(--bg-3);
    border: 1px solid var(--border);
    color: var(--text-3);
    font-family: var(--mono);
    font-size: 0.6rem;
    font-weight: 700;
    padding: 2px 5px;
    border-radius: 3px;
    letter-spacing: 0.08em;
    flex-shrink: 0;
    width: 36px;
    text-align: center;
  }
  .exfil-info { flex:1; min-width:0 }
  .exfil-name { display:block; font-family:var(--mono); font-size:0.72rem; color:var(--text-2) }
  .exfil-path { display:block; font-family:var(--mono); font-size:0.62rem; color:var(--text-3); overflow:hidden; text-overflow:ellipsis; white-space:nowrap }


  .upload-lbl.disabled { opacity: 0.4; cursor: not-allowed }
</style>
