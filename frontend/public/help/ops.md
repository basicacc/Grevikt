# Ops

The **Ops** page is the multi-session operations layer. Everything that applies across sessions — campaigns, loot, bulk commands, automated scheduling, and playbooks — lives here. Switch between tabs using the toolbar at the top.

---

## CAMPAIGNS

Campaigns are scoped workspaces that group sessions, builds, loot, and operators around a shared objective (e.g. a single engagement or target organisation).

### Active campaign

A campaign selector appears in the top navigation bar when you have campaigns. Setting a campaign as **Active** scopes the entire UI to that campaign — the sessions list, builds list, and loot tab all filter to show only items from that campaign (plus any unassigned items). To go back to seeing everything, deactivate the campaign.

Sessions and builds automatically inherit the campaign of whoever created or deployed them, based on that operator's active campaign at the time.

### Creating a campaign

Click **+ New Campaign** in the Campaigns tab, enter a name and optional description, and click **Create**.

### Campaign cards

Each campaign shows as a card with:

| Element | Description |
|---------|-------------|
| **Name / description** | Campaign name and optional one-line description |
| **Stats bar** | Live counts of sessions, builds, members, and loot scoped to this campaign |
| **Set Active / Deactivate** | Make this your active campaign (scopes the whole UI) or clear it |
| **Members ▼** | Expand the inline member panel |
| **Delete** | Permanently delete the campaign |

### Managing members

Click **Members ▼** on a campaign card. The panel expands inline showing:
- All current members with their username and role badge
- A **×** button on each member to remove them

To add a new member:
1. Type a username in the search box — a dropdown shows matching operators
2. Select the user
3. Choose a role from the dropdown:

| Role | What they can do |
|------|-----------------|
| **operator** | Full access — can see and command sessions assigned to this campaign |
| **viewer** | Read-only — can browse sessions and loot but cannot send commands |
| **admin** | Can also manage campaign membership and settings |

4. Click **Add**

---

## LOOT

Cross-session loot browser. Shows all collected credentials, credential search, and file loot across every session you have access to.

### Filters

| Filter | Effect |
|--------|--------|
| **Type** | Show only `chromium_creds`, `firefox_creds`, `wifi_profiles`, `hash_dump`, or `generic_creds` |
| **Session** | Scope to a single session ID |
| **Campaign** | Scope to a campaign — auto-set when you have an active campaign |

### Export

- **Export CSV** — download all loot as a CSV
- **Export Creds CSV** — download parsed credentials only (username, password, domain)

### Credential search

Switch to **Search** mode to query credentials across all sessions by username or domain. Returns matching entries with source session and type.

---

## TIMELINE

Chronological event feed across all sessions — session connections, exfil events, commands sent, and audit entries.

### Filters

- **Session** — scope to one session ID
- **Type** — filter by event type (session, exfil, command, etc.)
- **Date From / To** — narrow by date range (ISO date pickers)

Events are colour-coded by type: blue for session events, red for credential exfil, purple for media captures, amber for file exfil, green for general events.

---

## EXFIL

Browsable table of all exfil files received across all sessions — screenshots, keylogs, audio recordings, credential dumps, and pulled files.

### Columns

| Column | Description |
|--------|-------------|
| **TAG** | Exfil type pill (SCREENSHOT, KEYLOG, RECON, CREDS, etc.) |
| **FILENAME** | Filename. Images show a thumbnail. Click to preview in the lightbox. |
| **SESSION** | Session ID the file came from |
| **SIZE** | File size |
| **DATE** | Received timestamp |
| **DL** | Download button. For spoke-hosted files, downloads directly from the spoke VPS. |

### Filters

- **Tag** — show only a specific exfil type
- **Session** — scope to a single session

### Spoke badge

Files from remote spoke sessions show the spoke ID next to the filename. The download link points directly to the spoke's public URL — hub bandwidth is not used.

---

## BULK

Send the same command to many sessions at once.

### Select mode

Manually tick sessions from the list. Click **SEND TO SELECTED** to queue the command for all selected sessions.

### Filter mode

Set **OS filter** (windows / linux / android) and optionally a **tag** filter. A preview shows how many sessions match. Click **SEND TO FILTERED** to queue the command for all matching sessions.

---

## SCHEDULE

Schedule commands to run at a repeating cron interval against a single session.

### Creating a schedule

| Field | What to enter |
|-------|--------------|
| **Session ID** | The target session |
| **Command** | Command name (e.g. `screenshot`) |
| **Arg** | Argument string (optional) |
| **Cron** | Standard 5-field cron expression (e.g. `*/30 * * * *` = every 30 minutes) |

Click **Add Schedule**. The scheduler evaluates intervals on the backend — commands fire even if you're not logged in.

The LAST RUN column shows when the schedule last fired. A `—` means it hasn't run yet.

### Managing schedules

- **Delete** — remove a schedule permanently
- Schedules are per-session. If the session disconnects, queued commands wait until it reconnects.

---

## PLAYBOOKS

Playbooks are saved sequences of commands that run against a session in order, with optional delays between steps.

### Creating a playbook

1. Enter a **name** and optional description
2. Set the **trigger**: `manual` (run on demand) or `on_connect` (fires automatically whenever a matching session connects)
3. Add steps — each step is a command + optional arg + optional wait (seconds before the next step)
4. Click **Create Playbook**

### Running a playbook

Expand a playbook row, select a **Session ID**, and click **Run**. The run log shows the last 10 executions.

### Step types

| Type | What it does |
|------|-------------|
| `cmd` | Queues a command to the session |
| `wait` | Pauses between steps (set `wait_seconds`) |

### Trigger: on_connect

When trigger is set to `on_connect`, the playbook fires automatically every time a new session connects. Useful for standard recon and data collection on every fresh implant.

---

## What's next

| Topic | Where |
|-------|-------|
| Running commands in individual sessions | **Sessions** |
| All available commands and their arguments | **Commands** |
| Scheduling and automating via the API | **API Reference** |
