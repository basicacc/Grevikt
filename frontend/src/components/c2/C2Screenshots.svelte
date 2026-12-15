<script>
  export let androidStreamFps
  export let androidStreamQuality
  export let autoRefreshScreenshots
  export let currentPlatform
  export let deleteFile
  export let lockedByOther
  export let screenshotFiles
  export let screenshotInterval
  export let screenshotMode
  export let selectedSid
  export let toggleAutoRefresh
  export let triggerCmd
  export let triggerFeedback
  export let webcamInterval
  export let webcamMode
  import { api, mediaUrl, thumbUrl } from '../../lib/api.js'
  import { lightbox } from '../../lib/stores.js'
  import { fmtTs, formatBytes, tagColor } from '../../lib/utils.js'
</script>

      <div class="gallery-wrap">
        {#if currentPlatform === 'android'}
        <!-- Android: one-shot screenshot + screen stream + screen record -->
        <div class="toolbar">
          <span class="section-title" style="margin-right:0.5rem">SCREENSHOT</span>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('screenshot')}>Capture</button>
          {#if triggerFeedback['screenshot']}<span class="ok-badge">sent</span>{/if}
          <button class="tbtn" class:tbtn-active={autoRefreshScreenshots} on:click={toggleAutoRefresh} style="margin-left:auto">
            {autoRefreshScreenshots ? 'Auto ON' : 'Auto'}
          </button>
          <span class="info-txt">{screenshotFiles.length} · {formatBytes(screenshotFiles.reduce((a,f)=>a+f.size,0))}</span>
        </div>
        <div class="toolbar" style="border-top:none;padding-top:0;flex-wrap:wrap;gap:0.4rem">
          <span class="section-title" style="margin-right:0.5rem">STREAM</span>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('screen_start')}>Start</button>
          <button class="tbtn audio-stop-btn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('screen_stop')}>Stop</button>
          <label class="audio-dur-lbl">FPS <input type="number" class="audio-dur-input" bind:value={androidStreamFps} min="1" max="15" style="width:3rem"></label>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('screen_fps', String(androidStreamFps))}>Set FPS</button>
          <label class="audio-dur-lbl">Q <input type="number" class="audio-dur-input" bind:value={androidStreamQuality} min="1" max="100" style="width:3.5rem"></label>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('screen_quality', String(androidStreamQuality))}>Set Q</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('screen_status')}>Status</button>
          {#if triggerFeedback['screen_start'] || triggerFeedback['screen_stop'] || triggerFeedback['screen_fps'] || triggerFeedback['screen_quality']}<span class="ok-badge">sent</span>{/if}
        </div>
        <div class="toolbar" style="border-top:none;padding-top:0;gap:0.4rem">
          <span class="section-title" style="margin-right:0.5rem">RECORD</span>
          <label class="audio-dur-lbl"><input type="number" class="audio-dur-input" bind:value={screenshotInterval} min="10" max="3600" style="width:4rem"> <span class="info-txt">sec</span></label>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('screen_record', String(screenshotInterval))}>Record</button>
          <button class="tbtn audio-stop-btn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('screen_record_stop')}>Stop</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('screen_record_status')}>Status</button>
          {#if triggerFeedback['screen_record']}<span class="ok-badge">sent</span>{/if}
        </div>
        {:else}
        <!-- Windows/Linux: screenshot + webcam -->
        <div class="toolbar">
          <select class="audio-mode-sel" bind:value={screenshotMode}>
            <option value="single">Single</option>
            <option value="continuous">Continuous</option>
          </select>
          {#if screenshotMode === 'continuous'}
          <label class="audio-dur-lbl">
            <input type="number" class="audio-dur-input" bind:value={screenshotInterval} min="5" max="3600" placeholder="30">
            <span class="info-txt">sec</span>
          </label>
          {/if}
          <button class="tbtn" disabled={!selectedSid || lockedByOther}
            on:click={() => triggerCmd('screenshot', screenshotMode === 'continuous' ? `continuous:${screenshotInterval}` : '')}>
            {screenshotMode === 'continuous' ? 'Start' : 'Screenshot'}
          </button>
          <button class="tbtn audio-stop-btn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('screenshot', 'stop')}>Stop</button>
          <span class="toolbar-sep"></span>
          <select class="audio-mode-sel" bind:value={webcamMode}>
            <option value="single">Single</option>
            <option value="continuous">Continuous</option>
          </select>
          {#if webcamMode === 'continuous'}
          <label class="audio-dur-lbl">
            <input type="number" class="audio-dur-input" bind:value={webcamInterval} min="5" max="3600" placeholder="30">
            <span class="info-txt">sec</span>
          </label>
          {/if}
          <button class="tbtn" disabled={!selectedSid || lockedByOther}
            on:click={() => triggerCmd('webcam', webcamMode === 'continuous' ? `continuous:${webcamInterval}` : '')}>
            {webcamMode === 'continuous' ? 'Start' : 'Webcam'}
          </button>
          <button class="tbtn audio-stop-btn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('webcam', 'stop')}>Stop Cam</button>
          <button class="tbtn" class:tbtn-active={autoRefreshScreenshots} on:click={toggleAutoRefresh}>
            {autoRefreshScreenshots ? 'Auto ON' : 'Auto-refresh'}
          </button>
          {#if triggerFeedback['screenshot'] || triggerFeedback['webcam']}<span class="ok-badge">sent</span>{/if}
          <span class="info-txt ml-auto">{screenshotFiles.length} · {formatBytes(screenshotFiles.reduce((a,f)=>a+f.size,0))}</span>
        </div>
        {/if}
        {#if screenshotFiles.length === 0}
          <div class="empty-msg padded">No screenshots yet.</div>
        {:else}
          <div class="gallery-grid">
            {#each screenshotFiles as f}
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
  .toolbar-sep {
    width: 1px;
    height: 18px;
    background: var(--border);
    margin: 0 0.2rem;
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
  .audio-dur-lbl {
    display: flex;
    align-items: center;
    gap: 4px;
  }
  .audio-dur-input { width: 52px !important; padding: 0.25rem 0.4rem !important; background: var(--bg-3) !important; border: 1px solid var(--border) !important; color: var(--text) !important; font-family: var(--mono) !important; font-size: 0.72rem !important; border-radius: 4px !important; text-align: center !important; }
  .audio-dur-input::-webkit-inner-spin-button { opacity: 0.5 !important; }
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
