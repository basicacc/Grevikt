<script>
  export let androidAmbientDur
  export let audioDuration
  export let audioFiles
  export let audioMode
  export let currentPlatform
  export let deleteFile
  export let downloadExfilFile
  export let lockedByOther
  export let selectedSid
  export let triggerCmd
  export let triggerFeedback
  import { api, mediaUrl } from '../../lib/api.js'
  import { fmtTs, formatBytes } from '../../lib/utils.js'
</script>

      <div class="audio-wrap">
        {#if currentPlatform === 'android'}
        <!-- Android: ambient mic + live stream -->
        <div class="toolbar">
          <span class="section-title" style="margin-right:0.5rem">AMBIENT</span>
          <label class="audio-dur-lbl"><input type="number" class="audio-dur-input" bind:value={androidAmbientDur} min="1" max="300" style="width:3.5rem"> <span class="info-txt">sec</span></label>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('ambient_record', String(androidAmbientDur))}>Record</button>
          <button class="tbtn audio-stop-btn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('ambient_stop')}>Stop</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('ambient_status')}>Status</button>
          {#if triggerFeedback['ambient_record']}<span class="ok-badge">sent</span>{/if}
        </div>
        <div class="toolbar" style="border-top:none;padding-top:0">
          <span class="section-title" style="margin-right:0.5rem">LIVE STREAM</span>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('live_audio_start')}>Start</button>
          <button class="tbtn audio-stop-btn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('live_audio_stop')}>Stop</button>
          {#if triggerFeedback['live_audio_start']}<span class="ok-badge">sent</span>{/if}
          <span class="info-txt ml-auto">{audioFiles.length} recording(s) · {formatBytes(audioFiles.reduce((a,f)=>a+f.size,0))}</span>
        </div>
        {:else}
        <!-- Windows/Linux -->
        <div class="toolbar">
          <select class="audio-mode-sel" bind:value={audioMode}>
            <option value="single">Single</option>
            <option value="continuous">Continuous</option>
          </select>
          <label class="audio-dur-lbl">
            <input type="number" class="audio-dur-input" bind:value={audioDuration} min="1" max="300" placeholder="10">
            <span class="info-txt">sec</span>
          </label>
          <button class="tbtn" disabled={!selectedSid || lockedByOther}
            on:click={() => triggerCmd('audio', audioMode === 'continuous' ? `continuous:${audioDuration}` : `${audioDuration}`)}>
            {audioMode === 'continuous' ? 'Start' : 'Record'}
          </button>
          <button class="tbtn audio-stop-btn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('audio', 'stop')}>Stop</button>
          {#if triggerFeedback['audio']}<span class="ok-badge">sent</span>{/if}
          <span class="info-txt ml-auto">{audioFiles.length} recording(s) · {formatBytes(audioFiles.reduce((a,f)=>a+f.size,0))}</span>
        </div>
        {/if}
        {#if audioFiles.length === 0}
          <div class="empty-msg padded">No recordings yet.</div>
        {:else}
          {#each audioFiles as f}
            <div class="audio-item">
              <div class="audio-meta">
                <span class="tfile-name">{f.filename}</span>
                <span class="tfile-meta">{fmtTs(f.ts)} · {formatBytes(f.size)}</span>
                <button class="icon-btn" on:click={() => downloadExfilFile(f.rel_path, f.filename)}>↓</button>
                <button class="del-btn-sm" on:click={() => deleteFile(f.rel_path)}>✕</button>
              </div>
              <audio controls src={mediaUrl(`/api/exfil/file/${f.rel_path}`)} class="audio-player"></audio>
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
  .tfile-name { font-family:var(--mono); font-size:0.72rem; color:var(--text-2); flex:1 }
  .tfile-meta { font-family:var(--mono); font-size:0.62rem; color:var(--text-3) }
  .audio-mode-sel { padding: 0.25rem 0.5rem !important; background: var(--bg-3) !important; border: 1px solid var(--border) !important; color: var(--text-2) !important; font-family: var(--mono) !important; font-size: 0.72rem !important; border-radius: 4px !important; cursor: pointer !important; }
  .audio-dur-lbl {
    display: flex;
    align-items: center;
    gap: 4px;
  }
  .audio-dur-input { width: 52px; padding: 0.25rem 0.4rem; background: var(--bg-3); border: 1px solid var(--border); color: var(--text); font-family: var(--mono); font-size: 0.72rem; border-radius: 4px; text-align: center }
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
  .audio-item { padding: 0.5rem 0.75rem; border-bottom: 1px solid #1e1e1e }
  .audio-meta { display:flex; align-items:center; gap:8px; margin-bottom:5px }
  .audio-player { width:100%; height:30px; border-radius:4px }


  .upload-lbl.disabled { opacity: 0.4; cursor: not-allowed }
</style>
