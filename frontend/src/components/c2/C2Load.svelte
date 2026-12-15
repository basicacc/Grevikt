<script>
  import { liveEvents } from '../../lib/stores.js'

  export let currentPlatform
  export let executeLoad
  export let handleLoadFile
  export let loadArgs
  export let loadFile
  export let loadRunning
  export let loadStatus
  export let loadType
  export let loaderAcceptMap
  export let lockedByOther
  export let selectedSid
  import { api } from '../../lib/api.js'
  import { fetchDownload, fmtTs, formatBytes } from '../../lib/utils.js'
</script>

      <div class="load-wrap">
        <div class="toolbar">
          <select class="load-type-select" bind:value={loadType}>
            <option value="bof">BOF (.o)</option>
            {#if currentPlatform !== 'linux'}
            <option value="pe">PE (.exe/.dll)</option>
            {/if}
            <option value="shellcode">Shellcode (.bin)</option>
            {#if currentPlatform !== 'linux'}
            <option value="dotnet">.NET Assembly</option>
            {/if}
          </select>
          <label class="tbtn upload-lbl">
            {loadFile ? loadFile.name : 'Select File'}
            <input type="file" accept={loaderAcceptMap[loadType]} style="display:none" on:change={handleLoadFile} />
          </label>
          <input type="text" class="load-args-input" placeholder="Arguments (optional)"
            bind:value={loadArgs} />
          <button class="tbtn" disabled={!selectedSid || !loadFile || loadRunning || lockedByOther}
            on:click={executeLoad}>Execute</button>
          {#if loadStatus}<span class="ok-badge">{loadStatus}</span>{/if}
        </div>
        <div class="payload-hint">
          {#if loadType === 'bof'}BOF: Beacon Object File (.o) — CS-compatible, runs in-process
          {:else if loadType === 'pe'}PE: Reflective in-memory load — EXE runs in thread, DLL gets DllMain called
          {:else if loadType === 'shellcode'}Shellcode: Raw position-independent code — mapped RX and executed
          {:else if loadType === 'dotnet'}.NET: CLR hosted in-process — runs assembly entry point via COM
          {/if}
        </div>
        <div class="load-output-list">
          {#each $liveEvents.filter(e => e.tag === 'BOF_OUTPUT' && e.session === selectedSid) as ev}
            <div class="load-output-entry">
              <span class="file-ts">{fmtTs(ev.ts)}</span>
              <span class="file-name">{ev.filename}</span>
              <span class="file-size">{formatBytes(ev.size)}</span>
              <button class="icon-btn" on:click={async () => { const res = await fetch(`/api/exfil/file/${ev.rel_path}`); const blob = await res.blob(); window.open(URL.createObjectURL(blob), '_blank') }}>view</button>
              <button class="icon-btn" on:click={() => fetchDownload(`/api/exfil/file/${ev.rel_path}`, ev.filename || ev.rel_path.split('/').pop())}>↓</button>
            </div>
          {/each}
          {#if $liveEvents.filter(e => e.tag === 'BOF_OUTPUT' && e.session === selectedSid).length === 0}
            <div class="empty-msg padded">No loader output yet. Select type, upload payload, and execute.</div>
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
  .load-wrap { display: flex; flex-direction: column; height: 100% }
  .load-type-select { background: #1a1a1a !important; border: 1px solid #333 !important; color: var(--text-1) !important; padding: 0.3rem 0.5rem !important; font-family: var(--mono) !important; font-size: 0.75rem !important; border-radius: 3px !important; }
  .load-args-input { background: #1a1a1a; border: 1px solid #333; color: var(--text-1); padding: 0.3rem 0.5rem; font-family: var(--mono); font-size: 0.75rem; border-radius: 3px; flex: 1; max-width: 300px }
  .load-args-input::placeholder { color: var(--text-3) !important; }
  .load-output-list { flex: 1; overflow-y: auto; padding: 0.5rem 0.75rem }
  .load-output-entry {
    display: flex; align-items: center; gap: 0.5rem;
    padding: 0.35rem 0; border-bottom: 1px solid #1e1e1e;
    font-size: 0.75rem; font-family: var(--mono);
  }

</style>
