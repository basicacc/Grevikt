---
tags: [grevikt, backend]
---

# Campaigns — Workspaces

Campaigns are scoped workspaces that let teams organize sessions, builds, and loot. Each user can have one active campaign at a time. Sessions and builds inherit the creator's active campaign at creation time.

---

## campaign.py

Small helper module with high-level campaign operations:

```python
async def get_user_role(campaign_id, user_id) -> str | None
# Returns "readonly" | "operator" | "admin" | None

async def require_role(campaign_id, user_id, min_role="operator") -> bool
# True if user has >= min_role in the campaign
# Role hierarchy: readonly=0, operator=1, admin=2

async def assign_session_campaign(session_id, campaign_id)
# UPDATE sessions SET campaign_id = ?

async def assign_build_campaign(build_id, campaign_id)
# UPDATE builds SET campaign_id = ?
```

---

## Campaign Inheritance Flow

![campaigns](../assets/diagrams/campaigns.svg)

---

## Member Roles

| Role | Can read | Can act | Can manage members |
|---|---|---|---|
| `readonly` | ✓ | ✗ | ✗ |
| `operator` | ✓ | ✓ | ✗ |
| `admin` | ✓ | ✓ | ✓ |

Global admin/owner roles bypass all campaign checks.

---

## campaign_routes.py — API Routes

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/campaigns` | List campaigns user is member of |
| `POST` | `/api/campaigns` | Create new campaign |
| `GET` | `/api/campaigns/{id}` | Get campaign details |
| `PATCH` | `/api/campaigns/{id}` | Update campaign (name, description, status) |
| `DELETE` | `/api/campaigns/{id}` | Delete campaign (admin only) |
| `GET` | `/api/campaigns/{id}/members` | List members |
| `POST` | `/api/campaigns/{id}/members` | Add member |
| `DELETE` | `/api/campaigns/{id}/members/{user_id}` | Remove member |
| `PATCH` | `/api/campaigns/{id}/members/{user_id}` | Change member role |
| `POST` | `/api/campaigns/{id}/activate` | Set as current user's active campaign |
| `POST` | `/api/campaigns/deactivate` | Clear active campaign |
| `GET` | `/api/campaigns/active` | Get current user's active campaign |

---

## visibleSessions (Frontend)

The frontend derives a `visibleSessions` store:

```javascript
export const visibleSessions = derived(
  [sessions, activeCampaign],
  ([$sessions, $activeCampaign]) => {
    if (!$activeCampaign) return $sessions
    return $sessions.filter(s => !s.campaign_id || s.campaign_id === $activeCampaign.id)
  }
)
```

- No active campaign = show all sessions
- Active campaign = show sessions in that campaign **+ unassigned sessions** (`campaign_id = null`)
- This ensures operators can always see sessions that weren't campaign-tagged

---

## Access Enforcement — Session Routes

`sessions_routes.py` includes `_authorize_session()`:

```python
async def _authorize_session(session_id, user, admin):
    # 1. Look up live session
    # 2. Check user_id ownership for non-admins
    # 3. If session has campaign_id, check membership:
    camp_id = getattr(session, "campaign_id", None)
    if not admin and camp_id:
        role = await db.get_campaign_member_role(camp_id, user_id)
        if role is None:
            raise HTTPException(404, "Session not found")
```

Non-members see a 404 (not a 403) to avoid leaking session existence.
