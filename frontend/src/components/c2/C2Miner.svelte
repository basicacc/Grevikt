<script>
  export let _minerPolling
  export let isSelectedOnline
  export let lockedByOther
  export let minerStart
  export let minerStat
  export let minerStatus
  export let minerStop
  export let selectedSid
</script>

      <div class="miner-wrap">
        {#if !selectedSid}
          <div class="empty-msg padded">Select a session from the sidebar first.</div>
        {:else}
          <div class="miner-toolbar">
            <button class="tbtn" disabled={lockedByOther || !isSelectedOnline} on:click={() => minerStart('cpu')}>START CPU</button>
            <button class="tbtn" disabled={lockedByOther || !isSelectedOnline} on:click={() => minerStart('gpu')}>START GPU</button>
            <button class="tbtn" disabled={lockedByOther || !isSelectedOnline} on:click={() => minerStart('both')}>START BOTH</button>
            <button class="tbtn audio-stop-btn" disabled={lockedByOther || !isSelectedOnline} on:click={minerStop}>STOP</button>
            <button class="tbtn" disabled={lockedByOther || !isSelectedOnline || _minerPolling} on:click={minerStatus}>{_minerPolling ? 'POLLING...' : 'REFRESH STATUS'}</button>
          </div>
          {#if minerStat}
            <div class="miner-stat-grid">
              <div class="mstat-row"><span class="mstat-k">RUNNING</span><span class="mstat-v {minerStat.running ? 'mstat-on' : 'mstat-off'}">{minerStat.running ? 'YES' : 'NO'}</span></div>
              <div class="mstat-row"><span class="mstat-k">ALGO</span><span class="mstat-v">{minerStat.algo || '—'}</span></div>
              <div class="mstat-row"><span class="mstat-k">CPU THREADS</span><span class="mstat-v">{minerStat.cpu_threads ?? '—'}</span></div>
              <div class="mstat-row"><span class="mstat-k">GPU THREADS</span><span class="mstat-v">{minerStat.gpu_threads ?? '—'}</span></div>
              <div class="mstat-row"><span class="mstat-k">HASHRATE</span><span class="mstat-v">{minerStat.hashrate != null ? `${minerStat.hashrate.toFixed(2)} H/s` : '—'}</span></div>
              <div class="mstat-row"><span class="mstat-k">SHARES</span><span class="mstat-v mstat-on">{minerStat.shares ?? 0}</span></div>
              <div class="mstat-row"><span class="mstat-k">REJECTS</span><span class="mstat-v {(minerStat.rejects ?? 0) > 0 ? 'mstat-off' : ''}">{minerStat.rejects ?? 0}</span></div>
              <div class="mstat-row"><span class="mstat-k">UPTIME</span><span class="mstat-v">{minerStat.uptime != null ? `${minerStat.uptime}s` : '—'}</span></div>
              <div class="mstat-row"><span class="mstat-k">RANDOMX LIB</span><span class="mstat-v {minerStat.randomx_lib ? 'mstat-on' : 'mstat-off'}">{minerStat.randomx_lib ? 'LOADED' : 'MISSING'}</span></div>
              <div class="mstat-row"><span class="mstat-k">OPENCL LIB</span><span class="mstat-v {minerStat.opencl ? 'mstat-on' : 'mstat-off'}">{minerStat.opencl ? 'LOADED' : 'MISSING'}</span></div>
              {#if minerStat.pool_connected != null}
              <div class="mstat-row"><span class="mstat-k">POOL CONN</span><span class="mstat-v {minerStat.pool_connected ? 'mstat-on' : 'mstat-off'}">{minerStat.pool_connected ? 'CONNECTED' : 'DISCONNECTED'}</span></div>
              <div class="mstat-row"><span class="mstat-k">JOB ACTIVE</span><span class="mstat-v {minerStat.job_active ? 'mstat-on' : 'mstat-off'}">{minerStat.job_active ? 'YES' : 'NO'}</span></div>
              {/if}
            </div>
          {:else}
            <div class="si-footer">No status yet — click REFRESH STATUS to poll the implant.</div>
          {/if}
        {/if}
      </div>

<style>
  .audio-stop-btn:not(:disabled) {
    border-color: rgba(239, 68, 68, 0.4);
    color: var(--red, #ef4444);
  }
  .audio-stop-btn:hover:not(:disabled) {
    border-color: rgba(239, 68, 68, 0.7) !important;
    color: #ef4444 !important;
    background: rgba(239, 68, 68, 0.08) !important;
  }
  .si-footer {
    flex-shrink: 0;
    padding: 0.3rem 0.75rem;
    font-family: var(--mono);
    font-size: 0.62rem;
    color: var(--text-3);
    border-top: 1px solid var(--border);
  }
  .miner-wrap { flex:1; display:flex; flex-direction:column; overflow:hidden }
  .miner-toolbar {
    flex-shrink: 0;
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.4rem 0.75rem;
    border-bottom: 1px solid var(--border);
    background: var(--bg-2);
  }
  .miner-stat-grid {
    display: flex;
    flex-direction: column;
    padding: 0.75rem 1rem;
    gap: 0;
  }
  .mstat-row {
    display: flex;
    align-items: baseline;
    gap: 1rem;
    padding: 0.25rem 0;
    border-bottom: 1px solid var(--border);
    font-family: var(--mono);
    font-size: 0.72rem;
  }
  .mstat-k { color: var(--text-3); font-size: 0.6rem; letter-spacing: 0.1em; min-width: 120px; text-transform: uppercase }
  .mstat-v { color: var(--text-1) }
  .mstat-on { color: var(--green) }


  .upload-lbl.disabled { opacity: 0.4; cursor: not-allowed }
  .mstat-off { color: var(--red) }
</style>
