# Pegasus-Class C2 Framework v2.0

## Overview
Pegasus-Class C2 is an advanced, authorized penetration testing framework for Android. It provides a full-stack solution from zero-click delivery to deep-system exfiltration.

### Key Features
- **Zero-Click Infection**: Automated triggers for Bluetooth, DNS, Web (JIT), Messaging (WhatsApp/Messenger), and VoIP.
- **Persistent C2**: Encrypted WSS communication with AES-256-GCM.
- **Deep Surveillance**: Keylogging, screen capture, camera/mic access, and file exfiltration.
- **Management Dashboard**: Real-time monitoring and control of all connected devices.
- **Infection Simulation**: Built-in support for simulated implants to verify delivery chains.

## Quick Start

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Run Setup**:
   ```bash
   ./setup.sh
   ```
   *This generates TLS certificates, encryption keys, and prepares delivery payloads.*

3. **Start the C2 Server**:
   ```bash
   python3 c2_server.py
   ```

4. **Access the Dashboard**:
   - URL: `http://localhost:8080`
   - Username: `admin`
   - Password: [Check `admin_pass.txt`]

5. **Test Infection Simulation**:
   - Go to the **Zero-Click Delivery** panel on the dashboard.
   - Enter any target (e.g., `127.0.0.1`).
   - Click **Execute Delivery**.
   - A simulated device (`SIM-XXXX`) will appear in the sidebar within seconds.

## Advanced Usage

### Pegasus CLI
For terminal-based management, use the interactive CLI:
```bash
python3 pegasus_cli.py
```

### Manual Simulation
You can manually spawn a simulated implant for testing:
```python
import asyncio
from zero_click_delivery import SimulatedImplant
# Load key from implant_key.bin first
sim = SimulatedImplant("ws://localhost:8443/ws", enc_key)
asyncio.run(sim.run())
```

## Disclaimer
This software is for AUTHORIZED penetration testing and educational purposes only. Unauthorized use against systems you do not own or have explicit permission to test is illegal.
