<script>
  export let groups
  export let revoke
  export let stats
  export let users
</script>



  <!-- Role Capabilities Matrix -->
  <div class="section">
    <h3 class="section-title">ROLE CAPABILITIES</h3>
    <p class="role-matrix-desc">What each role level can do. Roles are hierarchical — higher roles inherit everything below.</p>
    <div class="role-matrix-wrap">
      <table class="role-matrix">
        <thead>
          <tr>
            <th class="rm-cap">CAPABILITY</th>
            <th class="rm-role">support</th>
            <th class="rm-role">operator</th>
            <th class="rm-role">admin</th>
            <th class="rm-role">owner</th>
          </tr>
        </thead>
        <tbody>
          {#each [
            ['View sessions list',           true,  true,  true,  true ],
            ['View builds list',             true,  true,  true,  true ],
            ['View users list',              true,  true,  true,  true ],
            ['View exfil / loot',            true,  true,  true,  true ],
            ['View listeners / gates',       true,  true,  true,  true ],
            ['View audit log',               true,  true,  true,  true ],
            ['View dashboard stats',         true,  true,  true,  true ],
            ['Create users (up to operator)',false, false, true,  true ],
            ['Create users (up to support)', false, true,  true,  true ],
            ['Create users (user only)',     true,  true,  true,  true ],
            ['Create / manage invites',      true,  true,  true,  true ],
            ['Extend / revoke licenses',     true,  true,  true,  true ],
            ['Add user notes',               true,  true,  true,  true ],
            ['Revoke user tokens',           true,  true,  true,  true ],
            ['Suspend / disable users',      true,  true,  true,  true ],
            ['Kill / takeover sessions',     false, true,  true,  true ],
            ['Send bulk commands',           false, true,  true,  true ],
            ['Stop / start listeners',       false, true,  true,  true ],
            ['Manage campaign members',      false, true,  true,  true ],
            ['Force password change',        false, false, true,  true ],
            ['Set user password',            false, false, true,  true ],
            ['Change user roles',            false, false, true,  true ],
            ['Delete users',                 false, false, true,  true ],
            ['Revoke build tokens',          false, false, true,  true ],
            ['Manage IP rules',              false, false, true,  true ],
            ['Manage groups',                false, false, true,  true ],
            ['Password policy settings',     false, false, true,  true ],
            ['Server configuration',         false, false, true,  true ],
            ['Backups (create/download)',     false, false, true,  true ],
            ['Emergency kill all',           false, false, true,  true ],
            ['Impersonate users',            false, false, true,  true ],
            ['Stop server',                  false, false, false, true ],
            ['Restore backup',               false, false, false, true ],
          ] as [cap, s, op, ad, ow]}
            <tr>
              <td class="rm-cap">{cap}</td>
              <td class="rm-cell" class:rm-yes={s} class:rm-no={!s}>{s ? '✓' : '—'}</td>
              <td class="rm-cell" class:rm-yes={op} class:rm-no={!op}>{op ? '✓' : '—'}</td>
              <td class="rm-cell" class:rm-yes={ad} class:rm-no={!ad}>{ad ? '✓' : '—'}</td>
              <td class="rm-cell" class:rm-yes={ow} class:rm-no={!ow}>{ow ? '✓' : '—'}</td>
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
  </div>

<style>  .section { margin-bottom: 2rem; padding-top: 1rem; border-top: 1px solid var(--border); }
  .section-title { font-family: var(--mono); font-size: 0.72rem; font-weight: 700; letter-spacing: 0.12em; color: var(--text-2); margin-bottom: 0.8rem; }
  .activity-header .section-title { margin: 0; }
  .role-matrix-desc { font-size: 0.8rem; color: var(--text-3); margin: 0 0 0.75rem; }
  .role-matrix-wrap { overflow-x: auto; }
  .role-matrix { width: 100%; border-collapse: collapse; font-size: 0.75rem; }
  .role-matrix thead th { font-family: var(--mono); font-size: 0.6rem; letter-spacing: 0.1em; color: var(--text-3); padding: 6px 10px; border-bottom: 1px solid var(--border); text-align: center; }
  .role-matrix thead th.rm-cap { text-align: left; }
  .role-matrix tbody tr:nth-child(even) { background: rgba(255,255,255,0.02); }
  .role-matrix tbody td { padding: 5px 10px; border-bottom: 1px solid rgba(255,255,255,0.04); }
  .rm-cap { color: var(--text-2); min-width: 200px; }
  .rm-role { min-width: 80px; }
  .rm-cell { text-align: center; font-family: var(--mono); font-size: 0.7rem; }
  .rm-yes { color: var(--green); }
  .rm-no { color: var(--text-3); }
</style>
