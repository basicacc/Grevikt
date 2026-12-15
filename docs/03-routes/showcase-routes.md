---
tags: [grevikt, routes, saas, landing]
---

# Showcase Routes

`backend/routes/showcase_routes.py` serves the public-facing marketing/landing page for the SaaS offering.

---

## Endpoints

### `GET /landing`

Serves the landing page with pricing tiers, feature list, and demo video cards.

The page is rendered as inline HTML (not a static file). It includes:
- Pricing table (starter / basic / pro / elite tiers from `TIER_LIMITS`)
- Feature comparison grid
- Demo video cards pointing to `/landing/media/{filename}`
- Registration/contact links

No auth required.

---

### `GET /landing/media/{filename}`

Serves static media files (demo videos, screenshots) from `showcase_media/` directory.

Supported types: `.mp4`, `.webm`, `.png`, `.jpg`, `.gif`.

No auth required.

---

### `GET /demo`

Redirects to `/landing`. Convenience alias.

---

## See Also

- [[database]] — `TIER_LIMITS` dict for pricing page data
- [[auth-routes]] — registration flow linked from landing page
- [[license]] — license activation and tier management
