---
tags: [grevikt, routes, phishing, delivery]
---

# Phishing Routes

`backend/routes/phish.py` handles email phishing, lure page cloning, and lure file delivery.

Requires **operator** role.

---

## Email

### `POST /api/phish/send`

Sends a phishing email via SMTP.

**Body:**
```json
{
  "provider": "gmail",
  "smtp_user": "attacker@gmail.com",
  "smtp_pass": "app_password",
  "to": ["victim@example.com"],
  "subject": "Your account",
  "body_html": "<p>Click here: <a href='...'>link</a></p>",
  "from_name": "IT Support"
}
```

**`provider` presets:**
- `gmail` → `smtp.gmail.com:587` with STARTTLS
- `disroot` → `disroot.org:587` with STARTTLS
- `custom` → `smtp_host` + `smtp_port` required in body

Uses `smtplib.SMTP` with `starttls()`. The `from_name` overrides the display name while the actual SMTP envelope sender is `smtp_user`.

---

## Lure Page Cloning

### `POST /api/phish/fetch-page`

Clones a web page for use as a phishing lure.

**Body:**
```json
{
  "url": "https://login.example.com",
  "download_url": "/dl/abc123/file",
  "inject_banner": true,
  "banner_text": "Your download is ready"
}
```

**Flow:**
1. `requests.get(url)` — fetches the target page
2. `BeautifulSoup` parses HTML
3. All relative URLs in `href`, `src`, `action` are absolutized to the original domain
4. If `download_url` is set: all `<a href="*.exe">`, `<a href="*.msi">`, `<a href="*.zip">` links are replaced with `download_url`
5. If `inject_banner`: inserts a Bootstrap alert div at top of `<body>` with `banner_text`
6. Returns cloned HTML as string

The cloned HTML is then stored as a lure token entry and served from `/dl/{token}`.

---

## Lure Delivery

### `GET /dl/{token}`

Serves a cloned lure HTML page.

Looks up the token in the `lure_tokens` table (or in-memory), returns the stored HTML with `Content-Type: text/html`.

---

### `GET /dl/{token}/file`

Serves the implant binary associated with the lure token.

**Logic:** looks in the build output directory associated with the token's build ID, finds the largest `.exe`, `.dll`, or `.bin` file, and streams it with `application/octet-stream`.

This is the link that all cloned download buttons point to after `fetch-page` processing.

---

## See Also

- [[supplychain-routes]] — package-based delivery
- [[delivery]] — delivery route overview
- [[build-routes]] — generating the payload binary the lure serves
- [[database]] — lure token storage
