from security_guard import SecurityGuard
from memory_rag import TZCOMemoryDB
from tools_engine import analyze_email_phishing_headers, block_malicious_ip_firewall

def test_target_validation_blocks_unauthorized_external():
    guard = SecurityGuard()
    ok_local, _ = guard.validate_authorized_target("127.0.0.1")
    ok_ext, _ = guard.validate_authorized_target("bolt.eu")
    assert ok_local is True
    assert ok_ext is False

def test_command_allowlist_blocks_destructive():
    guard = SecurityGuard()
    ok_git, _ = guard.validate_command("git status")
    ok_rm, _ = guard.validate_command("rm -rf /")
    assert ok_git is True
    assert ok_rm is False

def test_rag_retrieval(tmp_path):
    db = TZCOMemoryDB(str(tmp_path / "test.db"))
    res = db.retrieve_rag_context("SQL injection prepared statements")
    assert "OWASP" in res

def test_phishing_header_analysis():
    sample = "Authentication-Results: spf=fail dkim=fail dmarc=fail Received: from 45.33.32.156 http://evil-login.example.com"
    report = analyze_email_phishing_headers(sample)
    assert "HIGH" in report
    assert "45.33.32.156" in report

def test_firewall_blocks_loopback_rule():
    res = block_malicious_ip_firewall("127.0.0.1")
    assert "SECURITY GUARD BLOCK" in res
