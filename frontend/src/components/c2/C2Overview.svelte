<script>
  export let audioFiles
  export let c2SubTab
  export let cookieFiles
  export let credFiles
  export let currentPlatform
  export let fileExfilFiles
  export let isSelectedOnline
  export let keylogFiles
  export let lockedByOther
  export let procList
  export let queueItems
  export let reconFiles
  export let requestShell
  export let screenshotFiles
  export let selCaps
  export let selectedSession
  export let selectedSid
  export let triggerCmd
  import { fmtTs, relativeTime } from '../../lib/utils.js'
</script>

      <div class="overview-panel">
        {#if !selectedSession}
          <div class="empty-msg padded">Select a session from the sidebar to see an overview.</div>
        {:else}
          {@const sidParts = (selectedSid || '').split('_')}
          <div class="ov-grid">
            <div class="ov-card">
              <div class="ov-section-title">IDENTITY</div>
              <div class="ov-row"><span class="ov-label">Hostname</span><span class="ov-val">{sidParts[1] || '—'}</span></div>
              <div class="ov-row"><span class="ov-label">User</span><span class="ov-val">{sidParts.slice(2).join('_') || '—'}</span></div>
              <div class="ov-row"><span class="ov-label">IP / Addr</span><span class="ov-val">{selectedSession.addr || '—'}</span></div>
              <div class="ov-row"><span class="ov-label">Platform</span><span class="ov-val">{selectedSession.os || currentPlatform}</span></div>
              {#if selectedSession.spoke_id}<div class="ov-row"><span class="ov-label">Spoke</span><span class="ov-val">{selectedSession.spoke_id}</span></div>{/if}
            </div>
            <div class="ov-card">
              <div class="ov-section-title">BEACON</div>
              <div class="ov-row"><span class="ov-label">Status</span>
                <span class="ov-val" style="color:{isSelectedOnline ? 'var(--green)' : 'var(--text-3)'}">{isSelectedOnline ? '● Online' : '○ Offline'}</span>
              </div>
              <div class="ov-row"><span class="ov-label">Last seen</span><span class="ov-val">{selectedSession.last_seen ? relativeTime(selectedSession.last_seen) : '—'}</span></div>
              <div class="ov-row"><span class="ov-label">Connected</span><span class="ov-val">{selectedSession.connected_at ? fmtTs(selectedSession.connected_at) : '—'}</span></div>
              <div class="ov-row"><span class="ov-label">Queue</span>
                <span class="ov-val" style="color:{queueItems.length ? 'var(--amber)' : 'var(--text-3)'}">{queueItems.length} pending</span>
              </div>
            </div>
            <div class="ov-card">
              <div class="ov-section-title">MODULES ({selCaps.size})</div>
              {#if selCaps.size === 0}
                <div class="ov-empty">No module data — wait for next beacon or run Recon.</div>
              {:else}
                <div class="ov-caps-grid">
                  {#each [...selCaps].sort() as cap}
                    <span class="ov-cap-chip">{cap}</span>
                  {/each}
                </div>
              {/if}
            </div>
            <div class="ov-card">
              <div class="ov-section-title">QUICK ACTIONS</div>
              <div class="ov-actions">
                <button class="tbtn" disabled={!isSelectedOnline || lockedByOther} on:click={() => { triggerCmd('screenshot'); c2SubTab = 'SCREENSHOTS' }}>Screenshot</button>
                <button class="tbtn" disabled={!isSelectedOnline || lockedByOther} on:click={() => { triggerCmd('recon'); c2SubTab = 'RECON' }}>Recon</button>
                <button class="tbtn" disabled={!isSelectedOnline || lockedByOther} on:click={() => { triggerCmd('keylogger'); c2SubTab = 'KEYLOG' }}>Keylog</button>
                <button class="tbtn" disabled={!isSelectedOnline || lockedByOther} on:click={() => { triggerCmd('credentials'); c2SubTab = 'CREDS' }}>Creds</button>
                <button class="tbtn" disabled={!isSelectedOnline || lockedByOther} on:click={requestShell}>Shell</button>
                {#if currentPlatform !== 'android'}
                <button class="tbtn" disabled={!isSelectedOnline || lockedByOther} on:click={() => { triggerCmd('clipboard'); c2SubTab = 'CLIPBOARD' }}>Clipboard</button>
                {/if}
              </div>
            </div>
            <div class="ov-card ov-card-wide">
              <div class="ov-section-title">CAPTURED DATA</div>
              <div class="ov-data-grid">
                {#each [
                  { label: 'Screenshots', count: screenshotFiles.length, tab: 'SCREENSHOTS', color: '#e5e5e5' },
                  { label: 'Keylogs', count: keylogFiles.length, tab: 'KEYLOG', color: '#c8c8c8' },
                  { label: 'Audio', count: audioFiles.length, tab: 'AUDIO', color: '#b0b0b0' },
                  { label: 'Recon', count: reconFiles.length, tab: 'RECON', color: '#4ade80' },
                  { label: 'Creds', count: credFiles.length + cookieFiles.length, tab: 'CREDS', color: '#ef4444' },
                  { label: 'Files', count: fileExfilFiles.length, tab: 'FILES', color: '#888' },
                  { label: 'Processes', count: procList.length, tab: 'PROCESSES', color: '#60a5fa' },
                ] as item}
                  <button class="ov-data-btn" on:click={() => c2SubTab = item.tab}
                    style="border-color:{item.count ? item.color + '44' : 'var(--border)'}">
                    <span class="ov-data-count" style="color:{item.count ? item.color : 'var(--text-3)'}">{item.count}</span>
                    <span class="ov-data-label">{item.label}</span>
                  </button>
                {/each}
              </div>
            </div>
          </div>
        {/if}
      </div>

<style>
  .overview-panel { padding: 0.85rem; overflow-y: auto; flex: 1; }
  .ov-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 0.7rem; }
  .ov-card { background: var(--bg-2); border: 1px solid var(--border); border-radius: 5px; padding: 0.7rem; }
  .ov-card-wide { grid-column: 1 / -1; }
  .ov-section-title { font-family: var(--mono); font-size: 0.58rem; font-weight: 700; letter-spacing: 0.12em; color: var(--text-3); text-transform: uppercase; margin-bottom: 0.45rem; }
  .ov-row { display: flex; align-items: baseline; gap: 0.5rem; margin-bottom: 0.25rem; }
  .ov-label { font-family: var(--mono); font-size: 0.62rem; color: var(--text-3); width: 72px; flex-shrink: 0; }
  .ov-val { font-family: var(--mono); font-size: 0.7rem; color: var(--text); }
  .ov-empty { font-family: var(--mono); font-size: 0.62rem; color: var(--text-3); }
  .ov-caps-grid { display: flex; flex-wrap: wrap; gap: 0.25rem; margin-top: 0.1rem; }
  .ov-cap-chip { font-family: var(--mono); font-size: 0.56rem; padding: 1px 5px; background: var(--bg-3); border: 1px solid var(--border); border-radius: 3px; color: var(--text-2); }
  .ov-actions { display: flex; flex-wrap: wrap; gap: 0.35rem; }
  .ov-data-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(100px, 1fr)); gap: 0.5rem; }
  .ov-data-btn { background: var(--bg-3); border: 1px solid var(--border); border-radius: 4px; padding: 0.5rem 0.4rem; cursor: pointer; display: flex; flex-direction: column; align-items: center; gap: 0.15rem; transition: border-color 0.15s, background 0.12s; }
  .ov-data-btn:hover { background: var(--bg); }
  .ov-data-count { font-family: var(--mono); font-size: 1.3rem; font-weight: 700; line-height: 1; }
  .ov-data-label { font-family: var(--mono); font-size: 0.56rem; color: var(--text-3); }


  .upload-lbl.disabled { opacity: 0.4; cursor: not-allowed }
</style>
