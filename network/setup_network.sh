#!/usr/bin/env bash
# Ubuntu Desktop with NetworkManager. Connect ONLY to the isolated lab switch.
# Find the wired device with: nmcli device status
# Preview DHCP: bash network/setup_network.sh enp3s0 --print-dhcp
# Set Ethernet: sudo bash network/setup_network.sh enp3s0 --apply
# Undo the lab profile: sudo nmcli connection delete lab-enp3s0
# Then reconnect your previous wired profile if needed.
set -euo pipefail

device=${1:-}
mode=${2:-}
if [[ $# != 2 || ! $device =~ ^[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,14}$ ||
      ( $mode != --print-dhcp && $mode != --apply ) ]]; then
    echo "Usage: bash $0 ETHERNET_DEVICE --print-dhcp | --apply" >&2
    exit 1
fi

# Run Python from the repository root so it can import the team's config.
cd -- "$(dirname -- "$0")/.."
settings=$(python3 -B - "$device" "$mode" <<'PY'
import sys
from ipaddress import IPv4Network
from pathlib import Path
from config import ADMIN_IP, SUBNET, DHCP_RANGE_START, DHCP_RANGE_END

network = IPv4Network(SUBNET)
if sys.argv[2] == "--print-dhcp":
    template = Path("network/dnsmasq.conf.example").read_text(encoding="utf-8")
    print(template.format(
        interface=sys.argv[1], admin_ip=ADMIN_IP, netmask=network.netmask,
        start=DHCP_RANGE_START, end=DHCP_RANGE_END,
        reserved1=network[10], reserved2=network[11],
        reserved3=network[12], reserved4=network[13],
    ))
else:
    print(f"{ADMIN_IP}/{network.prefixlen}", network)
PY
)

if [[ $mode == --print-dhcp ]]; then
    printf '%s\n' "$settings"
    exit 0
fi

read -r address subnet <<< "$settings"
if [[ $(nmcli -g GENERAL.TYPE device show "$device") != ethernet ]]; then
    echo "Select a wired Ethernet device from nmcli device status." >&2
    exit 1
fi

# Check narrower and broader routes too. The default route is normal for Wi-Fi.
ip -j -4 route show | python3 -B -c '
import json, sys
from ipaddress import IPv4Network

lab = IPv4Network(sys.argv[1])
device = sys.argv[2]
for route in json.load(sys.stdin):
    destination = route.get("dst", "default")
    if destination in ("default", "0.0.0.0/0") or route.get("dev") == device:
        continue
    if lab.overlaps(IPv4Network(destination, strict=False)):
        other = route.get("dev", "another route")
        sys.exit(f"Stopping: {lab} overlaps {destination} on {other}.")
' "$subnet" "$device"

# Keep the existing wired profile intact. Only activate the new one manually
# so a future connection to a different switch does not reuse the lab IP.
profile="lab-$device"
profiles=$(nmcli -g NAME connection show)
if grep -Fxq "$profile" <<< "$profiles"; then
    echo "Profile $profile already exists. Inspect it with nmcli connection show $profile" >&2
    echo "To reuse it, run: sudo nmcli connection up $profile ifname $device" >&2
    exit 1
fi

nmcli connection add type ethernet ifname "$device" con-name "$profile" \
    connection.autoconnect no ipv4.method manual ipv4.addresses "$address" \
    ipv4.never-default yes ipv6.method disabled
nmcli connection up "$profile" ifname "$device"
echo "Lab Ethernet active on $device at $address. DHCP has not been started."
