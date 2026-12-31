#!/usr/bin/env bash
# Generates the Ed25519 SSH keypair used by the Admin PC to manage lab PCs.

set -euo pipefail

# Locate project root (one directory up from scripts/) so it works from anywhere
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
KEY_DIR="${PROJECT_ROOT}/keys"
KEY_FILE="${KEY_DIR}/lab_admin_ed25519"

# Create keys/ directory with owner-only permissions
mkdir -p "${KEY_DIR}"
chmod 700 "${KEY_DIR}"

# Prevent accidentally wiping a key already deployed to lab PCs
if [[ -f "${KEY_FILE}" && "${1:-}" != "--force" ]]; then
    echo "SSH key already exists at: ${KEY_FILE}"
    echo "Run './scripts/generate_keys.sh --force' only if you need to replace it."
    echo ""
    echo "Current public key (${KEY_FILE}.pub):"
    cat "${KEY_FILE}.pub"
    exit 0
fi

rm -f "${KEY_FILE}" "${KEY_FILE}.pub"

echo "Generating Ed25519 SSH keypair for Lab Admin PC..."
ssh-keygen -t ed25519 -f "${KEY_FILE}" -N "" -C "lab-admin@192.168.10.1"

# Enforce strict permissions required by OpenSSH
chmod 600 "${KEY_FILE}"
chmod 644 "${KEY_FILE}.pub"

echo ""
echo "Keypair ready! Copy the public key line below onto target lab PCs:"
echo "------------------------------------------------------------------"
cat "${KEY_FILE}.pub"
echo "------------------------------------------------------------------"