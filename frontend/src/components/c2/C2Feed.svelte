<script>
  import { liveEvents } from '../../lib/stores.js'

  export let isSelectedOnline
  export let selectedSid
  import { api, mediaUrl, thumbUrl } from '../../lib/api.js'
  import { lightbox } from '../../lib/stores.js'
  import { fmtTs, formatBytes, tagColor } from '../../lib/utils.js'
</script>

      <div class="feed">
        {#if selectedSid && !isSelectedOnline}
          <div class="empty-msg padded" style="color:var(--text-2);font-family:var(--mono);font-size:0.8rem">
            Session offline — use the tabs above to browse captured data (screenshots, keylog, files, etc.)
          </div>
        {:else if $liveEvents.length === 0}
          <div class="empty-msg padded">Waiting for data…</div>
        {:else}
          {#each $liveEvents as ev}
            <div class="feed-row">
              <span class="feed-ts">{fmtTs(ev.ts)}</span>
              <span class="feed-tag" style="background:{tagColor(ev.tag)}18;color:{tagColor(ev.tag)};border-color:{tagColor(ev.tag)}44">{ev.tag}</span>
              <span class="feed-sess">{ev.session || ''}</span>
              {#if ev.filename}<span class="feed-file">{ev.filename}</span>{/if}
              {#if ev.size}<span class="feed-size">{formatBytes(ev.size)}</span>{/if}
              {#if ['SCREENSHOT','WEBCAM','CLIPBOARD_IMG'].includes(ev.tag) && ev.rel_path}
                <img class="feed-thumb" src={thumbUrl(ev.rel_path, 200)} alt={ev.tag}
                  on:error={(e) => (e.currentTarget.style.display = 'none')}
                  on:click={() => lightbox.set({ src:mediaUrl(`/api/exfil/file/${ev.rel_path}`), name:ev.filename })} />
              {/if}
            </div>
          {/each}
        {/if}
      </div>

<style>
  .feed { flex: 1; overflow-y: auto }
  .feed-row {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 5px 10px;
    border-bottom: 1px solid #1e1e1e;
    flex-wrap: wrap;
    animation: fade-up 0.15s ease;
  }
  .feed-row:hover { background: var(--bg-2) }
  .feed-ts   { font-family:var(--mono); font-size:0.65rem; color:var(--text-3); white-space:nowrap }
  .feed-tag  { font-family:var(--mono); font-size:0.62rem; font-weight:700; padding:2px 6px; border-radius:3px; border:1px solid; white-space:nowrap }
  .feed-sess { font-family:var(--mono); font-size:0.62rem; color:var(--text-3); max-width:120px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap }
  .feed-file { font-family:var(--mono); font-size:0.72rem; color:var(--text-2); flex:1 }
  .feed-size { font-family:var(--mono); font-size:0.62rem; color:var(--text-3); white-space:nowrap }
  .feed-thumb {
    height: 32px;
    width: auto;
    cursor: pointer;
    border-radius: 3px;
    border: 1px solid var(--border);
    transition: transform 0.15s, border-color 0.15s;
  }
  .feed-thumb:hover { transform: scale(1.08); border-color: var(--text-3) }

</style>
