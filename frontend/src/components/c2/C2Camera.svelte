<script>
  export let androidCamSide
  export let deleteFile
  export let lockedByOther
  export let screenshotFiles
  export let selectedSid
  export let triggerCmd
  export let triggerFeedback
  import { api, mediaUrl, thumbUrl } from '../../lib/api.js'
  import { lightbox } from '../../lib/stores.js'
  import { fmtTs, formatBytes, tagColor } from '../../lib/utils.js'
</script>

      <div class="gallery-wrap">
        <div class="toolbar" style="flex-wrap:wrap;gap:0.4rem">
          <span class="section-title" style="margin-right:0.5rem">PHOTO</span>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('webcam', 'back')}>Back Cam</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('webcam', 'front')}>Front Cam</button>
          {#if triggerFeedback['webcam']}<span class="ok-badge">sent</span>{/if}
        </div>
        <div class="toolbar" style="border-top:none;padding-top:0;flex-wrap:wrap;gap:0.4rem">
          <span class="section-title" style="margin-right:0.5rem">VIDEO</span>
          <select class="audio-mode-sel" bind:value={androidCamSide}>
            <option value="back">Back</option>
            <option value="front">Front</option>
          </select>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('cam_record', androidCamSide)}>Record</button>
          <button class="tbtn audio-stop-btn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('cam_stop')}>Stop</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('cam_status')}>Status</button>
          {#if triggerFeedback['cam_record']}<span class="ok-badge">sent</span>{/if}
          <span class="info-txt ml-auto">{screenshotFiles.filter(f=>f.tag==='WEBCAM').length} captures</span>
        </div>
        {#if screenshotFiles.filter(f=>f.tag==='WEBCAM').length === 0}
          <div class="empty-msg padded">No camera captures yet.</div>
        {:else}
          <div class="gallery-grid">
            {#each screenshotFiles.filter(f=>f.tag==='WEBCAM') as f}
              <div class="gallery-card"
                on:click={() => lightbox.set({ src:mediaUrl(`/api/exfil/file/${f.rel_path}`), name:f.filename })}
                role="button" tabindex="0">
                <img src={thumbUrl(f.rel_path)} alt={f.filename} loading="lazy"
                  on:error={(e) => (e.currentTarget.style.display = 'none')} />
                <div class="gallery-info">
                  <span class="gtag" style="color:{tagColor(f.tag)}">{f.tag}</span>
                  <span>{fmtTs(f.ts)}</span>
                  <span>{formatBytes(f.size)}</span>
                  <button class="del-btn-sm" on:click|stopPropagation={() => deleteFile(f.rel_path)}>✕</button>
                </div>
              </div>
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
  .gallery-wrap { flex: 1; overflow-y: auto; display: flex; flex-direction: column }
  .gallery-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
    gap: 8px;
    padding: 0.75rem;
  }
  .gallery-card {
    background: var(--bg-2);
    border: 1px solid var(--border);
    border-radius: 8px;
    overflow: hidden;
    cursor: pointer;
    transition: border-color 0.15s;
  }
  .gallery-card:hover {
    border-color: var(--text-3);
  }
  .gallery-card img { width:100%; height:110px; object-fit:cover; display:block }
  .gallery-info { padding: 5px 8px; display:flex; align-items:center; gap:6px; font-family:var(--mono); font-size:0.62rem; color:var(--text-3) }
  .gtag { font-weight:700 }
  .audio-mode-sel { padding: 0.25rem 0.5rem !important; background: var(--bg-3) !important; border: 1px solid var(--border) !important; color: var(--text-2) !important; font-family: var(--mono) !important; font-size: 0.72rem !important; border-radius: 4px !important; cursor: pointer !important; }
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
