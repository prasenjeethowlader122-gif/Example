#!/bin/bash
#
# setup.sh — Pegasus-Class C2 Framework v2.0
# Modular structure initialization script
#

set -e

CYAN='\033[0;36m'
GREEN='\033[0;32m'
NC='\033[0m'

echo -e "${CYAN}Initializing NSO-Pegasus-Mirror Framework...${NC}"

# Ensure directories exist
mkdir -p patn delivery sms_engine mqtt_c2 implants/ios implants/android hooks collection encryption exploits core web data database certs

# Initialize Python environment
pip install -r requirements.txt

# Generate SSL certificates
if [ ! -f certs/c2.crt ]; then
    echo -e "${CYAN}[*] Generating self-signed TLS certificates...${NC}"
    openssl req -x509 -newkey rsa:4096 -keyout certs/c2.key -out certs/c2.crt -days 365 -nodes -subj "/C=US/ST=California/L=San Francisco/O=NSO/CN=localhost" 2>/dev/null
fi

# Initialize Database
mkdir -p database

# Generate initial configs
cat > data/config.json << EOC
{
    "version": "2.0.0",
    "network": "PATN",
    "encryption": "AES-256-GCM",
    "c2_router": "enabled"
}
EOC

echo -e "${GREEN}[+] Setup complete. Start the C2 server with: PYTHONPATH=. python3 c2_server.py${NC}"
