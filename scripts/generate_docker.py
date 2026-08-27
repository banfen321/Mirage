#!/usr/bin/env python3
import json
import os
import subprocess
import secrets
import uuid
import sys

import urllib.request

# Configuration generator for Sing-box Reality.

# Import auto_target logic (assuming it's in the same dir or handled via path)
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
try:
    import auto_target
except ImportError:
    print("[!] auto_target.py not found. Using default fallback.")
    auto_target = None

def generate_short_id():
    return secrets.token_hex(4)

def generate_keypair():
    """
    Attempts to generate keys using the local sing-box binary.
    """
    try:
        # Run reality-keypair directly
        cmd = ["sing-box", "generate", "reality-keypair"]
        output = subprocess.check_output(cmd).decode().strip()
        
        lines = output.splitlines()
        private_key = None
        public_key = None
        
        for line in lines:
            # Sing-box output format (1.10.x+):
            # PrivateKey: ...
            # PublicKey: ...
            if "PrivateKey" in line:
                private_key = line.split(":")[1].strip()
            if "PublicKey" in line:
                public_key = line.split(":")[1].strip()
                
        if private_key and public_key:
            return private_key, public_key
    except Exception as e:
        print(f"[!] Local sing-box keygen failed: {e}")
        
    return "REPLACE_ME_PRIVATE_KEY", "REPLACE_ME_PUBLIC_KEY"

def get_public_ip():
    """Detects server public IP."""
    try:
        with urllib.request.urlopen("https://api64.ipify.org?format=json", timeout=5) as url:
            data = json.loads(url.read().decode())
            return data.get("ip")
    except Exception:
        return ""

YOUTUBE_DOMAINS = [
    "youtube.com",
    "youtu.be",
    "googlevideo.com",
    "ytimg.com",
    "youtubei.googleapis.com",
    "youtube-nocookie.com",
    "youtubekids.com",
]


def create_server_config(users, private_key, dest_sni, short_ids):
    inbound = {
        "type": "vless",
        "tag": "vless-in",
        "listen": "::",
        "listen_port": 10443,
        "users": users,
        "tls": {
            "enabled": True,
            "server_name": dest_sni,
            "reality": {
                "enabled": True,
                "handshake": {
                    "server": dest_sni,
                    "server_port": 443
                },
                "private_key": private_key,
                "short_id": short_ids
            }
        }
    }
    
    config = {
        "log": {
            "level": "warn",
            "timestamp": True
        },
        "dns": {
            "servers": [
                {
                    "tag": "local",
                    "type": "local"
                }
            ]
        },
        "inbounds": [inbound],
        "outbounds": [
            {"type": "direct", "tag": "direct"},
            {"type": "block", "tag": "block"}
        ],
        "route": {
            "rules": [
                # Self-imposed YouTube block. Server-side so it applies to
                # every client of this proxy, regardless of their own config.
                {"domain_suffix": YOUTUBE_DOMAINS, "action": "reject"}
            ]
        }
    }
    return config


def create_client_json(uuid, name, server_ip, server_port, public_key, short_id, sni, fingerprint="chrome"):
    """
    Generates a full Sing-box Client Config (JSON).
    Includes Split Tunneling and Fragmentation for Anti-DPI.
    """
    return {
        "log": {"level": "warn", "timestamp": True},
        "dns": {
            "servers": [
                {"tag": "google", "address": "udp://8.8.8.8", "detour": "proxy"},
                {"tag": "local", "address": "local", "detour": "direct"}
            ],
            "rules": [
                {"outbound": "any", "server": "local"}
            ]
        },
        "inbounds": [
            {
                "type": "tun",
                "tag": "tun-in",
                "interface_name": "tun0",
                "inet4_address": "172.19.0.1/30",
                "auto_route": True,
                "strict_route": True
            }
        ],
        "outbounds": [
            {
                "type": "vless",
                "tag": "proxy",
                "server": server_ip,
                "server_port": server_port,
                "uuid": uuid,
                "flow": "xtls-rprx-vision",
                "packet_encoding": "xudp",
                "tls": {
                    "enabled": True,
                    "server_name": sni,
                    "utls": {"enabled": True, "fingerprint": fingerprint},
                    "reality": {
                        "enabled": True,
                        "public_key": public_key,
                        "short_id": short_id
                    }
                },
                "multiplex": {
                    "enabled": True,
                    "protocol": "smux",
                    "max_connections": 8,
                    "min_streams": 4,
                    "padding": True
                }
            },
            {
                "type": "fragment",
                "tag": "fragment-out",
                "method": "tlshello",
                "length": "100-200",
                "interval": "10-20"
            },
            {"type": "direct", "tag": "direct"},
            {"type": "block", "tag": "block"}
        ],
        "route": {
            "rules": [
                {"protocol": "dns", "outbound": "proxy"},
                {"geosite": "category-ads-all", "outbound": "block"},
                # Apply fragmentation to the proxy outbound
                {"outbound": "proxy", "protocol": "tls", "action": "hijack", "next": "fragment-out"},
                {"geoip": ["private", "cn", "ru"], "outbound": "direct"}
            ],
            "auto_detect_interface": True
        }
    }

def main():
    print("--- Mirage Configuration Generator ---")
    
    # 1. Select Target
    manual_sni = input("Enter decoy SNI (e.g. www.mi.com) or leave blank for auto-detect: ").strip()
    if manual_sni:
        dest_sni = manual_sni
        print(f"[*] Using manual decoy: {dest_sni}")
    elif auto_target:
        dest_sni = auto_target.select_best_target()
    else:
        dest_sni = input("Enter Target SNI (e.g. www.microsoft.com): ").strip()

    detected_ip = get_public_ip()
    ip_prompt = f"Enter Server Public IP (default {detected_ip}): " if detected_ip else "Enter Server Public IP: "
    server_ip = input(ip_prompt).strip() or detected_ip
    
    if not server_ip:
        print("[!] Fatal: Server Public IP is required.")
        sys.exit(1)
        
    # 2. Generate Keys
    print("[*] Generating Keys...")
    private_key, public_key = generate_keypair()
    short_ids = [generate_short_id() for _ in range(4)]
    
    # 3. Create Users
    try:
        num_users = int(input("How many users to generate? (default 1): ") or 1)
    except:
        num_users = 1
        
    users = []
    client_profiles_links = []
    client_json_files = []
    
    config_dir = "../config"
    os.makedirs(config_dir, exist_ok=True)

    for i in range(num_users):
        custom_name = input(f"Enter name for user {i+1} (default 'mirage-{i+1}'): ").strip()
        u_name = custom_name if custom_name else f"mirage-{i+1}"
        u_uuid = str(uuid.uuid4())
        users.append({"uuid": u_uuid, "flow": "xtls-rprx-vision", "name": u_name})
        
        # Helper: VLESS Link (with Fragment and Multiplexing)
        # Note: link format varies by client, but common parameters are used here.
        link = (f"vless://{u_uuid}@{server_ip}:443?security=reality&encryption=none"
                f"&pbk={public_key}&headerType=none&fp=chrome&type=tcp"
                f"&flow=xtls-rprx-vision&sni={dest_sni}&sid={short_ids[0]}&spx=%2F"
                f"&fragment=100-200,10-20,tlshello" # Fragment param for some clients
                f"&mux=1#{u_name}")
        client_profiles_links.append(link)

        # Helper: JSON Profile
        c_json = create_client_json(u_uuid, u_name, server_ip, 443, public_key, short_ids[0], dest_sni)
        json_filename = f"client_{u_name}.json"
        with open(f"{config_dir}/{json_filename}", "w") as f:
            json.dump(c_json, f, indent=2)
        client_json_files.append(json_filename)

    # 4. Write Server Config
    server_conf = create_server_config(users, private_key, dest_sni, short_ids)
    with open(f"{config_dir}/config.json", "w") as f:
        json.dump(server_conf, f, indent=2)
    print(f"[+] Server config saved to {config_dir}/config.json")
    
    # 5. Docker Compose is now static.
    print("[*] skipping docker-compose.yml generation (using static master file).")
    
    # 6. Output Client Links
    print("\n--- CLIENT LINKS (For Apps) ---")
    if "REPLACE_ME" in public_key:
        print("[!] WARNING: Keys were not generated strictly. Replace placeholders!")
    
    for link in client_profiles_links:
        print(f"[{link.split('#')[-1]}]")
        print(link)
        print("-" * 20)

    print("\n--- CLIENT JSON FILES (Advanced) ---")
    print(f"Generated {len(client_json_files)} JSON profiles in {config_dir}/")
    print("Import these .json files into 'Sing-box' app for full Split Tunneling support.")


if __name__ == "__main__":
    main()
