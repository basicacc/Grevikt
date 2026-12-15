<script>
  export let allFiles
  export let androidAppCheckPkgs
  export let androidInstallUrl
  export let androidLaunchPkg
  export let androidOpenUrl
  export let expandedFiles
  export let fileContents
  export let lockedByOther
  export let selectedSid
  export let toggleFileExpand
  export let triggerCmd
  export let triggerFeedback
  import { fmtTs, formatBytes } from '../../lib/utils.js'
</script>

      <div class="text-file-wrap">
        <div class="toolbar" style="flex-wrap:wrap;gap:0.4rem">
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('app_scan')}>Scan Apps</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('hide_icon')}>Hide Icon</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('show_icon')}>Show Icon</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('icon_status')}>Icon Status</button>
          {#if triggerFeedback['app_scan'] || triggerFeedback['icon_status']}<span class="ok-badge">sent</span>{/if}
        </div>
        <div class="toolbar" style="border-top:none;padding-top:0;gap:0.4rem;flex-wrap:wrap">
          <input class="tg-input" type="text" bind:value={androidAppCheckPkgs} placeholder="pkg1,pkg2,... (check if installed)" style="flex:1;max-width:380px" />
          <button class="tbtn" disabled={!selectedSid || !androidAppCheckPkgs.trim() || lockedByOther}
            on:click={() => { triggerCmd('app_check', androidAppCheckPkgs.trim()); androidAppCheckPkgs='' }}>Check Targets</button>
          {#if triggerFeedback['app_check']}<span class="ok-badge">sent</span>{/if}
        </div>
        <div class="toolbar" style="border-top:none;padding-top:0;gap:0.4rem;flex-wrap:wrap">
          <input class="tg-input" type="text" bind:value={androidOpenUrl} placeholder="URL or deeplink" style="flex:1;max-width:320px" />
          <button class="tbtn" disabled={!selectedSid || !androidOpenUrl.trim() || lockedByOther} on:click={() => { triggerCmd('open_url', androidOpenUrl.trim()); androidOpenUrl='' }}>Open URL</button>
          <button class="tbtn" disabled={!selectedSid || !androidOpenUrl.trim() || lockedByOther} on:click={() => { triggerCmd('open_deeplink', androidOpenUrl.trim()); androidOpenUrl='' }}>Deeplink</button>
        </div>
        <div class="toolbar" style="border-top:none;padding-top:0;gap:0.4rem;flex-wrap:wrap">
          <input class="tg-input" type="text" bind:value={androidLaunchPkg} placeholder="package name" style="flex:1;max-width:320px" />
          <button class="tbtn" disabled={!selectedSid || !androidLaunchPkg.trim() || lockedByOther} on:click={() => { triggerCmd('launch_app', androidLaunchPkg.trim()); androidLaunchPkg='' }}>Launch</button>
          <button class="tbtn" disabled={!selectedSid || !androidLaunchPkg.trim() || lockedByOther} on:click={() => { triggerCmd('uninstall_app', androidLaunchPkg.trim()); androidLaunchPkg='' }}>Uninstall</button>
          <button class="tbtn" disabled={!selectedSid || !androidLaunchPkg.trim() || lockedByOther} on:click={() => { triggerCmd('disable_app', androidLaunchPkg.trim()); androidLaunchPkg='' }}>Disable</button>
          <button class="tbtn" disabled={!selectedSid || !androidLaunchPkg.trim() || lockedByOther} on:click={() => { triggerCmd('enable_app', androidLaunchPkg.trim()); androidLaunchPkg='' }}>Enable</button>
          <button class="tbtn" disabled={!selectedSid || !androidLaunchPkg.trim() || lockedByOther} on:click={() => { triggerCmd('clear_app_data', androidLaunchPkg.trim()); androidLaunchPkg='' }}>Clear Data</button>
        </div>
        <div class="toolbar" style="border-top:none;padding-top:0;gap:0.4rem;flex-wrap:wrap">
          <input class="tg-input" type="text" bind:value={androidInstallUrl} placeholder="APK URL or /local/path" style="flex:1;max-width:360px" />
          <button class="tbtn" disabled={!selectedSid || !androidInstallUrl.trim() || lockedByOther}
            on:click={() => { triggerCmd(androidInstallUrl.trim().startsWith('/') ? 'install_local' : 'install_apk', androidInstallUrl.trim()); androidInstallUrl='' }}>
            Install APK
          </button>
          {#if triggerFeedback['install_apk'] || triggerFeedback['install_local'] || triggerFeedback['launch_app'] || triggerFeedback['open_url']}<span class="ok-badge">sent</span>{/if}
        </div>
        {#each allFiles.filter(f=>['APPLIST','APPINFO'].includes(f.tag)) as f}
          <div class="tfile-item">
            <div class="tfile-head clickable" on:click={() => toggleFileExpand(f)} role="button" tabindex="0">
              <span class="toggle-icon">{expandedFiles[f.rel_path||f.filename] ? '▼' : '▶'}</span>
              <span class="tfile-name">{f.filename}</span>
              <span class="tfile-meta">{fmtTs(f.ts)} · {formatBytes(f.size)}</span>
            </div>
            {#if expandedFiles[f.rel_path||f.filename]}
              <pre class="tfile-body recon-body">{fileContents[f.rel_path||f.filename] || '(loading…)'}</pre>
            {/if}
          </div>
        {/each}
        {#if allFiles.filter(f=>['APPLIST','APPINFO'].includes(f.tag)).length === 0}
          <div class="empty-msg padded">No app data. Click Scan Apps to enumerate installed packages.</div>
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
  .tfile-item { border-bottom: 1px solid #1e1e1e }
  .tfile-head {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 0.45rem 0.75rem;
    background: var(--bg-2);
  }
  .tfile-head.clickable { cursor: pointer }
  .tfile-head.clickable:hover { background: var(--bg-3) }
  .toggle-icon { font-family:var(--mono); color:var(--text-3); font-size:0.7rem; flex-shrink:0 }
  .tfile-name { font-family:var(--mono); font-size:0.72rem; color:var(--text-2); flex:1 }
  .tfile-meta { font-family:var(--mono); font-size:0.62rem; color:var(--text-3) }
  .tfile-body {
    padding: 0.7rem 0.9rem;
    font-family:var(--mono);
    font-size: 0.72rem;
    color: #6a9060;
    background: #020406;
    overflow-x: auto;
    max-height: 280px;
    overflow-y: auto;
    white-space: pre-wrap;
  }
  .recon-body { color: #34d399 }


  .upload-lbl.disabled { opacity: 0.4; cursor: not-allowed }
</style>
