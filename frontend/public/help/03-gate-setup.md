# Gate Setup

A Gate is a small forwarding binary you run on a remote machine. Implants connect to the Gate; the Gate forwards all traffic to the Grevikt backend over HTTPS. The backend's real address is never exposed to targets.

**Never point implants directly at the Grevikt backend.** Always use a Gate.

---

![Video: Gate setup end-to-end in under 5 minutes](video-placeholder)

## Step 1 — Build the Gate binary

Go to **Settings → GATES** and click **BUILD GATE**.

![Screenshot: GATES panel with BUILD GATE button highlighted](img/settings-gates.png)

| Field | What to set |
|-------|------------|
| **OS** | `linux` for a VPS (most common), or `windows` |
| **Architecture** | `x64` for almost all VPS and modern machines |
| **Listen port** | Port implants connect to. Use 443 to blend with HTTPS traffic. |
| **Transports** | Select every transport you want the Gate to accept from implants. |

Download the binary after generating.

---

## Step 2 — Get a machine to run the Gate on

You need a machine reachable from the internet.

### Option A — VPS (recommended)
Any VPS works: Hetzner, DigitalOcean, Vultr, Linode, OVH, etc. The Gate is lightweight — any $5/month instance is sufficient. Choose a provider that is slow to respond to abuse reports for longer-lived infrastructure.

### Option B — Cloudflare Tunnel (no VPS needed)
Cloudflare Tunnel lets you expose your Gate through Cloudflare's infrastructure for free. The target connects to a Cloudflare address; Cloudflare forwards to your Gate wherever it runs.

### Option C — Pivot host
If you already have a machine in the target's network or a machine with a public IP, you can run the Gate there.

---

## Step 3 — Deploy and expose the Gate

### Method A: Direct VPS

Open the firewall port and run the Gate:

```bash
# Ubuntu/Debian UFW:
sudo ufw allow 443/tcp

# iptables:
sudo iptables -I INPUT -p tcp --dport 443 -j ACCEPT

# Copy and run:
scp grevikt-gate root@YOUR_VPS_IP:/opt/grevikt-gate
ssh root@YOUR_VPS_IP "chmod +x /opt/grevikt-gate && sudo /opt/grevikt-gate"
```

The Gate connects back to the backend and registers. Use the VPS public IP as **Gate Host** in your implant build.

To run as a persistent service:

```bash
cat > /etc/systemd/system/grevikt-gate.service << 'EOF'
[Unit]
Description=Grevikt Gate
After=network.target

[Service]
ExecStart=/opt/grevikt-gate
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now grevikt-gate
```

---

### Method B: Cloudflare Quick Tunnel (no account needed)

Fastest way to get a Gate online. Install `cloudflared` on the machine running the Gate:

```bash
# Start Gate on a local HTTPS port
sudo ./grevikt-gate

# Open a Cloudflare tunnel:
cloudflared tunnel --config /dev/null --url https://localhost:443 --no-tls-verify
```

Cloudflare prints a public URL like:
```
https://random-words.trycloudflare.com
```

Use that domain as **Gate Host** in your implant build.

> Quick tunnels generate a new random domain every restart. For stable operations use a named tunnel (Method C) or a VPS.

---

### Method C: Cloudflare Named Tunnel (stable domain)

Gives you a permanent subdomain (e.g. `gate1.yourdomain.com`) that survives restarts. Requires a domain on Cloudflare.

```bash
cloudflared tunnel login
cloudflared tunnel create gate1

cat > ~/.cloudflared/gate1.yml << 'EOF'
tunnel: gate1
credentials-file: /root/.cloudflared/<TUNNEL_ID>.json

ingress:
  - service: https://localhost:443
    originRequest:
      noTLSVerify: true
EOF

cloudflared tunnel route dns gate1 gate1.yourdomain.com
cloudflared tunnel --config ~/.cloudflared/gate1.yml run gate1
```

Use `gate1.yourdomain.com` as **Gate Host** in your implant build.

---

### Method D: Nginx reverse proxy

TLS termination behind Nginx on port 443:

```bash
sudo apt install nginx certbot python3-certbot-nginx
sudo certbot --nginx -d gate1.yourdomain.com
```

Add to nginx config:
```nginx
server {
    listen 443 ssl;
    server_name gate1.yourdomain.com;

    ssl_certificate /etc/letsencrypt/live/gate1.yourdomain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/gate1.yourdomain.com/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
    }
}
```

Run the Gate on a local port, for example `127.0.0.1:9443` (not exposed publicly — Nginx fronts it).

---

## Step 4 — Configure implants to use the Gate

In the Build page:
- **Gate Host** → Gate's public address (VPS IP, Cloudflare domain, or your custom domain)
- **Port** → whatever port the Gate listens on publicly (typically 443)
- **Transport** → match what the Gate is configured to accept

For a TCP build, the Gate uses two ports. Set the implant ports to match:

| Gate setting | Implant setting |
|---|---|
| TCP exfil port (default 4443) | **Exfil port** |
| Shell port (default 4444) | **C2 port** (the shell port) |

A Gate that only forwards HTTP traffic needs no shell port. An implant with no Gate
is refused by the backend unless `DEV_DIRECT_CONNECT=1` is set. Use that flag for
local tests only, never on a server with real users.

---

## If a Gate is burned

If a Gate's IP or domain gets flagged or blocked:

1. Deploy a new Gate on a fresh VPS or tunnel
2. For sessions still alive: use **PATCH** in the C2 session sidebar to hotpatch the gate host without redeploying
3. Rebuild implants for any future deliveries pointing at the new Gate address

---

## Multiple Gates

Run one Gate per engagement or target group. If Gate A is burned, Gate B's sessions are unaffected. The backend supports unlimited simultaneous Gates.

For maximum resilience, build implants with **fallback transports** so they can switch protocols if the primary is blocked.
