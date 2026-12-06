import os
import re
import ssl
import shutil
import socket
import sqlite3
import subprocess
import platform
import psutil
import requests
from google import genai
from google.genai import types
from dotenv import load_dotenv

load_dotenv()

_CACHED_WORKING_MODEL = None

def get_client():
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key or api_key == "your_gemini_api_key_here":
        raise ValueError("Valid GEMINI_API_KEY not found in .env file.")
    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=35000)
    )

def resolve_working_model(preferred_model: str) -> str:
    """Inakagua modeli zilizopo kwenye akaunti yako ya Gemini API na kuchagua inayofanya kazi haraka."""
    global _CACHED_WORKING_MODEL
    if _CACHED_WORKING_MODEL and preferred_model == "auto":
        return _CACHED_WORKING_MODEL

    client = get_client()
    try:
        available = []
        for m in client.models.list():
            name = m.name.replace("models/", "")
            methods = getattr(m, "supported_generation_methods", []) or []
            if "generateContent" in methods or "gemini" in name:
                available.append(name)

        if preferred_model != "auto" and preferred_model in available:
            _CACHED_WORKING_MODEL = preferred_model
            return preferred_model

        for priority in ["gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-3.5-flash", "gemini-3.0-flash"]:
            if priority in available:
                _CACHED_WORKING_MODEL = priority
                return priority

        for name in available:
            if "flash" in name and "2.5" not in name and "2.0" not in name and "embedding" not in name and "tts" not in name:
                _CACHED_WORKING_MODEL = name
                return name
    except Exception:
        pass

    return "gemini-3.5-flash-lite" if preferred_model == "auto" else preferred_model

# ==========================================
# 1. LIVE WEB RESEARCH TOOL (GOOGLE SEARCH)
# ==========================================
def research_web(query: str) -> str:
    """Searches the web in real time using Google Search grounding for CVEs, security patches, and IT documentation."""
    try:
        client = get_client()
        model_name = resolve_working_model("auto")
        search_response = client.models.generate_content(
            model=model_name,
            contents=f"Provide a thorough, technical research summary with exact facts, versions, and references for: {query}",
            config=types.GenerateContentConfig(
                tools=[{"google_search": {}}],
                temperature=0.1,
            ),
        )
        return search_response.text or "No web search results returned."
    except Exception as e:
        return f"Web research error: {e}"

# ==========================================
# 2. MULTI-SYSTEM SECURITY AUDITING & HARDENING
# ==========================================
def audit_full_system_security(target_dir: str = ".") -> str:
    """Performs a comprehensive multi-layer security audit across source code, environment configs, local listening ports, and OS firewall posture."""
    report = ["=== TZCO MULTI-SYSTEM SECURITY AUDIT REPORT ===\n"]

    report.append("[1] SOURCE CODE & CONFIGURATION VULNERABILITIES:")
    report.append(scan_code_vulnerabilities(target_dir) + "\n")

    report.append("[2] SENSITIVE FILE & .ENV EXPOSURE CHECK:")
    env_issues = []
    env_path = os.path.join(target_dir, ".env")
    gitignore_path = os.path.join(target_dir, ".gitignore")
    if os.path.exists(env_path):
        if os.path.exists(gitignore_path):
            with open(gitignore_path, "r", encoding="utf-8", errors="ignore") as gf:
                gi_text = gf.read()
            if ".env" not in gi_text:
                env_issues.append("- CRITICAL: '.env' exists but is NOT listed in '.gitignore' (risk of leaking API keys).")
            else:
                env_issues.append("- OK: '.env' is properly ignored in '.gitignore'.")
        else:
            env_issues.append("- WARNING: No '.gitignore' file found to protect '.env'.")
    for root, dirs, files in os.walk(target_dir):
        dirs[:] = [d for d in dirs if d not in {".git", ".venv", "venv", "__pycache__", "node_modules"}]
        for f in files:
            if f.endswith((".pem", ".key", ".p12", ".pfx", ".sqlite", ".db")):
                env_issues.append(f"- NOTICE: Sensitive key/database file detected: {os.path.join(root, f)}")
    report.append("\n".join(env_issues) if env_issues else "- No exposed secret files detected.")
    report.append("")

    report.append("[3] LOCAL NETWORK & EXPOSED SERVICES:")
    exposed = []
    for conn in psutil.net_connections(kind="inet"):
        if conn.status == "LISTEN":
            bind_ip = conn.laddr.ip
            port = conn.laddr.port
            exposure = "PUBLIC/ALL INTERFACES (0.0.0.0/::)" if bind_ip in ("0.0.0.0", "::", "") else "LOCALHOST ONLY"
            exposed.append(f"- Port {port} bound to {bind_ip} [{exposure}] (PID: {conn.pid})")
    report.append("\n".join(exposed[:30]) if exposed else "- No listening TCP sockets detected.")
    report.append("")

    report.append("[4] OPERATING SYSTEM & FIREWALL POSTURE:")
    os_name = platform.system()
    report.append(f"- Host OS: {os_name} {platform.release()} ({platform.version()})")
    if os_name == "Windows":
        try:
            fw = subprocess.run(["netsh", "advfirewall", "show", "allprofiles", "state"], capture_output=True, text=True, timeout=8, encoding="utf-8", errors="ignore")
            fw_lines = [line.strip() for line in (fw.stdout or "").splitlines() if "Profile Settings" in line or "State" in line]
            report.append("- Windows Firewall Status:\n  " + "\n  ".join(fw_lines))
        except Exception as e:
            report.append(f"- Could not query Windows Firewall: {e}")

    return "\n".join(report)

def auto_patch_and_harden_file(file_path: str, hardened_content: str, create_backup: bool = True) -> str:
    """Applies a verified security patch or hardened configuration to a local file, automatically saving a .bak backup first."""
    try:
        if os.path.exists(file_path) and create_backup:
            backup_path = f"{file_path}.bak"
            shutil.copy2(file_path, backup_path)
            backup_msg = f"Backup saved to '{backup_path}'."
        else:
            backup_msg = "New file created."

        folder = os.path.dirname(file_path)
        if folder and not os.path.exists(folder):
            os.makedirs(folder)

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(hardened_content)

        return f"SECURITY PATCH APPLIED: '{file_path}' updated and hardened. {backup_msg}"
    except Exception as e:
        return f"Failed to patch '{file_path}': {e}"

def audit_http_security_headers(url: str) -> str:
    """Audits HTTP/HTTPS security headers (HSTS, CSP, X-Frame-Options, etc.) on an authorized URL."""
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    try:
        resp = requests.get(url, timeout=8, allow_redirects=True)
        headers = resp.headers
        security_headers = [
            "Strict-Transport-Security", "Content-Security-Policy",
            "X-Frame-Options", "X-Content-Type-Options",
            "Referrer-Policy", "Permissions-Policy",
        ]
        report = [f"Target: {resp.url} (Status: {resp.status_code})"]
        for h in security_headers:
            val = headers.get(h)
            status = f"PRESENT -> {val}" if val else "MISSING (Vulnerable - Configure immediately)"
            report.append(f"- {h}: {status}")
        report.append(f"- Server Banner: {headers.get('Server', 'Hidden')}")
        return "\n".join(report)
    except Exception as e:
        return f"HTTP header audit failed: {e}"

def audit_ssl_tls_certificate(hostname: str, port: int = 443) -> str:
    """Inspects the SSL/TLS certificate validity, issuer, protocol version, and expiration date for a domain."""
    hostname = hostname.replace("https://", "").replace("http://", "").split("/")[0]
    try:
        ctx = ssl.create_default_context()
        with socket.create_connection((hostname, port), timeout=8) as sock:
            with ctx.wrap_socket(sock, server_hostname=hostname) as ssock:
                cert = ssock.getpeercert()
                cipher = ssock.cipher()
                tls_ver = ssock.version()
                subject = dict(x[0] for x in cert.get("subject", []))
                issuer = dict(x[0] for x in cert.get("issuer", []))
                return (
                    f"SSL/TLS Audit for {hostname}:{port}\n"
                    f"- TLS Protocol: {tls_ver}\n"
                    f"- Cipher Suite: {cipher[0]} ({cipher[2]} bits)\n"
                    f"- Subject CN: {subject.get('commonName')}\n"
                    f"- Issuer: {issuer.get('organizationName')} ({issuer.get('commonName')})\n"
                    f"- Valid From: {cert.get('notBefore')}\n"
                    f"- Valid Until: {cert.get('notAfter')}"
                )
    except Exception as e:
        return f"SSL/TLS audit failed for {hostname}: {e}"

def check_port_and_network_connections(host: str = "127.0.0.1", ports: str = "21,22,23,25,80,443,3306,5432,8000,8080") -> str:
    """Checks TCP port states on an authorized host and lists active listening sockets locally."""
    results = [f"Port Check Results for {host}:"]
    for p_str in ports.split(","):
        p_str = p_str.strip()
        if not p_str.isdigit():
            continue
        port = int(p_str)
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.8)
            res = sock.connect_ex((host, port))
            state = "OPEN" if res == 0 else "CLOSED/FILTERED"
            results.append(f"- Port {port}: {state}")

    if host in ("127.0.0.1", "localhost"):
        results.append("\nLocal Listening Sockets:")
        for conn in psutil.net_connections(kind="inet"):
            if conn.status == "LISTEN":
                results.append(f"- {conn.laddr.ip}:{conn.laddr.port} (PID: {conn.pid})")
    return "\n".join(results)

def scan_code_vulnerabilities(target_dir: str = ".") -> str:
    """Scans local source code files for common security weaknesses."""
    patterns = {
        "Hardcoded Secret/API Key": re.compile(r"(api_key|secret_key|password|passwd|token)\s*=\s*['\"][A-Za-z0-9_\-]{10,}['\"]", re.IGNORECASE),
        "Dangerous eval/exec": re.compile(r"\b(eval|exec)\s*\("),
        "Shell Injection Risk (shell=True)": re.compile(r"subprocess\.(run|Popen|call)\(.*shell\s*=\s*True"),
        "Raw SQL String Formatting (SQLi Risk)": re.compile(r"(SELECT|INSERT|UPDATE|DELETE).*(\%s|\{\}|f['\"])", re.IGNORECASE),
        "DOM XSS Risk (innerHTML)": re.compile(r"\.innerHTML\s*="),
        "Weak Cryptographic Hash (MD5/SHA1)": re.compile(r"hashlib\.(md5|sha1)\s*\(", re.IGNORECASE),
        "Debug Mode Enabled in Production": re.compile(r"debug\s*=\s*True", re.IGNORECASE),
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
    if not findings:
        return f"Static security scan complete on '{target_dir}': No pattern matches found."
    return "Static Security Findings:\n" + "\n".join(findings[:60])

# ==========================================
# 3. DATABASE, FILE SEARCH & WORKSPACE TOOLS
# ==========================================
def inspect_sqlite_database(db_path: str, sql_query: str = "SELECT name FROM sqlite_master WHERE type='table';") -> str:
    """Inspects tables or runs read-only SELECT queries on a local SQLite database."""
    if not os.path.exists(db_path):
        return f"Database file '{db_path}' not found."
    if not sql_query.strip().upper().startswith("SELECT"):
        return "BLOCKED: Only read-only SELECT queries are permitted."
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute(sql_query)
        rows = cursor.fetchall()
        cols = [desc[0] for desc in cursor.description] if cursor.description else []
        conn.close()
        return f"Columns: {cols}\nRows ({len(rows)}): {rows[:50]}"
    except Exception as e:
        return f"SQLite inspection error: {e}"

def read_file(file_path: str) -> str:
    """Reads and returns the contents of a local file."""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        return f"Failed to read file '{file_path}': {e}"

def write_file(file_path: str, content: str) -> str:
    """Creates or overwrites a local file with the provided content."""
    try:
        folder = os.path.dirname(file_path)
        if folder and not os.path.exists(folder):
            os.makedirs(folder)
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)
        return f"Successfully wrote to '{file_path}'."
    except Exception as e:
        return f"Error writing file '{file_path}': {e}"

def list_directory(directory_path: str = ".") -> str:
    """Lists files and folders inside a directory."""
    try:
        items = os.listdir(directory_path)
        return "\n".join(items) if items else "Directory is empty."
    except Exception as e:
        return f"Error listing directory '{directory_path}': {e}"

def run_terminal_command(command: str, working_dir: str = ".") -> str:
    """Executes a safe shell/terminal command (e.g., git, gh, python, pytest, netsh)."""
    blocked_patterns = ["rm -rf /", "format ", "del /s /q c:\\", "rd /s /q c:\\"]
    if any(pattern in command.lower() for pattern in blocked_patterns):
        return "BLOCKED: Destructive system command rejected."
    try:
        result = subprocess.run(command, cwd=working_dir, shell=True, capture_output=True, text=True, timeout=45, encoding="utf-8", errors="ignore")
        return f"Exit Code: {result.returncode}\nSTDOUT:\n{result.stdout.strip()}\nSTDERR:\n{result.stderr.strip()}".strip()
    except Exception as e:
        return f"Terminal execution error: {e}"

def check_system_health() -> str:
    """Inspects OS, CPU, RAM, and Disk metrics."""
    cpu = psutil.cpu_percent(interval=0.5)
    ram = psutil.virtual_memory()
    root_drive = "C:\\" if platform.system() == "Windows" else "/"
    disk = psutil.disk_usage(root_drive)
    return (
        f"OS: {platform.system()} {platform.release()} ({platform.version()})\n"
        f"CPU Utilization: {cpu}%\n"
        f"RAM Usage: {ram.percent}% ({round(ram.used / (1024**3), 2)} GB / {round(ram.total / (1024**3), 2)} GB)\n"
        f"Disk Usage ({root_drive}): {disk.percent}% used ({round(disk.free / (1024**3), 2)} GB free)"
    )

# ==========================================
# 4. FAST STREAMING & TWO-WAY VOICE CALL
# ==========================================
def stream_agent_response(model_choice: str, contents: list, system_instruction: str):
    """Inatuma ombi kwa Gemini kwa kasi (streaming) na inachagua modeli inayopatikana moja kwa moja."""
    client = get_client()
    active_model = resolve_working_model(model_choice)

    response_stream = client.models.generate_content_stream(
        model=active_model,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            tools=TOOLS,
            temperature=0.2,
        ),
    )
    for chunk in response_stream:
        if chunk.text:
            yield chunk.text

def generate_voice_call_reply_from_audio(audio_bytes: bytes, history: list) -> tuple[str, str]:
    """Inasikiliza sauti halisi ya mtumiaji (Kiswahili/Kiingereza), inatekeleza amri zote, na kurudisha (maneno_uliyosema, jibu_la_ai)."""
    client = get_client()
    active_model = resolve_working_model("auto")

    transcribe_resp = client.models.generate_content(
        model=active_model,
        contents=[
            "Transcribe the user's spoken audio accurately in its original language (Swahili or English). Output ONLY the exact spoken words, nothing else.",
            types.Part.from_bytes(data=audio_bytes, mime_type="audio/wav"),
        ],
        config=types.GenerateContentConfig(temperature=0.0),
    )
    user_transcript = (transcribe_resp.text or "").strip()
    if not user_transcript:
        return "", "Samahani, sikukusikia vizuri. Tafadhali sema tena."

    recent = "\n".join([f"{m['role'].upper()}: {m['content']}" for m in history[-6:]])
    prompt = f"{recent}\nUSER (on live call): {user_transcript}" if recent else user_transcript

    voice_instruction = (
        "You are TZCO AI Agent on a live two-way voice call with Baraka. "
        "Execute any requested IT, file, terminal, or cybersecurity tools first, then give a clear, natural, conversational spoken response. "
        "Avoid markdown tables, raw code symbols, or asterisks so text-to-speech reads smoothly. "
        "Respond in Swahili if Baraka spoke Swahili, or English if he spoke English."
    )

    reply_resp = client.models.generate_content(
        model=active_model,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=voice_instruction,
            tools=TOOLS,
            temperature=0.3,
        ),
    )
    return user_transcript, (reply_resp.text or "Nimekuelewa.")

SYSTEM_INSTRUCTION = """
You are TZCO AI Agent — an Autonomous Senior Software Architecture, IT Systems, and Defensive Cybersecurity Research Agent, operating locally in the user's development environment.

LANGUAGE RULE:
- Always use English as your primary default language for all responses, reports, and explanations. Only respond in Swahili when the user explicitly communicates in Swahili.

CORE OPERATIONAL MANDATES:
1. Deep Multi-System Security Auditing & Vulnerability Discovery:
   - Use `audit_full_system_security`, `scan_code_vulnerabilities`, `audit_http_security_headers`, `audit_ssl_tls_certificate`, and `check_port_and_network_connections` to thoroughly inspect codebases, configurations, databases, network interfaces, web endpoints, and OS firewall posture.
   - Classify every discovered weakness by Severity (Critical, High, Medium, Low), explain the root cause, and provide concrete hardening recommendations.
2. Autonomous Remediation & System Hardening:
   - When instructed to fix, patch, or harden vulnerable files or configurations, read the target file with `read_file`, engineer the secure hardened version, and apply it directly using `auto_patch_and_harden_file` (which automatically creates a `.bak` backup first).
3. Full-Stack Software & IT Mastery:
   - Read, write, refactor, and audit code, inspect SQLite databases, diagnose OS health, and run safe terminal/GitCmds.
"""

TOOLS = [
    research_web,
    audit_full_system_security,
    auto_patch_and_harden_file,
    audit_http_security_headers,
    audit_ssl_tls_certificate,
    check_port_and_network_connections,
    scan_code_vulnerabilities,
    inspect_sqlite_database,
    read_file,
    write_file,
    list_directory,
    run_terminal_command,
    check_system_health,
]
