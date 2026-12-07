import os
import time
import hashlib
from urllib.parse import urlparse
from dotenv import load_dotenv

load_dotenv()

ALLOWED_TERMINAL_PREFIXES = (
    "git ", "gh ", "python ", "pytest", "pip ", "dir", "ls", "code ",
    "netsh advfirewall", "netsh wlan show", "ipconfig", "ping ",
    "nslookup ", "tracert ", "nmap ", "bandit ", "semgrep ", "trivy ", "clamscan ",
    "start ", "explorer "
)

class SecurityGuard:
    def __init__(self, db_logger=None):
        self.db_logger = db_logger
        self.rate_window = []

    def verify_password(self, input_password: str) -> bool:
        expected = os.environ.get("TZCO_ACCESS_PASSWORD", "")
        if not expected:
            return True
        return hashlib.sha256(input_password.encode()).hexdigest() == hashlib.sha256(expected.encode()).hexdigest()

    def check_rate_limit(self, max_requests_per_min: int = 50) -> tuple[bool, str]:
        now = time.time()
        self.rate_window = [t for t in self.rate_window if now - t < 60]
        if len(self.rate_window) >= max_requests_per_min:
            return False, "RATE LIMIT EXCEEDED: Too many requests per minute."
        self.rate_window.append(now)
        return True, "OK"

    def validate_authorized_target(self, target: str) -> tuple[bool, str]:
        raw_allowed = os.environ.get("TZCO_AUTHORIZED_DOMAINS", "localhost,127.0.0.1")
        allowed_hosts = [h.strip().lower() for h in raw_allowed.split(",") if h.strip()]

        clean = target.strip().lower()
        if "://" in clean:
            clean = urlparse(clean).hostname or clean
        else:
            clean = clean.split(":")[0].split("/")[0]

        if clean in allowed_hosts or clean.startswith("192.168.") or clean.startswith("10."):
            return True, f"Target '{clean}' verified as authorized."
        return False, (
            f"SECURITY GUARD BLOCK: Active probing on external target '{clean}' is blocked because it is not listed "
            f"in TZCO_AUTHORIZED_DOMAINS. Use passive OSINT tools (`passive_domain_osint`, "
            f"`investigate_attacker_ip_and_threat_intel`, `analyze_email_phishing_headers`) or add authorized domains in .env."
        )

    def validate_command(self, command: str) -> tuple[bool, str]:
        clean_cmd = command.strip().lower()
        dangerous_operators = ["&&", "||", ";", "|", ">", "<", "`", "$("]
        if any(op in clean_cmd for op in dangerous_operators):
            return False, "SECURITY GUARD BLOCK: Chained shell operators are blocked."
        if not any(clean_cmd.startswith(prefix) for prefix in ALLOWED_TERMINAL_PREFIXES):
            return False, f"SECURITY GUARD BLOCK: Command '{command}' is not in the approved allowlist."
        return True, "Command allowed."

    def audit(self, actor: str, action: str, target: str, status: str, details: str = ""):
        if self.db_logger:
            self.db_logger.log_audit_event(actor, action, target, status, details)
