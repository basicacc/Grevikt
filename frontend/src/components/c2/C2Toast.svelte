<script>
  export let TOAST_AUMIDS
  export let TOAST_SCENARIOS
  export let applyToastScenario
  export let lockedByOther
  export let selectedSid
  export let sendToast
  export let toastAumidKey
  export let toastBody
  export let toastBtnText
  export let toastBtnUrl
  export let toastCustomAumid
  export let toastSending
  export let toastStatus
  export let toastTitle
</script>

      <div class="toast-wrap">
        {#if !selectedSid}
          <div class="empty-msg padded">Select a session from the sidebar first.</div>
        {:else}

        <div class="toast-row">
          <span class="toast-label">SCENARIO</span>
          <div class="toast-scenarios">
            {#each TOAST_SCENARIOS as sc}
            <button class="tbtn" on:click={() => applyToastScenario(sc)}>{sc.label}</button>
            {/each}
          </div>
        </div>

        <div class="toast-row">
          <span class="toast-label">AUMID</span>
          <select class="tg-select" bind:value={toastAumidKey}>
            {#each TOAST_AUMIDS as a}
            <option value={a.value}>{a.label}</option>
            {/each}
          </select>
        </div>
        {#if toastAumidKey === '__custom__'}
        <div class="toast-row">
          <span class="toast-label">CUSTOM AUMID</span>
          <input class="tg-input" bind:value={toastCustomAumid}
            placeholder="e.g. MSEdge or full PackageFamily!App" spellcheck="false" />
        </div>
        {/if}

        <div class="toast-row">
          <span class="toast-label">TITLE</span>
          <input class="tg-input" bind:value={toastTitle} placeholder="Notification title" />
        </div>

        <div class="toast-row toast-row-top">
          <span class="toast-label">BODY</span>
          <textarea class="tg-input toast-body" bind:value={toastBody} rows="3"
            placeholder="Notification body text (optional)" spellcheck="false" />
        </div>

        <div class="toast-row">
          <span class="toast-label">BTN TEXT</span>
          <input class="tg-input" bind:value={toastBtnText} placeholder="e.g. Continue  (leave empty for no button)" />
        </div>
        <div class="toast-row">
          <span class="toast-label">BTN URL</span>
          <input class="tg-input" bind:value={toastBtnUrl} placeholder="https://… or ms-settings:/ etc." spellcheck="false" />
        </div>

        <div class="toast-note">
          Button uses <code>activationType="protocol"</code> — any protocol URL works (https, ms-settings, ms-msedge, etc.).
          Leave both fields empty for a simple notification with no button.
        </div>

        <button class="build-btn" style="margin-top:0.6rem;max-width:280px"
          disabled={toastSending || lockedByOther || !toastTitle.trim() || (!toastAumidKey || toastAumidKey === '__custom__' && !toastCustomAumid.trim())}
          on:click={sendToast}>
          {#if toastSending}SENDING...{:else}SEND TOAST{/if}
        </button>

        {#if toastStatus}
        <div class="toast-status" class:ok={toastStatus.ok} class:err={!toastStatus.ok}>
          {toastStatus.ok ? 'OK:' : 'ERR:'} {toastStatus.msg}
        </div>
        {/if}

        {/if}
      </div>

<style>
  .toast-wrap {
    padding: 1rem;
    display: flex;
    flex-direction: column;
    gap: 0;
    max-width: 560px;
  }
  .toast-row {
    display: flex;
    align-items: center;
    gap: 0.6rem;
    margin-bottom: 0.4rem;
  }
  .toast-row-top { align-items: flex-start }
  .toast-label {
    font-family: var(--mono);
    font-size: 0.62rem;
    font-weight: 700;
    letter-spacing: 0.1em;
    color: var(--text-3);
    text-transform: uppercase;
    width: 88px;
    flex-shrink: 0;
  }
  .toast-scenarios {
    display: flex;
    flex-wrap: wrap;
    gap: 0.3rem;
  }
  .toast-body { resize: vertical !important; line-height: 1.45 !important; }
  .toast-note {
    font-family: var(--mono);
    font-size: 0.65rem;
    color: var(--text-3);
    line-height: 1.5;
    margin-top: 0.2rem;
    margin-bottom: 0.2rem;
  }
  .toast-note code { color: var(--text-2) }
  .toast-status {
    margin-top: 0.5rem;
    padding: 0.35rem 0.7rem;
    border-radius: 5px;
    font-family: var(--mono);
    font-size: 0.75rem;
    animation: fade-up 0.15s ease;
  }
  .toast-status.ok  { background: rgba(61,153,112,0.08);  color: var(--green); border: 1px solid rgba(61,153,112,0.25) }
  .toast-status.err { background: rgba(192,64,64,0.08);   color: var(--red);   border: 1px solid rgba(192,64,64,0.25) }


  .upload-lbl.disabled { opacity: 0.4; cursor: not-allowed }
  .patch-status.ok { color: var(--green) }
  .patch-status.err { color: var(--red) }
</style>
