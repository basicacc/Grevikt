<script>
  export let androidDormantUntil
  export let lockedByOther
  export let selectedSid
  export let triggerCmd
  export let triggerFeedback
</script>

      <div class="destruct-wrap">
        {#if !selectedSid}
          <div class="empty-msg padded">Select a session first.</div>
        {:else}
        <div class="destruct-section">
          <div class="section-head">
            <span class="section-title">DORMANT MODE</span>
          </div>
          <p class="destruct-desc">Suspend all C2 activity. The implant goes dark — no beacons, no commands — until a wake trigger fires. Useful to avoid detection during high-scrutiny periods.</p>
          <div class="tg-row" style="gap:0.5rem;flex-wrap:wrap;margin-bottom:0.6rem">
            <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('dormant')}>Go Dormant Now</button>
            <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('dormant_wake')}>Wake Now</button>
            <button class="tbtn" disabled={!selectedSid || lockedByOther} on:click={() => triggerCmd('dormant_status')}>Status</button>
            {#if triggerFeedback['dormant'] || triggerFeedback['dormant_wake']}<span class="ok-badge">sent</span>{/if}
          </div>
          <div class="tg-row" style="gap:0.5rem;align-items:center">
            <span class="tg-label">UNTIL</span>
            <input class="tg-input" type="datetime-local" bind:value={androidDormantUntil} style="flex:1;max-width:260px" />
            <button class="tbtn" disabled={!selectedSid || !androidDormantUntil || lockedByOther}
              on:click={() => { triggerCmd('dormant_until', String(new Date(androidDormantUntil).getTime())); androidDormantUntil='' }}>
              Schedule
            </button>
          </div>
        </div>
        {/if}
      </div>

<style>
  .destruct-wrap {
    padding: 1.2rem;
    overflow-y: auto;
    height: 100%;
  }
  .destruct-section {
    max-width: 560px;
  }
  .destruct-desc {
    font-family: var(--mono);
    font-size: 0.72rem;
    color: var(--text-2);
    line-height: 1.6;
    margin-bottom: 0.4rem;
  }


  .upload-lbl.disabled { opacity: 0.4; cursor: not-allowed }
</style>
