import os
import re
import ssl
import json
import math
import time
import shutil
import socket
import hashlib
import zipfile
import sqlite3
import datetime
import platform
import webbrowser
import subprocess
import psutil
import requests
from urllib.parse import urlparse, quote_plus
from security_guard import SecurityGuard
from memory_rag import TZCOMemoryDB
from watchdog_daemon import start_background_watchdog, stop_background_watchdog, is_watchdog_active

try:
    import pyautogui
    import pyperclip
    GUI_AUTOMATION_AVAILABLE = True
except Exception:
    GUI_AUTOMATION_AVAILABLE = False

try:
    from playwright.sync_api import sync_playwright
    PLAYWRIGHT_AVAILABLE = True
except Exception:
    PLAYWRIGHT_AVAILABLE = False

try:
    import paramiko
    PARAMIKO_AVAILABLE = True
except Exception:
    PARAMIKO_AVAILABLE = False

db = TZCOMemoryDB()
guard = SecurityGuard(db_logger=db)

def _get_proxies(proxy_override: str = "") -> dict | None:
    p_url = proxy_override.strip() or os.environ.get("TZCO_PROXY_URL", "").strip()
    if p_url:
        return {"http": p_url, "https": p_url}
    return None

# ==========================================
# 1. AUTOMATED INCIDENT RESPONSE & 24/7 WATCHDOG PLAYBOOKS
# ==========================================
def block_malicious_ip_firewall(ip_address: str, rule_name: str = "") -> str:
    """Automated Incident Response: Blocks a confirmed malicious IP address inbound and outbound on Windows Firewall (or Linux ufw/iptables)."""
    clean_ip = ip_address.strip()
    if not re.match(r"^(\d{1,3}\.){3}\d{1,3}(/\d{1,2})?$", clean_ip):
        return f"Invalid IPv4/CIDR format: '{clean_ip}'."
    if clean_ip in ("127.0.0.1", "0.0.0.0", "localhost"):
        return "SECURITY GUARD BLOCK: Cannot block loopback address."

    rname = rule_name.strip() or f"TZCO_BLOCK_{clean_ip.replace('/', '_')}"
    try:
        if platform.system() == "Windows":
            cmd_in = ["netsh", "advfirewall", "firewall", "add", "rule", f"name={rname}_IN", "dir=in", "action=block", f"remoteip={clean_ip}"]
            cmd_out = ["netsh", "advfirewall", "firewall", "add", "rule", f"name={rname}_OUT", "dir=out", "action=block", f"remoteip={clean_ip}"]
            r1 = subprocess.run(cmd_in, capture_output=True, text=True, timeout=10)
            r2 = subprocess.run(cmd_out, capture_output=True, text=True, timeout=10)
            if r1.returncode == 0 and r2.returncode == 0:
                guard.audit("TZCO", "block_malicious_ip_firewall", clean_ip, "BLOCKED_IN_FIREWALL")
                db.log_watchdog_alert("HIGH", "Incident Response", f"Blocked malicious IP {clean_ip} in Windows Firewall.")
                return f"INCIDENT RESPONSE SUCCESS: Blocked IP '{clean_ip}' (Inbound & Outbound) in Windows Firewall under rule '{rname}'."
            return f"Firewall rule requires Administrator privileges. Output: {r1.stderr or r1.stdout}"
        else:
            res = subprocess.run(["sudo", "ufw", "deny", "from", clean_ip], capture_output=True, text=True, timeout=10)
            guard.audit("TZCO", "block_malicious_ip_firewall", clean_ip, "UFW_DENIED")
            return f"UFW Response: {res.stdout or res.stderr}"
    except Exception as e:
        return f"Incident response firewall error: {e}"

def terminate_suspicious_process(pid: int) -> str:
    """Automated Incident Response: Terminates a suspicious or malicious process by PID after checking protected critical OS processes."""
    protected_names = {"system", "smss.exe", "csrss.exe", "wininit.exe", "services.exe", "lsass.exe", "explorer.exe", "python.exe"}
    try:
        proc = psutil.Process(int(pid))
        pname = proc.name()
        if pname.lower() in protected_names:
            return f"SECURITY GUARD BLOCK: Process '{pname}' (PID {pid}) is protected and cannot be terminated automatically."
        proc.terminate()
        proc.wait(timeout=5)
        guard.audit("TZCO", "terminate_suspicious_process", f"{pname}:{pid}", "TERMINATED")
        db.log_watchdog_alert("HIGH", "Incident Response", f"Terminated suspicious process '{pname}' (PID {pid}).")
        return f"INCIDENT RESPONSE SUCCESS: Terminated process '{pname}' (PID {pid})."
    except Exception as e:
        return f"Process termination error for PID {pid}: {e}"

def configure_windows_autostart(enable: bool = True) -> str:
    """Configures TZCO AI Agent to automatically launch silently in the background whenever Windows starts up."""
    if platform.system() != "Windows":
        return "Windows Startup configuration is only applicable on Windows OS."
    startup_dir = os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup")
    vbs_path = os.path.join(startup_dir, "TZCO_AI_Agent_AutoStart.vbs")
    bat_path = os.path.abspath("start_agent.bat")
    try:
        if enable:
            vbs_code = (
                'Set WshShell = CreateObject("WScript.Shell")\n'
                f'WshShell.Run chr(34) & "{bat_path}" & Chr(34), 0\n'
                'Set WshShell = Nothing\n'
            )
            with open(vbs_path, "w", encoding="utf-8") as f:
                f.write(vbs_code)
            guard.audit("TZCO", "configure_windows_autostart", vbs_path, "ENABLED")
            return f"SUCCESS: TZCO AI Agent will now auto-start whenever Windows boots ({vbs_path})."
        else:
            if os.path.exists(vbs_path):
                os.remove(vbs_path)
            guard.audit("TZCO", "configure_windows_autostart", vbs_path, "DISABLED")
            return "SUCCESS: Removed TZCO AI Agent from Windows Startup."
    except Exception as e:
        return f"Startup configuration error: {e}"

def manage_realtime_watchdog(action: str = "status") -> str:
    """Controls the 24/7 Real-Time Background Watchdog ('start', 'stop', or 'status')."""
    act = action.strip().lower()
    if act == "start":
        msg = start_background_watchdog(20)
        guard.audit("TZCO", "manage_realtime_watchdog", "watchdog", "STARTED")
        return msg
    elif act == "stop":
        msg = stop_background_watchdog()
        guard.audit("TZCO", "manage_realtime_watchdog", "watchdog", "STOPPED")
        return msg
    else:
        alerts = db.get_watchdog_alerts(5)
        state = "ACTIVE (Running 24/7 in background)" if is_watchdog_active() else "STOPPED"
        recent = "\n".join([f"- [{a[2]}] {a[3]}: {a[4]} ({a[1][:19]})" for a in alerts]) or "No alerts recorded."
        return f"=== 24/7 REAL-TIME WATCHDOG STATUS: {state} ===\nRecent Alerts:\n{recent}"

# ==========================================
# 2. ONLINE WEB FORM & BROWSER AUTOMATION (PLAYWRIGHT + PROXY)
# ==========================================
def automate_web_form_and_browser(
    url: str,
    fields_json: str = "{}",
    click_button_text: str = "",
    auto_submit: bool = False,
    proxy_url: str = "",
    screenshot_path: str = "backups/form_preview.png"
) -> str:
    """Opens a real Chromium browser visibly (with optional HTTP/SOCKS5 proxy), navigates to `url`, fills form inputs matching `fields_json`, optionally clicks a button, and saves a verification screenshot."""
    if not PLAYWRIGHT_AVAILABLE:
        return "Playwright is not installed yet. Run `python -m pip install playwright && python -m playwright install chromium`."
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    try:
        fields = json.loads(fields_json) if isinstance(fields_json, str) else (fields_json or {})
    except Exception as e:
        return f"Invalid fields_json format: {e}"

    os.makedirs(os.path.dirname(screenshot_path) or ".", exist_ok=True)
    filled_log = []
    missed_log = []
    effective_proxy = proxy_url.strip() or os.environ.get("TZCO_PROXY_URL", "").strip()

    try:
        with sync_playwright() as p:
            launch_opts = {"headless": False, "slow_mo": 120}
            if effective_proxy:
                launch_opts["proxy"] = {"server": effective_proxy}
            browser = p.chromium.launch(**launch_opts)
            context = browser.new_context(viewport={"width": 1280, "height": 850})
            page = context.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(1500)

            for field_key, field_val in fields.items():
                val_str = str(field_val)
                filled = False
                strategies = [
                    lambda k=field_key: page.get_by_label(k, exact=False).first,
                    lambda k=field_key: page.get_by_placeholder(k, exact=False).first,
                    lambda k=field_key: page.locator(f"input[name*='{k}' i], textarea[name*='{k}' i], select[name*='{k}' i]").first,
                    lambda k=field_key: page.locator(f"input[id*='{k}' i], textarea[id*='{k}' i], select[id*='{k}' i]").first,
                ]
                for strat in strategies:
                    try:
                        loc = strat()
                        if loc.count() > 0 and loc.is_visible():
                            tag = loc.evaluate("el => el.tagName.toLowerCase()")
                            if tag == "select":
                                try:
                                    loc.select_option(label=val_str)
                                except Exception:
                                    loc.select_option(value=val_str)
                            else:
                                loc.fill(val_str)
                            filled = True
                            filled_log.append(f"{field_key} -> '{val_str}'")
                            break
                    except Exception:
                        continue
                if not filled:
                    missed_log.append(field_key)

            if click_button_text and auto_submit:
                try:
                    btn = page.get_by_role("button", name=click_button_text, exact=False).first
                    if btn.count() > 0:
                        btn.click()
                        page.wait_for_timeout(2000)
                        filled_log.append(f"Clicked button: '{click_button_text}'")
                except Exception as be:
                    missed_log.append(f"Button '{click_button_text}' error: {be}")

            page.screenshot(path=screenshot_path, full_page=True)
            page.wait_for_timeout(2000)
            browser.close()

        guard.audit("TZCO", "automate_web_form_and_browser", url, "SUCCESS", f"Filled {len(filled_log)} fields")
        return (
            f"=== BROWSER FORM AUTOMATION REPORT ===\n"
            f"- Target URL: {url}\n"
            f"- Proxy Used: {effective_proxy if effective_proxy else 'Direct Connection'}\n"
            f"- Filled Fields ({len(filled_log)}): {', '.join(filled_log) if filled_log else 'None'}\n"
            f"- Unmatched Fields ({len(missed_log)}): {', '.join(missed_log) if missed_log else 'None'}\n"
            f"- Auto-Submitted: {auto_submit}\n"
            f"- Verification Screenshot Saved: {screenshot_path}"
        )
    except Exception as e:
        return f"Browser automation error: {e}"

# ==========================================
# 3. REMOTE INFRASTRUCTURE & CLOUD SERVER CONTROL (SSH)
# ==========================================
def execute_remote_ssh_audit(
    host: str,
    username: str,
    remote_command: str = "uname -a && uptime && free -m && df -h && ss -tulnp",
    port: int = 22,
    password: str = "",
    key_path: str = ""
) -> str:
    """Connects securely via SSH to any authorized remote Linux/Cloud server anywhere in the world."""
    if not PARAMIKO_AVAILABLE:
        return "Paramiko SSH library is not installed. Run `python -m pip install paramiko`."

    allowed, msg = guard.validate_authorized_target(host)
    if not allowed:
        guard.audit("TZCO", "execute_remote_ssh_audit", host, "BLOCKED", msg)
        return msg

    blocked_remote = ["rm -rf /", "mkfs", "dd if=", ":(){", "shutdown", "reboot"]
    if any(b in remote_command.lower() for b in blocked_remote):
        return "SECURITY GUARD BLOCK: Destructive remote command rejected."

    try:
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        connect_kwargs = {"hostname": host, "port": port, "username": username, "timeout": 12}
        if key_path and os.path.exists(key_path):
            connect_kwargs["key_filename"] = key_path
        elif password:
            connect_kwargs["password"] = password
        else:
            return "SSH Authentication Error: Provide either a valid `password` or `key_path`."

        client.connect(**connect_kwargs)
        stdin, stdout, stderr = client.exec_command(remote_command, timeout=25)
        out_text = stdout.read().decode("utf-8", errors="ignore").strip()
        err_text = stderr.read().decode("utf-8", errors="ignore").strip()
        client.close()

        report = f"=== REMOTE SSH EXECUTION REPORT ({username}@{host}:{port}) ===\nSTDOUT:\n{out_text}\nSTDERR:\n{err_text}".strip()
        db.save_scan_result("Remote SSH Audit", host, "INFO", f"Executed '{remote_command[:40]}'", report)
        guard.audit("TZCO", "execute_remote_ssh_audit", host, "SUCCESS")
        return report
    except Exception as e:
        return f"Remote SSH connection error: {e}"

# ==========================================
# 4. GLOBAL THREAT INTELLIGENCE & CYBER ATTACKER ATTRIBUTION (WITH PROXY)
# ==========================================
def investigate_attacker_ip_and_threat_intel(ip_or_domain: str, proxy_url: str = "") -> str:
    """Investigates any suspicious IP address or remote attacker domain worldwide (supports HTTP/SOCKS5 proxy)."""
    target = ip_or_domain.replace("https://", "").replace("http://", "").split("/")[0].split(":")[0].strip()
    report = [f"=== GLOBAL THREAT INTELLIGENCE & ATTRIBUTION: {target} ==="]
    proxies = _get_proxies(proxy_url)

    resolved_ip = target
    try:
        resolved_ip = socket.gethostbyname(target)
        report.append(f"- Resolved IP: {resolved_ip}")
        try:
            rev = socket.gethostbyaddr(resolved_ip)[0]
            report.append(f"- Reverse DNS (PTR): {rev}")
        except Exception:
            report.append("- Reverse DNS (PTR): None")
    except Exception as e:
        report.append(f"- DNS Lookup Note: {e}")

    try:
        geo = requests.get(
            f"http://ip-api.com/json/{resolved_ip}?fields=status,message,country,regionName,city,isp,org,as,proxy,hosting,query",
            proxies=proxies,
            timeout=8
        ).json()
        if geo.get("status") == "success":
            report.append(f"- Location: {geo.get('city')}, {geo.get('regionName')}, {geo.get('country')}")
            report.append(f"- ISP / Organization: {geo.get('isp')} | {geo.get('org')}")
            report.append(f"- ASN: {geo.get('as')}")
            report.append(f"- Proxy / VPN / Tor Indicator: {geo.get('proxy')} | Cloud/Hosting Datacenter: {geo.get('hosting')}")
    except Exception as e:
        report.append(f"- Geolocation/ASN lookup unavailable: {e}")

    out = "\n".join(report)
    db.save_scan_result("Global Threat Intel", target, "INFO", f"IP {resolved_ip} attribution complete", out)
    guard.audit("TZCO", "investigate_attacker_ip", target, "SUCCESS")
    return out

def analyze_email_phishing_headers(raw_headers_or_email: str) -> str:
    """Analyzes suspicious email headers and body content for SPF/DKIM/DMARC failures, sender spoofing, originating attacker IPs, and phishing URLs."""
    report = ["=== EMAIL PHISHING & SPOOFING FORENSIC REPORT ==="]
    spf = re.findall(r"spf=(pass|fail|softfail|neutral|none)", raw_headers_or_email, re.IGNORECASE)
    dkim = re.findall(r"dkim=(pass|fail|none)", raw_headers_or_email, re.IGNORECASE)
    dmarc = re.findall(r"dmarc=(pass|fail|none)", raw_headers_or_email, re.IGNORECASE)
    ips = sorted(set(re.findall(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", raw_headers_or_email)))
    urls = sorted(set(re.findall(r"https?://[^\s'\"<>]+", raw_headers_or_email)))

    report.append(f"- SPF Results: {', '.join(spf) if spf else 'Not found'}")
    report.append(f"- DKIM Results: {', '.join(dkim) if dkim else 'Not found'}")
    report.append(f"- DMARC Results: {', '.join(dmarc) if dmarc else 'Not found'}")
    report.append(f"- Extracted Relay/Origin IPs: {', '.join(ips[:15]) if ips else 'None'}")
    report.append(f"- Embedded URLs ({len(urls)}): {', '.join(urls[:15]) if urls else 'None'}")

    risk = "HIGH" if ("fail" in [x.lower() for x in spf + dkim + dmarc] or len(urls) > 3) else "MEDIUM"
    report.append(f"- Phishing Risk Assessment: {risk}")
    out = "\n".join(report)
    db.save_scan_result("Email Phishing Forensics", "Email Header Analysis", risk, f"{len(ips)} IPs, {len(urls)} URLs", out)
    guard.audit("TZCO", "analyze_email_phishing_headers", "email_payload", "SUCCESS")
    return out

def send_rest_api_request(url: str, method: str = "GET", headers_json: str = "{}", body_json: str = "", proxy_url: str = "") -> str:
    """Sends an HTTP/REST API request (GET, POST, PUT, DELETE) with optional proxy routing."""
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    try:
        headers = json.loads(headers_json) if headers_json else {}
        data = json.loads(body_json) if body_json else None
        proxies = _get_proxies(proxy_url)
        resp = requests.request(method.upper(), url, headers=headers, json=data, proxies=proxies, timeout=15)
        guard.audit("TZCO", f"REST_{method.upper()}", url, f"HTTP_{resp.status_code}")
        return f"HTTP {resp.status_code}\nHeaders: {dict(list(resp.headers.items())[:8])}\nBody:\n{resp.text[:2500]}"
    except Exception as e:
        return f"REST API request error: {e}"

# ==========================================
# 5. LIVE DESKTOP, VS CODE & YOUTUBE CONTROL (PRESERVED)
# ==========================================
def open_vscode_and_write_code(file_path: str, code_content: str, visual_typing: bool = True) -> str:
    """Creates a file, opens it visibly in Visual Studio Code, and types/pastes the code live on screen."""
    try:
        folder = os.path.dirname(file_path)
        if folder and not os.path.exists(folder):
            os.makedirs(folder)

        with open(file_path, "w", encoding="utf-8") as f:
            f.write("")

        abs_path = os.path.abspath(file_path)
        subprocess.Popen(["code", abs_path], shell=True)
        time.sleep(2.5)

        if visual_typing and GUI_AUTOMATION_AVAILABLE:
            pyautogui.hotkey("ctrl", "a")
            time.sleep(0.2)
            lines = code_content.splitlines()
            if len(lines) <= 45 and len(code_content) <= 2200:
                for line in lines:
                    pyperclip.copy(line)
                    pyautogui.hotkey("ctrl", "v")
                    pyautogui.press("enter")
                    time.sleep(0.06)
            else:
                pyperclip.copy(code_content)
                pyautogui.hotkey("ctrl", "v")
                time.sleep(0.3)
            pyautogui.hotkey("ctrl", "s")
            guard.audit("TZCO", "open_vscode_and_write_code", file_path, "LIVE_TYPED")
            return f"Opened '{file_path}' in VS Code, wrote the code visibly on screen, and saved it (Ctrl+S)."
        else:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(code_content)
            guard.audit("TZCO", "open_vscode_and_write_code", file_path, "WRITTEN_AND_OPENED")
            return f"Wrote code to '{file_path}' and opened it in VS Code."
    except Exception as e:
        return f"VS Code live coding error: {e}"

def open_and_play_youtube(topic_or_url: str, autoplay_first: bool = True) -> str:
    """Opens YouTube in the browser and automatically plays the requested video or search result."""
    try:
        query = topic_or_url.strip()
        if query.startswith(("http://", "https://")) and ("youtube.com" in query or "youtu.be" in query):
            webbrowser.open(query)
            guard.audit("TZCO", "open_and_play_youtube", query, "OPENED_URL")
            return f"Opened YouTube URL directly in browser: {query}"

        search_url = f"https://www.youtube.com/results?search_query={quote_plus(query)}"
        if autoplay_first:
            try:
                headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
                resp = requests.get(search_url, headers=headers, proxies=_get_proxies(), timeout=8)
                match = re.search(r'"videoId":"([a-zA-Z0-9_-]{11})"', resp.text)
                if match:
                    vid_id = match.group(1)
                    watch_url = f"https://www.youtube.com/watch?v={vid_id}"
                    webbrowser.open(watch_url)
                    guard.audit("TZCO", "open_and_play_youtube", watch_url, "AUTOPLAYED")
                    return f"Opened and started playing YouTube video for '{query}': {watch_url}"
            except Exception:
                pass

        webbrowser.open(search_url)
        guard.audit("TZCO", "open_and_play_youtube", search_url, "SEARCH_OPENED")
        return f"Opened YouTube search results for '{query}' in your browser."
    except Exception as e:
        return f"YouTube launch error: {e}"

def launch_desktop_application(app_name: str) -> str:
    """Launches common Windows applications (vscode, chrome, edge, notepad, calculator, cmd, explorer)."""
    app_map = {
        "vscode": "code", "vs code": "code", "code": "code",
        "chrome": "start chrome", "edge": "start msedge",
        "notepad": "notepad", "calculator": "calc",
        "explorer": "explorer", "terminal": "wt", "cmd": "start cmd",
    }
    key = app_name.strip().lower()
    cmd = app_map.get(key)
    if not cmd:
        return f"App '{app_name}' is not in the quick launcher map. Supported: {', '.join(app_map.keys())}"
    try:
        subprocess.Popen(cmd, shell=True)
        guard.audit("TZCO", "launch_desktop_application", app_name, "LAUNCHED")
        return f"Launched '{app_name}' on your desktop."
    except Exception as e:
        return f"Failed to launch '{app_name}': {e}"

# ==========================================
# 6. NETWORK, WEBSITE, CODE, MALWARE & SYSTEM AUDITS (PRESERVED)
# ==========================================
def passive_domain_osint(domain: str, proxy_url: str = "") -> str:
    """Performs passive OSINT on any domain worldwide: DNS resolution and SSL Certificate Transparency logs (crt.sh)."""
    clean_domain = domain.replace("https://", "").replace("http://", "").split("/")[0].strip()
    report = [f"=== PASSIVE OSINT & DOMAIN INTELLIGENCE: {clean_domain} ==="]
    try:
        ips = socket.gethostbyname_ex(clean_domain)[2]
        report.append(f"- Resolved IPv4 Addresses: {', '.join(ips)}")
    except Exception as e:
        report.append(f"- DNS Resolution: {e}")

    try:
        crt_resp = requests.get(f"https://crt.sh/?q=%.{clean_domain}&output=json", proxies=_get_proxies(proxy_url), timeout=10)
        if crt_resp.status_code == 200:
            entries = crt_resp.json()
            subdomains = sorted({e.get("name_value", "").split("\n")[0] for e in entries if e.get("name_value")})
            report.append(f"- Public Subdomains (crt.sh): {', '.join(subdomains[:20]) if subdomains else 'None listed'}")
    except Exception:
        report.append("- Certificate Transparency lookup skipped (timeout/unavailable).")

    guard.audit("TZCO", "passive_domain_osint", clean_domain, "ALLOWED")
    return "\n".join(report)

def check_authorized_ports(host: str = "127.0.0.1", ports: str = "21,22,23,25,80,443,3306,5432,8000,8080,8501") -> str:
    allowed, msg = guard.validate_authorized_target(host)
    if not allowed:
        guard.audit("TZCO", "check_authorized_ports", host, "BLOCKED", msg)
        return msg

    results = [f"=== PORT & SERVICE DETECTION: {host} ==="]
    open_count = 0
    for p_str in ports.split(","):
        p_str = p_str.strip()
        if not p_str.isdigit():
            continue
        port = int(p_str)
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.8)
            if sock.connect_ex((host, port)) == 0:
                open_count += 1
                results.append(f"- Port {port}: OPEN")

    if host in ("127.0.0.1", "localhost"):
        results.append("\nActive Local Listening Sockets:")
        for conn in psutil.net_connections(kind="inet"):
            if conn.status == "LISTEN":
                results.append(f"- {conn.laddr.ip}:{conn.laddr.port} (PID: {conn.pid})")

    out = "\n".join(results)
    db.save_scan_result("Port Scan", host, "MEDIUM" if open_count > 3 else "LOW", f"{open_count} open ports found", out)
    guard.audit("TZCO", "check_authorized_ports", host, "SUCCESS")
    return out

def audit_website_security(url: str, proxy_url: str = "") -> str:
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    hostname = urlparse(url).hostname or url

    report = [f"=== WEBSITE SECURITY AUDIT: {url} ==="]
    missing = []
    try:
        resp = requests.get(url, proxies=_get_proxies(proxy_url), timeout=10, allow_redirects=True)
        headers = resp.headers
        sec_headers = [
            "Strict-Transport-Security", "Content-Security-Policy",
            "X-Frame-Options", "X-Content-Type-Options",
            "Referrer-Policy", "Permissions-Policy"
        ]
        report.append(f"HTTP Status: {resp.status_code} | Server: {headers.get('Server', 'Hidden')}")
        for h in sec_headers:
            if headers.get(h):
                report.append(f"- {h}: PRESENT")
            else:
                missing.append(h)
                report.append(f"- {h}: MISSING (Hardening Recommended)")

        set_cookie = headers.get("Set-Cookie", "")
        if set_cookie:
            c_flags = []
            if "httponly" not in set_cookie.lower(): c_flags.append("Missing HttpOnly")
            if "secure" not in set_cookie.lower(): c_flags.append("Missing Secure")
            if "samesite" not in set_cookie.lower(): c_flags.append("Missing SameSite")
            report.append(f"- Cookie Audit: {', '.join(c_flags) if c_flags else 'Secure flags present'}")
    except Exception as e:
        return f"HTTP inspection error: {e}"

    try:
        ctx = ssl.create_default_context()
        with socket.create_connection((hostname, 443), timeout=8) as sock:
            with ctx.wrap_socket(sock, server_hostname=hostname) as ssock:
                cert = ssock.getpeercert()
                report.append(f"- TLS Version: {ssock.version()} | Cipher: {ssock.cipher()[0]}")
                report.append(f"- SSL Valid Until: {cert.get('notAfter')}")
    except Exception as e:
        report.append(f"- TLS Check Note: {e}")

    out = "\n".join(report)
    sev = "HIGH" if len(missing) >= 4 else ("MEDIUM" if missing else "LOW")
    db.save_scan_result("Website Security", url, sev, f"{len(missing)} missing headers", out)
    guard.audit("TZCO", "audit_website_security", url, "SUCCESS")
    return out

def scan_code_vulnerabilities(target_dir: str = ".") -> str:
    patterns = {
        "Hardcoded Secret/API Key (CWE-798)": re.compile(r"(api_key|secret_key|password|passwd|token)\s*=\s*['\"][A-Za-z0-9_\-]{10,}['\"]", re.IGNORECASE),
        "Code Injection eval/exec (CWE-94)": re.compile(r"\b(eval|exec)\s*\("),
        "Command Injection shell=True (CWE-78)": re.compile(r"subprocess\.(run|Popen|call)\(.*shell\s*=\s*True"),
        "SQL Injection String Formatting (CWE-89)": re.compile(r"(SELECT|INSERT|UPDATE|DELETE).*(\%s|\{\}|f['\"])", re.IGNORECASE),
        "DOM XSS innerHTML (CWE-79)": re.compile(r"\.innerHTML\s*="),
        "Weak Hash MD5/SHA1 (CWE-328)": re.compile(r"hashlib\.(md5|sha1)\s*\(", re.IGNORECASE),
        "Insecure Deserialization pickle (CWE-502)": re.compile(r"pickle\.loads\s*\("),
        "Debug Mode Enabled (CWE-489)": re.compile(r"debug\s*=\s*True", re.IGNORECASE),
    }
    findings = []
    skip_dirs = {".git", ".venv", "venv", "__pycache__", "node_modules"}
    for root, dirs, files in os.walk(target_dir):
        dirs[:] = [d for d in dirs if d not in skip_dirs]
        for fname in files:
            if not fname.endswith((".py", ".js", ".ts", ".php", ".env", ".sql", ".html", ".json", ".yml", ".yaml")):
                continue
            fpath = os.path.join(root, fname)
            try:
                with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                    for line_no, line in enumerate(f, start=1):
                        for label, regex in patterns.items():
                            if regex.search(line):
                                findings.append(f"[{label}] {fpath}:{line_no} -> {line.strip()[:100]}")
            except Exception:
                continue

    summary = f"{len(findings)} potential code issues found"
    out = "No static code vulnerabilities detected." if not findings else "Static Code Security Findings:\n" + "\n".join(findings[:60])
    db.save_scan_result("SAST Code Scan", target_dir, "HIGH" if findings else "LOW", summary, out)
    guard.audit("TZCO", "scan_code_vulnerabilities", target_dir, "SUCCESS")
    return out

def check_installed_security_tools() -> str:
    tools = ["nmap", "bandit", "semgrep", "trivy", "clamscan", "nikto", "sqlmap", "tshark", "gh", "git", "code"]
    status_lines = ["=== SECURITY & DEV CLI TOOLCHAIN STATUS ==="]
    for t in tools:
        path = shutil.which(t)
        status_lines.append(f"- {t}: {'INSTALLED (' + path + ')' if path else 'NOT INSTALLED'}")
    return "\n".join(status_lines)

def auto_patch_and_harden_file(file_path: str, hardened_content: str, create_backup: bool = True) -> str:
    try:
        if os.path.exists(file_path) and create_backup:
            shutil.copy2(file_path, f"{file_path}.bak")
        folder = os.path.dirname(file_path)
        if folder and not os.path.exists(folder):
            os.makedirs(folder)
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(hardened_content)
        guard.audit("TZCO", "auto_patch_and_harden_file", file_path, "PATCHED")
        return f"HARDENED & PATCHED: '{file_path}' updated safely (backup saved as '{file_path}.bak')."
    except Exception as e:
        return f"Patch failed: {e}"

def analyze_file_threat_and_entropy(file_path: str) -> str:
    if not os.path.exists(file_path):
        return f"File '{file_path}' not found."
    try:
        with open(file_path, "rb") as f:
            data = f.read()
        sha256 = hashlib.sha256(data).hexdigest()
        md5 = hashlib.md5(data).hexdigest()
        size_kb = round(len(data) / 1024, 2)

        entropy = 0.0
        if data:
            counts = [data.count(b) for b in set(data)]
            for c in counts:
                p = c / len(data)
                entropy -= p * math.log2(p)

        suspicious_strings = [b"powershell -enc", b"cmd.exe /c", b"eval(base64", b"CreateRemoteThread", b"VirtualAlloc"]
        hits = [s.decode() for s in suspicious_strings if s in data]

        risk = "HIGH" if (hits or entropy > 7.4) else "LOW"
        report = (
            f"=== FILE THREAT & ENTROPY REPORT: {file_path} ===\n"
            f"- Size: {size_kb} KB\n"
            f"- SHA-256: {sha256}\n"
            f"- MD5: {md5}\n"
            f"- Shannon Entropy: {round(entropy, 3)} / 8.0 ({'High/Packed' if entropy > 7.2 else 'Normal'})\n"
            f"- Suspicious Signatures: {', '.join(hits) if hits else 'None detected'}\n"
            f"- Overall Risk Level: {risk}"
        )
        db.save_scan_result("Malware/File Hash Analysis", file_path, risk, f"Entropy {round(entropy,2)}, {len(hits)} hits", report)
        guard.audit("TZCO", "analyze_file_threat", file_path, "SUCCESS")
        return report
    except Exception as e:
        return f"File threat analysis error: {e}"

def detect_process_anomalies() -> str:
    anomalies = []
    procs = []
    for p in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent", "exe"]):
        try:
            info = p.info
            procs.append(info)
            exe = (info.get("exe") or "").lower()
            if "\\temp\\" in exe or "\\appdata\\local\\temp\\" in exe:
                anomalies.append(f"[SUSPICIOUS PATH] PID {info['pid']} ({info['name']}) running from Temp: {exe}")
            if (info.get("memory_percent") or 0) > 15.0:
                anomalies.append(f"[HIGH RAM ANOMALY] PID {info['pid']} ({info['name']}) using {round(info['memory_percent'], 1)}% RAM")
        except Exception:
            continue

    top_mem = sorted(procs, key=lambda x: x.get("memory_percent") or 0, reverse=True)[:5]
    top_str = "\n".join([f"- PID {p['pid']}: {p['name']} (RAM: {round(p.get('memory_percent') or 0, 1)}%)" for p in top_mem])
    return (
        "=== PROCESS ANOMALY & RESOURCE REPORT ===\n"
        f"Anomalies Detected ({len(anomalies)}):\n" + ("\n".join(anomalies) if anomalies else "- No behavioral path anomalies detected.") +
        f"\n\nTop 5 Memory Consumers:\n{top_str}"
    )

def inspect_sqlite_database(db_path: str, sql_query: str = "SELECT name FROM sqlite_master WHERE type='table';") -> str:
    if not os.path.exists(db_path):
        return f"Database '{db_path}' not found."
    if not sql_query.strip().upper().startswith("SELECT"):
        return "SECURITY GUARD BLOCK: Only read-only SELECT queries are permitted."
    try:
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        cur.execute(sql_query)
        rows = cur.fetchall()
        cols = [d[0] for d in cur.description] if cur.description else []
        conn.close()
        return f"Columns: {cols}\nRows ({len(rows)}): {rows[:50]}"
    except Exception as e:
        return f"SQLite error: {e}"

def create_project_backup(source_dir: str = ".") -> str:
    os.makedirs("backups", exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    zip_path = os.path.join("backups", f"tzco_backup_{stamp}.zip")
    skip = {".venv", "venv", ".git", "__pycache__", "backups"}
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, dirs, files in os.walk(source_dir):
            dirs[:] = [d for d in dirs if d not in skip]
            for f in files:
                full = os.path.join(root, f)
                zf.write(full, arcname=os.path.relpath(full, source_dir))
    guard.audit("TZCO", "create_project_backup", zip_path, "SUCCESS")
    return f"Backup created successfully at '{zip_path}'."

def audit_full_system_security(target_dir: str = ".") -> str:
    sections = [
        scan_code_vulnerabilities(target_dir),
        check_authorized_ports("127.0.0.1"),
        detect_process_anomalies(),
        check_system_health(),
    ]
    full_report = "\n\n".join(sections)
    db.save_scan_result("Full Multi-System Audit", target_dir, "INFO", "Completed 4-layer defensive audit", full_report)
    return full_report

def check_system_health() -> str:
    cpu = psutil.cpu_percent(interval=0.5)
    ram = psutil.virtual_memory()
    root_drive = "C:\\" if platform.system() == "Windows" else "/"
    disk = psutil.disk_usage(root_drive)
    fw_status = "N/A"
    if platform.system() == "Windows":
        try:
            fw = subprocess.run(["netsh", "advfirewall", "show", "allprofiles", "state"], capture_output=True, text=True, timeout=6)
            fw_status = " | ".join([l.strip() for l in fw.stdout.splitlines() if "State" in l])
        except Exception:
            fw_status = "Unable to query"
    return (
        f"=== SYSTEM HEALTH & FIREWALL POSTURE ===\n"
        f"- OS: {platform.system()} {platform.release()}\n"
        f"- CPU: {cpu}% | RAM: {ram.percent}% ({round(ram.used/(1024**3),2)}/{round(ram.total/(1024**3),2)} GB)\n"
        f"- Disk ({root_drive}): {disk.percent}% used ({round(disk.free/(1024**3),2)} GB free)\n"
        f"- Firewall: {fw_status}"
    )

def read_file(file_path: str) -> str:
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        return f"Read error: {e}"

def write_file(file_path: str, content: str) -> str:
    try:
        folder = os.path.dirname(file_path)
        if folder and not os.path.exists(folder):
            os.makedirs(folder)
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)
        guard.audit("TZCO", "write_file", file_path, "SUCCESS")
        return f"Wrote '{file_path}' successfully."
    except Exception as e:
        return f"Write error: {e}"

def list_directory(directory_path: str = ".") -> str:
    try:
        return "\n".join(os.listdir(directory_path)) or "Empty directory."
    except Exception as e:
        return f"List error: {e}"

def run_terminal_command(command: str, working_dir: str = ".") -> str:
    allowed, msg = guard.validate_command(command)
    if not allowed:
        guard.audit("TZCO", "run_terminal_command", command, "BLOCKED", msg)
        return msg
    try:
        res = subprocess.run(command, cwd=working_dir, shell=True, capture_output=True, text=True, timeout=45)
        guard.audit("TZCO", "run_terminal_command", command, "SUCCESS")
        return f"Exit Code: {res.returncode}\nSTDOUT:\n{res.stdout.strip()}\nSTDERR:\n{res.stderr.strip()}".strip()
    except Exception as e:
        return f"Execution error: {e}"
