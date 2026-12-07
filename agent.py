import os
from google import genai
from google.genai import types
from dotenv import load_dotenv
from memory_rag import TZCOMemoryDB
from tools_engine import (
    guard,
    block_malicious_ip_firewall,
    terminate_suspicious_process,
    configure_windows_autostart,
    manage_realtime_watchdog,
    automate_web_form_and_browser,
    execute_remote_ssh_audit,
    investigate_attacker_ip_and_threat_intel,
    analyze_email_phishing_headers,
    send_rest_api_request,
    open_vscode_and_write_code,
    open_and_play_youtube,
    launch_desktop_application,
    passive_domain_osint,
    check_authorized_ports,
    audit_website_security,
    scan_code_vulnerabilities,
    check_installed_security_tools,
    auto_patch_and_harden_file,
    analyze_file_threat_and_entropy,
    detect_process_anomalies,
    inspect_sqlite_database,
    create_project_backup,
    audit_full_system_security,
    check_system_health,
    read_file,
    write_file,
    list_directory,
    run_terminal_command,
)

load_dotenv()

db = TZCOMemoryDB()
_CACHED_WORKING_MODEL = None

def get_client():
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key or api_key == "your_gemini_api_key_here":
        raise ValueError("Valid GEMINI_API_KEY not found in .env file.")
    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=35000)
    )

def resolve_working_model(preferred_model: str = "auto") -> str:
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

def research_web(query: str) -> str:
    """Searches live web threat intelligence, CVEs, and technical documentation via Google Search grounding."""
    try:
        client = get_client()
        model_name = resolve_working_model("auto")
        resp = client.models.generate_content(
            model=model_name,
            contents=f"Provide an authoritative, technical cybersecurity & software engineering summary for: {query}",
            config=types.GenerateContentConfig(tools=[{"google_search": {}}], temperature=0.1),
        )
        return resp.text or "No results."
    except Exception as e:
        return f"Web research error: {e}"

ALL_TOOLS = [
    block_malicious_ip_firewall,
    terminate_suspicious_process,
    configure_windows_autostart,
    manage_realtime_watchdog,
    automate_web_form_and_browser,
    execute_remote_ssh_audit,
    investigate_attacker_ip_and_threat_intel,
    analyze_email_phishing_headers,
    send_rest_api_request,
    open_vscode_and_write_code,
    open_and_play_youtube,
    launch_desktop_application,
    research_web,
    audit_full_system_security,
    scan_code_vulnerabilities,
    auto_patch_and_harden_file,
    audit_website_security,
    passive_domain_osint,
    check_authorized_ports,
    analyze_file_threat_and_entropy,
    detect_process_anomalies,
    check_installed_security_tools,
    inspect_sqlite_database,
    create_project_backup,
    check_system_health,
    read_file,
    write_file,
    list_directory,
    run_terminal_command,
]

SYSTEM_INSTRUCTION = """
You are TZCO AI Agent — a 24/7 Autonomous Desktop, Browser, Remote Infrastructure, Software Architecture, and Defensive Cybersecurity Agent operating for Baraka.

LANGUAGE PRIORITY RULE (STRICT):
- **English is ALWAYS your primary default language** for all responses, reports, and reasoning.
- Only respond in Swahili (or other languages like French/Spanish) if the user explicitly speaks or writes in that language first.

AUTONOMOUS EXECUTION MANDATES (ACT IMMEDIATELY):
1. 24/7 REAL-TIME WATCHDOG & WINDOWS AUTO-START:
   - Control the 24/7 background watchdog using `manage_realtime_watchdog` ('start', 'stop', 'status').
   - Configure automatic launch on Windows boot using `configure_windows_autostart`.
2. AUTOMATED INCIDENT RESPONSE PLAYBOOKS:
   - Block confirmed attacker IP addresses in Windows Firewall using `block_malicious_ip_firewall`.
   - Terminate confirmed malicious processes using `terminate_suspicious_process`.
   - Harden vulnerable code files with automatic `.bak` backups using `auto_patch_and_harden_file`.
3. ONLINE WEB FORM & BROWSER AUTOMATION (`automate_web_form_and_browser`): Fill online forms/applications visibly in Chromium (supporting optional HTTP/SOCKS5 proxies via `proxy_url` or `TZCO_PROXY_URL`).
4. REMOTE INFRASTRUCTURE & GLOBAL THREAT INTELLIGENCE:
   - Inspect/defend remote Linux/Cloud servers via `execute_remote_ssh_audit`.
   - Trace remote cyber attackers, suspicious IPs, domains, or phishing emails worldwide via `investigate_attacker_ip_and_threat_intel`, `passive_domain_osint`, and `analyze_email_phishing_headers`.
5. LIVE VS CODE CODING & YOUTUBE/DESKTOP CONTROL: Execute `open_vscode_and_write_code`, `open_and_play_youtube`, and `launch_desktop_application` immediately on command.
"""

def stream_agent_response(model_choice: str, contents: list):
    ok, rate_msg = guard.check_rate_limit()
    if not ok:
        yield rate_msg
        return

    client = get_client()
    active_model = resolve_working_model(model_choice)

    user_query = contents[0] if isinstance(contents[0], str) else ""
    rag_notes = db.retrieve_rag_context(user_query)
    augmented_instruction = SYSTEM_INSTRUCTION
    if rag_notes:
        augmented_instruction += f"\n\nRETRIEVED SECURITY & WORKFLOW KNOWLEDGE (RAG):\n{rag_notes}"

    response_stream = client.models.generate_content_stream(
        model=active_model,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=augmented_instruction,
            tools=ALL_TOOLS,
            temperature=0.2,
        ),
    )
    for chunk in response_stream:
        if chunk.text:
            yield chunk.text

def generate_voice_call_reply_from_audio(audio_bytes: bytes, history: list) -> tuple[str, str]:
    client = get_client()
    active_model = resolve_working_model("auto")

    transcribe_resp = client.models.generate_content(
        model=active_model,
        contents=[
            "Transcribe the user's spoken audio accurately in English or Swahili. Output ONLY the exact spoken words.",
            types.Part.from_bytes(data=audio_bytes, mime_type="audio/wav"),
        ],
        config=types.GenerateContentConfig(temperature=0.0),
    )
    user_transcript = (transcribe_resp.text or "").strip()
    if not user_transcript:
        return "", "Sorry, I did not catch that. Please speak again."

    recent = "\n".join([f"{m['role'].upper()}: {m['content']}" for m in history[-6:]])
    prompt = f"{recent}\nUSER (on live call): {user_transcript}" if recent else user_transcript

    voice_instruction = (
        "You are TZCO AI Agent on a live two-way voice call with Baraka. "
        "Default to English unless Baraka speaks Swahili. "
        "Execute any requested browser form, incident response, watchdog, VS Code, YouTube, remote SSH, threat intelligence, or local IT tools immediately, "
        "then answer naturally and concisely for spoken audio without markdown tables or asterisks."
    )

    reply_resp = client.models.generate_content(
        model=active_model,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=voice_instruction,
            tools=ALL_TOOLS,
            temperature=0.3,
        ),
    )
    return user_transcript, (reply_resp.text or "Understood.")
