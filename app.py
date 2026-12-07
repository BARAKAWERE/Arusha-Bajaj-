import os
import json
import hashlib
import streamlit as st
import streamlit.components.v1 as components
from google.genai import types
from memory_rag import TZCOMemoryDB
from watchdog_daemon import start_background_watchdog, stop_background_watchdog, is_watchdog_active
from tools_engine import (
    guard,
    check_system_health,
    check_installed_security_tools,
    create_project_backup,
    configure_windows_autostart,
)
from agent import stream_agent_response, generate_voice_call_reply_from_audio

LOGO_PATH = "tzco_logo.png"
page_icon = LOGO_PATH if os.path.exists(LOGO_PATH) else "🛡️"

st.set_page_config(
    page_title="TZCO AI Agent Enterprise",
    page_icon=page_icon,
    layout="centered",
    initial_sidebar_state="collapsed"
)

db = TZCOMemoryDB()
start_background_watchdog(20)

# ==========================================
# GLOBAL CYBER-DARK THEME CSS (FIXES ALL WHITE INPUTS & BUTTONS)
# ==========================================
CUSTOM_CSS = """
<style>
    /* 1. Force Deep Cyber-Dark Background Across Entire App */
    .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"], section.main {
        background: radial-gradient(circle at 50% 0%, #111b33 0%, #090c14 50%, #05070b 100%) !important;
        color: #F3F4F6 !important;
        font-family: 'Inter', 'Segoe UI', Roboto, sans-serif !important;
    }
    header[data-testid="stHeader"], [data-testid="stBottom"], [data-testid="stBottomBlockContainer"] {
        background: #090c14 !important;
        border-top: 1px solid rgba(59, 130, 246, 0.18) !important;
    }
    #MainMenu, footer { visibility: hidden; }
    .block-container { max-width: 860px; padding-top: 1.4rem; padding-bottom: 6.5rem; }

    /* 2. Force All Text & Markdown to Bright Readable Colors */
    p, li, span, label, h1, h2, h3, h4, .stMarkdown, .stCaption {
        color: #F3F4F6 !important;
    }

    /* 3. Fix Chat Input Box (Dark Background + Crisp White Typed Text) */
    [data-testid="stChatInput"], [data-testid="stChatInput"] > div {
        background-color: #131926 !important;
        border: 1.5px solid #2D3B55 !important;
        border-radius: 16px !important;
        box-shadow: 0 4px 20px rgba(0, 0, 0, 0.45) !important;
    }
    [data-testid="stChatInput"]:focus-within {
        border-color: #3B82F6 !important;
        box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.28) !important;
    }
    [data-testid="stChatInput"] textarea,
    [data-testid="stChatInputTextArea"],
    textarea, input[type="text"], input[type="password"] {
        background-color: #131926 !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        caret-color: #60A5FA !important;
        font-size: 0.98rem !important;
    }
    [data-testid="stChatInput"] textarea::placeholder,
    input::placeholder, textarea::placeholder {
        color: #94A3B8 !important;
        -webkit-text-fill-color: #94A3B8 !important;
        opacity: 1 !important;
    }
    [data-testid="stChatInput"] button {
        background-color: #2563EB !important;
        color: #FFFFFF !important;
        border-radius: 12px !important;
    }

    /* 4. Fix All Buttons & Popovers (Dark Glass Style — No White Boxes!) */
    div.stButton > button,
    [data-testid="stPopover"] > button,
    [data-testid="stFormSubmitButton"] > button {
        background: linear-gradient(180deg, #1A2234 0%, #121826 100%) !important;
        color: #F8FAFC !important;
        border: 1px solid #2E3C56 !important;
        border-radius: 12px !important;
        font-weight: 500 !important;
        transition: all 0.2s ease !important;
    }
    div.stButton > button:hover,
    [data-testid="stPopover"] > button:hover {
        background: linear-gradient(180deg, #24314B 0%, #192236 100%) !important;
        border-color: #60A5FA !important;
        color: #FFFFFF !important;
        transform: translateY(-1px);
    }
    div.stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #2563EB 0%, #1D4ED8 100%) !important;
        border: 1px solid #60A5FA !important;
        color: #FFFFFF !important;
    }

    /* 5. Popover Dropdown Panels & Selectboxes */
    [data-testid="stPopoverBody"], div[data-baseweb="popover"], div[data-baseweb="select"] > div {
        background-color: #131926 !important;
        color: #F8FAFC !important;
        border: 1px solid #2E3C56 !important;
        border-radius: 14px !important;
    }

    /* 6. Tabs Styling */
    button[data-baseweb="tab"] {
        background-color: transparent !important;
        color: #94A3B8 !important;
        font-weight: 600 !important;
    }
    button[data-baseweb="tab"][aria-selected="true"] {
        color: #60A5FA !important;
        border-bottom-color: #3B82F6 !important;
    }

    /* 7. Chat Message Cards */
    [data-testid="stChatMessage"] {
        background: rgba(19, 25, 38, 0.88) !important;
        border: 1px solid rgba(59, 130, 246, 0.22) !important;
        border-radius: 16px !important;
        padding: 14px 18px !important;
        margin-bottom: 12px !important;
        box-shadow: 0 4px 14px rgba(0, 0, 0, 0.3) !important;
    }

    /* 8. Top Command Banner & Hero Card */
    .tzco-banner {
        background: linear-gradient(90deg, rgba(23,37,66,0.85) 0%, rgba(15,23,42,0.9) 100%);
        border: 1px solid rgba(96, 165, 250, 0.3);
        border-radius: 14px;
        padding: 10px 16px;
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin-bottom: 10px;
    }
    .hero-card {
        background: linear-gradient(180deg, rgba(23,34,58,0.65) 0%, rgba(13,18,30,0.85) 100%);
        border: 1px solid rgba(96, 165, 250, 0.25);
        border-radius: 20px;
        padding: 24px 20px;
        text-align: center;
        margin: 12px 0 18px 0;
    }
    .hero-title {
        font-size: 2.0rem;
        font-weight: 700;
        background: linear-gradient(90deg, #FFFFFF 0%, #93C5FD 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-top: 8px;
    }
    .hero-sub {
        font-size: 0.9rem;
        color: #94A3B8 !important;
        margin-top: 6px;
    }
    .live-call-box {
        background: linear-gradient(180deg, rgba(29,53,99,0.85) 0%, rgba(13,18,30,0.95) 100%);
        border: 1px solid #3B82F6;
        border-radius: 20px;
        padding: 20px;
        text-align: center;
        margin: 12px 0;
    }
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

# ==========================================
# USER AUTHENTICATION LOCK SCREEN
# ==========================================
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

if not st.session_state.authenticated:
    _, lock_col, _ = st.columns([1, 2.2, 1])
    with lock_col:
        st.markdown("<div style='height:3.5rem;'></div>", unsafe_allow_html=True)
        if os.path.exists(LOGO_PATH):
            st.image(LOGO_PATH, width=80)
        st.markdown("### 🔒 TZCO AI Agent Enterprise")
        st.caption("Authorized Personnel Only — Baraka Shadrack Were")
        pwd = st.text_input("Access Password", type="password", placeholder="Enter password (e.g. Baraka@2026)...")
        if st.button("🔓 Unlock Command Center", use_container_width=True, type="primary"):
            if guard.verify_password(pwd):
                st.session_state.authenticated = True
                guard.audit("Baraka", "LOGIN", "TZCO_UI", "SUCCESS")
                st.rerun()
            else:
                guard.audit("Unknown", "LOGIN", "TZCO_UI", "FAILED")
                st.error("Access Denied.")
    st.stop()

# ==========================================
# SESSION STATE INIT
# ==========================================
if "messages" not in st.session_state:
    st.session_state.messages = db.get_recent_messages(30)
if "voice_reply" not in st.session_state:
    st.session_state.voice_reply = False
if "selected_model" not in st.session_state:
    st.session_state.selected_model = "auto"
if "live_call_active" not in st.session_state:
    st.session_state.live_call_active = False
if "last_audio_hash" not in st.session_state:
    st.session_state.last_audio_hash = ""
if "call_turn" not in st.session_state:
    st.session_state.call_turn = 0

def speak_text_browser(text: str):
    clean_text = text.replace("`", "").replace("*", "").replace("#", "").replace("\n", " ")
    safe_json = json.dumps(clean_text[:1500])
    components.html(f"""
        <script>
            window.speechSynthesis.cancel();
            const utterance = new SpeechSynthesisUtterance({safe_json});
            utterance.rate = 1.03;
            window.speechSynthesis.speak(utterance);
        </script>
    """, height=0)

# ==========================================
# TOP COMMAND BAR
# ==========================================
wd_badge = "🟢 24/7 Watchdog Active" if is_watchdog_active() else "🔴 Watchdog Off"
top_l, top_r = st.columns([4.2, 2.4])
with top_l:
    st.markdown(
        f"""
        <div class="tzco-banner">
            <div>
                <span style="font-size:1.15rem; font-weight:700; color:#FFFFFF;">🛡️ TZCO AI AGENT</span>
                <span style="font-size:0.8rem; color:#60A5FA; margin-left:8px;">ENTERPRISE EDITION</span>
            </div>
            <span style="font-size:0.82rem; color:#34D399; font-weight:600;">{wd_badge}</span>
        </div>
        """,
        unsafe_allow_html=True
    )
with top_r:
    b1, b2, b3 = st.columns(3)
    if b1.button("🗑️ Clear", help="New Chat Session", use_container_width=True):
        db.clear_messages()
        st.session_state.messages = []
        st.session_state.live_call_active = False
        st.rerun()
    if b2.button("🔒 Lock", help="Lock TZCO Agent", use_container_width=True):
        st.session_state.authenticated = False
        st.rerun()
    with b3.popover("⚙️ Tools", use_container_width=True):
        st.session_state.selected_model = st.selectbox("Model", ["auto", "gemini-3.5-flash-lite", "gemini-3.8-flash"])
        st.session_state.voice_reply = st.toggle("🔊 Voice Reply", value=st.session_state.voice_reply)
        if st.button("🚀 Enable Windows Auto-Start", use_container_width=True):
            st.success(configure_windows_autostart(True))
        if st.button("💾 Backup Workspace (.zip)", use_container_width=True):
            st.success(create_project_backup("."))

# ==========================================
# NAVIGATION TABS
# ==========================================
tab_chat, tab_sec, tab_net, tab_rag = st.tabs([
    "💬 AI Agent & Voice",
    "🛡️ Watchdog & Threat Intel",
    "📡 System & Toolchain",
    "📚 Knowledge & Audit Logs"
])

with tab_chat:
    if st.session_state.live_call_active:
        st.markdown("""
            <div class="live-call-box">
                <h3 style="margin:0; color:#FFFFFF;">🎙️ TZCO Two-Way Voice Call</h3>
                <p style="color:#CBD5E1; font-size:0.9rem; margin-top:6px;">
                    Tap <b>Record</b> below, speak your command, and tap <b>Stop</b> — TZCO will execute and reply out loud.
                </p>
            </div>
        """, unsafe_allow_html=True)
        call_audio = st.audio_input("Speak to TZCO", key=f"live_mic_{st.session_state.call_turn}")
        _, c_end, _ = st.columns([1.5, 2, 1.5])
        if c_end.button("🔴 End Live Call", use_container_width=True):
            st.session_state.live_call_active = False
            components.html("<script>window.speechSynthesis.cancel();</script>", height=0)
            st.rerun()

        if call_audio is not None:
            audio_bytes = call_audio.getvalue()
            h = hashlib.md5(audio_bytes).hexdigest()
            if h != st.session_state.last_audio_hash:
                st.session_state.last_audio_hash = h
                with st.spinner("TZCO is listening and executing..."):
                    user_said, ai_reply = generate_voice_call_reply_from_audio(audio_bytes, st.session_state.messages)
                    if user_said:
                        st.session_state.messages.append({"role": "user", "content": f"📞 {user_said}"})
                        db.save_message("user", f"📞 {user_said}")
                    st.session_state.messages.append({"role": "assistant", "content": ai_reply})
                    db.save_message("assistant", ai_reply)
                    speak_text_browser(ai_reply)
                    st.session_state.call_turn += 1
                    st.rerun()

    quick_prompt = None
    if not st.session_state.messages and not st.session_state.live_call_active:
        st.markdown('<div class="hero-card">', unsafe_allow_html=True)
        if os.path.exists(LOGO_PATH):
            _, c_m, _ = st.columns([2.6, 1, 2.6])
            c_m.image(LOGO_PATH, width=76)
        st.markdown('<div class="hero-title">Welcome back, Baraka</div>', unsafe_allow_html=True)
        st.markdown('<div class="hero-sub">24/7 Watchdog • Incident Response • Browser Automation • Global Threat Intel • VS Code</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

        c1, c2 = st.columns(2)
        with c1:
            if st.button("📝 Auto-Fill Web Form in Browser", use_container_width=True):
                quick_prompt = "Demonstrate `automate_web_form_and_browser` by opening `https://httpbin.org/forms/post`, filling customer name 'Baraka Shadrack Were', telephone '+255757755174', email 'emmanuel@baptasafaris.com', and saving a verification screenshot."
            if st.button("💻 Live Coding in VS Code", use_container_width=True):
                quick_prompt = "Open VS Code and write a Python network health & security monitor script in `tzco_net_watch.py` so I can watch you type it."
        with c2:
            if st.button("🛡️ Run 24/7 Watchdog & Full Audit", use_container_width=True):
                quick_prompt = "Check `manage_realtime_watchdog` status and run `audit_full_system_security` on my workspace."
            if st.button("🌐 Global Threat Intel Lookup", use_container_width=True):
                quick_prompt = "Investigate IP 45.33.32.156 using `investigate_attacker_ip_and_threat_intel` and give a clear defensive summary."

    for msg in st.session_state.messages:
        avatar = "🧑‍💻" if msg["role"] == "user" else (LOGO_PATH if os.path.exists(LOGO_PATH) else "🛡️")
        with st.chat_message(msg["role"], avatar=avatar):
            st.markdown(msg["content"])

    uploaded_media = None
    recorded_audio = None
    camera_frame = None

    t1, t2, t3, t4, t5 = st.columns([1.0, 1.0, 1.4, 1.0, 2.6])
    with t1:
        with st.popover("➕ File", use_container_width=True):
            uploaded_media = st.file_uploader(
                "Attach",
                type=["png", "jpg", "jpeg", "webp", "mp4", "mov", "avi", "mp3", "wav", "py", "js", "html", "json", "txt", "log", "db", "sqlite", "eml"],
                label_visibility="collapsed"
            )
    with t2:
        with st.popover("🎙️ Mic", use_container_width=True):
            recorded_audio = st.audio_input("Voice", label_visibility="collapsed")
    with t3:
        if st.button("📞 Live Call", use_container_width=True):
            st.session_state.live_call_active = not st.session_state.live_call_active
            st.rerun()
    with t4:
        with st.popover("📹 Cam", use_container_width=True):
            camera_frame = st.camera_input("Camera", label_visibility="collapsed")
    with t5:
        tags = []
        if uploaded_media: tags.append(f"📎 `{uploaded_media.name}`")
        if recorded_audio: tags.append("🎙️ `Voice ready`")
        if camera_frame: tags.append("📹 `Camera ready`")
        if tags:
            st.caption("Attached: " + " • ".join(tags))

    typed_prompt = st.chat_input("Type your command or question here (English default)...")
    final_prompt = typed_prompt or quick_prompt

    if not final_prompt and (recorded_audio or camera_frame or uploaded_media):
        if st.button("🚀 Send Attachment", type="primary"):
            final_prompt = "Analyze the attached media or file thoroughly."

    if final_prompt:
        user_display = final_prompt
        if uploaded_media: user_display += f"\n\n*(📎 {uploaded_media.name})*"
        if recorded_audio: user_display += "\n\n*(🎙️ Voice Note)*"
        if camera_frame: user_display += "\n\n*(📹 Camera Snapshot)*"

        st.session_state.messages.append({"role": "user", "content": user_display})
        db.save_message("user", user_display)
        with st.chat_message("user", avatar="🧑‍💻"):
            st.markdown(user_display)

        assistant_avatar = LOGO_PATH if os.path.exists(LOGO_PATH) else "🛡️"
        with st.chat_message("assistant", avatar=assistant_avatar):
            try:
                contents = [final_prompt]
                if uploaded_media is not None:
                    fbytes = uploaded_media.getvalue()
                    mime = uploaded_media.type or "application/octet-stream"
                    if mime.startswith(("image/", "video/", "audio/", "application/pdf")):
                        contents.append(types.Part.from_bytes(data=fbytes, mime_type=mime))
                    else:
                        contents.append(f"\n--- FILE ({uploaded_media.name}) ---\n{fbytes.decode('utf-8', errors='ignore')}")
                if recorded_audio is not None:
                    contents.append(types.Part.from_bytes(data=recorded_audio.getvalue(), mime_type="audio/wav"))
                if camera_frame is not None:
                    contents.append(types.Part.from_bytes(data=camera_frame.getvalue(), mime_type="image/jpeg"))

                if len(st.session_state.messages) > 1:
                    recent = st.session_state.messages[-7:-1]
                    hist_ctx = "Recent history:\n" + "\n".join([f"{m['role'].upper()}: {m['content']}" for m in recent]) + "\n\nCurrent Request:\n"
                    contents[0] = hist_ctx + final_prompt

                with st.spinner("TZCO Planner & Tools executing..."):
                    reply_text = st.write_stream(
                        stream_agent_response(st.session_state.selected_model, contents)
                    )
                if not reply_text:
                    reply_text = "Task completed."
                    st.markdown(reply_text)

                st.session_state.messages.append({"role": "assistant", "content": reply_text})
                db.save_message("assistant", reply_text)

                if st.session_state.voice_reply:
                    speak_text_browser(reply_text)
            except Exception as e:
                st.error(f"Error: {e}")

with tab_sec:
    st.subheader("🚨 24/7 Real-Time Watchdog Alerts")
    c_w1, c_w2 = st.columns(2)
    if c_w1.button("▶️ Start 24/7 Watchdog", use_container_width=True):
        st.success(start_background_watchdog(20))
    if c_w2.button("⏹️ Stop Watchdog", use_container_width=True):
        st.warning(stop_background_watchdog())

    alerts = db.get_watchdog_alerts(15)
    if not alerts:
        st.info("No real-time anomalies detected by the 24/7 Watchdog.")
    else:
        for aid, ts, sev, cat, msg, res in alerts:
            st.markdown(f"**🔴 [{sev}] {cat}** (`{ts[:19]}`) — {msg}")

    st.divider()
    st.subheader("🛡️ Vulnerability, Threat Intel & Scan History")
    scans = db.get_scan_history(20)
    if not scans:
        st.info("No security scans recorded yet.")
    else:
        for sid, ts, stype, target, sev, summary in scans:
            badge = "🔴" if sev in ("CRITICAL", "HIGH") else ("🟡" if sev == "MEDIUM" else "🟢")
            st.markdown(f"**{badge} [{sev}] {stype}** — `{target}` ({ts[:16]})\n> {summary}")

with tab_net:
    st.subheader("📡 Local System & Security Toolchain")
    if st.button("🔄 Refresh Live Diagnostics"):
        st.code(check_system_health())
        st.code(check_installed_security_tools())
    else:
        st.code(check_system_health())

with tab_rag:
    st.subheader("📚 Add Custom Knowledge to RAG Memory")
    with st.form("rag_form"):
        k_title = st.text_input("Topic / Framework Title")
        k_body = st.text_area("Security Rules, Notes, or Documentation")
        if st.form_submit_button("Save to Knowledge Base"):
            if k_title and k_body:
                db.add_knowledge(k_title, k_body)
                st.success(f"Saved '{k_title}' into TZCO RAG Knowledge Base.")

    st.divider()
    st.subheader("📜 Security Guard Audit Logs")
    logs = db.get_audit_logs(30)
    for ts, actor, action, target, status, details in logs:
        st.caption(f"`{ts[:19]}` | **{actor}** -> `{action}` on `{target}` | **{status}** {details}")