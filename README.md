# Project Mirage: High-End Stealth VPN (V2)

> **OpSec Level**: High  
> **Protocol**: VLESS + XTLS-Reality + Fragment + Vision + uTLS  
> **Infrastructure**: Docker / Sing-box / Hardened Alpine

---

## 🚀 Quick Start (Deployment)

### 1. Server Preparation (VPS)
*   **OS**: `Debian 12` or `Ubuntu 22.04+`.
*   **Docker**: Install Docker and Docker Compose.
    ```bash
    curl -fsSL https://get.docker.com | sh
    ```

### 2. Installation (One-Command-Deploy)
Mirage features an automated setup process. Simply run the deployment script:

```bash
cd mirage
chmod +x deploy.sh
./deploy.sh
```

**Automated Steps:**
1.  **Dependency Check**: Verifies that Docker is installed.
2.  **Config Generation**: Launches a setup wizard if keys are missing.
3.  **Kernel Tuning**: Applies BBR and TCP optimizations for better performance.
4.  **VPN Launch**: Starts the `mirage-vpn` core container.

---

## 🛠 Technology Stack

### 1. VLESS + XTLS-Reality (Stealth)
Uses **VLESS** for efficient data transmission and **Reality** to simulate standard TLS traffic by mirroring real certificates (e.g., Microsoft, Google), making the server invisible to DPI.

### 2. Packet Fragmentation (Anti-DPI)
Splits the TLS handshake into fragments to bypass advanced blocking systems (TSPU/GFW) that look for specific VPN patterns at the start of a connection.

### 3. Kernel Hardening (BBR + TFO)
The `sysctl_hardening.sh` script optimizes the host kernel:
*   **BBR**: Google's congestion control algorithm for maximum speed on high-latency links.
*   **TCP Fast Open (TFO)**: Reduces TLS handshake time.

---

## 📱 Client Applications

Ensure your client supports **Reality** and **Fragment** protocols:

*   **Android**: [v2rayNG](https://github.com/2dust/v2rayNG), [NekoBox](https://github.com/MatsuriDayo/NekoBoxForAndroid).
*   **iOS**: [V2Box](https://apps.apple.com/app/v2box-v2ray-client/id6446814690), [FoXray](https://apps.apple.com/app/foxray/id6448898396), [Shadowrocket](https://apps.apple.com/app/shadowrocket/id932747118).
*   **Desktop**: [Hiddify Next](https://github.com/hiddify/hiddify-next), [NekoRay](https://github.com/MatsuriDayo/nekoray).

---

## 🛡 Security (OpSec)

### Traffic Protection
*   **Encryption**: ChaCha20-Poly1305 / AES-256-GCM over TLS 1.3.
*   **PFS**: Keys change frequently to ensure past traffic remains secure even if the server is compromised.

### Container Security
*   **Rootless mode**: The container runs as a non-privileged user.
*   **ReadOnly FS**: The filesystem is locked to prevent unauthorized modifications.
*   **Minimal Capabilities**: Only essential Linux capabilities are granted.

---

## 🔧 Project Structure
```bash
.
├── config/             # Auto-generated configurations
├── docker/             # Dockerfile (Hardened Alpine)
├── scripts/
│   ├── auto_target.py  # Smart donor selection
│   ├── generate_docker.py # Config generator with fragmentation support
│   └── sysctl_hardening.sh # Kernel tuning script
└── docker-compose.yml  # Main orchestrator
```