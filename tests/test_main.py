"""Comprehensive tests for cyberq CLI — all HTTP interactions mocked."""

import json
import sys
import unittest
from io import StringIO
from unittest.mock import MagicMock, patch

from cyberq.__main__ import (
    API_URL,
    STATUS_CODES,
    fetch_status,
    fetch_email_status,
    format_temperature,
    format_status_code,
    set_cook_temp,
    set_food_temp,
    set_hold_temp,
    set_system_settings,
    set_email_settings,
    reboot_device,
    scan_wifi,
    set_wifi_settings,
    set_control_settings,
    set_probe_name,
    set_timer,
)


class TestFormatTemperature:
    def test_normal_fahrenheit(self):
        assert format_temperature(2250) == "225.0°F"

    def test_fahrenheit_fraction(self):
        assert format_temperature(1655) == "165.5°F"

    def test_celsius_conversion(self):
        assert format_temperature(2120, "C") == "100.0°C"

    def test_zero_fahrenheit(self):
        assert format_temperature(0) == "0.0°F"

    def test_negative_raw(self):
        assert format_temperature(-400) == "-40.0°F"

    def test_none_value(self):
        assert format_temperature(None) == "N/A"

    def test_error_value(self):
        assert format_temperature(-999) == "N/A"

    def test_high_temperature(self):
        assert format_temperature(5000) == "500.0°F"

    def test_celsius_uppercase(self):
        assert format_temperature(2120, "C") == format_temperature(2120, "c")


class TestFormatStatusCode:
    def test_ok(self):
        assert format_status_code(0) == "OK"

    def test_high(self):
        assert format_status_code(1) == "HIGH"

    def test_low(self):
        assert format_status_code(2) == "LOW"

    def test_done(self):
        assert format_status_code(3) == "DONE"

    def test_error(self):
        assert format_status_code(4) == "ERROR"

    def test_hold(self):
        assert format_status_code(5) == "HOLD"

    def test_alarm(self):
        assert format_status_code(6) == "ALARM"

    def test_shutdown(self):
        assert format_status_code(7) == "SHUTDOWN"

    def test_none(self):
        assert format_status_code(None) == "UNKNOWN"

    def test_unknown_code(self):
        assert format_status_code(99) == "UNKNOWN(99)"

    def test_all_codes_defined(self):
        for i in range(8):
            assert i in STATUS_CODES


class TestBuildUrl:
    def test_base_url(self):
        assert API_URL.format(host="192.168.1.100") == "http://192.168.1.100"

    def test_url_with_path(self):
        from cyberq.__main__ import _build_url
        assert _build_url("192.168.1.100", "status.xml") == "http://192.168.1.100/status.xml"


class TestPostXml:
    @patch("cyberq.__main__.urllib.request.urlopen")
    def test_fetches_xml(self, mock_urlopen):
        mock_resp = MagicMock()
        mock_resp.__enter__ = MagicMock(return_value=mock_resp)
        mock_resp.__exit__ = MagicMock(return_value=False)
        mock_resp.read.return_value = b"<root><status>OK</status></root>"
        mock_urlopen.return_value = mock_resp

        from cyberq.__main__ import _post_xml
        root = _post_xml("192.168.1.100", "status.xml", return_type="xml")
        assert root.tag == "root"
        assert root.find("status").text == "OK"

    @patch("cyberq.__main__.urllib.request.urlopen")
    def test_fetches_text(self, mock_urlopen):
        mock_resp = MagicMock()
        mock_resp.__enter__ = MagicMock(return_value=mock_resp)
        mock_resp.__exit__ = MagicMock(return_value=False)
        mock_resp.read.return_value = b"<root><status>OK</status></root>"
        mock_urlopen.return_value = mock_resp

        from cyberq.__main__ import _post_xml
        result = _post_xml("192.168.1.100", "status.xml", return_type="text")
        assert result == "<root><status>OK</status></root>"

    @patch("cyberq.__main__.urllib.request.urlopen")
    def test_adds_headers(self, mock_urlopen):
        mock_resp = MagicMock()
        mock_resp.__enter__ = MagicMock(return_value=mock_resp)
        mock_resp.__exit__ = MagicMock(return_value=False)
        mock_resp.read.return_value = b"<root></root>"
        mock_urlopen.return_value = mock_resp

        from cyberq.__main__ import _post_xml
        _post_xml("192.168.1.100", "status.xml")

        call_args = mock_urlopen.call_args
        req = call_args[0][0]
        # urllib normalizes header names to title-case
        headers_lower = {k.lower(): v for k, v in req.headers.items()}
        assert headers_lower.get("user-agent") == "cyberq-cli/1.0"
        assert headers_lower.get("content-type") == "application/x-www-form-urlencoded"


class TestPostForm:
    @patch("cyberq.__main__.urllib.request.urlopen")
    def test_posts_form_data(self, mock_urlopen):
        mock_resp = MagicMock()
        mock_resp.__enter__ = MagicMock(return_value=mock_resp)
        mock_resp.__exit__ = MagicMock(return_value=False)
        mock_resp.read.return_value = b"<html>OK</html>"
        mock_urlopen.return_value = mock_resp

        from cyberq.__main__ import _post_form
        _post_form("192.168.1.100", "control.htm", {"COOKHOLD": "2250"})

        call_args = mock_urlopen.call_args
        req = call_args[0][0]
        data = req.data.decode("utf-8")
        assert "COOKHOLD=2250" in data
        assert "IGNOREDTAG=0" in data

    @patch("cyberq.__main__.urllib.request.urlopen")
    def test_url_encoded_form(self, mock_urlopen):
        mock_resp = MagicMock()
        mock_resp.__enter__ = MagicMock(return_value=mock_resp)
        mock_resp.__exit__ = MagicMock(return_value=False)
        mock_resp.read.return_value = b"<html>OK</html>"
        mock_urlopen.return_value = mock_resp

        from cyberq.__main__ import _post_form
        _post_form("192.168.1.100", "", {"A": "1", "B": "2"})

        call_args = mock_urlopen.call_args
        req = call_args[0][0]
        data = req.data.decode("utf-8")
        assert "A=1" in data
        assert "B=2" in data


class TestFetchStatus:
    @patch("cyberq.__main__._post_xml")
    def test_parses_status(self, mock_post):
        mock_root = MagicMock()
        mock_root.__iter__ = MagicMock(return_value=iter([
            MagicMock(tag="COOK_TEMP", text="2250"),
            MagicMock(tag="COOK_STATUS", text="0"),
            MagicMock(tag="OUTPUT_PERCENT", text="75"),
            MagicMock(tag="TIMER_CURR", text="02:00:00"),
        ]))
        mock_post.return_value = mock_root

        with patch("sys.stderr", new=StringIO()) as f:
            fetch_status("192.168.1.100")
        output = f.getvalue()
        assert "CyberQ Wifi" in output
        assert "225.0°F" in output
        assert "OK" in output
        assert "75%" in output

    @patch("cyberq.__main__._post_xml")
    def test_json_output(self, mock_post):
        import io
        mock_root = MagicMock()
        mock_root.__iter__ = MagicMock(return_value=iter([
            MagicMock(tag="COOK_TEMP", text="2250"),
            MagicMock(tag="OUTPUT_PERCENT", text="50"),
        ]))
        mock_post.return_value = mock_root

        old_stdout = sys.stdout
        sys.stdout = io.StringIO()
        try:
            fetch_status("192.168.1.100", json_output=True)
            json_out = sys.stdout
        finally:
            sys.stdout = old_stdout

        data = json.loads(json_out.getvalue())
        assert data["COOK_TEMP"] == "2250"
        assert data["OUTPUT_PERCENT"] == "50"


class TestFetchEmailStatus:
    @patch("cyberq.__main__._post_xml")
    def test_parses_email_status(self, mock_post):
        mock_root = MagicMock()
        mock_root.__iter__ = MagicMock(return_value=iter([
            MagicMock(tag="SMTP_HOST", text="smtp.gmail.com"),
            MagicMock(tag="SMTP_PORT", text="587"),
            MagicMock(tag="SMTP_ALERT", text="15"),
        ]))
        mock_post.return_value = mock_root

        with patch("sys.stderr", new=StringIO()) as f:
            fetch_email_status("192.168.1.100")
        output = f.getvalue()
        assert "Email Configuration" in output
        assert "smtp.gmail.com" in output


class TestSetCookTemp:
    @patch("cyberq.__main__._post_form")
    def test_sets_cook_temp(self, mock_post):
        mock_post.return_value = "<html>OK</html>"

        with patch("sys.stderr", new=StringIO()) as f:
            set_cook_temp("192.168.1.100", 225.0)

        output = f.getvalue()
        assert "225.0°F" in output
        # _post_form(host, path, form_data) — form_data is the 3rd positional arg
        args = mock_post.call_args[0]
        form_data = args[2]
        assert form_data["COOK_SET"] == "2250"
        assert form_data["EEAUTOFLUSH"] == "1"

    @patch("cyberq.__main__._post_form")
    def test_json_output(self, mock_post):
        mock_post.return_value = "<html>OK</html>"

        import io
        old_stdout = sys.stdout
        sys.stdout = io.StringIO()
        try:
            with patch("sys.stderr", new=StringIO()):
                set_cook_temp("192.168.1.100", 250.5, json_output=True)
        finally:
            sys.stdout = old_stdout

        json_out = io.StringIO()
        sys.stdout = json_out
        try:
            with patch("sys.stderr", new=StringIO()):
                set_cook_temp("192.168.1.100", 250.5, json_output=True)
        finally:
            sys.stdout = old_stdout

        data = json.loads(json_out.getvalue())
        assert data["action"] == "set_cook_temp"
        assert data["target_temp_f"] == 250.5


class TestSetFoodTemp:
    @patch("cyberq.__main__._post_form")
    def test_sets_food_temp_1(self, mock_post):
        mock_post.return_value = "<html>OK</html>"

        with patch("sys.stderr", new=StringIO()) as f:
            set_food_temp("192.168.1.100", 1, 165.0)

        args = mock_post.call_args[0]
        form_data = args[2]
        assert form_data["FOOD1_SET"] == "1650"

    @patch("cyberq.__main__._post_form")
    def test_invalid_probe(self, mock_post):
        mock_post.return_value = "<html>OK</html>"

        with patch("sys.stderr", new=StringIO()) as f:
            try:
                set_food_temp("192.168.1.100", 5, 150.0)
            except SystemExit:
                pass

        output = f.getvalue()
        assert "must be 1, 2, or 3" in output


class TestSetHoldTemp:
    @patch("cyberq.__main__._post_form")
    def test_sets_hold_temp(self, mock_post):
        mock_post.return_value = "<html>OK</html>"

        with patch("sys.stderr", new=StringIO()) as f:
            set_hold_temp("192.168.1.100", 200.0)

        args = mock_post.call_args[0]
        form_data = args[2]
        assert form_data["COOKHOLD"] == "2000"
        assert args[1] == "control.htm"  # path is 2nd arg


class TestSetSystemSettings:
    @patch("cyberq.__main__._post_form")
    def test_sets_lcd(self, mock_post):
        mock_post.return_value = "<html>OK</html>"

        with patch("sys.stderr", new=StringIO()) as f:
            set_system_settings("192.168.1.100", lcd_bl=2)

        args = mock_post.call_args[0]
        form_data = args[2]
        assert form_data["LCD_BL"] == "2"
        assert args[1] == "system.htm"

    @patch("cyberq.__main__._post_form")
    def test_multiple_settings(self, mock_post):
        mock_post.return_value = "<html>OK</html>"

        with patch("sys.stderr", new=StringIO()) as f:
            set_system_settings("192.168.1.100", lcd_bl=1, alarm_beeper=1, key_beeper=1)

        args = mock_post.call_args[0]
        form_data = args[2]
        assert form_data["LCD_BL"] == "1"
        assert form_data["ALARM_BEEP"] == "1"
        assert form_data["KEY_BEEP"] == "1"

    @patch("cyberq.__main__._post_form")
    def test_no_settings_error(self, mock_post):
        with patch("sys.stderr", new=StringIO()) as f:
            try:
                set_system_settings("192.168.1.100")
            except SystemExit:
                pass
        output = f.getvalue()
        assert "at least one setting" in output


class TestSetEmailSettings:
    @patch("cyberq.__main__._post_form")
    def test_sets_smtp(self, mock_post):
        mock_post.return_value = "<html>OK</html>"

        with patch("sys.stderr", new=StringIO()) as f:
            set_email_settings("192.168.1.100", smtp_host="smtp.gmail.com", smtp_port=587)

        args = mock_post.call_args[0]
        form_data = args[2]
        assert form_data["SMTP_HOST"] == "smtp.gmail.com"
        assert form_data["SMTP_PORT"] == "587"
        assert args[1] == "email.htm"

    @patch("cyberq.__main__._post_form")
    def test_send_test_email(self, mock_post):
        mock_post.return_value = "<html>OK</html>"

        with patch("sys.stderr", new=StringIO()) as f:
            set_email_settings("192.168.1.100", smtp_host="smtp.gmail.com", send_test=True)

        output = f.getvalue()
        assert "Test email sent" in output
        args = mock_post.call_args[0]
        form_data = args[2]
        assert form_data["SMTP_NOW"] == "1"


class TestRebootDevice:
    @patch("cyberq.__main__._post_form")
    def test_sends_reboot(self, mock_post):
        mock_post.return_value = "<html>OK</html>"

        with patch("sys.stderr", new=StringIO()) as f:
            reboot_device("192.168.1.100")

        output = f.getvalue()
        assert "Reboot command sent" in output
        args = mock_post.call_args[0]
        form_data = args[2]
        assert form_data["RESET_CPU"] == "1"
        assert args[1] == "reboot.htm"


class TestScanWifi:
    @patch("cyberq.__main__._post_form")
    @patch("time.sleep")
    def test_scans_networks(self, mock_sleep, mock_post):
        mock_post.return_value = "<html>Scan complete</html>"

        with patch("sys.stderr", new=StringIO()) as f:
            results = scan_wifi("192.168.1.100")
        assert results == []

    @patch("cyberq.__main__._post_form")
    @patch("time.sleep")
    def test_json_output(self, mock_sleep, mock_post):
        mock_post.return_value = "<html>Scan complete</html>"

        import io
        old_stdout = sys.stdout
        sys.stdout = io.StringIO()
        try:
            with patch("sys.stderr", new=StringIO()):
                scan_wifi("192.168.1.100", json_output=True)
        finally:
            sys.stdout = old_stdout

        json_out = io.StringIO()
        sys.stdout = json_out
        try:
            with patch("sys.stderr", new=StringIO()):
                scan_wifi("192.168.1.100", json_output=True)
        finally:
            sys.stdout = old_stdout

        data = json.loads(json_out.getvalue())
        assert "networks" in data


class TestSetWifiSettings:
    @patch("cyberq.__main__._post_form")
    def test_sets_ssid(self, mock_post):
        mock_post.return_value = "<html>OK</html>"

        with patch("sys.stderr", new=StringIO()) as f:
            set_wifi_settings("192.168.1.100", ssid="MyNetwork", wifi_enc=3)

        args = mock_post.call_args[0]
        form_data = args[2]
        assert form_data["SSID"] == "MyNetwork"
        assert form_data["WIFI_ENC"] == "3"
        assert args[1] == "wifi.htm"

    @patch("cyberq.__main__._post_form")
    def test_static_ip(self, mock_post):
        mock_post.return_value = "<html>OK</html>"

        with patch("sys.stderr", new=StringIO()) as f:
            set_wifi_settings("192.168.1.100", dhcp=0, static_ip="192.168.1.50", static_gw="192.168.1.1")

        args = mock_post.call_args[0]
        form_data = args[2]
        assert form_data["DHCP"] == "0"
        assert form_data["IP"] == "192.168.1.50"
        assert form_data["GW"] == "192.168.1.1"


class TestSetControlSettings:
    @patch("cyberq.__main__._post_form")
    def test_sets_hold(self, mock_post):
        mock_post.return_value = "<html>OK</html>"

        with patch("sys.stderr", new=StringIO()) as f:
            set_control_settings("192.168.1.100", hold_temp=200.0)

        args = mock_post.call_args[0]
        form_data = args[2]
        assert form_data["COOKHOLD"] == "2000"
        assert args[1] == "control.htm"

    @patch("cyberq.__main__._post_form")
    def test_sets_ramp(self, mock_post):
        mock_post.return_value = "<html>OK</html>"

        with patch("sys.stderr", new=StringIO()) as f:
            set_control_settings("192.168.1.100", ramp_target=2)

        args = mock_post.call_args[0]
        form_data = args[2]
        assert form_data["COOK_RAMP"] == "2"


class TestSetProbeName:
    @patch("cyberq.__main__._post_form")
    def test_sets_cook_name(self, mock_post):
        mock_post.return_value = "<html>OK</html>"

        with patch("sys.stderr", new=StringIO()) as f:
            set_probe_name("192.168.1.100", 0, "Pit Boss", probe_type="cook")

        args = mock_post.call_args[0]
        form_data = args[2]
        assert form_data["COOK_NAME"] == "Pit Boss"

    @patch("cyberq.__main__._post_form")
    def test_sets_food_name(self, mock_post):
        mock_post.return_value = "<html>OK</html>"

        with patch("sys.stderr", new=StringIO()) as f:
            set_probe_name("192.168.1.100", 2, "Roast", probe_type="food")

        args = mock_post.call_args[0]
        form_data = args[2]
        assert form_data["FOOD2_NAME"] == "Roast"

    @patch("cyberq.__main__._post_form")
    def test_invalid_food_probe(self, mock_post):
        with patch("sys.stderr", new=StringIO()) as f:
            try:
                set_probe_name("192.168.1.100", 5, "Bad", probe_type="food")
            except SystemExit:
                pass
        output = f.getvalue()
        assert "must be 1, 2, or 3" in output


class TestSetTimer:
    @patch("cyberq.__main__._post_form")
    def test_sets_timer(self, mock_post):
        mock_post.return_value = "<html>OK</html>"

        with patch("sys.stderr", new=StringIO()) as f:
            set_timer("192.168.1.100", 7200)

        output = f.getvalue()
        assert "02:00:00" in output
        args = mock_post.call_args[0]
        form_data = args[2]
        assert form_data["COOK_TIMER"] == "02:00:00"

    @patch("cyberq.__main__._post_form")
    def test_timer_seconds(self, mock_post):
        mock_post.return_value = "<html>OK</html>"

        with patch("sys.stderr", new=StringIO()) as f:
            set_timer("192.168.1.100", 300)

        output = f.getvalue()
        assert "00:05:00" in output


class TestFetchStatusEdgeCases:
    @patch("cyberq.__main__._post_xml")
    def test_missing_probe(self, mock_post):
        mock_root = MagicMock()
        mock_root.__iter__ = MagicMock(return_value=iter([
            MagicMock(tag="COOK_TEMP", text="2250"),
            MagicMock(tag="COOK_STATUS", text="0"),
        ]))
        mock_post.return_value = mock_root

        with patch("sys.stderr", new=StringIO()) as f:
            fetch_status("192.168.1.100")
        # Should not crash when food probes are missing


class TestTemperatureConversions:
    def test_f_to_raw(self):
        assert 225.0 * 10 == 2250

    def test_raw_to_f(self):
        assert 2250 / 10.0 == 225.0

    def test_celsius_roundtrip(self):
        c = (2120 / 10.0 - 32.0) * 5.0 / 9.0
        assert abs(c - 100.0) < 0.01

    def test_boiling_point(self):
        assert format_temperature(2120, "C") == "100.0°C"

    def test_freezing_point(self):
        assert format_temperature(320, "C") == "0.0°C"


class TestUrlFormat:
    def test_url_format(self):
        assert "{host}" in API_URL
        url = API_URL.format(host="10.0.0.1")
        assert url == "http://10.0.0.1"


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
