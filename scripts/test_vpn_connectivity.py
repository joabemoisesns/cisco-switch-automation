import argparse
import json
import subprocess
import sys
from datetime import datetime


def ping_target(target_ip, count=3, timeout_sec=2):
    cmd = ["ping", "-c", str(count), "-W", str(timeout_sec), target_ip]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
    reachable = proc.returncode == 0
    summary = ""
    for line in proc.stdout.splitlines():
        if "packet loss" in line or "rtt " in line:
            summary = line.strip()
    return {
        "target": target_ip,
        "reachable": reachable,
        "summary": summary or proc.stderr.strip(),
    }


def main():
    parser = argparse.ArgumentParser(description="Valida conectividade do tunel IPsec (169.255.1.0/30 e LANs)")
    parser.add_argument("--peer-tunnel-ip", default="169.255.1.2")
    parser.add_argument("--remote-lan-probe", default="")
    parser.add_argument("--count", type=int, default=3)
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()

    checks = [ping_target(args.peer_tunnel_ip, count=args.count)]
    if args.remote_lan_probe:
        checks.append(ping_target(args.remote_lan_probe, count=args.count))

    all_ok = all(item["reachable"] for item in checks)
    report = {
        "timestamp_utc": datetime.utcnow().isoformat() + "Z",
        "status": "OK" if all_ok else "ALERT_TUNNEL_UNREACHABLE",
        "checks": checks,
    }

    if args.as_json:
        print(json.dumps(report, indent=2))
    else:
        print("[{}] {}".format(report["status"], report["timestamp_utc"]))
        for item in checks:
            print(" - {} -> reachable={} ({})".format(item["target"], item["reachable"], item["summary"]))

    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
