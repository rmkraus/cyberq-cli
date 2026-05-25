---
name: cyberq-cli
description: CLI client and Hermes skill for the CyberQ Wifi Temperature Controller — read temperatures, set setpoints, configure PID, scan WiFi, and manage email alerts.
---

# cyberq-cli — Hermes Agent Skill

CLI tool for the **CyberQ Wifi Temperature Controller** (BBQ/smoker PID controller).

## Install

```bash
pip install cyberq-cli
# or from source:
git clone https://github.com/rmkraus/cyberq-cli
cd cyberq-cli && pip install -e .
```

## Default Host

Set `CYBERQ_HOST` env var to avoid specifying `--host` on every command:

```bash
export CYBERQ_HOST=192.168.4.238
```

## Commands

| Command | Description |
|---------|-------------|
| `cyberq status` | Full device status (all probe temps, output%, system) |
| `cyberq status --json` | JSON output for parsing |
| `cyberq email-status` | Email config and alert stats |
| `cyberq cook-temp --temp 225` | Set cook probe to 225°F |
| `cyberq food-temp --probe 1 --temp 165` | Set food probe 1 to 165°F |
| `cyberq hold-temp --temp 200` | Set hold temperature to 200°F |
| `cyberq system-settings --lcd-bl 2` | Set LCD backlight (0=Off, 1=Always, 2=Auto, 3=Dim, 4=DimAuto) |
| `cyberq system-settings --alarm-beeper 1` | Turn on alarm beeper |
| `cyberq email-settings --smtp-host smtp.gmail.com --smtp-port 587` | Configure email |
| `cyberq email-settings --send-test` | Send a test email now |
| `cyberq reboot` | Reboot the device |
| `cyberq scan-wifi` | Scan for available WiFi networks |
| `cyberq wifi-settings --ssid MySSID --enc 3 --key password` | Set WiFi credentials |
| `cyberq control-settings --hold-temp 200 --ramp-target 2` | PID control parameters |
| `cyberq probe-name --type cook --name "Pit Boss"` | Name a probe |
| `cyberq timer --seconds 14400` | Set 4-hour countdown timer |

## Temperature Reference

- **Raw from device**: tenths of °F (e.g., 2250 = 225.0°F)
- **CLI accepts**: standard °F (int/float) — converts internally
- **Status codes**: 0=OK, 1=HIGH, 2=LOW, 3=DONE, 4=ERROR, 5=HOLD, 6=ALARM, 7=SHUTDOWN

## Common Workflows

### Monitor your smoker
```bash
cyberq status
# → Shows all probe temps, setpoints, heater output%, timer
```

### Check JSON for scripting
```bash
cyberq status --json | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('COOK_TEMP','?'))"
```

### Set and monitor
```bash
cyberq cook-temp --temp 225
cyberq food-temp --probe 2 --temp 160
cyberq timer --seconds 14400
```

### Configure WiFi
```bash
cyberq scan-wifi
cyberq wifi-settings --ssid "HomeNetwork" --enc 3 --key "password" --dhcp 1
```

### Email alerts
```bash
cyberq email-settings --smtp-host smtp.gmail.com --smtp-port 587 \
    --smtp-user you@gmail.com --smtp-pwd "app-password" \
    --smtp-to owner@email.com --smtp-subject "Smoker Alert" --smtp-interval 15
cyberq email-settings --send-test
```

## Pitfalls

- **No authentication by default** — device is controlled by anyone on the local network unless HTTP auth is configured in WiFi settings
- **Temperatures are tenths of °F** — 225°F = 2250 raw. The CLI handles conversion automatically
- **Form POST required** — this is an embedded device, not a REST API. All writes are HTML form POSTs
- **Connection errors** — the device can be slow to respond; consider the 30s timeout
- **Email SMTP password** — stored in plaintext on the device. Use app-specific passwords if required
