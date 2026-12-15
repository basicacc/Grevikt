<script>
  export let CRON_PRESETS
  export let backupCreating
  export let backups
  export let backupsLoading
  export let createBackup
  export let createFullBackup
  export let deleteBackup
  export let downloadBackup
  export let fullBackupCreating
  export let loadBackupRemote
  export let loadBackupRetention
  export let loadBackupSchedule
  export let loadBackups
  export let loading
  export let remB2AppKey
  export let remB2Bucket
  export let remB2Endpoint
  export let remB2KeyId
  export let remPrefix
  export let remS3AccessKey
  export let remS3Bucket
  export let remS3Prefix
  export let remS3Region
  export let remS3SecretKey
  export let remSftpHost
  export let remSftpPass
  export let remSftpPath
  export let remSftpPort
  export let remSftpUser
  export let remoteEnabled
  export let remoteLoading
  export let remoteMsg
  export let remoteTestMsg
  export let remoteTesting
  export let remoteType
  export let restoreBackup
  export let retKeepCount
  export let retLoading
  export let retMaxAgeDays
  export let retMsg
  export let retRunMsg
  export let retRunning
  export let runBackupRetention
  export let saveBackupRemote
  export let saveBackupRetention
  export let saveBackupSchedule
  export let schedCron
  export let schedEnabled
  export let schedLastRun
  export let schedLoading
  export let schedMsg
  export let schedNextRun
  export let schedType
  export let testBackupRemote
  export let uploadBackup
  export let verifyBackup
  export let verifyResults
</script>


  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">BACKUPS ({backups.length})</h3>
      <div style="display:flex;gap:6px">
        <button class="btn-refresh" on:click={loadBackups}>REFRESH</button>
        <button class="btn btn-secondary" on:click={createFullBackup} disabled={fullBackupCreating}>
          {fullBackupCreating ? 'CREATING…' : 'FULL BACKUP'}
        </button>
        <button class="btn btn-accent" on:click={createBackup} disabled={backupCreating}>
          {backupCreating ? 'CREATING…' : 'DB BACKUP'}
        </button>
        <button class="btn btn-accent" on:click={uploadBackup}>UPLOAD</button>
      </div>
    </div>
    {#if backupsLoading}
      <div class="loading">Loading…</div>
    {:else if backups.length === 0}
      <p class="empty-msg">No backups yet</p>
    {:else}
      <div class="table-scroll">
        <table class="log-table">
          <thead><tr>
            <th>FILENAME</th><th>TYPE</th><th>SIZE</th><th>CREATED</th><th></th>
          </tr></thead>
          <tbody>
            {#each backups as b}
              {@const vr = verifyResults[b.filename]}
              <tr>
                <td class="mono">{b.filename}</td>
                <td><span class="status-badge {b.full ? 'badge-warn' : 'badge-ok'}">{b.full ? 'FULL' : 'DB'}</span></td>
                <td>{(b.size / 1024 / 1024).toFixed(2)} MB</td>
                <td>{new Date(b.created_at * 1000).toLocaleString()}</td>
                <td>
                  <div style="display:flex;gap:4px;flex-wrap:wrap;align-items:center">
                    <button class="tbtn" on:click={() => downloadBackup(b.filename)}>DOWNLOAD</button>
                    <button class="tbtn" on:click={() => verifyBackup(b.filename)} disabled={vr?.loading}>
                      {vr?.loading ? '…' : 'VERIFY'}
                    </button>
                    <button class="tbtn tbtn-warn" on:click={() => restoreBackup(b.filename)}>RESTORE</button>
                    <button class="tbtn tbtn-warn" on:click={() => deleteBackup(b.filename)}>DELETE</button>
                  </div>
                  {#if vr && !vr.loading}
                    <div class="backup-verify-result" class:bvr-ok={vr.valid} class:bvr-err={!vr.valid}>
                      {vr.valid ? '✓' : '✗'} {vr.msg}
                    </div>
                  {/if}
                </td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    {/if}
  </div>

  <!-- SCHEDULED BACKUPS -->
  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">SCHEDULED BACKUPS</h3>
      <button class="tbtn" on:click={loadBackupSchedule} disabled={schedLoading}>REFRESH</button>
    </div>

    {#if schedLoading && !schedNextRun && !schedLastRun}
      <p class="empty-msg">Loading…</p>
    {:else}
      <!-- status row -->
      <div class="sched-status-row">
        <div class="sched-stat">
          <span class="sched-stat-label">STATUS</span>
          <span class="sched-stat-val">
            {#if schedEnabled}
              <span class="at-chip at-chip-ok">ENABLED</span>
            {:else}
              <span class="at-chip at-chip-off">DISABLED</span>
            {/if}
          </span>
        </div>
        <div class="sched-stat">
          <span class="sched-stat-label">LAST RUN</span>
          <span class="sched-stat-val">{schedLastRun ? new Date(schedLastRun * 1000).toLocaleString() : '—'}</span>
        </div>
        <div class="sched-stat">
          <span class="sched-stat-label">NEXT RUN</span>
          <span class="sched-stat-val">{schedNextRun ? new Date(schedNextRun * 1000).toLocaleString() : (schedEnabled ? 'Computing…' : '—')}</span>
        </div>
      </div>

      <!-- config form -->
      <div class="sched-form">
        <label class="sched-toggle">
          <input type="checkbox" bind:checked={schedEnabled} />
          <span>Enabled</span>
        </label>
        <select class="filter-select" bind:value={schedType}>
          <option value="db">DB only</option>
          <option value="full">Full (DB + files)</option>
        </select>
        <input class="filter-input sched-cron-input" bind:value={schedCron} placeholder="cron expression" style="font-family:var(--mono);width:140px" />
        {#each CRON_PRESETS as p}
          <button class="tbtn" class:tbtn-accent={schedCron === p.cron} on:click={() => schedCron = p.cron}>{p.label}</button>
        {/each}
        <button class="tbtn tbtn-accent" on:click={saveBackupSchedule}>SAVE</button>
      </div>
      <p class="sched-hint">Cron format: minute hour day month weekday (UTC). Presets fill the field — edit freely.</p>
      {#if schedMsg}
        <p class="empty-msg" style="color:{schedMsg === 'Saved' ? 'var(--green)' : 'var(--red)'};margin-top:4px">{schedMsg}</p>
      {/if}
    {/if}
  </div>

  <!-- RETENTION POLICY -->
  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">RETENTION POLICY</h3>
      <button class="tbtn" on:click={loadBackupRetention} disabled={retLoading}>REFRESH</button>
    </div>

    {#if retLoading && !retKeepCount}
      <p class="empty-msg">Loading…</p>
    {:else}
      <div class="ret-form">
        <label class="ret-label">Keep last</label>
        <input class="filter-input ret-input" type="number" min="1" bind:value={retKeepCount} />
        <label class="ret-label">backups</label>
        <span class="ret-sep">·</span>
        <label class="ret-label">Delete older than</label>
        <input class="filter-input ret-input" type="number" min="0" bind:value={retMaxAgeDays} />
        <label class="ret-label">days <span class="ret-hint">(0 = no age limit)</span></label>
        <button class="tbtn tbtn-accent" on:click={saveBackupRetention}>SAVE</button>
        <button class="tbtn" on:click={runBackupRetention} disabled={retRunning}>
          {retRunning ? 'RUNNING…' : 'RUN NOW'}
        </button>
      </div>
      {#if retMsg}
        <p class="empty-msg" style="color:{retMsg === 'Saved' ? 'var(--green)' : 'var(--red)'};margin-top:4px">{retMsg}</p>
      {/if}
      {#if retRunMsg}
        <p class="empty-msg" style="color:var(--green);margin-top:4px">{retRunMsg}</p>
      {/if}
    {/if}
  </div>

  <!-- REMOTE DESTINATION -->
  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">REMOTE DESTINATION</h3>
      <button class="tbtn" on:click={loadBackupRemote} disabled={remoteLoading}>REFRESH</button>
    </div>
    <p class="sched-hint" style="margin-bottom:10px">Backups are pushed to the remote destination automatically after creation. Credentials are stored server-side and not returned after saving.</p>

    <div class="rem-row">
      <label class="ret-label">Type</label>
      <select class="filter-select" bind:value={remoteType}>
        <option value="none">Local only</option>
        <option value="s3">S3</option>
        <option value="b2">Backblaze B2</option>
        <option value="sftp">SFTP</option>
      </select>
      {#if remoteType !== 'none'}
        <label class="sched-toggle" style="margin-left:8px">
          <input type="checkbox" bind:checked={remoteEnabled} />
          <span>Enabled</span>
        </label>
      {/if}
    </div>

    {#if remoteType === 's3'}
      <div class="rem-fields">
        <div class="rem-field"><label>Bucket</label><input class="filter-input" bind:value={remS3Bucket} placeholder="my-bucket" /></div>
        <div class="rem-field"><label>Region</label><input class="filter-input" bind:value={remS3Region} placeholder="us-east-1" style="width:110px" /></div>
        <div class="rem-field"><label>Prefix</label><input class="filter-input" bind:value={remS3Prefix} placeholder="backups/" style="width:110px" /></div>
        <div class="rem-field"><label>Access Key ID</label><input class="filter-input" bind:value={remS3AccessKey} placeholder="AKIA…" style="width:180px" /></div>
        <div class="rem-field"><label>Secret Key</label><input class="filter-input" type="password" bind:value={remS3SecretKey} placeholder={remS3SecretKey === '***' ? '(configured)' : 'secret…'} style="width:180px" /></div>
      </div>
    {:else if remoteType === 'b2'}
      <div class="rem-fields">
        <div class="rem-field"><label>Bucket</label><input class="filter-input" bind:value={remB2Bucket} placeholder="my-bucket" /></div>
        <div class="rem-field"><label>Endpoint</label><input class="filter-input" bind:value={remB2Endpoint} placeholder="https://s3.us-west-004.backblazeb2.com" style="width:300px" /></div>
        <div class="rem-field"><label>Prefix</label><input class="filter-input" bind:value={remPrefix} placeholder="backups/" style="width:110px" /></div>
        <div class="rem-field"><label>Key ID</label><input class="filter-input" bind:value={remB2KeyId} placeholder="key ID…" style="width:180px" /></div>
        <div class="rem-field"><label>App Key</label><input class="filter-input" type="password" bind:value={remB2AppKey} placeholder={remB2AppKey === '***' ? '(configured)' : 'app key…'} style="width:180px" /></div>
      </div>
    {:else if remoteType === 'sftp'}
      <div class="rem-fields">
        <div class="rem-field"><label>Host</label><input class="filter-input" bind:value={remSftpHost} placeholder="backup.example.com" style="width:200px" /></div>
        <div class="rem-field"><label>Port</label><input class="filter-input" type="number" bind:value={remSftpPort} style="width:70px" /></div>
        <div class="rem-field"><label>Username</label><input class="filter-input" bind:value={remSftpUser} placeholder="backupuser" /></div>
        <div class="rem-field"><label>Password</label><input class="filter-input" type="password" bind:value={remSftpPass} placeholder={remSftpPass === '***' ? '(configured)' : 'password…'} /></div>
        <div class="rem-field"><label>Remote path</label><input class="filter-input" bind:value={remSftpPath} placeholder="/backups" style="width:160px" /></div>
      </div>
    {/if}

    {#if remoteType !== 'none'}
      <div class="rem-actions">
        <button class="tbtn tbtn-accent" on:click={saveBackupRemote}>SAVE</button>
        <button class="tbtn" on:click={testBackupRemote} disabled={remoteTesting}>
          {remoteTesting ? 'TESTING…' : 'TEST CONNECTION'}
        </button>
      </div>
      {#if remoteMsg}
        <p class="empty-msg" style="color:{remoteMsg === 'Saved' ? 'var(--green)' : 'var(--red)'};margin-top:6px">{remoteMsg}</p>
      {/if}
      {#if remoteTestMsg}
        <p class="empty-msg" style="color:{remoteTestMsg.startsWith('✓') ? 'var(--green)' : 'var(--red)'};margin-top:4px;font-family:var(--mono)">{remoteTestMsg}</p>
      {/if}
    {/if}
  </div>

<style>  .section { margin-bottom: 2rem; padding-top: 1rem; border-top: 1px solid var(--border); }
  .section-title { font-family: var(--mono); font-size: 0.72rem; font-weight: 700; letter-spacing: 0.12em; color: var(--text-2); margin-bottom: 0.8rem; }
  .actions-cell .tbtn { margin-right: 0.3rem; }
  .tbtn-warn { color: var(--amber); border-color: rgba(160, 120, 48, 0.3); }
  .tbtn-warn:hover { color: var(--amber); border-color: rgba(160, 120, 48, 0.6); background: rgba(160, 120, 48, 0.08); }
  .mono { font-variant-numeric: tabular-nums; }
  .lh-suspicious .mono { color: #f0a000; font-weight: 600; }
  .empty-msg { font-family: var(--mono); font-size: 0.7rem; color: var(--text-3); }
  .activity-header { display: flex; align-items: center; gap: 12px; margin-bottom: 8px; flex-wrap: wrap; }
  .activity-header .section-title { margin: 0; }
  .status-badge { padding: 1px 6px; border-radius: 3px; font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: .04em; }
  .status-badge.suspended { background: rgba(239,68,68,0.12); color: #ef4444; }
  .tbtn-warn { border-color: #fbbf24; color: #fbbf24; }
  .tbtn-warn:hover { background: rgba(251,191,36,0.1); }
  .ar-disabled .tbtn { opacity: 1; }
  .filter-select, .filter-input { background: var(--bg-2) !important; border: 1px solid var(--border) !important; border-radius: 4px !important; color: var(--text) !important; font-family: var(--mono) !important; font-size: 0.75rem !important; padding: 4px 8px !important; outline: none !important; }
  .filter-select:focus, .filter-input:focus { border-color: var(--accent) !important; }
  .filter-input::placeholder { color: var(--text-3) !important; }
  .filter-select option { background: #0a0e14; color: var(--text); }
  .backup-verify-result { font-size: 0.7rem; font-family: var(--mono); margin-top: 4px; padding: 2px 6px; border-radius: 3px; }
  .bvr-ok { color: #86efac; background: rgba(34,197,94,0.1); }
  .bvr-err { color: #fca5a5; background: rgba(239,68,68,0.1); }
  .sched-status-row { display: flex; gap: 20px; flex-wrap: wrap; margin-bottom: 14px; }
  .sched-stat { display: flex; flex-direction: column; gap: 3px; }
  .sched-stat-label { font-family: var(--mono); font-size: 0.62rem; letter-spacing: 0.08em; color: var(--text-3); }
  .sched-stat-val { font-size: 0.8rem; color: var(--text); }
  .sched-form { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .sched-toggle { display: flex; align-items: center; gap: 6px; font-size: 0.8rem; cursor: pointer; }
  .sched-hint { font-size: 0.68rem; color: var(--text-3); margin: 6px 0 0; }
  .ret-form { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .ret-label { font-family: var(--mono); font-size: 0.72rem; color: var(--text-2); }
  .ret-input { width: 68px !important; text-align: center !important; }
  .ret-sep { color: var(--text-3); }
  .ret-hint { font-size: 0.65rem; color: var(--text-3); }
  .rem-row { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 12px; }
  .rem-fields { display: flex; flex-wrap: wrap; gap: 10px 20px; margin-bottom: 12px; }
  .rem-field { display: flex; flex-direction: column; gap: 4px; }
  .rem-field label { font-family: var(--mono); font-size: 0.62rem; letter-spacing: 0.07em; color: var(--text-3); text-transform: uppercase; }
  .rem-actions { display: flex; gap: 8px; }
  .at-chip { font-family: var(--mono); font-size: 0.62rem; font-weight: 700; letter-spacing: 0.08em; padding: 2px 7px; border-radius: 3px; }
  .at-chip-ok { background: rgba(34,197,94,0.12); color: #86efac; }
  .at-chip-off { background: rgba(255,255,255,0.05); color: var(--text-3); }
  .badge-ok { background: rgba(52,211,153,0.12); color: #34d399; }
  .badge-warn { background: rgba(251,191,36,0.12); color: #fbbf24; }
</style>
