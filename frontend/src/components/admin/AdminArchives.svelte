<script>
  export let adminArchiveUser
  export let adminArchives
  export let adminArchivesLoading
  export let downloadExfilArchive
  export let loadAdminArchives
  export let selectedUserForArchive
  export let users
</script>

  <div class="section panel">
    <div class="activity-header">
      <h3 class="section-title">EXFIL ARCHIVES</h3>
      <button class="btn-refresh" on:click={loadAdminArchives}>REFRESH</button>
    </div>
    {#if adminArchivesLoading}
      <div class="empty-msg">Loading…</div>
    {:else if adminArchives.length === 0}
      <div class="empty-msg">No archives yet. Archives are created automatically when a user's exfil threshold is reached, or triggered manually.</div>
    {:else}
      <table class="data-table archives-table">
        <colgroup>
          <col style="width:140px">
          <col style="width:70px">
          <col style="width:100px">
          <col style="width:180px">
          <col style="width:100px">
          <col style="width:100px">
        </colgroup>
        <thead><tr>
          <th>User</th><th>Files</th><th>Size</th><th>Created</th><th>Expires</th><th>Actions</th>
        </tr></thead>
        <tbody>
          {#each adminArchives as a}
            {@const expired = a.expires_at < Date.now()/1000}
            <tr class:dim={expired}>
              <td class="mono">{a.username || a.user_id.slice(0,8)}</td>
              <td>{a.file_count.toLocaleString()}</td>
              <td>{(a.size_bytes / 1073741824) >= 1 ? (a.size_bytes / 1073741824).toFixed(2) + ' GB' : (a.size_bytes / 1048576).toFixed(1) + ' MB'}</td>
              <td>{new Date(a.created_at * 1000).toLocaleString()}</td>
              <td style="color:{expired ? 'var(--danger,#e55)' : 'var(--text-muted,#888)'}">{expired ? 'Expired' : new Date(a.expires_at * 1000).toLocaleDateString()}</td>
              <td>
                {#if !expired}
                  {#if a.presigned_url?.startsWith('/')}
                    <button class="tbtn tbtn-sm" on:click={() => downloadExfilArchive(a.id)}>↓ Download</button>
                  {:else if a.presigned_url}
                    <a class="tbtn tbtn-sm" href={a.presigned_url} target="_blank" rel="noreferrer">↓ Download</a>
                  {/if}
                {:else}
                  <span style="color:var(--text-muted,#666);font-size:0.75rem">expired</span>
                {/if}
              </td>
            </tr>
          {/each}
        </tbody>
      </table>
    {/if}

    <div class="activity-header" style="margin-top:1.2rem">
      <h3 class="section-title">MANUAL ARCHIVE TRIGGER</h3>
    </div>
    <p class="empty-msg" style="margin-bottom:0.6rem">Manually archive all exfil data for a specific user into a zip file. Download appears in the table above when complete.</p>
    <div style="display:flex;gap:8px;align-items:center">
      <select bind:value={selectedUserForArchive} style="flex:1;max-width:300px;background:var(--surface);border:1px solid var(--border);color:var(--text);padding:4px 8px;border-radius:4px">
        <option value="">— select user —</option>
        {#each users as u}
          <option value={u.id}>{u.username}</option>
        {/each}
      </select>
      <button class="tbtn" disabled={!selectedUserForArchive} on:click={() => adminArchiveUser(selectedUserForArchive)}>
        Archive User Exfil
      </button>
    </div>
  </div>

<style>  .section { margin-bottom: 2rem; padding-top: 1rem; border-top: 1px solid var(--border); }
  .section-title { font-family: var(--mono); font-size: 0.72rem; font-weight: 700; letter-spacing: 0.12em; color: var(--text-2); margin-bottom: 0.8rem; }
  .actions-cell .tbtn { margin-right: 0.3rem; }
  .mono { font-variant-numeric: tabular-nums; }
  .lh-suspicious .mono { color: #f0a000; font-weight: 600; }
  .empty-msg { font-family: var(--mono); font-size: 0.7rem; color: var(--text-3); }
  .activity-header { display: flex; align-items: center; gap: 12px; margin-bottom: 8px; flex-wrap: wrap; }
  .activity-header .section-title { margin: 0; }
  .tbtn-sm { font-size: 9px; padding: 2px 6px; }
  .ar-disabled .tbtn { opacity: 1; }
  .tbtn-sm { font-size: 0.65rem; padding: 3px 7px; }
  .archives-table { width: auto; min-width: 700px; border-collapse: collapse; }
  .archives-table th, .archives-table td { padding: 6px 12px; text-align: left; border-bottom: 1px solid var(--border); white-space: nowrap; }
  .archives-table th { color: var(--text-muted, #888); font-size: 0.7rem; letter-spacing: 0.05em; text-transform: uppercase; }
  .archives-table tr.dim { opacity: 0.45; }
  .expired { color: var(--red); }
</style>
