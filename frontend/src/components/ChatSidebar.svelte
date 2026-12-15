<script>
  import { tick } from 'svelte'
  import { chatOpen, chatUnread, authUser, authToken } from '../lib/stores.js'
  import { apiJson, api } from '../lib/api.js'
  import { get } from 'svelte/store'
  import { fmtTs } from '../lib/utils.js'
  import emojiGroups from 'unicode-emoji-json/data-by-group.json'

  let _chatConfirmModal = null
  function _chatAskConfirm(opts) {
    return new Promise(resolve => { _chatConfirmModal = { ...opts, resolve } })
  }
  function _chatResolveConfirm(val) { if (_chatConfirmModal) { _chatConfirmModal.resolve(val); _chatConfirmModal = null } }

  let rooms = []
  let activeRoom = null
  let messages = []
  let loadingRooms = false
  let loadingMsgs = false
  let hasMore = false
  let msgInput = ''
  let editingId = null
  let editContent = ''
  let attachFiles = []
  let attachPreviews = []
  let msgListEl
  let inputEl
  let emojiPickerFor = null
  let emojiSearch = ''
  let emojiCat = 'smileys_emotion'

  // GIF picker
  let gifPickerOpen = false
  let gifSearch = ''
  let gifResults = []
  let gifLoading = false
  let gifSearchTimer = null
  let gifOffset = 0
  let gifTotal = 0

  const CAT_ICONS = {
    smileys_emotion: '😀', people_body: '👋', animals_nature: '🐶',
    food_drink: '🍔', travel_places: '✈️', activities: '⚽',
    objects: '💡', symbols: '❤️', flags: '🏳️',
  }

  $: emojiFiltered = (() => {
    const q = emojiSearch.trim().toLowerCase()
    const group = emojiGroups.find(g => g.slug === emojiCat)
    const base = (q ? emojiGroups.flatMap(g => g.emojis) : (group ? group.emojis : []))
    if (!q) return base
    return base.filter(e => e.name.includes(q) || e.slug.includes(q))
  })()
  let newRoomMode = null
  let newRoomTarget = ''
  let newRoomName = ''
  let newRoomSubject = ''
  let newRoomMembers = ''
  let newRoomError = ''
  let addMemberInput = ''
  let showMembers = false
  let blockedUsers = new Set()
  let roomActionError = ''
  let msgSearchQ = ''
  let msgSearchOpen = false
  let pinnedMsgs = []
  let showPinned = false

  $: isSupport = ['support','operator','admin','owner'].includes($authUser?.role)
  $: groupedRooms = {
    dm: rooms.filter(r => r.type === 'dm'),
    group: rooms.filter(r => r.type === 'group'),
    support: rooms.filter(r => r.type === 'support'),
  }
  $: totalUnread = rooms.reduce((s, r) => s + (r.unread || 0), 0)
  $: filteredMessages = msgSearchQ.trim()
    ? messages.filter(m => !m.deleted && m.content?.toLowerCase().includes(msgSearchQ.toLowerCase()))
    : messages
  $: { chatUnread.set(totalUnread) }
  $: dmOtherUsername = activeRoom?.type === 'dm' ? (activeRoom.other_username || null) : null
  $: dmIsBlocked = dmOtherUsername ? blockedUsers.has(dmOtherUsername) : false

  async function loadRooms() {
    loadingRooms = true
    try { rooms = await apiJson('/api/chat/rooms') } catch { rooms = [] }
    loadingRooms = false
  }

  async function loadBlocked() {
    try {
      const res = await apiJson('/api/chat/blocked')
      blockedUsers = new Set(res.blocked || [])
    } catch { blockedUsers = new Set() }
  }

  async function toggleBlock() {
    if (!dmOtherUsername) return
    roomActionError = ''
    try {
      if (dmIsBlocked) {
        await apiJson(`/api/chat/block/${encodeURIComponent(dmOtherUsername)}`, { method: 'DELETE' })
        blockedUsers = new Set([...blockedUsers].filter(u => u !== dmOtherUsername))
      } else {
        await apiJson('/api/chat/block', { method: 'POST', body: { username: dmOtherUsername } })
        blockedUsers = new Set([...blockedUsers, dmOtherUsername])
      }
    } catch (e) { roomActionError = e?.message || 'Error' }
  }

  async function deleteRoom() {
    if (!activeRoom) return
    roomActionError = ''
    const label = activeRoom.type === 'dm' ? 'Delete this DM?' : 'Delete this group for everyone?'
    if (!await _chatAskConfirm({ title: 'Delete Room', message: label, danger: true, confirmLabel: 'DELETE' })) return
    try {
      await apiJson(`/api/chat/rooms/${activeRoom.id}`, { method: 'DELETE' })
      rooms = rooms.filter(r => r.id !== activeRoom.id)
      activeRoom = null
      messages = []
    } catch (e) { roomActionError = e?.message || 'Error' }
  }

  async function leaveRoom() {
    if (!activeRoom) return
    roomActionError = ''
    if (!await _chatAskConfirm({ title: 'Leave Group', message: 'Leave this group?', confirmLabel: 'LEAVE' })) return
    try {
      await apiJson(`/api/chat/rooms/${activeRoom.id}/leave`, { method: 'POST' })
      rooms = rooms.filter(r => r.id !== activeRoom.id)
      activeRoom = null
      messages = []
    } catch (e) { roomActionError = e?.message || 'Error' }
  }

  async function loadPinned() {
    if (!activeRoom) return
    try {
      const res = await apiJson(`/api/chat/rooms/${activeRoom.id}/pinned`)
      pinnedMsgs = Array.isArray(res) ? res : []
    } catch { pinnedMsgs = [] }
  }

  async function pinMsg(msg) {
    const alreadyPinned = pinnedMsgs.find(m => m.id === msg.id)
    if (alreadyPinned) {
      try { await apiJson(`/api/chat/messages/${msg.id}/pin`, { method: 'DELETE' }) } catch {}
      pinnedMsgs = pinnedMsgs.filter(m => m.id !== msg.id)
    } else {
      try {
        const res = await apiJson(`/api/chat/messages/${msg.id}/pin`, { method: 'POST' })
        pinnedMsgs = Array.isArray(res) ? res : [...pinnedMsgs, msg]
      } catch { pinnedMsgs = [...pinnedMsgs, msg] }
    }
  }

  async function selectRoom(room) {
    activeRoom = room
    messages = []
    hasMore = false
    loadingMsgs = true
    showMembers = false
    emojiPickerFor = null
    msgSearchQ = ''
    msgSearchOpen = false
    showPinned = false
    pinnedMsgs = []
    try {
      const msgs = await apiJson(`/api/chat/rooms/${room.id}/messages?limit=50`)
      messages = msgs
      hasMore = msgs.length === 50
      rooms = rooms.map(r => r.id === room.id ? {...r, unread: 0} : r)
      await apiJson(`/api/chat/rooms/${room.id}/read`, { method: 'POST' })
    } catch {}
    loadingMsgs = false
    loadPinned()
    await tick()
    scrollBottom()
  }

  function scrollBottom() {
    if (msgListEl) msgListEl.scrollTop = msgListEl.scrollHeight
  }

  async function loadMore() {
    if (!activeRoom || !hasMore || messages.length === 0) return
    const before = messages[0].ts
    try {
      const older = await apiJson(`/api/chat/rooms/${activeRoom.id}/messages?before=${before}&limit=50`)
      hasMore = older.length === 50
      messages = [...older, ...messages]
    } catch {}
  }

  async function sendMessage() {
    if (!activeRoom) return
    const text = msgInput.trim()
    if (!text && attachFiles.length === 0) return
    msgInput = ''
    const fd = new FormData()
    fd.append('content', text)
    for (const f of attachFiles) fd.append('files', f)
    attachFiles = []
    attachPreviews = []
    try {
      const res = await api(`/api/chat/rooms/${activeRoom.id}/messages`, { method: 'POST', body: fd })
      const msg = await res.json()
      messages = [...messages, msg]
      await tick()
      scrollBottom()
    } catch {}
  }

  async function sendGif(gifUrl) {
    if (!activeRoom) return
    gifPickerOpen = false
    const fd = new FormData()
    fd.append('content', '')
    fd.append('gif_url', gifUrl)
    try {
      const res = await api(`/api/chat/rooms/${activeRoom.id}/messages`, { method: 'POST', body: fd })
      const msg = await res.json()
      messages = [...messages, msg]
      await tick()
      scrollBottom()
    } catch {}
  }

  async function loadGifs(reset = false) {
    if (reset) { gifOffset = 0; gifResults = [] }
    gifLoading = true
    try {
      const q = gifSearch.trim()
      const url = q
        ? `/api/chat/gifs/search?q=${encodeURIComponent(q)}&limit=24&offset=${gifOffset}`
        : `/api/chat/gifs/trending?limit=24&offset=${gifOffset}`
      const data = await apiJson(url)
      gifResults = reset ? data.gifs : [...gifResults, ...data.gifs]
      gifTotal = data.total
      gifOffset += data.gifs.length
    } catch {}
    gifLoading = false
  }

  function onGifSearchInput() {
    if (gifSearchTimer) clearTimeout(gifSearchTimer)
    gifSearchTimer = setTimeout(() => loadGifs(true), 400)
  }

  function openGifPicker() {
    gifPickerOpen = !gifPickerOpen
    if (gifPickerOpen && gifResults.length === 0) loadGifs(true)
  }

  async function startEdit(msg) {
    editingId = msg.id
    editContent = msg.content
    await tick()
  }

  async function submitEdit() {
    if (!editContent.trim()) return
    try {
      await apiJson(`/api/chat/messages/${editingId}`, { method: 'PATCH', body: { content: editContent.trim() } })
      messages = messages.map(m => m.id === editingId ? {...m, content: editContent.trim(), edited_at: Date.now()} : m)
    } catch {}
    editingId = null
    editContent = ''
  }

  async function deleteMsg(msg) {
    if (!await _chatAskConfirm({ title: 'Delete Message', message: 'Delete this message?', danger: true })) return
    try {
      await apiJson(`/api/chat/messages/${msg.id}`, { method: 'DELETE' })
      messages = messages.map(m => m.id === msg.id ? {...m, deleted: 1, content: '[deleted]'} : m)
    } catch {}
  }

  async function react(msgId, emoji) {
    emojiPickerFor = null
    emojiSearch = ''
    try {
      const reactions = await apiJson(`/api/chat/messages/${msgId}/react`, { method: 'POST', body: { emoji } })
      messages = messages.map(m => m.id === msgId ? {...m, reactions} : m)
    } catch {}
  }

  function pickFile() {
    const inp = document.createElement('input')
    inp.type = 'file'
    inp.multiple = true
    inp.onchange = () => {
      for (const f of Array.from(inp.files || [])) {
        attachFiles = [...attachFiles, f]
        const isImg = f.type.startsWith('image/')
        const url = isImg ? URL.createObjectURL(f) : null
        attachPreviews = [...attachPreviews, { name: f.name, url, isImg }]
      }
    }
    inp.click()
  }

  function removeAttach(i) {
    attachFiles = attachFiles.filter((_,j) => j !== i)
    attachPreviews = attachPreviews.filter((_,j) => j !== i)
  }

  async function createDm() {
    newRoomError = ''
    if (!newRoomTarget.trim()) return
    try {
      const room = await apiJson('/api/chat/dm', { method: 'POST', body: { username: newRoomTarget.trim() } })
      newRoomMode = null; newRoomTarget = ''
      if (!rooms.find(r => r.id === room.id)) rooms = [room, ...rooms]
      await selectRoom(room)
    } catch (e) { newRoomError = e.error || 'Failed' }
  }

  async function createGroup() {
    newRoomError = ''
    if (!newRoomName.trim()) return
    const members = newRoomMembers.split(',').map(s => s.trim()).filter(Boolean)
    try {
      const room = await apiJson('/api/chat/rooms', { method: 'POST', body: { name: newRoomName.trim(), members } })
      newRoomMode = null; newRoomName = ''; newRoomMembers = ''
      rooms = [room, ...rooms]
      await selectRoom(room)
    } catch (e) { newRoomError = e.error || 'Failed' }
  }

  async function createSupport() {
    newRoomError = ''
    try {
      const room = await apiJson('/api/chat/support', { method: 'POST', body: { subject: newRoomSubject.trim() || undefined } })
      newRoomMode = null; newRoomSubject = ''
      rooms = [room, ...rooms]
      await selectRoom(room)
    } catch (e) { newRoomError = e.error || 'Failed' }
  }

  async function addMember() {
    if (!activeRoom || !addMemberInput.trim()) return
    try {
      await apiJson(`/api/chat/rooms/${activeRoom.id}/members`, { method: 'POST', body: { username: addMemberInput.trim() } })
      addMemberInput = ''
    } catch {}
  }

  function roomLabel(room) {
    if (room.type === 'dm') return room.other_username || room.name || 'DM'
    return room.name || (room.type === 'support' ? 'Support' : 'Unnamed')
  }

  function handleKeydown(e) {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage() }
  }

  function handleEditKeydown(e) {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); submitEdit() }
    if (e.key === 'Escape') { editingId = null }
  }

  function attUrl(attId) {
    const tok = get(authToken)
    return `/api/chat/attachments/${attId}${tok ? `?token=${encodeURIComponent(tok)}` : ''}`
  }

  function isImgMime(mime) {
    return mime && mime.startsWith('image/')
  }

  export function handleChatEvent(ev) {
    const me = $authUser
    const forUsers = ev.for_users
    const targeted = forUsers !== null && forUsers !== undefined
    if (targeted && !forUsers.includes(me?.id)) {
      if (!(ev.room_type === 'support' && isSupport)) return
    }

    if (ev.type === 'chat_message') {
      if (activeRoom?.id === ev.room_id) {
        messages = [...messages, ev.message]
        tick().then(scrollBottom)
        apiJson(`/api/chat/rooms/${ev.room_id}/read`, { method: 'POST' }).catch(() => {})
      } else {
        rooms = rooms.map(r => r.id === ev.room_id ? {...r, unread: (r.unread || 0) + 1} : r)
      }
      if (!rooms.find(r => r.id === ev.room_id)) loadRooms()
    } else if (ev.type === 'chat_edit') {
      if (activeRoom?.id === ev.room_id) {
        messages = messages.map(m => m.id === ev.message_id ? {...m, content: ev.content, edited_at: ev.edited_at || Date.now()} : m)
      }
    } else if (ev.type === 'chat_delete') {
      if (activeRoom?.id === ev.room_id) {
        messages = messages.map(m => m.id === ev.message_id ? {...m, deleted: 1, content: '[deleted]'} : m)
      }
    } else if (ev.type === 'chat_react') {
      if (activeRoom?.id === ev.room_id) {
        messages = messages.map(m => m.id === ev.message_id ? {...m, reactions: ev.reactions} : m)
      }
    } else if (ev.type === 'chat_room_new') {
      if (ev.room && !rooms.find(r => r.id === ev.room.id)) {
        rooms = [ev.room, ...rooms]
      }
    } else if (ev.type === 'chat_room_deleted') {
      rooms = rooms.filter(r => r.id !== ev.room_id)
      if (activeRoom?.id === ev.room_id) { activeRoom = null; messages = [] }
    }
  }

  let _prevOpen = false
  $: if ($chatOpen && !_prevOpen) { loadRooms(); loadBlocked(); _prevOpen = true }
  $: if (!$chatOpen) { _prevOpen = false }
</script>

{#if $chatOpen}
<div class="chat-sidebar">
  <div class="chat-header">
    <span class="chat-title">CHAT</span>
    <div class="chat-header-actions">
      <button class="chat-icon-btn" title="Direct message" on:click={() => { newRoomMode = newRoomMode === 'dm' ? null : 'dm'; newRoomError = '' }}>DM</button>
      <button class="chat-icon-btn" title="New group" on:click={() => { newRoomMode = newRoomMode === 'group' ? null : 'group'; newRoomError = '' }}>GRP</button>
      {#if !(['support', 'operator'].includes($authUser?.role))}
        <button class="chat-icon-btn chat-support-btn" title="Open support ticket" on:click={() => { newRoomMode = newRoomMode === 'support' ? null : 'support'; newRoomError = '' }}>SUP</button>
      {/if}
      <button class="chat-close-btn" on:click={() => chatOpen.set(false)}>×</button>
    </div>
  </div>

  {#if newRoomMode === 'dm'}
  <div class="chat-new-form">
    <input class="chat-new-input" placeholder="Username..." bind:value={newRoomTarget}
      on:keydown={e => e.key === 'Enter' && createDm()} />
    <button class="chat-new-submit" on:click={createDm}>Open</button>
    {#if newRoomError}<span class="chat-new-err">{newRoomError}</span>{/if}
  </div>
  {:else if newRoomMode === 'group'}
  <div class="chat-new-form">
    <input class="chat-new-input" placeholder="Group name..." bind:value={newRoomName} />
    <input class="chat-new-input" placeholder="Members (comma-separated usernames)..." bind:value={newRoomMembers} />
    <button class="chat-new-submit" on:click={createGroup}>Create</button>
    {#if newRoomError}<span class="chat-new-err">{newRoomError}</span>{/if}
  </div>
  {:else if newRoomMode === 'support'}
  <div class="chat-new-form">
    <input class="chat-new-input" placeholder="Subject (optional)..." bind:value={newRoomSubject}
      on:keydown={e => e.key === 'Enter' && createSupport()} />
    <button class="chat-new-submit" on:click={createSupport}>Open Ticket</button>
    {#if newRoomError}<span class="chat-new-err">{newRoomError}</span>{/if}
  </div>
  {/if}

  <div class="chat-body">
    <div class="chat-rooms">
      {#if loadingRooms}
        <p class="chat-dim">Loading…</p>
      {:else}
        {#if groupedRooms.dm.length}
          <div class="room-section-label">DIRECT</div>
          {#each groupedRooms.dm as room (room.id)}
            <button class="room-item" class:room-active={activeRoom?.id === room.id}
              on:click={() => selectRoom(room)}>
              <span class="room-icon">◉</span>
              <span class="room-name">{room.other_username || room.name || 'DM'}</span>
              {#if room.unread > 0}<span class="room-unread">{room.unread}</span>{/if}
            </button>
          {/each}
        {/if}
        {#if groupedRooms.group.length}
          <div class="room-section-label">GROUPS</div>
          {#each groupedRooms.group as room (room.id)}
            <button class="room-item" class:room-active={activeRoom?.id === room.id}
              on:click={() => selectRoom(room)}>
              <span class="room-icon">⬡</span>
              <span class="room-name">{room.name || 'Group'}</span>
              {#if room.unread > 0}<span class="room-unread">{room.unread}</span>{/if}
            </button>
          {/each}
        {/if}
        {#if groupedRooms.support.length}
          <div class="room-section-label">SUPPORT</div>
          {#each groupedRooms.support as room (room.id)}
            <button class="room-item" class:room-active={activeRoom?.id === room.id}
              on:click={() => selectRoom(room)}>
              <span class="room-icon">⊛</span>
              <span class="room-name">{room.name || 'Support'}</span>
              {#if room.unread > 0}<span class="room-unread">{room.unread}</span>{/if}
            </button>
          {/each}
        {/if}
        {#if rooms.length === 0}
          <p class="chat-dim">No conversations.<br>Use DM / GRP / SUP to start one.</p>
        {/if}
      {/if}
    </div>

    <div class="chat-thread">
      {#if !activeRoom}
        <div class="chat-no-room">Select a conversation</div>
      {:else}
        <div class="thread-header">
          <span class="thread-title">{roomLabel(activeRoom)}</span>
          <span class="thread-type-pill thread-type-{activeRoom.type}">{activeRoom.type}</span>
          <button class="chat-icon-btn" class:chat-icon-btn-active={msgSearchOpen}
            title="Search messages" on:click={() => { msgSearchOpen = !msgSearchOpen; if (!msgSearchOpen) msgSearchQ = '' }}>🔍</button>
          <button class="chat-icon-btn" class:chat-icon-btn-active={showPinned}
            title="Pinned messages" on:click={() => showPinned = !showPinned}>
            📌{#if pinnedMsgs.length > 0}<span class="pin-count">{pinnedMsgs.length}</span>{/if}
          </button>
          {#if activeRoom.type === 'group'}
            <button class="chat-icon-btn" title="Members" on:click={() => showMembers = !showMembers}>👥</button>
            {#if activeRoom.created_by === $authUser?.id || isSupport}
              <button class="chat-icon-btn chat-danger-btn" title="Delete group" on:click={deleteRoom}>🗑</button>
            {:else}
              <button class="chat-icon-btn" title="Leave group" on:click={leaveRoom}>↩</button>
            {/if}
          {:else if activeRoom.type === 'dm'}
            <button class="chat-icon-btn" class:chat-blocked-btn={dmIsBlocked}
              title={dmIsBlocked ? 'Unblock user' : 'Block user'} on:click={toggleBlock}>
              {dmIsBlocked ? '🔓' : '🚫'}
            </button>
            <button class="chat-icon-btn chat-danger-btn" title="Delete DM" on:click={deleteRoom}>🗑</button>
          {:else if activeRoom.type === 'support' && isSupport}
            <button class="chat-icon-btn chat-danger-btn" title="Close ticket" on:click={deleteRoom}>🗑</button>
          {/if}
        </div>

        {#if msgSearchOpen}
          <div class="msg-search-bar">
            <span class="msg-search-icon">🔍</span>
            <input class="msg-search-input" placeholder="Search messages…" bind:value={msgSearchQ} autofocus
              on:keydown={e => e.key === 'Escape' && (msgSearchOpen = false, msgSearchQ = '')} />
            {#if msgSearchQ}<span class="msg-search-count">{filteredMessages.length} result{filteredMessages.length !== 1 ? 's' : ''}</span>{/if}
          </div>
        {/if}

        {#if showPinned}
          <div class="pinned-panel">
            <div class="pinned-panel-head">PINNED MESSAGES</div>
            {#if pinnedMsgs.length === 0}
              <p class="chat-dim" style="padding: 8px 10px; margin: 0">No pinned messages.</p>
            {:else}
              {#each pinnedMsgs as pm (pm.id)}
                <div class="pinned-row">
                  <span class="pinned-author">{pm.username}</span>
                  <span class="pinned-content">{pm.content || '[attachment]'}</span>
                  <button class="pinned-unpin" title="Unpin" on:click={() => pinMsg(pm)}>×</button>
                </div>
              {/each}
            {/if}
          </div>
        {/if}
        {#if roomActionError}
          <div class="chat-room-err">{roomActionError}</div>
        {/if}
        {#if dmIsBlocked}
          <div class="chat-blocked-banner">You have blocked this user. Unblock to send messages.</div>
        {/if}

        {#if showMembers && activeRoom.type === 'group'}
          <div class="thread-members">
            <input class="chat-new-input" placeholder="Add member by username..." bind:value={addMemberInput}
              on:keydown={e => e.key === 'Enter' && addMember()} />
          </div>
        {/if}

        <div class="msg-list" bind:this={msgListEl}>
          {#if hasMore}
            <button class="load-more-btn" on:click={loadMore}>Load older messages</button>
          {/if}
          {#if loadingMsgs}
            <p class="chat-dim">Loading…</p>
          {:else if messages.length === 0}
            <p class="chat-dim">No messages yet. Say something.</p>
          {:else if filteredMessages.length === 0 && msgSearchQ}
            <p class="chat-dim">No messages matching "{msgSearchQ}"</p>
          {:else}
            {#each filteredMessages as msg (msg.id)}
              {@const isOwn = msg.user_id === $authUser?.id}
              {@const isDeleted = msg.deleted === 1}
              {@const isPinned = pinnedMsgs.some(p => p.id === msg.id)}
              <div class="msg-row" class:msg-own={isOwn}>
                <div class="msg-meta">
                  <span class="msg-author">{msg.username}</span>
                  <span class="msg-ts">{fmtTs(Math.floor(msg.ts / 1000))}</span>
                  {#if msg.edited_at && !isDeleted}<span class="msg-edited">(edited)</span>{/if}
                </div>
                {#if editingId === msg.id}
                  <div class="msg-edit-wrap">
                    <textarea class="msg-edit-input" bind:value={editContent}
                      on:keydown={handleEditKeydown} rows="2"></textarea>
                    <div class="msg-edit-actions">
                      <button class="chat-icon-btn" on:click={submitEdit}>Save</button>
                      <button class="chat-icon-btn" on:click={() => editingId = null}>Cancel</button>
                    </div>
                  </div>
                {:else}
                  <div class="msg-bubble" class:msg-deleted={isDeleted}>
                    {#if !isDeleted && msg.attachments?.length}
                      <div class="msg-attachments">
                        {#each msg.attachments as att}
                          {#if isImgMime(att.mimetype)}
                            <a href={attUrl(att.id)} target="_blank" rel="noreferrer">
                              <img src={attUrl(att.id)} alt={att.filename} class="msg-img-att" />
                            </a>
                          {:else}
                            <a href={attUrl(att.id)} download={att.filename} class="msg-file-att">
                              📎 {att.filename}
                            </a>
                          {/if}
                        {/each}
                      </div>
                    {/if}
                    {#if !isDeleted && msg.gif_url}
                      <img src={msg.gif_url} alt="GIF" class="msg-gif" loading="lazy" />
                    {/if}
                    {#if msg.content}<p class="msg-text">{msg.content}</p>{/if}
                    {#if !isDeleted}
                      <div class="msg-actions">
                        <button class="msg-action-btn" on:click={() => emojiPickerFor = emojiPickerFor === msg.id ? null : msg.id} title="React">◇</button>
                        <button class="msg-action-btn" class:msg-pin-active={isPinned} on:click={() => pinMsg(msg)} title={isPinned ? 'Unpin' : 'Pin'}>†</button>
                        {#if isOwn}<button class="msg-action-btn" on:click={() => startEdit(msg)} title="Edit">✎</button>{/if}
                        {#if isOwn || isSupport}<button class="msg-action-btn msg-del-btn" on:click={() => deleteMsg(msg)} title="Delete">✕</button>{/if}
                      </div>
                      {#if emojiPickerFor === msg.id}
                        <div class="emoji-picker">
                          <input class="emoji-search" bind:value={emojiSearch} placeholder="search emoji…" on:click|stopPropagation />
                          <div class="emoji-cats">
                            {#each emojiGroups as group}
                              <button class="emoji-cat-btn" class:active={emojiCat === group.slug && !emojiSearch} title={group.name} on:click|stopPropagation={() => { emojiCat = group.slug; emojiSearch = '' }}>{CAT_ICONS[group.slug] ?? '•'}</button>
                            {/each}
                          </div>
                          <div class="emoji-grid">
                            {#each emojiFiltered as e}
                              <button class="emoji-btn" title={e.name} on:click={() => react(msg.id, e.emoji)}>{e.emoji}</button>
                            {/each}
                            {#if emojiFiltered.length === 0}
                              <span class="emoji-empty">no results</span>
                            {/if}
                          </div>
                        </div>
                      {/if}
                    {/if}
                  </div>
                {/if}
                {#if !isDeleted && msg.reactions && Object.keys(msg.reactions).length > 0}
                  <div class="msg-reactions">
                    {#each Object.entries(msg.reactions) as [emoji, userIds]}
                      <button class="reaction-chip"
                        class:reaction-mine={Array.isArray(userIds) && userIds.includes($authUser?.id)}
                        on:click={() => react(msg.id, emoji)}>
                        {emoji} {Array.isArray(userIds) ? userIds.length : userIds}
                      </button>
                    {/each}
                  </div>
                {/if}
              </div>
            {/each}
          {/if}
        </div>

        {#if gifPickerOpen}
          <div class="gif-picker">
            <div class="gif-picker-head">
              <input class="gif-search-input" placeholder="Search GIFs…" bind:value={gifSearch}
                on:input={onGifSearchInput} />
              <button class="gif-close-btn" on:click={() => gifPickerOpen = false}>×</button>
            </div>
            <div class="gif-grid">
              {#if gifLoading && gifResults.length === 0}
                <div class="gif-loading">Loading…</div>
              {:else if gifResults.length === 0}
                <div class="gif-loading">No results.</div>
              {:else}
                {#each gifResults as gif (gif.id)}
                  <button class="gif-cell" on:click={() => sendGif(gif.url)} title={gif.title}>
                    <img src={gif.preview} alt={gif.title} class="gif-thumb" loading="lazy" />
                  </button>
                {/each}
              {/if}
            </div>
            {#if gifResults.length > 0 && gifOffset < gifTotal}
              <button class="gif-load-more" on:click={() => loadGifs(false)}>
                {gifLoading ? 'Loading…' : 'Load more'}
              </button>
            {/if}
            <div class="gif-powered">Powered by GIPHY</div>
          </div>
        {/if}

        {#if attachPreviews.length > 0}
          <div class="attach-preview-row">
            {#each attachPreviews as prev, i}
              <div class="attach-preview-item">
                {#if prev.isImg}
                  <img src={prev.url} alt={prev.name} class="attach-preview-img" />
                {:else}
                  <span class="attach-preview-name">📎 {prev.name}</span>
                {/if}
                <button class="attach-remove" on:click={() => removeAttach(i)}>×</button>
              </div>
            {/each}
          </div>
        {/if}

        <div class="compose-row">
          <button class="compose-attach-btn" on:click={pickFile} title="Attach file">📎</button>
          <button class="compose-gif-btn" class:compose-gif-active={gifPickerOpen} on:click={openGifPicker} title="Send a GIF">GIF</button>
          <textarea class="compose-input" placeholder="Message…" bind:value={msgInput} bind:this={inputEl}
            on:keydown={handleKeydown} rows="1"></textarea>
          <button class="compose-send-btn" on:click={sendMessage}>↑</button>
        </div>
      {/if}
    </div>
  </div>
</div>
{/if}

{#if _chatConfirmModal}
<div class="chat-confirm-overlay" on:click|self={() => _chatResolveConfirm(false)}>
  <div class="chat-confirm-dialog">
    <h4 class="chat-confirm-title">{_chatConfirmModal.title}</h4>
    <p class="chat-confirm-msg">{_chatConfirmModal.message}</p>
    <div class="chat-confirm-actions">
      <button class="chat-confirm-btn" on:click={() => _chatResolveConfirm(false)}>CANCEL</button>
      <button class="chat-confirm-btn" class:chat-confirm-danger={_chatConfirmModal.danger} on:click={() => _chatResolveConfirm(true)}>
        {_chatConfirmModal.confirmLabel || 'CONFIRM'}
      </button>
    </div>
  </div>
</div>
{/if}

<style>
  .chat-confirm-overlay {
    position: fixed; inset: 0; background: rgba(0,0,0,0.6); z-index: 9999;
    display: flex; align-items: center; justify-content: center;
  }
  .chat-confirm-dialog {
    background: var(--bg-2, #161b22); border: 1px solid rgba(255,255,255,0.1);
    border-radius: 6px; padding: 1.25rem 1.5rem; max-width: 360px; width: 90%;
    box-shadow: 0 8px 40px rgba(0,0,0,0.6);
  }
  .chat-confirm-title { font-family: monospace; font-size: 0.85rem; letter-spacing: 0.05em; margin-bottom: 0.5rem; color: #e6edf3; }
  .chat-confirm-msg { font-size: 0.8rem; color: #8b949e; margin-bottom: 1rem; }
  .chat-confirm-actions { display: flex; gap: 8px; justify-content: flex-end; }
  .chat-confirm-btn {
    font-family: monospace; font-size: 0.72rem; letter-spacing: 0.06em;
    padding: 5px 12px; border-radius: 3px; border: 1px solid rgba(255,255,255,0.15);
    background: transparent; color: #e6edf3; cursor: pointer;
  }
  .chat-confirm-btn:hover { background: rgba(255,255,255,0.06); }
  .chat-confirm-danger { border-color: rgba(239,68,68,0.5); color: #f87171; }
  .chat-confirm-danger:hover { background: rgba(239,68,68,0.1); }

  .chat-sidebar {
    position: fixed;
    right: 0; top: 0; bottom: 0;
    width: 640px;
    background: var(--bg-1);
    border-left: 1px solid var(--border);
    display: flex;
    flex-direction: column;
    z-index: 1200;
    font-size: 0.78rem;
  }

  .chat-header {
    display: flex; align-items: center; justify-content: space-between;
    padding: 10px 12px;
    border-bottom: 1px solid var(--border);
    background: var(--bg-2);
    flex-shrink: 0;
  }

  .chat-title { font-weight: 700; letter-spacing: 0.1em; font-size: 0.7rem; color: var(--text-2); font-family: var(--mono) }

  .chat-header-actions { display: flex; gap: 4px; align-items: center }

  .chat-icon-btn {
    background: none; border: 1px solid var(--border); color: var(--text-3);
    padding: 2px 6px; border-radius: 3px; cursor: pointer; font-size: 0.65rem;
    font-family: var(--mono);
  }
  .chat-icon-btn:hover { color: var(--text-1); border-color: var(--text-3) }

  .chat-support-btn { color: #f59e0b; border-color: rgba(245,158,11,0.3) }
  .chat-danger-btn { color: #ef4444; border-color: rgba(239,68,68,0.3) }
  .chat-danger-btn:hover { color: #f87171; border-color: rgba(239,68,68,0.6) }
  .chat-blocked-btn { color: #8b5cf6; border-color: rgba(139,92,246,0.3) }

  .chat-room-err {
    font-size: 0.65rem; color: #ef4444; padding: 3px 10px;
    border-bottom: 1px solid var(--border); background: var(--bg-1);
  }
  .chat-blocked-banner {
    font-size: 0.65rem; color: #8b5cf6; background: rgba(139,92,246,0.08);
    border-bottom: 1px solid rgba(139,92,246,0.2);
    padding: 5px 10px; text-align: center;
  }

  .chat-close-btn {
    background: none; border: none; color: var(--text-3); cursor: pointer;
    font-size: 1.1rem; line-height: 1; padding: 0 4px;
  }
  .chat-close-btn:hover { color: var(--text-1) }

  .chat-new-form {
    padding: 8px 10px;
    background: var(--bg-2);
    border-bottom: 1px solid var(--border);
    display: flex; flex-direction: column; gap: 5px; flex-shrink: 0;
  }

  .chat-new-input {
    background: var(--bg-1); border: 1px solid var(--border); color: var(--text-1);
    padding: 5px 8px; border-radius: 3px; font-size: 0.72rem; width: 100%; box-sizing: border-box;
    font-family: inherit;
  }
  .chat-new-input:focus { outline: none; border-color: var(--accent) }

  .chat-new-submit {
    background: var(--accent); color: #fff; border: none; border-radius: 3px;
    padding: 5px 10px; cursor: pointer; font-size: 0.7rem; align-self: flex-end;
  }
  .chat-new-err { color: #ef4444; font-size: 0.68rem }

  .chat-body { display: flex; flex: 1; overflow: hidden; }

  .chat-rooms {
    width: 160px; flex-shrink: 0;
    border-right: 1px solid var(--border);
    overflow-y: auto; padding: 6px 0;
    background: var(--bg-2);
  }

  .room-section-label {
    font-size: 0.6rem; letter-spacing: 0.1em; color: var(--text-3);
    padding: 8px 10px 3px; font-weight: 700; font-family: var(--mono);
  }

  .room-item {
    display: flex; align-items: center; gap: 5px;
    width: 100%; padding: 6px 10px;
    background: none; border: none; cursor: pointer;
    color: var(--text-2); text-align: left; font-size: 0.72rem;
  }
  .room-item:hover { background: var(--bg-1); color: var(--text-1) }
  .room-active { background: var(--bg-1) !important; color: var(--accent) !important }

  .room-icon { font-size: 0.6rem; flex-shrink: 0; opacity: 0.6 }
  .room-name { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap }
  .room-unread {
    background: var(--accent); color: #fff;
    border-radius: 8px; font-size: 0.6rem; padding: 0 5px; flex-shrink: 0;
  }

  .chat-thread { flex: 1; display: flex; flex-direction: column; overflow: hidden; background: var(--bg-1); }

  .chat-no-room {
    flex: 1; display: flex; align-items: center; justify-content: center;
    color: var(--text-3); font-size: 0.75rem;
  }

  .thread-header {
    display: flex; align-items: center; gap: 6px;
    padding: 7px 10px; border-bottom: 1px solid var(--border);
    background: var(--bg-2); flex-shrink: 0;
  }
  .thread-title { font-weight: 600; color: var(--text-1); flex: 1; font-size: 0.75rem }

  .thread-type-pill {
    font-size: 0.58rem; padding: 1px 5px; border-radius: 3px; text-transform: uppercase;
    letter-spacing: 0.06em; font-weight: 700;
  }
  .thread-type-dm      { background: rgba(99,102,241,0.15); color: #818cf8 }
  .thread-type-group   { background: rgba(16,185,129,0.12); color: #10b981 }
  .thread-type-support { background: rgba(245,158,11,0.12); color: #f59e0b }

  .thread-members {
    padding: 6px 8px; border-bottom: 1px solid var(--border); background: var(--bg-2);
  }

  .msg-list {
    flex: 1; overflow-y: auto; padding: 8px;
    display: flex; flex-direction: column; gap: 6px;
    background: var(--bg-1);
  }

  .chat-dim { color: var(--text-3); font-size: 0.72rem; text-align: center; padding: 20px 10px; margin: 0 }

  .load-more-btn {
    background: none; border: 1px solid var(--border); color: var(--text-3);
    padding: 4px 8px; border-radius: 3px; cursor: pointer; font-size: 0.65rem;
    align-self: center; margin-bottom: 4px;
  }
  .load-more-btn:hover { color: var(--text-1) }

  .msg-row { display: flex; flex-direction: column; gap: 2px; position: relative }

  .msg-meta { display: flex; align-items: baseline; gap: 5px; }
  .msg-author { font-weight: 700; font-size: 0.7rem; color: var(--accent) }
  .msg-ts { font-size: 0.62rem; color: var(--text-3) }
  .msg-edited { font-size: 0.6rem; color: var(--text-3); font-style: italic }

  .msg-bubble {
    position: relative;
    background: var(--bg-2); border: 1px solid var(--border);
    border-radius: 4px; padding: 5px 8px; max-width: 100%;
  }
  .msg-deleted { opacity: 0.4; font-style: italic }
  .msg-text { margin: 0; white-space: pre-wrap; word-break: break-word; line-height: 1.45 }

  .msg-attachments { display: flex; flex-wrap: wrap; gap: 5px; margin-bottom: 4px }
  .msg-img-att { max-width: 100%; max-height: 180px; border-radius: 3px; object-fit: cover; display: block; }
  .msg-file-att {
    display: inline-flex; align-items: center; gap: 4px;
    background: var(--bg-1); border: 1px solid var(--border);
    border-radius: 3px; padding: 3px 7px; color: var(--text-2);
    font-size: 0.68rem; text-decoration: none;
  }
  .msg-file-att:hover { color: var(--accent) }

  .msg-actions {
    display: none; position: absolute; right: 4px; top: -14px;
    background: var(--bg-2); border: 1px solid var(--border);
    border-radius: 4px; padding: 2px; gap: 2px; flex-direction: row;
  }
  .msg-bubble:hover .msg-actions { display: flex }

  .msg-action-btn {
    background: none; border: none; cursor: pointer; color: var(--text-3);
    padding: 2px 4px; font-size: 0.75rem; border-radius: 2px;
  }
  .msg-action-btn:hover { color: var(--text-1); background: var(--bg-1) }
  .msg-del-btn:hover { color: #ef4444 }

  .emoji-picker {
    position: absolute; right: 4px; top: 22px;
    background: var(--bg-2); border: 1px solid var(--border);
    border-radius: 7px; padding: 6px; z-index: 20;
    width: 272px; box-shadow: 0 8px 32px rgba(0,0,0,0.5);
    display: flex; flex-direction: column; gap: 5px;
  }
  .emoji-search {
    width: 100%; box-sizing: border-box;
    background: var(--bg-1); border: 1px solid var(--border);
    border-radius: 4px; color: var(--text); font-family: var(--mono);
    font-size: 0.68rem; padding: 4px 8px; outline: none;
  }
  .emoji-search:focus { border-color: var(--accent); }
  .emoji-cats {
    display: flex; gap: 2px; flex-wrap: nowrap; overflow-x: auto;
    scrollbar-width: none; padding-bottom: 2px;
  }
  .emoji-cats::-webkit-scrollbar { display: none }
  .emoji-cat-btn {
    background: none; border: 1px solid transparent; border-radius: 4px;
    cursor: pointer; font-size: 1rem; padding: 2px 4px; flex-shrink: 0;
    opacity: 0.6; transition: opacity 0.1s, background 0.1s;
  }
  .emoji-cat-btn:hover { opacity: 1; background: var(--bg-1); }
  .emoji-cat-btn.active { opacity: 1; border-color: var(--border); background: var(--bg-1); }
  .emoji-grid {
    display: grid; grid-template-columns: repeat(8, 1fr);
    gap: 1px; max-height: 200px; overflow-y: auto;
    scrollbar-width: thin;
  }
  .emoji-btn {
    background: none; border: none; cursor: pointer; font-size: 1.1rem;
    padding: 3px; border-radius: 4px; line-height: 1; text-align: center;
    transition: background 0.08s;
  }
  .emoji-btn:hover { background: var(--bg-1); }
  .emoji-empty {
    grid-column: 1 / -1; font-size: 0.65rem; color: var(--text-3);
    font-family: var(--mono); text-align: center; padding: 8px 0;
  }

  .msg-reactions { display: flex; flex-wrap: wrap; gap: 3px; margin-top: 2px }
  .reaction-chip {
    background: var(--bg-2); border: 1px solid var(--border);
    border-radius: 10px; padding: 1px 6px; cursor: pointer; font-size: 0.72rem; color: var(--text-2);
  }
  .reaction-chip:hover { border-color: var(--accent) }
  .reaction-mine { background: rgba(99,102,241,0.15); border-color: rgba(99,102,241,0.4); color: #818cf8 }

  .msg-edit-wrap { display: flex; flex-direction: column; gap: 4px }
  .msg-edit-input {
    background: var(--bg-1); border: 1px solid var(--accent); color: var(--text-1);
    border-radius: 3px; padding: 5px 7px; resize: vertical; font-size: 0.76rem;
    font-family: inherit; width: 100%; box-sizing: border-box;
  }
  .msg-edit-actions { display: flex; gap: 4px; justify-content: flex-end }

  .attach-preview-row {
    display: flex; gap: 6px; padding: 4px 8px;
    background: var(--bg-2); border-top: 1px solid var(--border); flex-wrap: wrap; flex-shrink: 0;
  }
  .attach-preview-item { position: relative; display: inline-flex; align-items: center; }
  .attach-preview-img { height: 48px; max-width: 80px; border-radius: 3px; object-fit: cover; }
  .attach-preview-name {
    font-size: 0.68rem; color: var(--text-2);
    background: var(--bg-1); border: 1px solid var(--border);
    border-radius: 3px; padding: 2px 6px; max-width: 100px;
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }
  .attach-remove {
    position: absolute; top: -4px; right: -4px;
    background: #ef4444; color: #fff; border: none; border-radius: 50%;
    width: 14px; height: 14px; cursor: pointer; font-size: 0.65rem;
    display: flex; align-items: center; justify-content: center; padding: 0;
  }

  .compose-row {
    display: flex; align-items: flex-end; gap: 5px;
    padding: 7px 8px; border-top: 1px solid var(--border);
    background: var(--bg-2); flex-shrink: 0;
  }
  .compose-attach-btn {
    background: none; border: 1px solid var(--border); color: var(--text-3);
    border-radius: 3px; padding: 5px 7px; cursor: pointer; font-size: 0.85rem; flex-shrink: 0;
  }
  .compose-attach-btn:hover { color: var(--text-1) }
  .compose-input {
    flex: 1; background: var(--bg-1); border: 1px solid var(--border); color: var(--text-1);
    border-radius: 3px; padding: 6px 8px; resize: none; font-size: 0.76rem;
    font-family: inherit; line-height: 1.4; max-height: 100px; overflow-y: auto;
  }
  .compose-input:focus { outline: none; border-color: var(--accent) }
  .compose-send-btn {
    background: var(--accent); color: #fff; border: none; border-radius: 3px;
    padding: 6px 10px; cursor: pointer; font-size: 0.9rem; flex-shrink: 0; line-height: 1;
  }
  .compose-send-btn:hover { opacity: 0.85 }

  /* ── Message search ── */
  .chat-icon-btn-active { color: var(--accent) !important; border-color: var(--accent) !important; }
  .pin-count {
    display: inline-block; background: var(--accent); color: #fff;
    border-radius: 8px; font-size: 0.55rem; padding: 0 4px; margin-left: 2px;
  }
  .msg-search-bar {
    display: flex; align-items: center; gap: 6px;
    padding: 5px 10px; border-bottom: 1px solid var(--border);
    background: var(--bg-2); flex-shrink: 0;
  }
  .msg-search-icon { color: var(--text-3); font-size: 0.75rem; flex-shrink: 0; }
  .msg-search-input {
    flex: 1; background: var(--bg-1); border: 1px solid var(--border); color: var(--text-1);
    border-radius: 3px; padding: 4px 7px; font-size: 0.72rem; font-family: inherit;
  }
  .msg-search-input:focus { outline: none; border-color: var(--accent); }
  .msg-search-count { font-size: 0.62rem; color: var(--text-3); flex-shrink: 0; }

  /* ── Pinned messages panel ── */
  .pinned-panel {
    border-bottom: 1px solid var(--border);
    background: rgba(245,158,11,0.05); flex-shrink: 0; max-height: 140px; overflow-y: auto;
  }
  .pinned-panel-head {
    font-family: var(--mono); font-size: 0.58rem; font-weight: 700; letter-spacing: 0.1em;
    color: #f59e0b; padding: 4px 10px 2px;
  }
  .pinned-row {
    display: flex; align-items: center; gap: 6px;
    padding: 3px 10px; border-top: 1px solid rgba(245,158,11,0.1);
  }
  .pinned-author { font-size: 0.65rem; font-weight: 700; color: var(--accent); flex-shrink: 0; }
  .pinned-content {
    flex: 1; font-size: 0.68rem; color: var(--text-2);
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }
  .pinned-unpin {
    background: none; border: none; color: var(--text-3); cursor: pointer;
    font-size: 0.8rem; padding: 0 2px; flex-shrink: 0; line-height: 1;
  }
  .pinned-unpin:hover { color: #ef4444; }

  /* ── Pin button state ── */
  .msg-pin-active { color: #f59e0b !important; }

  /* ── GIF picker ── */
  .gif-picker {
    border-top: 1px solid var(--border);
    background: var(--bg-2);
    flex-shrink: 0;
    display: flex; flex-direction: column;
    max-height: 400px;
  }
  .gif-picker-head {
    display: flex; align-items: center; gap: 6px;
    padding: 6px 8px; border-bottom: 1px solid var(--border); flex-shrink: 0;
  }
  .gif-search-input {
    flex: 1; background: var(--bg-1); border: 1px solid var(--border); color: var(--text-1);
    border-radius: 3px; padding: 4px 8px; font-size: 0.72rem; font-family: inherit;
  }
  .gif-search-input:focus { outline: none; border-color: var(--accent); }
  .gif-close-btn {
    background: none; border: none; color: var(--text-3); cursor: pointer;
    font-size: 1rem; line-height: 1; padding: 0 3px;
  }
  .gif-close-btn:hover { color: var(--text-1); }
  .gif-grid {
    overflow-y: auto; display: grid; grid-template-columns: repeat(2, 1fr); gap: 4px;
    padding: 6px; flex: 1;
  }
  .gif-cell {
    background: var(--bg-1); border: 1px solid var(--border); border-radius: 3px;
    overflow: hidden; cursor: pointer; padding: 0; height: 120px;
  }
  .gif-cell:hover { border-color: var(--accent); }
  .gif-thumb { width: 100%; height: 100%; object-fit: cover; display: block; }
  .gif-loading {
    grid-column: 1 / -1; text-align: center; color: var(--text-3);
    font-size: 0.72rem; padding: 20px 0;
  }
  .gif-load-more {
    width: 100%; background: var(--bg-1); border: none; border-top: 1px solid var(--border);
    color: var(--text-3); cursor: pointer; padding: 6px; font-size: 0.68rem;
    font-family: var(--mono); flex-shrink: 0;
  }
  .gif-load-more:hover { color: var(--text-1); }
  .gif-powered {
    font-size: 0.58rem; color: var(--text-3); text-align: right;
    padding: 2px 8px; border-top: 1px solid var(--border);
    font-family: var(--mono); flex-shrink: 0;
  }

  /* ── GIF in compose row ── */
  .compose-gif-btn {
    background: none; border: 1px solid var(--border); color: var(--text-3);
    border-radius: 3px; padding: 5px 6px; cursor: pointer; font-size: 0.62rem;
    font-family: var(--mono); font-weight: 700; flex-shrink: 0; letter-spacing: 0.04em;
  }
  .compose-gif-btn:hover { color: var(--text-1); border-color: var(--text-3); }
  .compose-gif-active { color: var(--accent) !important; border-color: var(--accent) !important; }

  /* ── GIF in messages ── */
  .msg-gif {
    display: block; max-width: min(320px, 100%); height: auto; border-radius: 4px;
    margin-bottom: 2px;
  }
</style>
