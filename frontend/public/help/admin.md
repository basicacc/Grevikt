# Admin

The **Admin** panel is available to operators with `admin` or `owner` role. Access it from the navigation sidebar. It covers user management, licensing, announcements, audit logs, and system health.

---

## Role hierarchy

Grevikt uses five access levels in ascending order:

| Role | Level | What they can do |
|------|-------|-----------------|
| **user** | 1 | Basic read-only access |
| **support** | 2 | View users and sessions, no builds |
| **operator** | 3 | Full operational access — build, session, exfil |
| **admin** | 4 | All of the above + user management, announcements |
| **owner** | 5 | All of the above + license generation, role promotion to admin |

---

## User management

### Listing users

The users table shows all accounts with their role, license status, last login time, and whether 2FA is enabled. Use the search bar to filter by username or email.

### Creating users

Click **+ New User**. Fill in a username, temporary password, and assign a role. New users are prompted to change their password on first login if **Force password change** is checked.

You can also generate a **registration invite link** to let operators self-register without admin intervention. Invite links are single-use and expire after 24 hours.

### Editing a user

Click a user row to open their profile. Editable fields:

| Field | Notes |
|-------|-------|
| **Role** | Owners can promote up to admin; only owner-level can assign owner |
| **Status** | `active`, `disabled`, `suspended` |
| **License** | Attach or detach a license key |
| **Force password change** | User must change password on next login |
| **Require TOTP** | Enforce 2FA for this account |
| **Account expiry** | Set an expiry timestamp — account auto-disables after |
| **Email** | Optional — used for password reset and notifications |
| **Discord / Telegram** | Optional — used for per-user alert routing |

### Resetting a password

Open a user's profile and click **Reset Password** to set a new temporary password. The user will be forced to change it on next login.

### Deleting a user

Click **Delete** in the user profile. This permanently removes the account. Sessions and builds owned by that user are preserved but become orphaned.

---

## License management

Licenses gate feature access and account expiry. Each user account can have one license attached.

### Creating a license

Click **+ New License**. Set:

| Field | Description |
|-------|-------------|
| **Tier** | `basic`, `pro`, `enterprise` — controls which features are unlocked |
| **Expires at** | License expiry timestamp (unix) |
| **Template** | Optional JSON blob for per-license feature flags |

The generated license key is shown once — copy it before closing.

### Attaching a license

In a user's profile, paste the license key into the **License** field and save. The user's feature access updates immediately.

---

## Announcements

Announcements appear as a banner at the top of the UI for all users or a subset.

### Creating an announcement

Click **+ Announcement**. Fields:

| Field | Description |
|-------|-------------|
| **Message** | The text to show. Markdown supported. |
| **Level** | `info` (blue), `warn` (amber), `danger` (red) |
| **Expires at** | Auto-dismiss timestamp. Leave blank for permanent. |
| **Target role** | Show only to users at this role level or above. Leave blank for everyone. |

Announcements are dismissible per-user.

---

## Audit log

The audit log records every significant action taken by operators — logins, builds created, commands sent, user changes, license operations, and campaign actions.

### Viewing the log

Open **Audit** in the admin panel. The log shows:

| Column | Description |
|--------|-------------|
| **Time** | Timestamp of the action |
| **User** | Username of the actor |
| **Action** | Action type (e.g. `build_create`, `session_command`, `user_role_change`) |
| **Details** | JSON payload with action-specific fields |
| **IP** | Source IP of the request |

### Filtering

Filter by user, action type, and date range. Use the export button to download as CSV.

### Retention

Audit log entries are retained for a configurable period (default 90 days). The retention policy runs automatically — entries older than the threshold are purged on a schedule.

---

## System

The **System** tab shows:

- **Server uptime** and resource usage (CPU, memory, disk)
- **Active sessions** count
- **Background tasks** — scheduled jobs, active listeners, spoke connections
- **Database stats** — row counts per table
- **Gate health** — status of configured gates and their last heartbeat

### Backup

Trigger a manual database backup from the System tab, or configure an automatic remote backup target (S3-compatible or SFTP). Backups are encrypted before upload.

### IP filtering

Configure **IP allowlist** or **blocklist** rules under System → IP Filter. Rules support CIDR notation. Blocked IPs receive a 403 before any route logic runs. Allowlist mode rejects everything not explicitly permitted.

---

## Password policy

Set minimum password length, required character classes, and password expiry interval under **Settings → Password Policy**. The policy applies to all new passwords immediately — existing sessions are not invalidated, but users are prompted to change on next login if their password no longer meets policy.
