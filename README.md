# Pegasus-Class C2 Framework v2.0
Authorized Penetration Testing Framework

## Features
- **WSS Encrypted C2**: Secure communication on port 8443.
- **Advanced Management Dashboard**: Real-time monitoring and control on port 8080.
- **Zero-Click Delivery Engine**: Multiple infection vectors including Bluetooth, DNS, and Messaging.
- **Kernel-Level Exploitation**: Advanced privilege escalation and SELinux bypass.

## Quick Start
1. Install dependencies: `pip install -r requirements.txt`
2. Initialize environment: `./setup.sh`
3. Start C2 server: `python3 c2_server.py`
4. Access dashboard at `http://localhost:8080` (Check `admin_pass.txt` for password)

## Usage
Refer to [GUIDE.md](GUIDE.md) for detailed instructions on exploit delivery and device management.
