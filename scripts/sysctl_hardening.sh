#!/bin/bash

# System optimization and kernel hardening script.

CONF_FILE="/etc/sysctl.d/99-mirage-tuning.conf"
FORCE_YES=false
if [[ "$1" == "--yes" ]]; then FORCE_YES=true; fi

echo "[*] Project Mirage: System Tuning"

# 1. Check if we are in a container (we shouldn't modify host sysctl from inside a non-privileged container)
if [ ! -f /proc/1/sched ] && [ ! -d /proc/sys/net/ipv4 ]; then
    echo "[!] Error: sysctl requires access to /proc. Run this with --privileged or on host."
    exit 1
fi

apply_tuning() {
    echo "[*] Creating/Updating $CONF_FILE..."
    cat <<EOF > "$CONF_FILE"
# --- Mirage Optmization Profile ---
net.ipv4.tcp_syncookies = 1
net.ipv4.tcp_rfc1337 = 1
net.ipv6.conf.all.disable_ipv6 = 1
net.ipv6.conf.default.disable_ipv6 = 1
net.core.default_qdisc = fq
net.ipv4.tcp_congestion_control = bbr
net.ipv4.tcp_fastopen = 3
net.ipv4.tcp_keepalive_time = 60
net.ipv4.tcp_keepalive_intvl = 10
net.ipv4.tcp_keepalive_probes = 6
net.ipv4.tcp_window_scaling = 1
net.core.rmem_max = 67108864
net.core.wmem_max = 67108864
net.ipv4.tcp_rmem = 4096 87380 67108864
net.ipv4.tcp_wmem = 4096 65536 67108864
net.ipv4.tcp_mtu_probing = 1
net.ipv4.tcp_notsent_lowat = 16384
fs.file-max = 1000000
# Keep unprivileged ports protected (default 1024)
net.ipv4.ip_unprivileged_port_start = 1024
EOF
    echo "[*] Reloading sysctl settings..."
    sysctl -p "$CONF_FILE" > /dev/null 2>&1 || true
    
    echo "[*] Setting up Port Redirection (443 -> 10443) and Firewall rules..."
    # Ensure BOTH ports are ACCEPTED.
    # 443 is the entry point, 10443 is where traffic lands after NAT REDIRECT
    iptables -I INPUT -p tcp --dport 443 -j ACCEPT 2>/dev/null || true
    iptables -I INPUT -p tcp --dport 10443 -j ACCEPT 2>/dev/null || true
    
    # Delete old redirection rule if exists to avoid duplication
    iptables -t nat -D PREROUTING -p tcp --dport 443 -j DIRECT 2>/dev/null || true # Legacy cleanup
    iptables -t nat -D PREROUTING -p tcp --dport 443 -j REDIRECT --to-port 10443 2>/dev/null || true
    iptables -t nat -A PREROUTING -p tcp --dport 443 -j REDIRECT --to-port 10443
    echo "[+] Configuration applied successfully."
}

# 2. Check if already applied and matches
if [ -f "$CONF_FILE" ]; then
    echo "[i] Optimization file already exists. Overwriting to ensure latest parameters."
fi

if [ "$FORCE_YES" = true ]; then
    apply_tuning
else
    read -p "[?] Apply Mirage kernel optimizations (BBR, TFO, Buffers)? (y/N) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        apply_tuning
    else
        echo "[*] Skipping sysctl changes."
    fi
fi

# 3. Verification
echo "[*] Verifying BBR..."
if sysctl net.ipv4.tcp_congestion_control | grep -q "bbr"; then
    echo "    - BBR: [ACTIVE]"
else
    echo "    - BBR: [INACTIVE] (Kernel might not support it, but TCP will still work)"
fi
