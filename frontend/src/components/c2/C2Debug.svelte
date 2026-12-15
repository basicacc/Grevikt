<script>
  export let androidModClass
  export let androidModExecName
  export let androidModInvokeArg
  export let androidModInvokeMethod
  export let androidModInvokeName
  export let androidModKey
  export let androidModName
  export let androidModNamedClass
  export let androidModNamedUrl
  export let androidModUnloadName
  export let androidModUrl
  export let androidNotifDismissPkg
  export let androidNotifSuppressPkg
  export let androidNotifSuppressRegex
  export let androidOverlayContent
  export let androidOverlayH
  export let androidOverlayId
  export let androidOverlayW
  export let androidOverlayX
  export let androidOverlayY
  export let androidPermName
  export let androidSettingsAction
  export let currentPlatform
  export let debugFiles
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
        {#if currentPlatform === 'android'}
        <div class="toolbar" style="flex-wrap:wrap;gap:0.4rem">
          <span class="info-txt" style="font-size:0.7rem;text-transform:uppercase;letter-spacing:0.05em;opacity:0.6">Device Admin</span>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('admin_activate')}>Activate</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('admin_status')}>Status</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('admin_lock')}>Lock Screen</button>
          {#if triggerFeedback['admin_activate'] || triggerFeedback['admin_status'] || triggerFeedback['admin_lock']}<span class="ok-badge">sent</span>{/if}
        </div>
        <div class="toolbar" style="flex-wrap:wrap;gap:0.4rem;margin-top:0.4rem">
          <span class="info-txt" style="font-size:0.7rem;text-transform:uppercase;letter-spacing:0.05em;opacity:0.6">Battery</span>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('battery_status')}>Status</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('battery_bypass')}>Bypass Optimization</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('battery_oem')}>OEM Bypass</button>
          {#if triggerFeedback['battery_status'] || triggerFeedback['battery_bypass']}<span class="ok-badge">sent</span>{/if}
        </div>
        <div class="toolbar" style="flex-wrap:wrap;gap:0.4rem;margin-top:0.4rem">
          <span class="info-txt" style="font-size:0.7rem;text-transform:uppercase;letter-spacing:0.05em;opacity:0.6">Analysis Check</span>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('analysis_check')}>Run Check</button>
          {#if triggerFeedback['analysis_check']}<span class="ok-badge">sent</span>{/if}
        </div>
        <div class="toolbar" style="flex-wrap:wrap;gap:0.4rem;margin-top:0.4rem">
          <span class="info-txt" style="font-size:0.7rem;text-transform:uppercase;letter-spacing:0.05em;opacity:0.6">Permissions</span>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('check_perms')}>Check All</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('request_all_perms')}>Request All</button>
          {#if triggerFeedback['check_perms'] || triggerFeedback['request_all_perms']}<span class="ok-badge">sent</span>{/if}
        </div>
        <div class="toolbar" style="border-top:none;padding-top:0;flex-wrap:wrap;gap:0.4rem">
          <input class="tg-input" type="text" bind:value={androidPermName} placeholder="permission name" style="flex:1;max-width:340px" />
          <button class="tbtn" disabled={!selectedSid || !androidPermName.trim() || lockedByOther}
            on:click={() => { triggerCmd('request_perm', androidPermName.trim()); androidPermName='' }}>Request Specific</button>
          {#if triggerFeedback['request_perm']}<span class="ok-badge">sent</span>{/if}
        </div>
        <div class="toolbar" style="flex-wrap:wrap;gap:0.4rem;margin-top:0.4rem">
          <span class="info-txt" style="font-size:0.7rem;text-transform:uppercase;letter-spacing:0.05em;opacity:0.6">Notification Intercept</span>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('notif_status')}>Status</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('notif_list')}>List</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('notif_list_suppressed')}>List Suppressed</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('notif_dismiss_all')}>Dismiss All</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('notif_clear')}>Clear</button>
          {#if triggerFeedback['notif_status'] || triggerFeedback['notif_list'] || triggerFeedback['notif_dismiss_all']}<span class="ok-badge">sent</span>{/if}
        </div>
        <div class="toolbar" style="border-top:none;padding-top:0;flex-wrap:wrap;gap:0.4rem">
          <input class="tg-input" type="text" bind:value={androidNotifSuppressPkg} placeholder="package to suppress" style="flex:1;max-width:300px" />
          <button class="tbtn" disabled={!selectedSid || !androidNotifSuppressPkg.trim() || lockedByOther}
            on:click={() => { triggerCmd('notif_suppress_pkg', androidNotifSuppressPkg.trim()); androidNotifSuppressPkg='' }}>Suppress Pkg</button>
          <button class="tbtn" disabled={!selectedSid || !androidNotifSuppressPkg.trim() || lockedByOther}
            on:click={() => { triggerCmd('notif_unsuppress_pkg', androidNotifSuppressPkg.trim()); androidNotifSuppressPkg='' }}>Unsuppress</button>
          <input class="tg-input" type="text" bind:value={androidNotifSuppressRegex} placeholder="regex pattern" style="flex:1;max-width:260px;margin-top:0.3rem" />
          <button class="tbtn" disabled={!selectedSid || !androidNotifSuppressRegex.trim() || lockedByOther}
            on:click={() => { triggerCmd('notif_suppress_regex', androidNotifSuppressRegex.trim()); androidNotifSuppressRegex='' }}>Suppress Regex</button>
          <input class="tg-input" type="text" bind:value={androidNotifDismissPkg} placeholder="package to dismiss" style="flex:1;max-width:280px;margin-top:0.3rem" />
          <button class="tbtn" disabled={!selectedSid || !androidNotifDismissPkg.trim() || lockedByOther}
            on:click={() => { triggerCmd('notif_dismiss_pkg', androidNotifDismissPkg.trim()); androidNotifDismissPkg='' }}>Dismiss Pkg</button>
        </div>
        <div class="toolbar" style="flex-wrap:wrap;gap:0.4rem;margin-top:0.4rem">
          <span class="info-txt" style="font-size:0.7rem;text-transform:uppercase;letter-spacing:0.05em;opacity:0.6">Overlay</span>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('overlay_list')}>List</button>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('overlay_clear')}>Clear All</button>
          {#if triggerFeedback['overlay_list'] || triggerFeedback['overlay_clear']}<span class="ok-badge">sent</span>{/if}
        </div>
        <div class="toolbar" style="border-top:none;padding-top:0;flex-wrap:wrap;gap:0.4rem">
          <input class="tg-input" type="text" bind:value={androidOverlayContent} placeholder="overlay text" style="flex:1;min-width:120px" />
          <input class="tg-input" type="number" bind:value={androidOverlayX} placeholder="X" style="width:60px;min-width:0" />
          <input class="tg-input" type="number" bind:value={androidOverlayY} placeholder="Y" style="width:60px;min-width:0" />
          <input class="tg-input" type="number" bind:value={androidOverlayW} placeholder="W" style="width:60px;min-width:0" />
          <input class="tg-input" type="number" bind:value={androidOverlayH} placeholder="H" style="width:60px;min-width:0" />
          <button class="tbtn" disabled={!selectedSid || !androidOverlayContent.trim() || lockedByOther}
            on:click={() => triggerCmd('overlay_add', `${androidOverlayContent.trim()}|${androidOverlayX}|${androidOverlayY}|${androidOverlayW}|${androidOverlayH}`)}>Add Overlay</button>
          <input class="tg-input" type="text" bind:value={androidOverlayId} placeholder="overlay ID" style="width:100px;min-width:0;margin-top:0.3rem" />
          <button class="tbtn" disabled={!selectedSid || !androidOverlayId.trim() || lockedByOther}
            on:click={() => { triggerCmd('overlay_remove', androidOverlayId.trim()); androidOverlayId='' }}>Remove</button>
        </div>
        <div class="toolbar" style="flex-wrap:wrap;gap:0.4rem;margin-top:0.4rem">
          <span class="info-txt" style="font-size:0.7rem;text-transform:uppercase;letter-spacing:0.05em;opacity:0.6">Settings</span>
          <input class="tg-input" type="text" bind:value={androidSettingsAction} placeholder="action (blank = main settings)" style="flex:1;max-width:360px" />
          <button class="tbtn" disabled={!selectedSid || lockedByOther}
            on:click={() => triggerCmd('open_settings', androidSettingsAction.trim())}>Open</button>
          {#if triggerFeedback['open_settings']}<span class="ok-badge">sent</span>{/if}
        </div>
        <div class="toolbar" style="flex-wrap:wrap;gap:0.4rem;margin-top:0.4rem">
          <span class="info-txt" style="font-size:0.7rem;text-transform:uppercase;letter-spacing:0.05em;opacity:0.6">Runtime Modules</span>
          <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('mod_list')}>List Modules</button>
          {#if triggerFeedback['mod_list']}<span class="ok-badge">sent</span>{/if}
        </div>
        <div class="toolbar" style="border-top:none;padding-top:0;flex-wrap:wrap;gap:0.4rem">
          <input class="tg-input" type="text" bind:value={androidModUrl} placeholder="DEX URL" style="flex:1;min-width:160px" />
          <input class="tg-input" type="text" bind:value={androidModClass} placeholder="entry class" style="flex:1;min-width:160px" />
          <button class="tbtn" disabled={!selectedSid || !androidModUrl.trim() || !androidModClass.trim() || lockedByOther}
            on:click={() => { triggerCmd('mod_load', `${androidModUrl.trim()}|${androidModClass.trim()}`); androidModUrl=''; androidModClass='' }}>Load</button>
        </div>
        <div class="toolbar" style="border-top:none;padding-top:0;flex-wrap:wrap;gap:0.4rem">
          <input class="tg-input" type="text" bind:value={androidModName} placeholder="name" style="width:120px;min-width:0" />
          <input class="tg-input" type="text" bind:value={androidModNamedUrl} placeholder="DEX URL" style="flex:1;min-width:120px" />
          <input class="tg-input" type="text" bind:value={androidModNamedClass} placeholder="entry class" style="flex:1;min-width:120px" />
          <button class="tbtn" disabled={!selectedSid || !androidModName.trim() || !androidModNamedUrl.trim() || !androidModNamedClass.trim() || lockedByOther}
            on:click={() => { triggerCmd('mod_load_named', `${androidModName.trim()}|${androidModNamedUrl.trim()}|${androidModNamedClass.trim()}`); androidModName=''; androidModNamedUrl=''; androidModNamedClass='' }}>Load Named</button>
        </div>
        <div class="toolbar" style="border-top:none;padding-top:0;flex-wrap:wrap;gap:0.4rem">
          <input class="tg-input" type="text" bind:value={androidModExecName} placeholder="module name" style="width:160px;min-width:0" />
          <button class="tbtn" disabled={!selectedSid || !androidModExecName.trim() || lockedByOther}
            on:click={() => { triggerCmd('mod_exec', androidModExecName.trim()); androidModExecName='' }}>Exec</button>
          <input class="tg-input" type="text" bind:value={androidModUnloadName} placeholder="module name" style="width:160px;min-width:0" />
          <button class="tbtn" disabled={!selectedSid || !androidModUnloadName.trim() || lockedByOther}
            on:click={() => { triggerCmd('mod_unload', androidModUnloadName.trim()); androidModUnloadName='' }}>Unload</button>
        </div>
        <div class="toolbar" style="border-top:none;padding-top:0;flex-wrap:wrap;gap:0.4rem">
          <input class="tg-input" type="text" bind:value={androidModInvokeName} placeholder="module" style="width:120px;min-width:0" />
          <input class="tg-input" type="text" bind:value={androidModInvokeMethod} placeholder="method" style="width:120px;min-width:0" />
          <input class="tg-input" type="text" bind:value={androidModInvokeArg} placeholder="arg" style="flex:1;min-width:80px" />
          <button class="tbtn" disabled={!selectedSid || !androidModInvokeName.trim() || !androidModInvokeMethod.trim() || lockedByOther}
            on:click={() => { triggerCmd('mod_invoke', `${androidModInvokeName.trim()}|${androidModInvokeMethod.trim()}|${androidModInvokeArg.trim()}`); androidModInvokeName=''; androidModInvokeMethod=''; androidModInvokeArg='' }}>Invoke</button>
          {#if triggerFeedback['mod_load'] || triggerFeedback['mod_exec'] || triggerFeedback['mod_invoke']}<span class="ok-badge">sent</span>{/if}
        </div>
        <div class="toolbar" style="border-top:none;padding-top:0;flex-wrap:wrap;gap:0.4rem">
          <input class="tg-input" type="text" bind:value={androidModKey} placeholder="base64 decryption key" style="flex:1;max-width:360px" />
          <button class="tbtn" disabled={!selectedSid || !androidModKey.trim() || lockedByOther}
            on:click={() => { triggerCmd('mod_setkey', androidModKey.trim()); androidModKey='' }}>Set Key</button>
          {#if triggerFeedback['mod_setkey']}<span class="ok-badge">sent</span>{/if}
        </div>
        <div style="border-top:1px solid var(--border);margin:0.5rem 0"></div>
        {/if}
        <div class="toolbar">
          <span class="info-txt">Debug logs from modules (camera, audio, location, screenshot, etc.)</span>
          <span class="info-txt ml-auto">{debugFiles.length} log(s)</span>
        </div>
        {#if debugFiles.length === 0}
          <div class="empty-msg padded">No debug logs yet. Trigger a command and check back.</div>
        {:else}
          {#each debugFiles as f}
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
