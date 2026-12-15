<script>
  export let disconnectShell
  export let isSelectedOnline
  export let lockedByOther
  export let requestShell
  export let selectedSid
  export let setShell
  export let shellInput
  export let shellKeydown
  export let shellOutput
  export let shellOutputEl
  export let wsShell
</script>

      <div class="shell-wrap">
        {#if !selectedSid}
          <div class="empty-msg padded">Select a session from the sidebar first.</div>
        {:else}
          <div class="shell-head">
            <span class="shell-sid">{selectedSid}</span>
            <button class="tbtn" disabled={lockedByOther || !isSelectedOnline} on:click={requestShell}>CONNECT</button>
            <button class="tbtn audio-stop-btn" disabled={!wsShell} on:click={disconnectShell}>DISCONNECT</button>
            <button class="tbtn" on:click={() => setShell('')}>CLEAR</button>
          </div>
          {#if !isSelectedOnline}
            <div class="offline-msg">Session is offline. Shell unavailable.</div>
          {:else}
          <div class="shell-output" bind:this={shellOutputEl}>
            <pre>{shellOutput || '(waiting for output…)\nClick CONNECT SHELL to request a reverse shell from the implant.'}</pre>
          </div>

            <div class="shell-input-row">
              <span class="shell-prompt">$&nbsp;</span>
              <input class="shell-input-field" type="text" bind:value={shellInput}
                on:keydown={shellKeydown}
                placeholder="command… (Enter=send, Ctrl+C/D)"
                autocomplete="off" spellcheck="false" />
            </div>
          {/if}
        {/if}
      </div>

<style>
  .offline-msg {
    padding: 2rem 1.5rem;
    color: var(--text-3);
    font-family: var(--mono);
    font-size: 0.72rem;
    text-align: center;
  }
  .audio-stop-btn:not(:disabled) {
    border-color: rgba(239, 68, 68, 0.4);
    color: var(--red, #ef4444);
  }
  .audio-stop-btn:hover:not(:disabled) {
    border-color: rgba(239, 68, 68, 0.7) !important;
    color: #ef4444 !important;
    background: rgba(239, 68, 68, 0.08) !important;
  }
  .shell-wrap { flex:1; display:flex; flex-direction:column; overflow:hidden }
  .shell-head {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.4rem 0.75rem;
    border-bottom: 1px solid var(--border);
    background: var(--bg-2);
    flex-shrink: 0;
  }
  .shell-sid { font-family:var(--mono); font-size:0.68rem; color:var(--text-3); flex:1 }
  .shell-output {
    flex: 1;
    overflow-y: auto;
    padding: 0.75rem 1rem;
    background: #0a0a0a;
  }
  .shell-output pre {
    font-family: var(--mono);
    font-size: 0.8rem;
    color: var(--text);
    white-space: pre-wrap;
    word-break: break-all;
    line-height: 1.6;
  }
  .shell-input-row {
    display: flex;
    align-items: center;
    padding: 0.5rem 0.75rem;
    border-top: 1px solid var(--border);
    background: #0e0e0e;
    flex-shrink: 0;
  }
  .shell-prompt {
    font-family: var(--mono);
    color: var(--accent);
    font-size: 0.85rem;
    flex-shrink: 0;
  }
  .shell-input-field { flex: 1; background: transparent; border: none !important; color: var(--text); font-family: var(--mono); font-size: 0.82rem; outline: none; margin-left: 4px; box-shadow: none; width: auto }


  .upload-lbl.disabled { opacity: 0.4; cursor: not-allowed }
</style>
