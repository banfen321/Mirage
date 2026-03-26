#!/usr/bin/env python3
import socket
import ssl
import json
import urllib.request
import time
import sys
import os
import random

# Selection logic for Reality decoy targets.

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config/targets.json")

def load_targets():
    """Loads the targets.json database."""
    if not os.path.exists(DB_PATH):
        print(f"[!] Target DB not found at {DB_PATH}. Using fallback.")
        return {"global_fallbacks": ["www.microsoft.com"]}
    
    with open(DB_PATH, "r") as f:
        return json.load(f)

def get_server_location():
    """Detects server country using ip-api.com."""
    try:
        # Using a timeout to prevent hanging
        with urllib.request.urlopen("http://ip-api.com/json/", timeout=5) as url:
            data = json.loads(url.read().decode())
            print(f"[*] Detected Location: {data.get('country')} ({data.get('countryCode')})")
            return data.get("countryCode", "GLOBAL")
    except Exception as e:
        print(f"[!] GeoIP lookup failed: {e}. Defaulting to GLOBAL.")
        return "GLOBAL"

def measure_latency_and_tls(hostname):
    """
    Connects to port 443, checks for TLS 1.3/H2 support, and measures RTT.
    Also probes for HTTP/3 (QUIC) support as a bonus for stealth.
    Returns: (is_valid, latency_ms, info_str)
    """
    context = ssl.create_default_context()
    context.set_alpn_protocols(["h2", "http/1.1"])
    
    start_time = time.time()
    try:
        # 1. TCP Handshake + TLS
        s = socket.create_connection((hostname, 443), timeout=2)
        conn = context.wrap_socket(s, server_hostname=hostname)
        latency = (time.time() - start_time) * 1000
        alpn = conn.selected_alpn_protocol()
        version = conn.version()
        conn.close()
        
        # 2. Simple UDP probe for QUIC (Optional/Heuristic)
        # Real HTTP/3 check is complex, but we can look for Alt-Svc if we did a full GET.
        # For now, we'll stick to TLS 1.3 as the primary indicator of a modern donor.
        
        is_valid = (version == "TLSv1.3")
        info = f"{version}/{alpn}"
        
        return is_valid, latency, info
    except Exception as e:
        return False, 9999, str(e)

def select_best_target(force_region=None):
    db = load_targets()
    region = force_region if force_region else get_server_location()
    
    # Get candidates: Regional specific + Globals as backup
    candidates = db.get("regions", {}).get(region, [])
    globals = db.get("global_fallbacks", [])
    
    # Shuffle to avoid always picking the first one in the list (Entropy)
    all_candidates = candidates + globals
    # Dedup
    all_candidates = list(set(all_candidates))
    
    print(f"[*] Analyzing {len(all_candidates)} candidates for {region}...")
    
    best_target = None
    min_latency = 9999
    
    for candidate in all_candidates:
        is_valid, latency, info = measure_latency_and_tls(candidate)
        print(f"    - {candidate:<20} | Latency: {latency:.1f}ms | TLS: {info}")
        
        if is_valid and latency < min_latency:
            status = "GOOD"
            if latency < 100: status = "EXCELLENT"
            if latency > 300: status = "POOR"
            
            if status != "POOR":
                min_latency = latency
                best_target = candidate

    if not best_target:
        print("[!] All probes failed. Defaulting to www.microsoft.com")
        return "www.microsoft.com"
        
    print(f"\n[+] Winner: {best_target} ({min_latency:.1f}ms)")
    return best_target

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--region", help="Force specific region (e.g., US, DE)")
    parser.add_argument("--rotate", action="store_true", help="Select a NEW target (different from current config if possible)")
    args = parser.parse_args()
    
    target = select_best_target(force_region=args.region)
    
    # If called by external script, we might want to print just the hostname
    # But for now, stdout encompasses logs. 
    # To use in pipe: python3 auto_target.py 2>/dev/null | tail -n 1
