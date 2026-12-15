<script>
  export let deleteFile
  export let downloadExfilFile
  export let filesTagFilter
  export let filteredAllFiles
  import { fmtTs, formatBytes, tagColor } from '../../lib/utils.js'
</script>

      <div class="files-wrap">
        <div class="toolbar">
          {#each ['ALL','SCREENSHOT','KEYLOG','CLIPBOARD','RECON','AUDIO','CREDS','COOKIES','SMS','LOCATION','WEBCAM','FILE','PAM','FS','SSH_HARVEST','AF'] as t}
            <button class="tag-filter-btn" class:active={filesTagFilter===t}
              style={t!=='ALL' ? `--c:${tagColor(t)}` : ''}
              on:click={() => filesTagFilter=t}>{t}</button>
          {/each}
          <span class="info-txt ml-auto">{filteredAllFiles.length} · {formatBytes(filteredAllFiles.reduce((a,f)=>a+f.size,0))}</span>
        </div>
        <div class="file-table">
          {#each filteredAllFiles as f}
            <div class="file-row">
              <span class="file-tag-badge" style="color:{tagColor(f.tag)}">{f.tag}</span>
              <span class="file-name">{f.filename}</span>
              <span class="file-size">{formatBytes(f.size)}</span>
              <span class="file-ts">{fmtTs(f.ts)}</span>
              <button class="icon-btn" on:click={() => downloadExfilFile(f.rel_path, f.filename)}>↓</button>
              <button class="del-btn-sm" on:click={() => deleteFile(f.rel_path)}>✕</button>
            </div>
          {/each}
          {#if filteredAllFiles.length === 0}
            <div class="empty-msg padded">No files.</div>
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
  .tag-filter-btn {
    padding: 2px 7px;
    background: transparent;
    border: 1px solid var(--border);
    color: var(--text-3);
    font-family: var(--mono);
    font-size: 0.62rem;
    cursor: pointer;
    border-radius: 4px;
    transition: all 0.1s;
  }
  .tag-filter-btn:hover { color: var(--text-2) }
  .tag-filter-btn.active {
    border-color: var(--text-3);
    color: var(--text);
    background: rgba(255,255,255,0.04);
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
  .file-tag-badge { font-family:var(--mono); font-size:0.62rem; font-weight:700; width:80px; flex-shrink:0 }
  .file-name { font-family:var(--mono); font-size:0.72rem; color:var(--text-2); flex:1; min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap }
  .file-size { font-family:var(--mono); font-size:0.62rem; color:var(--text-3); width:60px; text-align:right; flex-shrink:0 }
  .file-ts   { font-family:var(--mono); font-size:0.62rem; color:var(--text-3); width:130px; text-align:right; flex-shrink:0 }


  .filter-sess-btn.active {
    border-color: var(--text-3);
    color: var(--text);
    background: rgba(255,255,255,0.04);
  }
  .stab.active { color: var(--text); border-bottom-color: var(--accent) }
  .stab.cap-missing.active { color: var(--text-3); border-bottom-color: #555; opacity: 0.8 }
  .preset-toggle-btn.active { color: var(--accent); border-color: var(--accent); }
</style>
