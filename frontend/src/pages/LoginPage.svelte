<script>
  import { onMount } from 'svelte'
  import { onDestroy } from 'svelte'
  import {
    login, totpVerify, totpSetup, totpEnable, totpRecover,
    savePendingLogin, loadPendingLogin, clearPendingLogin,
  } from '../lib/api.js'
  import { route, authToken, authUser } from '../lib/stores.js'

  export let invite = ''

  let username = ''
  let password = ''
  let confirmPassword = ''
  let error = ''
  let loading = false

  // TOTP state
  let totpStep = null  // null | 'verify' | 'setup' | 'recover'
  let totpPendingToken = ''
  let totpCode = ''
  let totpSecret = ''
  let totpQrPng = ''
  let totpUri = ''
  let totpSetupStep = 'qr'  // 'qr' | 'confirm' | 'backup'
  let totpBackupCodes = []
  let totpSetupLoading = false
  let totpCountdown = 30
  let totpCopied = false
  let totpCopiedSecret = false

  // Recovery (lost / replaced phone) state
  let recoverUser = ''
  let recoverPass = ''
  let recoverCode = ''
  let recoverDone = false
  let recoverLoading = false

  // Invite state
  let inviteInfo = null
  let inviteLoading = false
  let inviteError = ''
  let inviteSuccess = false

  let _codeTimer = null

  onMount(() => {
    if (invite) validateInvite()
    // Resume a 2FA challenge that survived a page refresh.
    const resume = loadPendingLogin()
    if (resume && !invite) {
      totpPendingToken = resume.token
      totpStep = resume.mode === 'setup' ? 'setup' : 'verify'
      if (resume.mode === 'setup') beginTotpSetup()
    }
    _codeTimer = setInterval(() => {
      totpCountdown = 30 - (Math.floor(Date.now() / 1000) % 30)
    }, 250)
    totpCountdown = 30 - (Math.floor(Date.now() / 1000) % 30)
  })

  onDestroy(() => { if (_codeTimer) clearInterval(_codeTimer) })

  function backToLogin() {
    totpStep = null
    totpCode = ''
    totpSecret = ''
    totpQrPng = ''
    totpUri = ''
    totpBackupCodes = []
    error = ''
    clearPendingLogin()
  }

  async function copyText(text) {
    try {
      await navigator.clipboard.writeText(text)
      return true
    } catch {
      return false
    }
  }

  async function validateInvite() {
    inviteLoading = true
    inviteError = ''
    try {
      const r = await fetch(`/api/auth/invite/${invite}`)
      const data = await r.json()
      if (!r.ok) {
        inviteError = data.error || 'Invalid invite'
      } else {
        inviteInfo = data
      }
    } catch {
      inviteError = 'Failed to validate invite'
    }
    inviteLoading = false
  }

  async function handleRedeem() {
    error = ''
    if (password !== confirmPassword) {
      error = 'Passwords do not match'
      return
    }
    loading = true
    try {
      const r = await fetch(`/api/auth/invite/${invite}/redeem`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password }),
      })
      const data = await r.json()
      if (!r.ok) {
        error = data.error || 'Failed to create account'
      } else {
        // Session lives in an HttpOnly cookie set by the server; memory only.
        authToken.set(data.access_token)
        authUser.set(data.user)
        inviteSuccess = true
        setTimeout(() => {
          window.location.hash = '#/dashboard'
          window.location.reload()
        }, 1500)
      }
    } catch {
      error = 'Network error'
    }
    loading = false
  }

  async function handleLogin() {
    error = ''
    loading = true
    const attemptUser = username.trim()
    try {
      const data = await login(attemptUser, password)
      if (data.requires_totp) {
        totpPendingToken = data.totp_pending_token
        savePendingLogin(totpPendingToken, 'verify')
        totpStep = 'verify'
        totpCode = ''
        recoverUser = attemptUser
        recoverPass = password
        loading = false
        return
      }
      if (data.requires_totp_setup) {
        totpPendingToken = data.totp_pending_token
        savePendingLogin(totpPendingToken, 'setup')
        totpStep = 'setup'
        totpSetupStep = 'qr'
        loading = false
        await beginTotpSetup()
        return
      }
      clearPendingLogin()
      route.set('#/dashboard')
      window.location.hash = '#/dashboard'
    } catch (e) {
      error = e.error || e.detail || 'Login failed'
    }
    loading = false
  }

  async function beginTotpSetup() {
    totpSetupLoading = true
    error = ''
    try {
      const data = await totpSetup(totpPendingToken)
      totpSecret = data.secret
      totpQrPng = data.qr_png
      totpUri = data.uri || ''
      totpSetupStep = 'qr'
    } catch (e) {
      error = e.error || 'Setup failed'
      if (e.code === 'totp_session_expired') backToLogin()
    }
    totpSetupLoading = false
  }

  async function confirmTotpSetup() {
    if (!totpCode.trim()) return
    totpSetupLoading = true; error = ''
    try {
      const data = await totpEnable(totpPendingToken, totpCode.trim())
      totpBackupCodes = data.backup_codes || []
      totpSetupStep = 'backup'
    } catch (e) {
      error = e.error || 'Invalid code'
      if (e.code === 'totp_session_expired') backToLogin()
    }
    totpSetupLoading = false
  }

  function finishSetup() {
    clearPendingLogin()
    route.set('#/dashboard')
    window.location.hash = '#/dashboard'
    window.location.reload()
  }

  async function handleRecover() {
    if (!recoverUser.trim() || !recoverPass || !recoverCode.trim()) return
    recoverLoading = true; error = ''
    try {
      await totpRecover(recoverUser.trim(), recoverPass, recoverCode.trim())
      recoverDone = true
      totpStep = null
      clearPendingLogin()
      username = recoverUser.trim()
      password = ''
    } catch (e) {
      error = e.error || 'Recovery failed'
    }
    recoverLoading = false
  }

  // Forgot password
  let forgotMode = false
  let forgotEmail = ''
  let forgotLoading = false
  let forgotDone = false
  let forgotError = ''

  async function handleForgotPassword() {
    if (!forgotEmail.trim()) return
    forgotLoading = true; forgotError = ''
    try {
      await fetch('/api/auth/password-reset/request', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: forgotEmail.trim() }),
      })
      forgotDone = true
    } catch {
      forgotError = 'Network error'
    }
    forgotLoading = false
  }

  async function submitTotpVerify() {
    if (!totpCode.trim()) return
    loading = true; error = ''
    try {
      await totpVerify(totpPendingToken, totpCode.trim())
      route.set('#/dashboard')
      window.location.hash = '#/dashboard'
    } catch (e) {
      error = e.error || 'Invalid code'
      totpCode = ''
      if (e.code === 'totp_session_expired') backToLogin()
    }
    loading = false
  }
</script>

<div class="auth-page">
  <div class="auth-inner">
    <div class="auth-brand">
      <span class="brand-name">GREVIKT</span>
      <span class="brand-tag">the unjust satisfies itself — we just return the grievance.</span>
    </div>

    <hr class="brand-rule" />

    {#if invite}
      {#if inviteLoading}
        <p class="invite-status">Validating invite...</p>
      {:else if inviteError}
        <div class="invite-error">{inviteError}</div>
        <button class="auth-link" on:click={() => { window.location.hash = '#/login' }}>Back to login</button>
      {:else if inviteSuccess}
        <div class="invite-ok">Account created. Redirecting...</div>
      {:else if inviteInfo}
        <p class="invite-msg">You've been invited. Choose a username and password.</p>
        <div class="invite-meta">
          <span class="invite-badge">{inviteInfo.tier.toUpperCase()}</span>
          {#if inviteInfo.role !== 'user'}
            <span class="invite-badge invite-role">{inviteInfo.role.toUpperCase()}</span>
          {/if}
        </div>
        <form class="auth-form" on:submit|preventDefault={handleRedeem}>
          <div class="field">
            <label for="inv-user">Username</label>
            <input id="inv-user" type="text" bind:value={username} autocomplete="username" />
          </div>
          <div class="field">
            <label for="inv-pass">Password</label>
            <input id="inv-pass" type="password" bind:value={password} autocomplete="new-password" />
          </div>
          <div class="field">
            <label for="inv-pass2">Confirm Password</label>
            <input id="inv-pass2" type="password" bind:value={confirmPassword} autocomplete="new-password" />
          </div>
          <button class="auth-btn" type="submit" disabled={loading || !username || !password || !confirmPassword}>
            {loading ? 'Creating account...' : 'Create Account'}
          </button>
          {#if error}
            <div class="auth-error">{error}</div>
          {/if}
        </form>
      {/if}
    {:else if totpStep === 'verify'}
      <div class="totp-step">
        <p class="totp-label">Two-factor authentication required</p>
        <p class="totp-sub">Enter the 6-digit code from your authenticator app, or one of your backup codes.</p>
        <form class="auth-form" on:submit|preventDefault={submitTotpVerify}>
          <div class="field">
            <label for="totp-code">Code <span class="totp-timer">{totpCountdown}s</span></label>
            <input id="totp-code" type="text" bind:value={totpCode}
              placeholder="123456 or XXXX-XXXX-XXXX-XXXX"
              inputmode="numeric"
              autocomplete="one-time-code" spellcheck="false" autofocus />
          </div>
          <button class="auth-btn" type="submit" disabled={loading || !totpCode.trim()}>
            {loading ? 'Verifying...' : 'Verify'}
          </button>
          {#if error}<div class="auth-error">{error}</div>{/if}
          <button class="auth-link" type="button" on:click={backToLogin}>← Back to login</button>
          <button class="auth-link auth-link-muted" type="button"
            on:click={() => { error = ''; totpCode = ''; totpStep = 'recover' }}>
            Lost your authenticator? Use a backup code
          </button>
        </form>
      </div>

    {:else if totpStep === 'setup'}
      <div class="totp-step">
        {#if totpSetupStep === 'qr'}
          <p class="totp-label">Set up two-factor authentication</p>
          <p class="totp-sub">2FA is required for your account. Open your authenticator app (Google Authenticator, Microsoft Authenticator, Authy, Aegis, 1Password…) and add this account by QR code or by the setup key below.</p>
          {#if totpSetupLoading}
            <p class="totp-loading">Generating QR code…</p>
          {:else if totpQrPng}
            <div class="qr-wrap">
              <img class="qr-img" src="data:image/png;base64,{totpQrPng}" alt="2FA QR code" />
            </div>
            <p class="totp-manual-label">Or add manually — account <strong>Grevikt</strong>, key:</p>
            <code class="totp-secret">{totpSecret}</code>
            <div class="totp-action-row">
              <button class="auth-link" type="button" on:click={async () => { totpCopiedSecret = await copyText(totpSecret) }}>
                {totpCopiedSecret ? '✓ key copied' : 'Copy key'}
              </button>
              <button class="auth-link" type="button" on:click={async () => { totpCopied = await copyText(totpUri) }}>
                {totpCopied ? '✓ link copied' : 'Copy otpauth:// link'}
              </button>
            </div>
            <p class="totp-hint">Type: time-based · 6 digits · 30 seconds · SHA1</p>
            <button class="auth-btn" style="margin-top:0.5rem" on:click={() => { totpSetupStep = 'confirm'; totpCode = ''; error = '' }}>
              I've added it — enter code →
            </button>
            <button class="auth-link auth-link-muted" type="button" on:click={backToLogin}>Cancel</button>
          {:else}
            <p class="totp-loading">Preparing…</p>
          {/if}
          {#if error}<div class="auth-error">{error}</div>{/if}

        {:else if totpSetupStep === 'confirm'}
          <p class="totp-label">Confirm your authenticator</p>
          <p class="totp-sub">Enter the 6-digit code your app is showing now. Codes change every 30 seconds — use the newest one.</p>
          <form class="auth-form" on:submit|preventDefault={confirmTotpSetup}>
            <div class="field">
              <label for="totp-confirm">Code <span class="totp-timer">{totpCountdown}s</span></label>
              <input id="totp-confirm" type="text" bind:value={totpCode}
                placeholder="123456" maxlength="6" inputmode="numeric"
                autocomplete="one-time-code" spellcheck="false" autofocus />
            </div>
            <button class="auth-btn" type="submit" disabled={totpSetupLoading || !totpCode.trim()}>
              {totpSetupLoading ? 'Confirming...' : 'Confirm & Enable'}
            </button>
            {#if error}<div class="auth-error">{error}</div>{/if}
            <button class="auth-link" type="button" on:click={() => { totpSetupStep = 'qr'; error = '' }}>← Back to QR</button>
          </form>

        {:else if totpSetupStep === 'backup'}
          <p class="totp-label">2FA is on — save your backup codes</p>
          <p class="totp-sub">Each code works once if you lose your phone. <strong>Store them now — they are not shown again.</strong> Recovery codes are also the only way back in if you replace your device.</p>
          <div class="backup-codes-box">
            {#each totpBackupCodes as c}
              <code class="backup-code">{c}</code>
            {/each}
          </div>
          <button class="auth-link" type="button" on:click={async () => { totpCopied = await copyText(totpBackupCodes.join('\n')) }}>
            {totpCopied ? '✓ copied' : 'Copy all codes'}
          </button>
          <button class="auth-btn" on:click={finishSetup}>I've saved my codes — Continue</button>
        {/if}
      </div>

    {:else if totpStep === 'recover'}
      <div class="totp-step">
        <p class="totp-label">Recover with a backup code</p>
        <p class="totp-sub">Enter your password and one unused backup code. This removes the current authenticator so you can set up a new phone.</p>
        <form class="auth-form" on:submit|preventDefault={handleRecover}>
          <div class="field">
            <label for="rec-user">Username</label>
            <input id="rec-user" type="text" bind:value={recoverUser} autocomplete="username" />
          </div>
          <div class="field">
            <label for="rec-pass">Password</label>
            <input id="rec-pass" type="password" bind:value={recoverPass} autocomplete="current-password" />
          </div>
          <div class="field">
            <label for="rec-code">Backup code</label>
            <input id="rec-code" type="text" bind:value={recoverCode} placeholder="XXXX-XXXX-XXXX-XXXX"
              spellcheck="false" autocomplete="off" />
          </div>
          <button class="auth-btn" type="submit" disabled={recoverLoading || !recoverUser || !recoverPass || !recoverCode.trim()}>
            {recoverLoading ? 'Recovering...' : 'Reset authenticator'}
          </button>
          {#if error}<div class="auth-error">{error}</div>{/if}
          <button class="auth-link" type="button" on:click={() => { error = ''; totpStep = 'verify' }}>← Back</button>
        </form>
      </div>

    {:else if forgotMode}
      {#if forgotDone}
        <div class="invite-ok">Check your inbox — if that email is registered a reset link was sent.</div>
        <button class="auth-link" on:click={() => { forgotMode = false; forgotDone = false; forgotEmail = '' }}>← Back to login</button>
      {:else}
        <p class="totp-label">Reset your password</p>
        <p class="totp-sub">Enter the email address on your account and we'll send a reset link.</p>
        <form class="auth-form" on:submit|preventDefault={handleForgotPassword}>
          <div class="field">
            <label for="fp-email">Email address</label>
            <input id="fp-email" type="email" bind:value={forgotEmail} autocomplete="email" autofocus />
          </div>
          <button class="auth-btn" type="submit" disabled={forgotLoading || !forgotEmail.trim()}>
            {forgotLoading ? 'Sending...' : 'Send reset link'}
          </button>
          {#if forgotError}<div class="auth-error">{forgotError}</div>{/if}
        </form>
        <button class="auth-link" on:click={() => { forgotMode = false; forgotError = '' }}>← Back to login</button>
      {/if}
    {:else}
      <form class="auth-form" on:submit|preventDefault={handleLogin}>
        <div class="field">
          <label for="login-user">Username</label>
          <input id="login-user" type="text" bind:value={username} autocomplete="username" />
        </div>
        <div class="field">
          <label for="login-pass">Password</label>
          <input id="login-pass" type="password" bind:value={password} autocomplete="current-password" />
        </div>

        <button class="auth-btn" type="submit" disabled={loading || !username || !password}>
          {loading ? 'Signing in...' : 'Sign in'}
        </button>

        {#if recoverDone}
          <div class="invite-ok">Authenticator reset. Sign in to set it up again.</div>
        {/if}
        {#if error}
          <div class="auth-error">{error}</div>
        {/if}
      </form>
      <button class="auth-link" style="margin-top:12px" on:click={() => { forgotMode = true; forgotDone = false; forgotEmail = ''; error = '' }}>
        Forgot password?
      </button>
    {/if}
  </div>
</div>

<style>
  .auth-page {
    display: flex;
    align-items: center;
    justify-content: center;
    height: 100vh;
    background: #0a0a0a;
  }
  .auth-inner {
    width: 100%;
    max-width: 320px;
  }
  .auth-brand {
    text-align: center;
  }
  .brand-name {
    display: block;
    font-family: var(--mono);
    font-size: 1.6rem;
    font-weight: 700;
    letter-spacing: 0.25em;
    color: #e5e5e5;
  }
  .brand-tag {
    display: block;
    font-size: 0.65rem;
    color: #484848;
    margin-top: 0.5rem;
    font-style: italic;
  }
  .brand-rule {
    border: none;
    border-top: 1px solid #282828;
    margin: 1.5rem 0;
  }
  .auth-form {
    display: flex;
    flex-direction: column;
    gap: 1rem;
  }
  .field label {
    display: block;
    font-family: 'Courier New', Courier, monospace;
    font-size: 11px;
    letter-spacing: 0.08em;
    color: #484848;
    margin-bottom: 0.3rem;
    text-transform: uppercase;
  }
  .field input {
    width: 100%;
    height: 36px;
    background: #0d0d0d;
    border: 1px solid #282828;
    border-radius: 2px;
    color: #e5e5e5;
    padding: 0 0.75rem;
    font-size: 13px;
    font-family: 'Courier New', Courier, monospace;
    box-sizing: border-box;
    outline: none;
    transition: border-color 0.15s;
  }
  .field input:focus {
    border-color: #a82020;
  }
  .auth-btn {
    width: 100%;
    height: 40px;
    font-family: 'Courier New', Courier, monospace;
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    background: #a82020;
    border: none;
    color: #e5e5e5;
    cursor: pointer;
    border-radius: 2px;
    transition: background 0.15s;
    margin-top: 0.5rem;
  }
  .auth-btn:hover:not(:disabled) {
    background: #c02828;
  }
  .auth-btn:disabled {
    opacity: 0.4;
    cursor: not-allowed;
  }
  .auth-error {
    font-size: 13px;
    color: #ef4444;
  }
  .invite-status {
    font-family: var(--mono);
    font-size: 12px;
    color: #888;
    text-align: center;
  }
  .invite-error {
    font-family: var(--mono);
    font-size: 13px;
    color: #ef4444;
    text-align: center;
    margin-bottom: 1rem;
  }
  .invite-ok {
    font-family: var(--mono);
    font-size: 13px;
    color: #4ade80;
    text-align: center;
  }
  .invite-msg {
    font-size: 13px;
    color: #888;
    text-align: center;
    margin-bottom: 0.8rem;
  }
  .invite-meta {
    display: flex;
    gap: 8px;
    justify-content: center;
    margin-bottom: 1rem;
  }
  .invite-badge {
    font-family: var(--mono);
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.1em;
    padding: 3px 10px;
    border: 1px solid rgba(74,222,128,0.3);
    color: #4ade80;
    border-radius: 3px;
  }
  .invite-role {
    border-color: rgba(251,191,36,0.3);
    color: #fbbf24;
  }
  .auth-link {
    display: block;
    text-align: center;
    font-family: var(--mono);
    font-size: 12px;
    color: #888;
    background: none;
    border: none;
    cursor: pointer;
    text-decoration: underline;
  }
  .auth-link:hover { color: #e5e5e5; }
  .field-opt {
    color: #484848;
    font-size: 10px;
    font-style: italic;
  }
  .totp-step { display: flex; flex-direction: column; gap: 0.75rem }
  .totp-label {
    font-family: -apple-system, 'Segoe UI', system-ui, sans-serif;
    font-size: 14px;
    font-weight: 600;
    color: #e5e5e5;
    margin: 0;
    text-align: center;
  }
  .totp-sub {
    font-size: 12px;
    color: #888;
    margin: 0;
    text-align: center;
    line-height: 1.5;
  }
  .totp-loading { font-size: 12px; color: #555; text-align: center; margin: 0 }
  .totp-manual-label { font-size: 11px; color: #666; margin: 0; text-align: center }
  .totp-secret {
    display: block;
    font-family: var(--mono);
    font-size: 11px;
    color: #a0a0a0;
    background: #141414;
    border: 1px solid #282828;
    border-radius: 4px;
    padding: 0.5rem 0.75rem;
    text-align: center;
    letter-spacing: 0.1em;
    word-break: break-all;
  }
  .qr-wrap {
    display: flex;
    justify-content: center;
    margin: 0.5rem 0;
  }
  .qr-img {
    width: 180px;
    height: 180px;
    border-radius: 2px;
    border: 2px solid #282828;
  }
  .backup-codes-box {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 6px;
    background: #0d0d0d;
    border: 1px solid #282828;
    border-radius: 2px;
    padding: 0.75rem;
    max-height: 220px;
    overflow-y: auto;
  }
  .backup-code {
    font-family: var(--mono);
    font-size: 9.5px;
    color: #c0c0c0;
    letter-spacing: 0.05em;
    user-select: all;
    cursor: pointer;
    padding: 3px 4px;
    border-radius: 3px;
    background: #141414;
    text-align: center;
  }
  .backup-code:hover { color: #fff; background: #1e1e1e }

  .totp-timer {
    font-family: var(--mono);
    font-size: 10px;
    color: #6b7280;
    font-weight: 400;
    margin-left: 6px;
  }
  .totp-action-row {
    display: flex;
    gap: 14px;
    justify-content: center;
    flex-wrap: wrap;
  }
  .totp-hint {
    font-size: 10px;
    color: #555;
    text-align: center;
    margin: 0;
    font-family: var(--mono);
  }
  .auth-link-muted { font-size: 10px; color: #5a5a5a }
  .auth-link-muted:hover { color: #9a9a9a }
</style>
