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
page_icon = LOGO_PATH if os.path.exists(LOGO_PATH) else "✨"

st.set_page_config(
    page_title="TZCO AI Agent Enterprise",
    page_icon=page_icon,
    layout="centered",
    initial_sidebar_state="collapsed"
)

db = TZCOMemoryDB()
# Automatically start 24/7 Real-Time Background Watchdog
start_background_watchdog(20)

# ==========================================
# USER AUTHENTICATION LOCK SCREEN
# ==========================================
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

if not st.session_state.authenticated:
    st.markdown("""
        <style>
            .stApp { background: #07080a; color: #E3E3E3; }
            #MainMenu, footer, header { visibility: hidden; }
        </style>
    """, unsafe_allow_html=True)
    _, lock_col, _ = st.columns([1, 2, 1])
    with lock_col:
        st.markdown("<div style='height:4rem;'></div>", unsafe_allow_html=True)
        if os.path.exists(LOGO_PATH):
            st.image(LOGO_PATH, width=75)
        st.markdown("### 🔒 TZCO AI Agent Locked")
        st.caption("Authorized Personnel Only — Baraka Shadrack Were")
        pwd = st.text_input("Access Password", type="password", placeholder="Enter password...")
        if st.button("Unlock Workspace", use_container_width=True, type="primary"):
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

# ==========================================
# MINIMALIST GEMINI DARK THEME CSS
# ==========================================
st.markdown("""
<style>
    .stApp {
        background: radial-gradient(circle at 50% 85%, #0e172a 0%, #07080a 55%, #000000 100%);
        color: #E3E3E3;
        font-family: 'Google Sans', 'Segoe UI', Roboto, sans-serif;
    }
    header[data-testid="stHeader"] { background: transparent; }
    #MainMenu, footer { visibility: hidden; }
    .block-container { max-width: 820px; padding-top: 1.6rem; padding-bottom: 6rem; }

    .hero-wrap { text-align: center; margin-top: 1.8rem; margin-bottom: 1.6rem; }
    .hero-title { font-size: 2.3rem; font-weight: 500; color: #F1F3F4; margin-top: 0.5rem; }
    .hero-sub { font-size: 0.9rem; color: #8E9196; margin-top: 0.2rem; }

    div.stButton > button[kind="secondary"] {
        background-color: transparent !important;
        color: #D2D5D9 !important;
        border: 1px solid rgba(255,255,255,0.08) !important;
        border-radius: 14px !important;
        text-align: left !important;
        justify-content: flex-start !important;
        padding: 0.7rem 1.1rem !important;
        font-size: 0.95rem !important;
    }
    div.stButton > button[kind="secondary"]:hover {
        background-color: rgba(255,255,255,0.06) !important;
        border-color: rgba(138, 180, 248, 0.35) !important;
        color: #FFFFFF !important;
    }

    [data-testid="stChatMessage"] {
        background-color: rgba(30, 31, 32, 0.75);
        border-radius: 18px;
        padding: 14px 18px;
        margin-bottom: 12px;
        border: 1px solid rgba(255,255,255,0.07);
    }

    [data-testid="stPopover"] > button {
        background-color: #1E1F20 !important;
        color: #C4C7C5 !important;
        border: 1px solid #333537 !important;
        border-radius: 50px !important;
        padding: 0.35rem 0.85rem !important;
    }

    .live-call-box {
        background: linear-gradient(180deg, rgba(24,38,68,0.85) 0%, rgba(13,17,23,0.95) 100%);
        border: 1px solid rgba(138, 180, 248, 0.35);
        border-radius: 24px;
        padding: 20px;
        text-align: center;
        margin: 12px 0;
    }
</style>
""", unsafe_allow_html=True)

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
# TOP BAR
# ==========================================
top_l, top_c, top_r = st.columns([2.6, 2.0, 2.4])
with top_l:
    wd_dot = "🟢 24/7 Watchdog" if is_watchdog_active() else "🔴 Watchdog Off"
    st.markdown(f"<span style='color:#9AA0A6; font-size:1.0rem;'><b>TZCO</b> <span style='color:#6E7278;'>Global</span> • <span style='font-size:0.8rem;'>{wd_dot}</span></span>", unsafe_allow_html=True)
with top_r:
    b1, b2, b3 = st.columns(3)
    if b1.button("📝", help="New Chat Session", use_container_width=True):
        db.clear_messages()
        st.session_state.messages = []
        st.session_state.live_call_active = False
        st.rerun()
    if b2.button("🔒", help="Lock TZCO Agent", use_container_width=True):
        st.session_state.authenticated = False
        st.rerun()
    with b3.popover("⚙️", use_container_width=True):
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
                <h3 style="margin:0; color:#F1F3F4;">🎙️ TZCO Two-Way Voice Call</h3>
                <p style="color:#9AA0A6; font-size:0.88rem; margin-top:6px;">
                    Tap <b>Mic</b> below, speak your question or command, and tap <b>Stop</b> — TZCO will execute and reply out loud.
                </p>
            </div>
        """, unsafe_allow_html=True)
        call_audio = st.audio_input("Speak to TZCO", key=f"live_mic_{st.session_state.call_turn}")
        _, c_end, _ = st.columns([1.5, 2, 1.5])
        if c_end.button("🔴 End Call", use_container_width=True):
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
        st.markdown('<div class="hero-wrap">', unsafe_allow_html=True)
        if os.path.exists(LOGO_PATH):
            _, c_m, _ = st.columns([2.6, 1, 2.6])
            c_m.image(LOGO_PATH, width=72)
        st.markdown('<div class="hero-title">Let’s jump in, Baraka</div>', unsafe_allow_html=True)
        st.markdown('<div class="hero-sub">24/7 Watchdog • Incident Response • Browser Forms • Global Threat Intel • VS Code</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

        _, mid_col, _ = st.columns([0.4, 4.2, 0.4])
        with mid_col:
            if st.button("📝   Fill out an online web form automatically in browser", use_container_width=True):
                quick_prompt = "Demonstrate `automate_web_form_and_browser` by opening `https://httpbin.org/forms/post`, filling customer name 'Baraka Shadrack Were', telephone '+255757755174', email 'emmanuel@baptasafaris.com', and saving a verification screenshot."
            if st.button("🛡️   Check 24/7 Real-Time Watchdog & run full security audit", use_container_width=True):
                quick_prompt = "Check `manage_realtime_watchdog` status and run `audit_full_system_security` on my workspace."
            if st.button("💻   Open VS Code & write live code on screen", use_container_width=True):
                quick_prompt = "Open VS Code and write a Python network health & security monitor script in `tzco_net_watch.py` so I can watch you type it."

    for msg in st.session_state.messages:
        avatar = "🧑‍💻" if msg["role"] == "user" else (LOGO_PATH if os.path.exists(LOGO_PATH) else "✨")
        with st.chat_message(msg["role"], avatar=avatar):
            st.markdown(msg["content"])

    uploaded_media = None
    recorded_audio = None
    camera_frame = None

    t1, t2, t3, t4, t5 = st.columns([0.75, 0.75, 1.35, 0.75, 3.4])
    with t1:
        with st.popover("➕"):
            uploaded_media = st.file_uploader(
                "Attach",
                type=["png", "jpg", "jpeg", "webp", "mp4", "mov", "avi", "mp3", "wav", "py", "js", "html", "json", "txt", "log", "db", "sqlite", "eml"],
                label_visibility="collapsed"
            )
    with t2:
        with st.popover("🎙️"):
            recorded_audio = st.audio_input("Voice", label_visibility="collapsed")
    with t3:
        if st.button("📞 Live Call", use_container_width=True):
            st.session_state.live_call_active = not st.session_state.live_call_active
            st.rerun()
    with t4:
        with st.popover("📹"):
            camera_frame = st.camera_input("Camera", label_visibility="collapsed")
    with t5:
        tags = []
        if uploaded_media: tags.append(f"📎 `{uploaded_media.name}`")
        if recorded_audio: tags.append("🎙️ `Voice ready`")
        if camera_frame: tags.append("📹 `Camera ready`")
        if tags:
            st.caption("Attached: " + " • ".join(tags))

    typed_prompt = st.chat_input("Ask TZCO AI Agent (English default) or issue any local/global command...")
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

        assistant_avatar = LOGO_PATH if os.path.exists(LOGO_PATH) else "✨"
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
