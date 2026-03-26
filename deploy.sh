#!/bin/bash

# Main deployment script for Project Mirage.

set -e

echo "--- Project Mirage: High-End Stealth VPN V2 ---"

# 1. Dependency Check
if ! command -v docker &> /dev/null; then
    echo "[!] Error: Docker is not installed. Please install it first."
    exit 1
fi

# 2. Build Services (Check if image exists)
if [[ "$(docker images -q mirage-vpn:latest 2> /dev/null)" == "" ]]; then
    echo "[*] Building Mirage image locally..."
    # Using --network=host is critical for Oracle Cloud/Restrictive environments
    docker build --network=host -t mirage-vpn:latest ./docker
else
    echo "[i] Mirage image already exists. Skipping build."
fi

# 3. Configuration Generation (if needed)
if [ ! -f "config/config.json" ]; then
    echo "[*] config/config.json not found. Running setup..."
    docker compose run --rm setup
else
    echo "[i] config/config.json already exists. Skipping setup."
fi

# 3. Kernel Optimizations
# Requires root privileges to write to /etc/sysctl.d/
echo "[*] Applying kernel optimizations..."
if [ "$EUID" -ne 0 ]; then
    sudo ./scripts/sysctl_hardening.sh
else
    ./scripts/sysctl_hardening.sh
fi

# 4. Final confirmation
echo ""
read -p "[?] Ready to launch VPN services? (y/N) " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "[*] Setup completed. You can start later with: docker compose up -d mirage"
    exit 0
fi

# 5. Launch
echo "[*] Starting containers..."
docker compose up -d mirage

echo ""
echo "[+] SUCCESS: Project Mirage is now active."
echo "[*] Log check: docker compose logs -f mirage"
