#!/usr/bin/env python3
"""cyberq-cli — CLI client for the CyberQ Wifi Temperature Controller.

Interacts with the CyberQ Wifi temperature controller's web interface to
read temperatures, set setpoints, configure system settings, and more.

All temperatures from the device come in tenths of degrees Fahrenheit.
Conversion:  °F = raw / 10,  raw = °F × 10

Status codes:
    0 = OK
    1 = HIGH
    2 = LOW
    3 = DONE
    4 = ERROR
    5 = HOLD
    6 = ALARM
    7 = SHUTDOWN
"""

import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

__all__ = [
    "STATUS_CODES",
    "fetch_status",
    "fetch_email_status",
    "format_temperature",
    "format_status_code",
    "set_cook_temp",
    "set_food_temp",
    "set_hold_temp",
    "set_system_settings",
    "set_email_settings",
    "reboot_device",
    "scan_wifi",
    "set_wifi_settings",
]

API_URL = "http://{host}"
TIMEOUT = 30  # seconds for API requests

STATUS_CODES = {
    0: "OK",
    1: "HIGH",
    2: "LOW",
    3: "DONE",
    4: "ERROR",
    5: "HOLD",
    6: "ALARM",
    7: "SHUTDOWN",
}


def format_temperature(raw_value, units="F"):
    """Convert raw tenths-Fahrenheit value to a human-readable string.

    Args:
        raw_value: Integer raw temperature from device (tenths of °F).
        units: 'F' for Fahrenheit, 'C' for Celsius.

    Returns:
        Formatted temperature string like '225.0°F' or '107.2°C'.
    """
    if raw_value is None or raw_value == -999:
        return "N/A"
    fahrenheit = raw_value / 10.0
    if units.upper() == "C":
        celsius = (fahrenheit - 32.0) * 5.0 / 9.0
        return f"{celsius:.1f}°C"
    return f"{fahrenheit:.1f}°F"


def format_status_code(code):
    """Convert numeric status code to readable string.

    Args:
        code: Numeric status code from device.

    Returns:
        Status description string (e.g. 'OK', 'HIGH', 'ERROR').
    """
    if code is None:
        return "UNKNOWN"
    return STATUS_CODES.get(code, f"UNKNOWN({code})")


def _build_url(host, path=""):
    """Build full device URL from host and optional path."""
    base = API_URL.format(host=host)
    if path:
        return f"{base}/{path}"
    return base


def _post_xml(host, path, body="IGNOREDTAG=0", return_type="text"):
    """Make a POST request to an XML endpoint.

    Args:
        host: Device IP address or hostname.
        path: XML endpoint path (e.g. 'status.xml').
        body: POST body data.
        return_type: 'xml' returns parsed ElementTree, 'text' returns raw string.

    Returns:
        Parsed XML ElementTree or raw response text.
    """
    url = _build_url(host, path)
    data = body.encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("User-Agent", "cyberq-cli/1.0")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            raw = resp.read().decode("utf-8")
            if return_type == "xml":
                return ET.fromstring(raw)
            return raw
    except urllib.error.URLError as e:
        print(f"Error: Failed to connect to {url} — {e}", file=sys.stderr)
        sys.exit(1)


def _post_form(host, path, form_data, return_type="text"):
    """Make a POST request to an HTML form page.

    Args:
        host: Device IP address or hostname.
        path: Form page path (e.g. 'control.htm').
        form_data: Dict of form field name → value.
        return_type: 'xml' returns parsed ElementTree, 'text' returns raw string.

    Returns:
        Parsed XML ElementTree or raw response text.
    """
    url = _build_url(host, path)
    # Combine incoming form_data with a default POST body
    combined = {}
    combined.update(form_data)
    if "IGNOREDTAG" not in combined:
        combined["IGNOREDTAG"] = "0"
    data = urllib.parse.urlencode(combined).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("User-Agent", "cyberq-cli/1.0")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            raw = resp.read().decode("utf-8")
            if return_type == "xml":
                return ET.fromstring(raw)
            return raw
    except urllib.error.URLError as e:
        print(f"Error: Failed to connect to {url} — {e}", file=sys.stderr)
        sys.exit(1)


def fetch_status(host, json_output=False):
    """Fetch and display full device status.

    Args:
        host: Device IP address or hostname.
        json_output: If True, output raw JSON to stdout.
    """
    root = _post_xml(host, "status.xml", return_type="xml")

    status = {}
    for child in root:
        status[child.tag] = child.text

    if json_output:
        print(json.dumps(status, indent=2))
        return

    # Parse key fields
    cook_temp = int(status.get("COOK_TEMP", -999))
    food1_temp = int(status.get("FOOD1_TEMP", -999))
    food2_temp = int(status.get("FOOD2_TEMP", -999))
    food3_temp = int(status.get("FOOD3_TEMP", -999))

    cook_status = int(status.get("COOK_STATUS", -1))
    food1_status = int(status.get("FOOD1_STATUS", -1))
    food2_status = int(status.get("FOOD2_STATUS", -1))
    food3_status = int(status.get("FOOD3_STATUS", -1))

    cook_set = int(status.get("COOK_SET", -999))
    food1_set = int(status.get("FOOD1_SET", -999))
    food2_set = int(status.get("FOOD2_SET", -999))
    food3_set = int(status.get("FOOD3_SET", -999))

    cook_name = status.get("COOK_NAME", "")
    food1_name = status.get("FOOD1_NAME", "")
    food2_name = status.get("FOOD2_NAME", "")
    food3_name = status.get("FOOD3_NAME", "")

    timer_cur = status.get("TIMER_CURR", "00:00:00")
    timer_status = int(status.get("TIMER_STATUS", 0))
    output_pct = int(status.get("OUTPUT_PERCENT", 0))

    timer_status_label = format_status_code(timer_status)
    if timer_status == 0:
        timer_status_label = "OFF"

    deg_units = int(status.get("DEG_UNITS", 1))
    unit_sym = "°C" if deg_units == 0 else "°F"

    print(f"{'═' * 55}", file=sys.stderr)
    print(f"  CyberQ Wifi — Device Status", file=sys.stderr)
    print(f"{'═' * 55}", file=sys.stderr)

    # Firmware
    fw_ver = status.get("FIRMWARE_VER", "N/A")
    mac = status.get("MAC_ADDR", "N/A")
    ip_addr = status.get("IP_ADDR", "N/A")
    ssid = status.get("SSID", "N/A")
    print(f"  Firmware: {fw_ver}  |  MAC: {mac}  |  IP: {ip_addr}", file=sys.stderr)
    print(f"  WiFi: {ssid}", file=sys.stderr)
    print(file=sys.stderr)

    # Cook probe
    print(f"  {'─' * 55}", file=sys.stderr)
    name_label = f"  {cook_name} (Cook):" if cook_name else "  Cook Probe:"
    print(f"{name_label}", file=sys.stderr)
    print(f"    Temperature: {format_temperature(cook_temp, unit_sym)}", file=sys.stderr)
    print(f"    Setpoint:    {format_temperature(cook_set, unit_sym)}", file=sys.stderr)
    print(f"    Status:      {format_status_code(cook_status)}", file=sys.stderr)
    print(file=sys.stderr)

    # Food probes
    for i in range(1, 4):
        temp = int(status.get(f"FOOD{i}_TEMP", -999))
        setp = int(status.get(f"FOOD{i}_SET", -999))
        code = int(status.get(f"FOOD{i}_STATUS", -1))
        fname = status.get(f"FOOD{i}_NAME", "")
        name_label = f"  {fname} (Food{i}):" if fname else f"  Food Probe {i}:"
        print(f"{name_label}", file=sys.stderr)
        print(f"    Temperature: {format_temperature(temp, unit_sym)}", file=sys.stderr)
        print(f"    Setpoint:    {format_temperature(setp, unit_sym)}", file=sys.stderr)
        print(f"    Status:      {format_status_code(code)}", file=sys.stderr)
        print(file=sys.stderr)

    # System info
    print(f"  {'─' * 55}", file=sys.stderr)
    print(f"  System:", file=sys.stderr)
    print(f"    Heater Output:  {output_pct}%", file=sys.stderr)
    print(f"    Hold Temp:      {format_temperature(int(status.get('COOKHOLD', -999)), unit_sym)}", file=sys.stderr)
    print(f"    Timer:          {timer_cur}  ({timer_status_label})", file=sys.stderr)
    print(f"    Cycle Time:     {status.get('COOK_CYCTIME', 'N/A')} min", file=sys.stderr)
    print(f"    PID Band:       {status.get('COOK_PROPBAND', 'N/A')}°F (tenths)", file=sys.stderr)
    ramp_val = int(status.get('COOK_RAMP', 0))
    ramp_labels = {0: "Off", 1: "Food1", 2: "Food2", 3: "Food3"}
    print(f"    Ramp Target:    {ramp_labels.get(ramp_val, 'Unknown')}", file=sys.stderr)
    fan_fault = int(status.get('FAN_SHORTED', 0))
    print(f"    Fan Fault:      {'YES' if fan_fault else 'No'}", file=sys.stderr)
    print(f"{'═' * 55}", file=sys.stderr)


def fetch_email_status(host, json_output=False):
    """Fetch and display email configuration/alert status.

    Args:
        host: Device IP address or hostname.
        json_output: If True, output raw JSON to stdout.
    """
    root = _post_xml(host, "email.xml", return_type="xml")

    status = {}
    for child in root:
        status[child.tag] = child.text

    if json_output:
        print(json.dumps(status, indent=2))
        return

    smtp_host = status.get("SMTP_HOST", "N/A")
    smtp_port = status.get("SMTP_PORT", "N/A")
    smtp_alert = status.get("SMTP_ALERT", "0")
    attempts = status.get("EMAIL_ATTEMPTS", "0")
    success = status.get("EMAIL_SUCCESS", "0")
    interval = status.get("SMTP_INTERVAL", "0")

    print(f"{'═' * 55}", file=sys.stderr)
    print(f"  CyberQ Wifi — Email Configuration", file=sys.stderr)
    print(f"{'═' * 55}", file=sys.stderr)
    print(f"  SMTP Server:  {smtp_host}:{smtp_port}", file=sys.stderr)
    print(f"  Alert Interval: {interval} min" if int(interval) > 0 else "  Alert Interval: OFF", file=sys.stderr)
    print(f"  Alert Throttle: {smtp_alert} min", file=sys.stderr)
    print(f"  Email Attempts: {attempts}", file=sys.stderr)
    print(f"  Email Success:  {success}", file=sys.stderr)
    print(f"{'═' * 55}", file=sys.stderr)


def set_cook_temp(host, temp_f, json_output=False):
    """Set cook probe temperature setpoint.

    Args:
        host: Device IP address or hostname.
        temp_f: Target temperature in Fahrenheit (float or int).
        json_output: If True, output JSON result to stdout.
    """
    form_data = {
        "COOK_SET": str(int(temp_f * 10)),
        "EEAUTOFLUSH": "1",
    }
    resp = _post_form(host, "", form_data)
    result = {"action": "set_cook_temp", "host": host, "target_temp_f": temp_f, "status": "ok"}
    if json_output:
        print(json.dumps(result, indent=2))
    else:
        print(f"Set cook temperature to {temp_f:.1f}°F", file=sys.stderr)


def set_food_temp(host, probe, temp_f, json_output=False):
    """Set a food probe temperature setpoint.

    Args:
        host: Device IP address or hostname.
        probe: Food probe number (1, 2, or 3).
        temp_f: Target temperature in Fahrenheit (float or int).
        json_output: If True, output JSON result to stdout.
    """
    if probe not in (1, 2, 3):
        print(f"Error: probe must be 1, 2, or 3", file=sys.stderr)
        sys.exit(1)

    form_data = {
        f"FOOD{probe}_SET": str(int(temp_f * 10)),
        "EEAUTOFLUSH": "1",
    }
    resp = _post_form(host, "", form_data)
    result = {"action": "set_food_temp", "host": host, "probe": probe, "target_temp_f": temp_f, "status": "ok"}
    if json_output:
        print(json.dumps(result, indent=2))
    else:
        print(f"Set food probe {probe} temperature to {temp_f:.1f}°F", file=sys.stderr)


def set_hold_temp(host, temp_f, json_output=False):
    """Set the hold temperature.

    Args:
        host: Device IP address or hostname.
        temp_f: Hold temperature in Fahrenheit (float or int).
        json_output: If True, output JSON result to stdout.
    """
    form_data = {
        "COOKHOLD": str(int(temp_f * 10)),
        "EEAUTOFLUSH": "1",
    }
    resp = _post_form(host, "control.htm", form_data)
    result = {"action": "set_hold_temp", "host": host, "target_temp_f": temp_f, "status": "ok"}
    if json_output:
        print(json.dumps(result, indent=2))
    else:
        print(f"Set hold temperature to {temp_f:.1f}°F", file=sys.stderr)


def set_system_settings(host, lcd_bl=None, lcd_contrast=None, alarm_beeper=None, key_beeper=None, json_output=False):
    """Set system settings (LCD, beeper, etc.).

    Args:
        host: Device IP address or hostname.
        lcd_bl: LCD backlight mode (0=Off, 1=Always On, 2=Auto, 3=Dim Always, 4=Dim Auto).
        lcd_contrast: LCD contrast level (1-10).
        alarm_beeper: Alarm beeper (0=Off, 1=On).
        key_beeper: Key click beeper (0=Off, 1=On).
        json_output: If True, output JSON result to stdout.
    """
    form_data = {}
    if lcd_bl is not None:
        form_data["LCD_BL"] = str(lcd_bl)
    if lcd_contrast is not None:
        form_data["LCD_CON"] = str(lcd_contrast)
    if alarm_beeper is not None:
        form_data["ALARM_BEEP"] = str(alarm_beeper)
    if key_beeper is not None:
        form_data["KEY_BEEP"] = str(key_beeper)

    if not form_data:
        print("Error: at least one setting must be specified", file=sys.stderr)
        sys.exit(1)

    form_data["EEAUTOFLUSH"] = "1"
    resp = _post_form(host, "system.htm", form_data)
    result = {"action": "set_system_settings", "host": host, "settings": form_data, "status": "ok"}
    if json_output:
        print(json.dumps(result, indent=2))
    else:
        settings_str = ", ".join(f"{k}={v}" for k, v in form_data.items())
        print(f"Updated system settings: {settings_str}", file=sys.stderr)


def set_email_settings(host, smtp_host=None, smtp_port=None, smtp_user=None,
                       smtp_pwd=None, smtp_to=None, smtp_from=None, smtp_subject=None,
                       smtp_alert_interval=None, send_test=None, json_output=False):
    """Configure email alert settings.

    Args:
        host: Device IP address or hostname.
        smtp_host: SMTP server hostname or IP.
        smtp_port: SMTP server port.
        smtp_user: SMTP authentication username.
        smtp_pwd: SMTP authentication password.
        smtp_to: Recipient email address.
        smtp_from: Sender email address.
        smtp_subject: Alert email subject line.
        smtp_alert_interval: Alert interval in minutes (0=off).
        send_test: If True, send a test email now.
        json_output: If True, output JSON result to stdout.
    """
    form_data = {}
    if smtp_host is not None:
        form_data["SMTP_HOST"] = smtp_host
    if smtp_port is not None:
        form_data["SMTP_PORT"] = str(smtp_port)
    if smtp_user is not None:
        form_data["SMTP_USER"] = smtp_user
    if smtp_pwd is not None:
        form_data["SMTP_PWD"] = smtp_pwd
    if smtp_to is not None:
        form_data["SMTP_TO"] = smtp_to
    if smtp_from is not None:
        form_data["SMTP_FROM"] = smtp_from
    if smtp_subject is not None:
        form_data["SMTP_SUBJ"] = smtp_subject
    if smtp_alert_interval is not None:
        form_data["SMTP_ALERT"] = str(smtp_alert_interval)
    if send_test:
        form_data["SMTP_NOW"] = "1"

    if not form_data:
        print("Error: at least one setting must be specified", file=sys.stderr)
        sys.exit(1)

    form_data["EEAUTOFLUSH"] = "1"
    resp = _post_form(host, "email.htm", form_data)
    result = {"action": "set_email_settings", "host": host, "settings_count": len(form_data), "status": "ok"}
    if json_output:
        print(json.dumps(result, indent=2))
    else:
        print(f"Updated {len(form_data)} email setting(s)", file=sys.stderr)
    if send_test:
        print("Test email sent", file=sys.stderr)


def reboot_device(host, json_output=False):
    """Reboot the device.

    Args:
        host: Device IP address or hostname.
        json_output: If True, output JSON result to stdout.
    """
    form_data = {"RESET_CPU": "1"}
    resp = _post_form(host, "reboot.htm", form_data)
    result = {"action": "reboot", "host": host, "status": "ok"}
    if json_output:
        print(json.dumps(result, indent=2))
    else:
        print("Reboot command sent to device", file=sys.stderr)


def scan_wifi(host, json_output=False):
    """Scan for available WiFi networks.

    Args:
        host: Device IP address or hostname.
        json_output: If True, output JSON result to stdout.

    Returns:
        List of dicts with keys: SSID, RSSI, CHANNEL, SECURITY, MAC
    """
    # Start the scan
    form_data = {"WIFI_SCAN_START": "1"}
    _post_form(host, "scan.htm", form_data)

    # Wait for scan to complete, then read results
    import time
    time.sleep(2)

    resp = _post_form(host, "scan.htm", return_type="text")
    results = []

    # Parse WiFi scan results from the HTML response
    import re
    ssid_pattern = re.compile(r'<td[^>]*>([^<]+)</td>\s*<td[^>]*>(-?\d+)</td>\s*<td[^>]*>([^<]*)</td>\s*<td[^>]*>([^<]*)</td>\s*<td[^>]*>([^<]*)</td>')
    for match in ssid_pattern.finditer(resp):
        ssid, rssi, channel, security, mac = match.groups()
        results.append({
            "ssid": ssid.strip(),
            "rssi": int(rssi),
            "channel": channel.strip(),
            "security": security.strip(),
            "mac": mac.strip(),
        })

    if json_output:
        print(json.dumps({"action": "scan_wifi", "host": host, "networks": results}, indent=2))
    else:
        print(f"{'=' * 55}", file=sys.stderr)
        print(f"  Available WiFi Networks ({len(results)} found)", file=sys.stderr)
        print(f"{'=' * 55}", file=sys.stderr)
        for net in results:
            rssi_label = "Excellent" if net["rssi"] > -50 else "Good" if net["rssi"] > -65 else "Fair" if net["rssi"] > -75 else "Weak"
            print(f"  {net['ssid']:<25s} RSSI: {net['rssi']:>4} dBm  {rssi_label:>8s}  CH:{net['channel']}  {net['security']}", file=sys.stderr)
        print(f"{'=' * 55}", file=sys.stderr)

    return results


def set_wifi_settings(host, wifi_profile=None, ssid=None, wifi_enc=None,
                      wifi_key=None, dhcp=None, static_ip=None, static_gw=None,
                      static_nm=None, static_dns=None, json_output=False):
    """Configure WiFi settings.

    Args:
        host: Device IP address or hostname.
        wifi_profile: WiFi profile (0=Home, 1=Away).
        ssid: Network SSID.
        wifi_enc: Encryption type (0=None, 1=WEP, 2=WPA, 3=WPA2).
        wifi_key: WiFi password.
        dhcp: Use DHCP (0=Off, 1=On).
        static_ip: Static IP address (required if dhcp=0).
        static_gw: Gateway (required if dhcp=0).
        static_nm: Netmask (required if dhcp=0).
        static_dns: DNS server (required if dhcp=0).
        json_output: If True, output JSON result to stdout.
    """
    form_data = {}
    if wifi_profile is not None:
        form_data["MULTI_WIFI_CHOICE"] = str(wifi_profile)
    if ssid is not None:
        form_data["SSID"] = ssid
    if wifi_enc is not None:
        form_data["WIFI_ENC"] = str(wifi_enc)
    if wifi_key is not None:
        form_data["WIFI_KEY"] = wifi_key
    if dhcp is not None:
        form_data["DHCP"] = str(dhcp)
    if static_ip is not None:
        form_data["IP"] = static_ip
    if static_gw is not None:
        form_data["GW"] = static_gw
    if static_nm is not None:
        form_data["NM"] = static_nm
    if static_dns is not None:
        form_data["DNS"] = static_dns

    if not form_data:
        print("Error: at least one WiFi setting must be specified", file=sys.stderr)
        sys.exit(1)

    form_data["EEAUTOFLUSH"] = "1"
    resp = _post_form(host, "wifi.htm", form_data)
    result = {"action": "set_wifi_settings", "host": host, "settings_count": len(form_data), "status": "ok"}
    if json_output:
        print(json.dumps(result, indent=2))
    else:
        print(f"Updated {len(form_data)} WiFi setting(s)", file=sys.stderr)


def set_control_settings(host, hold_temp=None, timeout_action=None, alarm_dev=None,
                         ramp_target=None, open_detect=None, cycle_time=None,
                         prop_band=None, json_output=False):
    """Set control/PID parameters.

    Args:
        host: Device IP address or hostname.
        hold_temp: Hold temperature in °F.
        timeout_action: Timeout action (0=None, 1=Hold, 2=Alarm, 3=Shutdown).
        alarm_dev: Alarm deviation threshold (tenths °F).
        ramp_target: Ramp target (0=Off, 1=Food1, 2=Food2, 3=Food3).
        open_detect: Open probe detection (0=Off, 1=On).
        cycle_time: PID cycle time in minutes.
        prop_band: PID proportional band (tenths °F).
        json_output: If True, output JSON result to stdout.
    """
    form_data = {}
    if hold_temp is not None:
        form_data["COOKHOLD"] = str(int(hold_temp * 10))
    if timeout_action is not None:
        form_data["TIMEOUT_ACTION"] = str(timeout_action)
    if alarm_dev is not None:
        form_data["ALARMDEV"] = str(int(alarm_dev * 10))
    if ramp_target is not None:
        form_data["COOK_RAMP"] = str(ramp_target)
    if open_detect is not None:
        form_data["OPENDETECT"] = str(open_detect)
    if cycle_time is not None:
        form_data["CYCTIME"] = str(cycle_time)
    if prop_band is not None:
        form_data["PROPBAND"] = str(int(prop_band * 10))

    if not form_data:
        print("Error: at least one control setting must be specified", file=sys.stderr)
        sys.exit(1)

    form_data["EEAUTOFLUSH"] = "1"
    resp = _post_form(host, "control.htm", form_data)
    result = {"action": "set_control_settings", "host": host, "settings_count": len(form_data), "status": "ok"}
    if json_output:
        print(json.dumps(result, indent=2))
    else:
        print(f"Updated {len(form_data)} control setting(s)", file=sys.stderr)


def set_probe_name(host, probe, name, probe_type="cook", json_output=False):
    """Set a probe name.

    Args:
        host: Device IP address or hostname.
        probe: Probe number (1, 2, 3 for food probes; omitted for cook).
        name: Probe name string.
        probe_type: 'cook' or 'food'.
        json_output: If True, output JSON result to stdout.
    """
    form_data = {}
    if probe_type == "cook":
        form_data["COOK_NAME"] = name
    elif probe_type == "food":
        if probe not in (1, 2, 3):
            print("Error: food probe number must be 1, 2, or 3", file=sys.stderr)
            sys.exit(1)
        form_data[f"FOOD{probe}_NAME"] = name
    else:
        print(f"Error: unknown probe type '{probe_type}'", file=sys.stderr)
        sys.exit(1)

    form_data["EEAUTOFLUSH"] = "1"
    resp = _post_form(host, "", form_data)
    result = {"action": "set_probe_name", "host": host, "probe_type": probe_type, "probe": probe, "name": name, "status": "ok"}
    if json_output:
        print(json.dumps(result, indent=2))
    else:
        print(f"Set {probe_type} probe name to '{name}'", file=sys.stderr)


def set_timer(host, duration_seconds, json_output=False):
    """Set the timer countdown.

    Args:
        host: Device IP address or hostname.
        duration_seconds: Timer duration in seconds.
        json_output: If True, output JSON result to stdout.
    """
    hours = int(duration_seconds) // 3600
    minutes = (int(duration_seconds) % 3600) // 60
    seconds = int(duration_seconds) % 60
    timer_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}"

    form_data = {
        "COOK_TIMER": timer_str,
        "EEAUTOFLUSH": "1",
    }
    resp = _post_form(host, "", form_data)
    result = {"action": "set_timer", "host": host, "duration_seconds": duration_seconds, "status": "ok"}
    if json_output:
        print(json.dumps(result, indent=2))
    else:
        print(f"Set timer to {timer_str}", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(
        prog="cyberq",
        description="CLI client for the CyberQ Wifi Temperature Controller.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  cyberq status --host 192.168.4.238\n"
            "  cyberq status --host 192.168.4.238 --json\n"
            "  cyberq cook-temp --host 192.168.4.238 --temp 225\n"
            "  cyberq food-temp --host 192.168.4.238 --probe 1 --temp 165\n"
            "  cyberq scan-wifi --host 192.168.4.238\n"
            "  cyberq reboot --host 192.168.4.238\n"
            "  cyberq email-status --host 192.168.4.238\n"
        ),
    )

    parser.add_argument(
        "--host",
        help="Device IP address or hostname (default: env CYBERQ_HOST or 192.168.4.238)",
        default=None,
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # --- status ---
    status_parser = subparsers.add_parser("status", help="Display full device status")
    status_parser.add_argument("--json", "-j", action="store_true", help="Output raw JSON")

    # --- email-status ---
    email_parser = subparsers.add_parser("email-status", help="Display email configuration")
    email_parser.add_argument("--json", "-j", action="store_true", help="Output raw JSON")

    # --- cook-temp ---
    cook_parser = subparsers.add_parser("cook-temp", help="Set cook probe temperature")
    cook_parser.add_argument("--temp", "-t", type=float, required=True, help="Temperature in °F")
    cook_parser.add_argument("--json", "-j", action="store_true", help="Output raw JSON")

    # --- food-temp ---
    food_parser = subparsers.add_parser("food-temp", help="Set food probe temperature")
    food_parser.add_argument("--probe", "-p", type=int, required=True, help="Food probe number (1-3)")
    food_parser.add_argument("--temp", "-t", type=float, required=True, help="Temperature in °F")
    food_parser.add_argument("--json", "-j", action="store_true", help="Output raw JSON")

    # --- hold-temp ---
    hold_parser = subparsers.add_parser("hold-temp", help="Set hold temperature")
    hold_parser.add_argument("--temp", "-t", type=float, required=True, help="Temperature in °F")
    hold_parser.add_argument("--json", "-j", action="store_true", help="Output raw JSON")

    # --- system-settings ---
    sys_parser = subparsers.add_parser("system-settings", help="Set system settings (LCD, beeper)")
    sys_parser.add_argument("--lcd-bl", type=int, help="LCD backlight (0=Off, 1=Always, 2=Auto, 3=Dim, 4=DimAuto)")
    sys_parser.add_argument("--lcd-contrast", type=int, help="LCD contrast (1-10)")
    sys_parser.add_argument("--alarm-beeper", type=int, help="Alarm beeper (0=Off, 1=On)")
    sys_parser.add_argument("--key-beeper", type=int, help="Key click beeper (0=Off, 1=On)")
    sys_parser.add_argument("--json", "-j", action="store_true", help="Output raw JSON")

    # --- email-settings ---
    email_set_parser = subparsers.add_parser("email-settings", help="Configure email alerts")
    email_set_parser.add_argument("--smtp-host", help="SMTP server hostname")
    email_set_parser.add_argument("--smtp-port", type=int, help="SMTP server port")
    email_set_parser.add_argument("--smtp-user", help="SMTP username")
    email_set_parser.add_argument("--smtp-pwd", help="SMTP password")
    email_set_parser.add_argument("--smtp-to", help="Recipient email")
    email_set_parser.add_argument("--smtp-from", help="Sender email")
    email_set_parser.add_argument("--smtp-subject", help="Alert subject line")
    email_set_parser.add_argument("--smtp-interval", type=int, help="Alert interval (minutes, 0=off)")
    email_set_parser.add_argument("--send-test", action="store_true", help="Send test email now")
    email_set_parser.add_argument("--json", "-j", action="store_true", help="Output raw JSON")

    # --- reboot ---
    reboot_parser = subparsers.add_parser("reboot", help="Reboot the device")
    reboot_parser.add_argument("--json", "-j", action="store_true", help="Output raw JSON")

    # --- scan-wifi ---
    scan_parser = subparsers.add_parser("scan-wifi", help="Scan for available WiFi networks")
    scan_parser.add_argument("--json", "-j", action="store_true", help="Output raw JSON")

    # --- wifi-settings ---
    wifi_parser = subparsers.add_parser("wifi-settings", help="Configure WiFi settings")
    wifi_parser.add_argument("--profile", type=int, help="WiFi profile (0=Home, 1=Away)")
    wifi_parser.add_argument("--ssid", help="Network SSID")
    wifi_parser.add_argument("--enc", type=int, help="Encryption (0=None, 1=WEP, 2=WPA, 3=WPA2)")
    wifi_parser.add_argument("--key", help="WiFi password")
    wifi_parser.add_argument("--dhcp", type=int, help="DHCP (0=Off, 1=On)")
    wifi_parser.add_argument("--static-ip", help="Static IP address")
    wifi_parser.add_argument("--static-gw", help="Gateway")
    wifi_parser.add_argument("--static-nm", help="Netmask")
    wifi_parser.add_argument("--static-dns", help="DNS server")
    wifi_parser.add_argument("--json", "-j", action="store_true", help="Output raw JSON")

    # --- control-settings ---
    ctrl_parser = subparsers.add_parser("control-settings", help="Set control/PID parameters")
    ctrl_parser.add_argument("--hold-temp", type=float, help="Hold temperature (°F)")
    ctrl_parser.add_argument("--timeout-action", type=int, help="Timeout action (0=None, 1=Hold, 2=Alarm, 3=Shutdown)")
    ctrl_parser.add_argument("--alarm-dev", type=float, help="Alarm deviation (°F)")
    ctrl_parser.add_argument("--ramp-target", type=int, help="Ramp target (0=Off, 1=Food1, 2=Food2, 3=Food3)")
    ctrl_parser.add_argument("--open-detect", type=int, help="Open probe detection (0=Off, 1=On)")
    ctrl_parser.add_argument("--cycle-time", type=int, help="PID cycle time (minutes)")
    ctrl_parser.add_argument("--prop-band", type=float, help="PID proportional band (°F tenths)")
    ctrl_parser.add_argument("--json", "-j", action="store_true", help="Output raw JSON")

    # --- probe-name ---
    name_parser = subparsers.add_parser("probe-name", help="Set probe name")
    name_parser.add_argument("--probe", type=int, help="Probe number (1-3 for food; omit for cook)")
    name_parser.add_argument("--name", "-n", required=True, help="Probe name")
    name_parser.add_argument("--type", "-t", choices=["cook", "food"], default="cook", help="Probe type")
    name_parser.add_argument("--json", "-j", action="store_true", help="Output raw JSON")

    # --- timer ---
    timer_parser = subparsers.add_parser("timer", help="Set timer countdown")
    timer_parser.add_argument("--seconds", "-s", type=int, required=True, help="Duration in seconds")
    timer_parser.add_argument("--json", "-j", action="store_true", help="Output raw JSON")

    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        sys.exit(0)

    # Resolve host
    host = args.host
    if host is None:
        host = getattr(sys, "modules", {}).get("os")
        import os
        host = os.environ.get("CYBERQ_HOST", "192.168.4.238")

    # Dispatch
    if args.command == "status":
        fetch_status(host, json_output=args.json)
    elif args.command == "email-status":
        fetch_email_status(host, json_output=args.json)
    elif args.command == "cook-temp":
        set_cook_temp(host, args.temp, json_output=args.json)
    elif args.command == "food-temp":
        set_food_temp(host, args.probe, args.temp, json_output=args.json)
    elif args.command == "hold-temp":
        set_hold_temp(host, args.temp, json_output=args.json)
    elif args.command == "system-settings":
        set_system_settings(
            host,
            lcd_bl=args.lcd_bl,
            lcd_contrast=args.lcd_contrast,
            alarm_beeper=args.alarm_beeper,
            key_beeper=args.key_beeper,
            json_output=args.json,
        )
    elif args.command == "email-settings":
        set_email_settings(
            host,
            smtp_host=args.smtp_host,
            smtp_port=args.smtp_port,
            smtp_user=args.smtp_user,
            smtp_pwd=args.smtp_pwd,
            smtp_to=args.smtp_to,
            smtp_from=args.smtp_from,
            smtp_subject=args.smtp_subject,
            smtp_alert_interval=args.smtp_interval,
            send_test=args.send_test,
            json_output=args.json,
        )
    elif args.command == "reboot":
        reboot_device(host, json_output=args.json)
    elif args.command == "scan-wifi":
        scan_wifi(host, json_output=args.json)
    elif args.command == "wifi-settings":
        set_wifi_settings(
            host,
            wifi_profile=args.profile,
            ssid=args.ssid,
            wifi_enc=args.enc,
            wifi_key=args.key,
            dhcp=args.dhcp,
            static_ip=args.static_ip,
            static_gw=args.static_gw,
            static_nm=args.static_nm,
            static_dns=args.static_dns,
            json_output=args.json,
        )
    elif args.command == "control-settings":
        set_control_settings(
            host,
            hold_temp=args.hold_temp,
            timeout_action=args.timeout_action,
            alarm_dev=args.alarm_dev,
            ramp_target=args.ramp_target,
            open_detect=args.open_detect,
            cycle_time=args.cycle_time,
            prop_band=args.prop_band,
            json_output=args.json,
        )
    elif args.command == "probe-name":
        set_probe_name(host, args.probe, args.name, probe_type=args.type, json_output=args.json)
    elif args.command == "timer":
        set_timer(host, args.seconds, json_output=args.json)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
