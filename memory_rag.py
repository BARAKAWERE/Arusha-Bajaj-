import re
import math
import sqlite3
import datetime
from collections import Counter

DB_PATH = "tzco_enterprise.db"

DEFAULT_KNOWLEDGE_DOCS = [
    ("OWASP Top 10 - A01 Broken Access Control", "Enforce Role-Based Access Control (RBAC), deny by default, validate server-side ownership on every API request, and disable directory listing."),
    ("OWASP Top 10 - A03 Injection (SQLi/XSS/Command)", "Use parameterized SQL queries (prepared statements), escape HTML outputs, avoid innerHTML with untrusted data, and avoid shell=True in subprocess calls."),
    ("OWASP Top 10 - A05 Security Misconfiguration", "Disable debug=True in production, set HSTS, CSP, X-Frame-Options, X-Content-Type-Options headers, remove default credentials, and close unused ports."),
    ("MITRE ATT&CK - T1059 Command & Scripting Interpreter", "Monitor PowerShell, Bash, and Python process trees; enforce command allowlisting and script block logging."),
    ("NIST CSF - Identify, Protect, Detect, Respond, Recover", "Maintain asset inventory, encrypt secrets (.env), run continuous vulnerability scans, maintain .bak/zip backups, and log all administrative events."),
    ("CWE-798 Use of Hard-coded Credentials", "Never store API keys, database passwords, or tokens directly in source code. Load them from environment variables (.env) excluded via .gitignore."),
    ("Global Threat Intelligence & Attacker Attribution", "To trace remote attackers or suspicious IPs/domains anywhere in the world safely, use `investigate_attacker_ip_and_threat_intel`, `passive_domain_osint`, and `analyze_email_phishing_headers` to gather ASN, geolocation, ISP abuse contacts, DNS/SPF/DMARC, and TLS records."),
    ("24/7 Watchdog & Automated Incident Response", "TZCO includes a 24/7 background system watchdog (`watchdog_daemon.py`) that logs real-time CPU/RAM/Temp-process alerts into `watchdog_alerts`, plus Automated Incident Response playbooks to block attacker IPs in Windows Firewall (`block_malicious_ip_firewall`) and terminate malicious processes (`terminate_suspicious_process`)."),
]

class TZCOMemoryDB:
    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self._init_db()
        self._seed_knowledge_base()

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def _init_db(self):
        conn = self._connect()
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                role TEXT,
                content TEXT
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS scan_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                scan_type TEXT,
                target TEXT,
                severity TEXT,
                summary TEXT,
                raw_report TEXT
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS knowledge_base (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT UNIQUE,
                content TEXT
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                actor TEXT,
                action TEXT,
                target TEXT,
                status TEXT,
                details TEXT
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS watchdog_alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                severity TEXT,
                category TEXT,
                message TEXT,
                resolved INTEGER DEFAULT 0
            )
        """)
        conn.commit()
        conn.close()

    def _seed_knowledge_base(self):
        conn = self._connect()
        cur = conn.cursor()
        for title, content in DEFAULT_KNOWLEDGE_DOCS:
            cur.execute("INSERT OR IGNORE INTO knowledge_base (title, content) VALUES (?, ?)", (title, content))
        conn.commit()
        conn.close()

    def add_knowledge(self, title: str, content: str):
        conn = self._connect()
        cur = conn.cursor()
        cur.execute("INSERT OR REPLACE INTO knowledge_base (title, content) VALUES (?, ?)", (title, content))
        conn.commit()
        conn.close()

    def retrieve_rag_context(self, query: str, top_k: int = 3) -> str:
        conn = self._connect()
        cur = conn.cursor()
        cur.execute("SELECT title, content FROM knowledge_base")
        docs = cur.fetchall()
        conn.close()

        def tokenize(text):
            return Counter(re.findall(r"[a-z0-9_]+", text.lower()))

        q_vec = tokenize(query)
        if not q_vec:
            return ""

        scored = []
        for title, content in docs:
            d_vec = tokenize(f"{title} {content}")
            common = set(q_vec.keys()) & set(d_vec.keys())
            num = sum(q_vec[k] * d_vec[k] for k in common)
            den = math.sqrt(sum(v*v for v in q_vec.values())) * math.sqrt(sum(v*v for v in d_vec.values()))
            score = num / den if den else 0.0
            if score > 0.05:
                scored.append((score, title, content))

        scored.sort(reverse=True, key=lambda x: x[0])
        if not scored:
            return ""
        return "\n".join([f"- [{t}]: {c}" for _, t, c in scored[:top_k]])

    def save_message(self, role: str, content: str):
        conn = self._connect()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO conversations (timestamp, role, content) VALUES (?, ?, ?)",
            (datetime.datetime.now().isoformat(), role, content)
        )
        conn.commit()
        conn.close()

    def get_recent_messages(self, limit: int = 30) -> list[dict]:
        conn = self._connect()
        cur = conn.cursor()
        cur.execute("SELECT role, content FROM conversations ORDER BY id DESC LIMIT ?", (limit,))
        rows = cur.fetchall()
        conn.close()
        return [{"role": r[0], "content": r[1]} for r in reversed(rows)]

    def clear_messages(self):
        conn = self._connect()
        cur = conn.cursor()
        cur.execute("DELETE FROM conversations")
        conn.commit()
        conn.close()

    def save_scan_result(self, scan_type: str, target: str, severity: str, summary: str, raw_report: str):
        conn = self._connect()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO scan_results (timestamp, scan_type, target, severity, summary, raw_report) VALUES (?, ?, ?, ?, ?, ?)",
            (datetime.datetime.now().isoformat(), scan_type, target, severity, summary, raw_report)
        )
        conn.commit()
        conn.close()

    def get_scan_history(self, limit: int = 25) -> list[tuple]:
        conn = self._connect()
        cur = conn.cursor()
        cur.execute("SELECT id, timestamp, scan_type, target, severity, summary FROM scan_results ORDER BY id DESC LIMIT ?", (limit,))
        rows = cur.fetchall()
        conn.close()
        return rows

    def log_audit_event(self, actor: str, action: str, target: str, status: str, details: str = ""):
        conn = self._connect()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO audit_logs (timestamp, actor, action, target, status, details) VALUES (?, ?, ?, ?, ?, ?)",
            (datetime.datetime.now().isoformat(), actor, action, target, status, details)
        )
        conn.commit()
        conn.close()

    def get_audit_logs(self, limit: int = 40) -> list[tuple]:
        conn = self._connect()
        cur = conn.cursor()
        cur.execute("SELECT timestamp, actor, action, target, status, details FROM audit_logs ORDER BY id DESC LIMIT ?", (limit,))
        rows = cur.fetchall()
        conn.close()
        return rows

    def log_watchdog_alert(self, severity: str, category: str, message: str):
        conn = self._connect()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO watchdog_alerts (timestamp, severity, category, message, resolved) VALUES (?, ?, ?, ?, 0)",
            (datetime.datetime.now().isoformat(), severity, category, message)
        )
        conn.commit()
        conn.close()

    def get_watchdog_alerts(self, limit: int = 30) -> list[tuple]:
        conn = self._connect()
        cur = conn.cursor()
        cur.execute("SELECT id, timestamp, severity, category, message, resolved FROM watchdog_alerts ORDER BY id DESC LIMIT ?", (limit,))
        rows = cur.fetchall()
        conn.close()
        return rows
