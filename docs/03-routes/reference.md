---
tags: [grevikt, routes, reference]
---

# Route reference

Generated from the app by `scripts/gen_route_docs.py`. Do not edit by hand;
run the script instead. Every row is a route the app actually serves.

448 routes.

## Auth

| Method | Path | Endpoint |
|---|---|---|
| `POST` | `/api/auth/email/confirm` | Confirm Email |
| `POST` | `/api/auth/email/send-verify` | Resend Verify |
| `POST` | `/api/auth/email/set` | Set Email |
| `GET` | `/api/auth/invite/{code}` | Validate Invite |
| `POST` | `/api/auth/invite/{code}/redeem` | Redeem Invite |
| `POST` | `/api/auth/login` | Login |
| `POST` | `/api/auth/logout` | Logout |
| `GET` | `/api/auth/me` | Me |
| `GET` | `/api/auth/notifications` | Get User Notifications |
| `GET` | `/api/auth/notifications/count` | Get User Notification Count |
| `POST` | `/api/auth/notifications/read-all` | Mark All User Notifications Read |
| `POST` | `/api/auth/notifications/{notif_id}/read` | Mark User Notification Read |
| `POST` | `/api/auth/onboarding/complete` | Onboarding Complete |
| `POST` | `/api/auth/password` | Change Password |
| `POST` | `/api/auth/password-reset/confirm` | Confirm Password Reset |
| `POST` | `/api/auth/password-reset/request` | Request Password Reset |
| `POST` | `/api/auth/refresh` | Refresh |
| `POST` | `/api/auth/register` | Register |
| `GET` | `/api/auth/sessions` | List My Sessions |
| `DELETE` | `/api/auth/sessions` | Revoke All My Sessions |
| `DELETE` | `/api/auth/sessions/{token_id}` | Revoke My Session |
| `POST` | `/api/auth/totp/backup-codes/regenerate` | Totp Regenerate Backup Codes |
| `POST` | `/api/auth/totp/disable` | Totp Disable |
| `POST` | `/api/auth/totp/enable` | Totp Enable |
| `DELETE` | `/api/auth/totp/pending` | Totp Discard Pending |
| `POST` | `/api/auth/totp/recover` | Totp Recover |
| `POST` | `/api/auth/totp/setup` | Totp Setup |
| `GET` | `/api/auth/totp/status` | Totp Status |
| `POST` | `/api/auth/totp/verify` | Totp Verify |
| `GET` | `/api/auth/users/search` | Search Users |

## Admin

| Method | Path | Endpoint |
|---|---|---|
| `GET` | `/api/admin/activity` | Admin Global Activity |
| `GET` | `/api/admin/activity-heatmap` | Activity Heatmap |
| `GET` | `/api/admin/alert-rules` | List Alert Rules |
| `POST` | `/api/admin/alert-rules` | Create Alert Rule |
| `PATCH` | `/api/admin/alert-rules/{rule_id}` | Update Alert Rule |
| `DELETE` | `/api/admin/alert-rules/{rule_id}` | Delete Alert Rule |
| `POST` | `/api/admin/alert-rules/{rule_id}/test` | Test Alert Rule |
| `GET` | `/api/admin/alert-thresholds` | Get Alert Thresholds |
| `POST` | `/api/admin/alert-thresholds` | Create Alert Threshold |
| `PATCH` | `/api/admin/alert-thresholds/{tid}` | Update Alert Threshold |
| `DELETE` | `/api/admin/alert-thresholds/{tid}` | Delete Alert Threshold |
| `GET` | `/api/admin/alerts` | Admin List Alerts |
| `POST` | `/api/admin/alerts/config` | Admin Alerts Config |
| `DELETE` | `/api/admin/alerts/{alert_id}` | Admin Delete Alert |
| `GET` | `/api/admin/announcements` | Admin List Announcements |
| `POST` | `/api/admin/announcements` | Admin Create Announcement |
| `DELETE` | `/api/admin/announcements/{ann_id}` | Admin Dismiss Announcement |
| `POST` | `/api/admin/announcements/{ann_id}/email` | Email Announcement |
| `GET` | `/api/admin/api-keys` | Admin List Api Keys |
| `POST` | `/api/admin/api-keys` | Admin Create Api Key |
| `DELETE` | `/api/admin/api-keys/{key_id}` | Admin Revoke Api Key |
| `DELETE` | `/api/admin/api-keys/{key_id}/permanent` | Admin Delete Api Key |
| `GET` | `/api/admin/archive/dl/{ticket}` | Admin Archive Dl |
| `GET` | `/api/admin/archive/ticket/{archive_id}` | Admin Archive Ticket |
| `GET` | `/api/admin/audit` | Admin Audit Search |
| `GET` | `/api/admin/audit-archives` | List Audit Archives |
| `POST` | `/api/admin/audit-archives/create` | Archive Audit Now |
| `DELETE` | `/api/admin/audit-archives/{filename}` | Delete Audit Archive |
| `GET` | `/api/admin/audit-archives/{filename}/download` | Download Audit Archive |
| `POST` | `/api/admin/audit-retention/run` | Run Audit Retention |
| `GET` | `/api/admin/audit/export` | Admin Audit Export |
| `GET` | `/api/admin/backup-remote` | Get Backup Remote |
| `POST` | `/api/admin/backup-remote` | Set Backup Remote |
| `POST` | `/api/admin/backup-remote/test` | Test Backup Remote |
| `GET` | `/api/admin/backup-retention` | Get Backup Retention |
| `POST` | `/api/admin/backup-retention` | Set Backup Retention |
| `POST` | `/api/admin/backup-retention/run` | Run Backup Retention |
| `GET` | `/api/admin/backup-schedule` | Get Backup Schedule |
| `POST` | `/api/admin/backup-schedule` | Set Backup Schedule |
| `GET` | `/api/admin/backups` | List Backups |
| `POST` | `/api/admin/backups` | Create Backup |
| `POST` | `/api/admin/backups/full` | Create Full Backup |
| `POST` | `/api/admin/backups/restore/{filename}` | Restore Backup |
| `POST` | `/api/admin/backups/upload` | Upload Backup |
| `DELETE` | `/api/admin/backups/{filename}` | Delete Backup |
| `GET` | `/api/admin/backups/{filename}/download` | Download Backup |
| `POST` | `/api/admin/backups/{filename}/verify` | Verify Backup |
| `GET` | `/api/admin/build-rules` | Admin Get Build Rules |
| `POST` | `/api/admin/build-rules` | Admin Create Build Rule |
| `PATCH` | `/api/admin/build-rules/{rule_id}` | Admin Update Build Rule |
| `DELETE` | `/api/admin/build-rules/{rule_id}` | Admin Delete Build Rule |
| `GET` | `/api/admin/builds` | Admin Builds |
| `POST` | `/api/admin/builds/bulk` | Admin Builds Bulk |
| `GET` | `/api/admin/builds/{build_id}/checkins` | Admin Build Checkins |
| `POST` | `/api/admin/builds/{build_id}/revoke_token` | Admin Revoke Build Token |
| `GET` | `/api/admin/campaigns` | Admin Campaigns |
| `POST` | `/api/admin/campaigns/{campaign_id}/members` | Admin Campaign Add Member |
| `DELETE` | `/api/admin/campaigns/{campaign_id}/members/{target_user_id}` | Admin Campaign Remove Member |
| `GET` | `/api/admin/campaigns/{campaign_id}/stats` | Admin Campaign Stats |
| `POST` | `/api/admin/campaigns/{campaign_id}/status` | Admin Campaign Status |
| `GET` | `/api/admin/codesign/status` | Codesign Status |
| `POST` | `/api/admin/codesign/upload` | Upload Codesign Pfx |
| `GET` | `/api/admin/dashboard` | Admin Dashboard |
| `GET` | `/api/admin/downloads` | Admin Downloads |
| `POST` | `/api/admin/emergency/kill_all` | Admin Kill All |
| `GET` | `/api/admin/exfil-retention` | Get Exfil Retention |
| `PUT` | `/api/admin/exfil-retention` | Set Exfil Retention |
| `POST` | `/api/admin/exfil-retention/run` | Run Exfil Retention |
| `POST` | `/api/admin/exfil/archive-user/{user_id}` | Admin Archive User Exfil |
| `GET` | `/api/admin/exfil/archives` | Admin List Exfil Archives |
| `POST` | `/api/admin/exfil/prune` | Admin Prune Missing Exfil |
| `GET` | `/api/admin/gates` | Admin Gates |
| `GET` | `/api/admin/gates/{gate_id}` | Admin Gate Detail |
| `POST` | `/api/admin/gates/{gate_id}/config` | Admin Update Gate Config |
| `POST` | `/api/admin/gates/{gate_id}/kill` | Admin Kill Gate |
| `POST` | `/api/admin/gates/{gate_id}/revoke` | Admin Revoke Gate |
| `GET` | `/api/admin/geo/{ip}` | Admin Geo Lookup |
| `GET` | `/api/admin/groups` | Admin List Groups |
| `POST` | `/api/admin/groups` | Admin Create Group |
| `PUT` | `/api/admin/groups/{group_id}` | Admin Update Group |
| `DELETE` | `/api/admin/groups/{group_id}` | Admin Delete Group |
| `POST` | `/api/admin/groups/{group_id}/members` | Admin Add Group Member |
| `DELETE` | `/api/admin/groups/{group_id}/members/{user_id}` | Admin Remove Group Member |
| `GET` | `/api/admin/health` | Admin Health |
| `GET` | `/api/admin/help` | Get Admin Help |
| `POST` | `/api/admin/impersonate/stop` | Admin Impersonate Stop |
| `POST` | `/api/admin/impersonate/{user_id}` | Admin Impersonate |
| `GET` | `/api/admin/invites` | Admin List Invites |
| `POST` | `/api/admin/invites` | Admin Create Invite |
| `DELETE` | `/api/admin/invites/{invite_id}` | Admin Revoke Invite |
| `DELETE` | `/api/admin/invites/{invite_id}/permanent` | Admin Delete Invite |
| `GET` | `/api/admin/ip-rules` | Admin List Ip Rules |
| `POST` | `/api/admin/ip-rules` | Admin Create Ip Rule |
| `DELETE` | `/api/admin/ip-rules/{rule_id}` | Admin Delete Ip Rule |
| `POST` | `/api/admin/license/create` | Create License Manual |
| `GET` | `/api/admin/licenses` | List Licenses |
| `GET` | `/api/admin/listeners` | Admin List Listeners |
| `POST` | `/api/admin/listeners/{name}/start` | Admin Start Listener |
| `POST` | `/api/admin/listeners/{name}/stop` | Admin Stop Listener |
| `GET` | `/api/admin/logins/geo` | Admin Logins Geo |
| `GET` | `/api/admin/logs` | Admin Get Logs |
| `POST` | `/api/admin/logs/clear` | Admin Clear Logs |
| `GET` | `/api/admin/loot` | Admin Loot |
| `DELETE` | `/api/admin/loot/file` | Admin Delete Loot File |
| `POST` | `/api/admin/metrics/clear` | Admin Metrics Clear |
| `GET` | `/api/admin/metrics/history` | Admin Metrics History |
| `GET` | `/api/admin/msf/check-update` | Msf Check Update |
| `GET` | `/api/admin/msf/config` | Msf Get Config |
| `POST` | `/api/admin/msf/config` | Msf Set Config |
| `GET` | `/api/admin/msf/info` | Msf Info |
| `GET` | `/api/admin/msf/instances` | Msf List Instances |
| `DELETE` | `/api/admin/msf/instances` | Msf Kill All Instances |
| `DELETE` | `/api/admin/msf/instances/{user_id}` | Msf Kill Instance |
| `POST` | `/api/admin/msf/restart` | Msf Restart |
| `POST` | `/api/admin/msf/start` | Msf Start |
| `POST` | `/api/admin/msf/stop` | Msf Stop |
| `POST` | `/api/admin/msf/update` | Msf Update |
| `GET` | `/api/admin/notifications` | Get Notifications |
| `GET` | `/api/admin/notifications/count` | Get Notification Count |
| `POST` | `/api/admin/notifications/read-all` | Mark All Read |
| `POST` | `/api/admin/notifications/{notif_id}/read` | Mark Notification Read |
| `GET` | `/api/admin/password-policy` | Get Password Policy |
| `PUT` | `/api/admin/password-policy` | Set Password Policy |
| `GET` | `/api/admin/permissions` | List All Permissions |
| `GET` | `/api/admin/permissions/defaults` | Get Permission Defaults |
| `GET` | `/api/admin/roles` | List Roles |
| `GET` | `/api/admin/server-config` | Get Server Config |
| `PUT` | `/api/admin/server-config` | Set Server Config |
| `GET` | `/api/admin/server/drain` | Admin Server Drain Status |
| `POST` | `/api/admin/server/drain` | Admin Server Drain Toggle |
| `POST` | `/api/admin/server/restart` | Admin Server Restart |
| `POST` | `/api/admin/server/stop` | Admin Server Stop |
| `GET` | `/api/admin/sessions` | Admin Sessions |
| `POST` | `/api/admin/sessions/bulk` | Admin Bulk Sessions |
| `POST` | `/api/admin/sessions/bulk/campaign` | Admin Bulk Sessions Campaign |
| `POST` | `/api/admin/sessions/bulk/reassign` | Admin Bulk Sessions Reassign |
| `GET` | `/api/admin/sessions/geo` | Admin Sessions Geo |
| `DELETE` | `/api/admin/sessions/geo/cache` | Admin Clear Geo Cache |
| `GET` | `/api/admin/sessions/{session_id}` | Admin Session Detail |
| `GET` | `/api/admin/sessions/{session_id}/commands` | Admin Session Commands |
| `POST` | `/api/admin/sessions/{session_id}/kill` | Admin Kill Session |
| `POST` | `/api/admin/sessions/{session_id}/reassign` | Admin Reassign Session |
| `POST` | `/api/admin/sessions/{session_id}/release` | Admin Release Session |
| `POST` | `/api/admin/sessions/{session_id}/takeover` | Admin Takeover Session |
| `POST` | `/api/admin/sessions/{session_id}/watch` | Admin Watch Session |
| `POST` | `/api/admin/smtp/test` | Test Smtp |
| `GET` | `/api/admin/stats` | Admin Stats |
| `GET` | `/api/admin/users` | List Users |
| `POST` | `/api/admin/users/bulk` | Bulk User Action |
| `POST` | `/api/admin/users/create` | Create User |
| `GET` | `/api/admin/users/{user_id}` | Get User |
| `DELETE` | `/api/admin/users/{user_id}` | Delete User |
| `GET` | `/api/admin/users/{user_id}/2fa` | Get User 2Fa |
| `DELETE` | `/api/admin/users/{user_id}/2fa` | Disable User 2Fa |
| `POST` | `/api/admin/users/{user_id}/2fa/force` | Force User 2Fa |
| `GET` | `/api/admin/users/{user_id}/activity` | Admin User Activity |
| `GET` | `/api/admin/users/{user_id}/api-keys` | Admin User Api Keys |
| `POST` | `/api/admin/users/{user_id}/expiry` | Set User Expiry |
| `GET` | `/api/admin/users/{user_id}/export` | Export User Data |
| `POST` | `/api/admin/users/{user_id}/extend` | Extend License |
| `POST` | `/api/admin/users/{user_id}/force_password_change` | Force Password Change |
| `GET` | `/api/admin/users/{user_id}/logins` | Get User Logins |
| `POST` | `/api/admin/users/{user_id}/notes` | Add User Note |
| `DELETE` | `/api/admin/users/{user_id}/notes/{note_id}` | Delete User Note |
| `GET` | `/api/admin/users/{user_id}/permissions` | Get User Permissions |
| `PUT` | `/api/admin/users/{user_id}/permissions` | Set User Permissions |
| `PATCH` | `/api/admin/users/{user_id}/permissions` | Patch User Permissions |
| `DELETE` | `/api/admin/users/{user_id}/permissions` | Reset User Permissions |
| `POST` | `/api/admin/users/{user_id}/revoke` | Revoke User License |
| `POST` | `/api/admin/users/{user_id}/revoke_tokens` | Revoke User Tokens |
| `POST` | `/api/admin/users/{user_id}/role` | Set User Role |
| `POST` | `/api/admin/users/{user_id}/set_password` | Admin Set Password |
| `POST` | `/api/admin/users/{user_id}/status` | Set User Status |
| `GET` | `/api/admin/users/{user_id}/tags` | Get User Tags |
| `POST` | `/api/admin/users/{user_id}/tags` | Add User Tag |
| `DELETE` | `/api/admin/users/{user_id}/tags/{tag}` | Remove User Tag |
| `PATCH` | `/api/admin/users/{user_id}/tier` | Patch User Tier |
| `GET` | `/api/admin/webhooks` | Admin List Webhooks |
| `POST` | `/api/admin/webhooks` | Admin Create Webhook |
| `PUT` | `/api/admin/webhooks/{webhook_id}` | Admin Update Webhook |
| `DELETE` | `/api/admin/webhooks/{webhook_id}` | Admin Delete Webhook |
| `GET` | `/api/admin/webhooks/{webhook_id}/log` | Admin Webhook Log |
| `POST` | `/api/admin/webhooks/{webhook_id}/test` | Admin Test Webhook |

## Sessions

| Method | Path | Endpoint |
|---|---|---|
| `GET` | `/api/sessions` | List Sessions |
| `DELETE` | `/api/sessions` | Delete Inactive Sessions |
| `POST` | `/api/sessions/bulk/command` | Bulk Command |
| `DELETE` | `/api/sessions/{session_id}` | Delete Session Record |
| `GET` | `/api/sessions/{session_id}/capabilities` | Get Session Capabilities |
| `POST` | `/api/sessions/{session_id}/command` | Send Command |
| `POST` | `/api/sessions/{session_id}/deploy` | Deploy To Session |
| `GET` | `/api/sessions/{session_id}/encrypt_keys` | List Encrypt Keys |
| `DELETE` | `/api/sessions/{session_id}/exfil` | Delete Session Exfil |
| `POST` | `/api/sessions/{session_id}/load` | Execute Load |
| `GET` | `/api/sessions/{session_id}/lock` | Get Lock |
| `POST` | `/api/sessions/{session_id}/lock` | Lock Session |
| `DELETE` | `/api/sessions/{session_id}/lock` | Unlock Session |
| `GET` | `/api/sessions/{session_id}/notes` | List Notes |
| `POST` | `/api/sessions/{session_id}/notes` | Add Note |
| `DELETE` | `/api/sessions/{session_id}/notes/{note_id}` | Delete Note |
| `POST` | `/api/sessions/{session_id}/patch` | Patch Config |
| `GET` | `/api/sessions/{session_id}/queue` | Get Queue |
| `POST` | `/api/sessions/{session_id}/queue` | Add To Queue |
| `DELETE` | `/api/sessions/{session_id}/queue` | Clear Queue |
| `DELETE` | `/api/sessions/{session_id}/queue/{index}` | Remove Queue Item |
| `POST` | `/api/sessions/{session_id}/shell/stop` | Shell Stop |
| `GET` | `/api/sessions/{session_id}/staged/{upload_id}` | Fetch Staged Upload |
| `GET` | `/api/sessions/{session_id}/tags` | List Tags |
| `POST` | `/api/sessions/{session_id}/tags` | Add Tag |
| `DELETE` | `/api/sessions/{session_id}/tags/{tag}` | Remove Tag |
| `POST` | `/api/sessions/{session_id}/upgrade` | Upgrade Implant |
| `POST` | `/api/sessions/{session_id}/upload` | Upload To Session |

## Build and toolchain

| Method | Path | Endpoint |
|---|---|---|
| `POST` | `/api/build` | Build Implant |
| `GET` | `/api/build/restrictions` | Build Restrictions |
| `GET` | `/api/builds` | List Builds |
| `GET` | `/api/builds/presets` | List Presets |
| `POST` | `/api/builds/presets` | Save Preset |
| `DELETE` | `/api/builds/presets/{preset_id}` | Delete Preset |
| `DELETE` | `/api/builds/{build_id}` | Delete Build Route |
| `GET` | `/api/builds/{build_id}/source` | View Source |

## Module catalogue

| Method | Path | Endpoint |
|---|---|---|
| `GET` | `/api/modules` | List Modules |

## Exploit (Metasploit)

| Method | Path | Endpoint |
|---|---|---|
| `POST` | `/api/exploit/console` | Console Create |
| `DELETE` | `/api/exploit/console/{cid}` | Console Destroy |
| `GET` | `/api/exploit/console/{cid}/read` | Console Read |
| `POST` | `/api/exploit/console/{cid}/write` | Console Write |
| `GET` | `/api/exploit/creds` | List Msf Creds |
| `GET` | `/api/exploit/jobs` | List Jobs |
| `DELETE` | `/api/exploit/jobs/{job_id}` | Stop Job |
| `POST` | `/api/exploit/launch` | Launch Exploit |
| `GET` | `/api/exploit/lhost-recommendation` | Lhost Recommendation |
| `POST` | `/api/exploit/loot/import` | Import Loot From Msf |
| `GET` | `/api/exploit/modules` | Search Modules |
| `GET` | `/api/exploit/modules/{path}` | Module Info |
| `POST` | `/api/exploit/msf/ensure` | Msf Ensure |
| `GET` | `/api/exploit/msf/status` | Msf User Status |
| `POST` | `/api/exploit/payload/generate` | Generate Payload |
| `POST` | `/api/exploit/payload/stage` | Create Staged Url |
| `GET` | `/api/exploit/sessions` | List Msf Sessions |
| `DELETE` | `/api/exploit/sessions/{msf_sid}` | Kill Msf Session |
| `POST` | `/api/exploit/sessions/{msf_sid}/command` | Msf Session Command |
| `GET` | `/api/exploit/sessions/{msf_sid}/output` | Msf Session Output |
| `GET` | `/api/exploit/stage/{token}` | Serve Stage |
| `GET` | `/api/exploit/status` | Exploit Status |
| `POST` | `/api/exploit/tunnel/start` | Start Tunnel |
| `DELETE` | `/api/exploit/tunnel/{session_id}` | Stop Tunnel |
| `GET` | `/api/exploit/tunnel/{session_id}/status` | Tunnel Status |
| `GET` | `/api/exploit/tunnels` | List Tunnels |
| `GET` | `/api/exploit/vulns` | List Msf Vulns |

## Exfil

| Method | Path | Endpoint |
|---|---|---|
| `POST` | `/api/exfil/archive-now` | Trigger Exfil Archive |
| `GET` | `/api/exfil/archives` | List Exfil Archives |
| `POST` | `/api/exfil/dl-ticket` | Create Dl Ticket |
| `GET` | `/api/exfil/dl/{ticket}` | Redeem Dl Ticket |
| `GET` | `/api/exfil/file/{rel_path}` | Exfil Serve |
| `DELETE` | `/api/exfil/file/{rel_path}` | Exfil Delete |
| `GET` | `/api/exfil/list` | Exfil List |
| `GET` | `/api/exfil/sessions` | Exfil Sessions List |
| `GET` | `/api/exfil/spoke-file/{rel_path}` | Spoke Serve File |
| `GET` | `/api/exfil/thumb/{rel_path}` | Exfil Thumb |

## Gates

| Method | Path | Endpoint |
|---|---|---|
| `GET` | `/api/gate/alerts` | Gate Alerts |
| `POST` | `/api/gate/dns` | Gate Dns Ingest |
| `GET` | `/api/gate/health` | Gate Health Check |
| `POST` | `/api/gate/health/report` | Gate Health Report |
| `POST` | `/api/gate/heartbeat` | Gate Heartbeat |
| `GET` | `/api/gate/heartbeats` | List Heartbeats |
| `DELETE` | `/api/gate/tcp/close/{tunnel_id}` | Tcp Tunnel Close |
| `POST` | `/api/gate/tcp/open` | Tcp Tunnel Open |
| `GET` | `/api/gate/tcp/recv/{tunnel_id}` | Tcp Tunnel Recv |
| `POST` | `/api/gate/tcp/send/{tunnel_id}` | Tcp Tunnel Send |
| `GET` | `/api/gates` | Gate List |
| `GET` | `/api/gates/health` | Gates Health |
| `POST` | `/api/gates/health/check` | Gates Health Check |
| `GET` | `/api/gates/plan` | Gate Plan View |
| `POST` | `/api/gates/{gate_id}/host` | Gate Set Host |

## Relay

| Method | Path | Endpoint |
|---|---|---|
| `GET` | `/api/relay/download/{build_id}/{filename}` | Download Relay |
| `POST` | `/api/relay/generate` | Generate Relay |
| `GET` | `/api/relay/list` | List Relays |
| `DELETE` | `/api/relay/{build_id}` | Delete Relay |

## Supply chain

| Method | Path | Endpoint |
|---|---|---|
| `POST` | `/api/supplychain/generate` | Generate Supply Chain |

## BadUSB

| Method | Path | Endpoint |
|---|---|---|
| `GET` | `/api/badusb/boards` | List Boards |
| `GET` | `/api/badusb/builds` | List Badusb Builds |
| `POST` | `/api/badusb/flash` | Flash Sketch |
| `POST` | `/api/badusb/generate` | Generate Badusb |
| `POST` | `/api/badusb/host` | Host Payload |
| `POST` | `/api/badusb/trust/start` | Start Trust Agent |
| `GET` | `/api/badusb/trust/status` | Trust Agent Status |
| `POST` | `/api/badusb/trust/stop` | Stop Trust Agent |

## Chat

| Method | Path | Endpoint |
|---|---|---|
| `GET` | `/api/chat/attachments/{att_id}` | Get Attachment |
| `POST` | `/api/chat/block` | Block User |
| `DELETE` | `/api/chat/block/{username}` | Unblock User |
| `GET` | `/api/chat/blocked` | Get Blocked |
| `POST` | `/api/chat/dm` | Open Dm |
| `GET` | `/api/chat/gifs/search` | Gifs Search |
| `GET` | `/api/chat/gifs/trending` | Gifs Trending |
| `PATCH` | `/api/chat/messages/{msg_id}` | Edit Message |
| `DELETE` | `/api/chat/messages/{msg_id}` | Delete Message |
| `POST` | `/api/chat/messages/{msg_id}/pin` | Pin Message |
| `DELETE` | `/api/chat/messages/{msg_id}/pin` | Unpin Message |
| `POST` | `/api/chat/messages/{msg_id}/react` | React |
| `GET` | `/api/chat/rooms` | List Rooms |
| `POST` | `/api/chat/rooms` | Create Group |
| `DELETE` | `/api/chat/rooms/{room_id}` | Delete Room |
| `POST` | `/api/chat/rooms/{room_id}/leave` | Leave Room |
| `GET` | `/api/chat/rooms/{room_id}/members` | Get Members |
| `POST` | `/api/chat/rooms/{room_id}/members` | Add Member |
| `GET` | `/api/chat/rooms/{room_id}/messages` | Get Messages |
| `POST` | `/api/chat/rooms/{room_id}/messages` | Send Message |
| `GET` | `/api/chat/rooms/{room_id}/pinned` | List Pinned |
| `POST` | `/api/chat/rooms/{room_id}/read` | Mark Read |
| `POST` | `/api/chat/support` | Open Support Ticket |

## Campaigns

| Method | Path | Endpoint |
|---|---|---|
| `GET` | `/api/campaigns` | List Campaigns |
| `POST` | `/api/campaigns` | Create Campaign |
| `GET` | `/api/campaigns/active` | Get Active Campaign |
| `PUT` | `/api/campaigns/active` | Set Active Campaign |
| `GET` | `/api/campaigns/{campaign_id}` | Get Campaign |
| `PUT` | `/api/campaigns/{campaign_id}` | Update Campaign |
| `DELETE` | `/api/campaigns/{campaign_id}` | Delete Campaign |
| `POST` | `/api/campaigns/{campaign_id}/assign_build/{build_id}` | Assign Build |
| `POST` | `/api/campaigns/{campaign_id}/assign_session/{session_id}` | Assign Session |
| `GET` | `/api/campaigns/{campaign_id}/members` | List Members |
| `POST` | `/api/campaigns/{campaign_id}/members` | Add Member |
| `DELETE` | `/api/campaigns/{campaign_id}/members/{target_user_id}` | Remove Member |
| `GET` | `/api/campaigns/{campaign_id}/my_role` | Get My Role |
| `GET` | `/api/campaigns/{campaign_id}/stats` | Get Campaign Stats |

## Events and live feed

| Method | Path | Endpoint |
|---|---|---|
| `GET` | `/api/events` | List Live Events |
| `DELETE` | `/api/events` | Purge Live Events |

## Detections

| Method | Path | Endpoint |
|---|---|---|
| `POST` | `/api/detections/report` | Report Detection |
| `GET` | `/api/detections/stats` | Detection Stats |

## Audit

| Method | Path | Endpoint |
|---|---|---|
| `GET` | `/api/audit` | Get Audit Log |
| `GET` | `/api/audit/timeline` | Get Timeline |

## Phishing

| Method | Path | Endpoint |
|---|---|---|
| `POST` | `/api/phish/clickfix` | Phish Clickfix |
| `POST` | `/api/phish/fetch-page` | Phish Fetch Page |
| `POST` | `/api/phish/lure` | Phish Lure |
| `POST` | `/api/phish/send` | Phish Send |

## Loot

| Method | Path | Endpoint |
|---|---|---|
| `GET` | `/api/loot` | List Loot |
| `GET` | `/api/loot/credentials/search` | Search Creds |
| `GET` | `/api/loot/{loot_id}` | Get Loot Item |

## Playbooks

| Method | Path | Endpoint |
|---|---|---|
| `GET` | `/api/playbooks` | List Playbooks |
| `POST` | `/api/playbooks` | Create Playbook |
| `GET` | `/api/playbooks/examples` | Get Examples |
| `GET` | `/api/playbooks/{pb_id}` | Get Playbook |
| `PUT` | `/api/playbooks/{pb_id}` | Update Playbook Route |
| `DELETE` | `/api/playbooks/{pb_id}` | Delete Playbook Route |
| `POST` | `/api/playbooks/{pb_id}/run/{session_id}` | Run Playbook |
| `POST` | `/api/playbooks/{pb_id}/toggle` | Toggle Playbook |

## Spokes

| Method | Path | Endpoint |
|---|---|---|
| `GET` | `/api/spokes` | List Spokes |
| `POST` | `/api/spokes/register` | Spoke Register |
| `POST` | `/api/spokes/{spoke_id}/disconnect` | Spoke Disconnect |
| `POST` | `/api/spokes/{spoke_id}/drain` | Spoke Drain |

## Settings

| Method | Path | Endpoint |
|---|---|---|
| `GET` | `/api/settings` | Get Settings |
| `POST` | `/api/settings` | Update Settings |
| `GET` | `/api/settings/api-keys` | List Api Keys |
| `POST` | `/api/settings/api-keys` | Create Api Key |
| `DELETE` | `/api/settings/api-keys/{key_id}` | Revoke Api Key Route |
| `DELETE` | `/api/settings/api-keys/{key_id}/permanent` | Delete Api Key Permanent |
| `GET` | `/api/settings/domain` | Get Custom Domain |
| `POST` | `/api/settings/domain` | Set Custom Domain |
| `POST` | `/api/settings/notifications` | Save Notification Config |
| `DELETE` | `/api/settings/notifications/{ntype}` | Delete Notification Config |
| `GET` | `/api/settings/password-policy` | Get Password Policy Public |
| `GET` | `/api/settings/relay-info` | Get Relay Info |

## Downloads

| Method | Path | Endpoint |
|---|---|---|
| `GET` | `/api/download/{build_id}/{filename}` | Download |

## Other

| Method | Path | Endpoint |
|---|---|---|
| `GET` | `/` | Root |
| `GET` | `/api/android/donor/list` | List Apk Donors |
| `POST` | `/api/android/donor/upload` | Upload Apk Donor |
| `GET` | `/api/announcements` | Get Active Announcements |
| `POST` | `/api/announcements/{ann_id}/dismiss` | Dismiss User Announcement |
| `GET` | `/api/approvals` | List Approvals |
| `POST` | `/api/approvals/{approval_id}/approve` | Approve Destructive |
| `POST` | `/api/approvals/{approval_id}/deny` | Deny Destructive |
| `GET` | `/api/cleanup` | List Cleanups |
| `POST` | `/api/cleanup/schedule` | Schedule Cleanup |
| `GET` | `/api/cleanup/{cleanup_id}` | Cleanup Status |
| `DELETE` | `/api/cleanup/{cleanup_id}` | Cancel Cleanup |
| `GET` | `/api/config/{session_id}` | Http Cmd Poll |
| `POST` | `/api/covirt/setup` | Covirt Setup |
| `GET` | `/api/covirt/status` | Covirt Status |
| `GET` | `/api/dd/poll/{agent_id}/{nonce}` | Dd Poll |
| `POST` | `/api/dd/upload/{agent_id}/{nonce}` | Dd Upload |
| `POST` | `/api/detgate/override` | Detgate Override |
| `POST` | `/api/detgate/scan` | Detgate Scan |
| `GET` | `/api/detgate/status` | Detgate Status |
| `GET` | `/api/detgate/verdict/{key}` | Detgate Verdict |
| `GET` | `/api/donor/list` | List Donors |
| `POST` | `/api/donor/upload` | Upload Donor |
| `GET` | `/api/icon/list` | List Icons |
| `POST` | `/api/icon/upload` | Upload Icon |
| `GET` | `/api/killswitch` | Get Switch |
| `POST` | `/api/killswitch` | Set Switch |
| `POST` | `/api/killswitch/campaign/{campaign_id}` | Set Campaign Switch |
| `GET` | `/api/listeners/tls` | Listener Tls |
| `GET` | `/api/loader/fetch/{load_id}` | Fetch Loader Payload |
| `POST` | `/api/ollvm/setup` | Ollvm Setup |
| `GET` | `/api/ollvm/status` | Ollvm Status |
| `GET` | `/api/operators/online` | Operators Online |
| `GET` | `/api/payload/list` | List Payloads |
| `POST` | `/api/payload/upload` | Upload Payload |
| `DELETE` | `/api/payload/{filename}` | Delete Payload |
| `POST` | `/api/rd/frame` | Rd Frame |
| `POST` | `/api/report` | Http Exfil Upload |
| `GET` | `/api/schedules` | List Schedules |
| `POST` | `/api/schedules` | Create Schedule |
| `DELETE` | `/api/schedules/{sched_id}` | Delete Schedule |
| `POST` | `/api/schedules/{sched_id}/toggle` | Toggle Schedule |
| `GET` | `/api/shell/{session_id}/in` | Http Shell Input |
| `POST` | `/api/shell/{session_id}/out` | Http Shell Output |
| `POST` | `/api/stage` | Stage Build |
| `POST` | `/api/stage/compile-loader` | Compile Loader |
| `GET` | `/api/stages` | List Stages |
| `DELETE` | `/api/stages/{token}` | Delete Stage |
| `GET` | `/api/topology` | Get Topology |
| `POST` | `/api/trojan/analyze` | Analyze Trojan |
| `GET` | `/api/trojan/list` | List Trojans |
| `POST` | `/api/trojan/upload` | Upload Trojan Exe |
| `GET` | `/demo` | Landing Page Legacy |
| `GET` | `/healthz` | Healthz |
| `GET` | `/landing` | Landing Page |
| `GET` | `/landing/media/{filename}` | Showcase Media |
| `GET` | `/payload/{filename}` | Serve Payload |
| `GET` | `/{filename}` | Root Static |

