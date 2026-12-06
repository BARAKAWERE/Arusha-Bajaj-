import os
import json
import hashlib
import datetime
import streamlit as st
import streamlit.components.v1 as components
from google.genai import types
from agent import stream_agent_response, generate_voice_call_reply_from_audio, SYSTEM_INSTRUCTION

LOGO_PATH = "tzco_logo.png"
page_icon = LOGO_PATH if os.path.exists(LOGO_PATH) else "✨"

st.set_page_config(
    page_title="TZCO AI Agent",
    page_icon=page_icon,
    layout="centered",
    initial_sidebar_state="collapsed"
)

MEMORY_FILE = "agent_memory.json"

def load_history():
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def save_history(messages):
    try:
        with open(MEMORY_FILE, "w", encoding="utf-8") as f:
            json.dump(messages, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

def export_markdown(messages) -> str:
    lines = [f"# TZCO AI Agent — Session ({datetime.datetime.now().strftime('%Y-%m-%d %H:%M')})\n"]
    for m in messages:
        role_label = "Baraka" if m["role"] == "user" else "TZCO AI Agent"
        lines.append(f"### {role_label}\n{m['content']}\n\n---\n")
    return "\n".join(lines)

if "messages" not in st.session_state:
    st.session_state.messages = load_history()
if "voice_reply" not in st.session_state:
    st.session_state.voice_reply = False
if "selected_model" not in st.session_state:
    st.session_state.selected_model = "auto"
if "mode_tab" not in st.session_state:
    st.session_state.mode_tab = "Chat"
if "live_call_active" not in st.session_state:
    st.session_state.live_call_active = False
if "last_audio_hash" not in st.session_state:
    st.session_state.last_audio_hash = ""
if "call_turn" not in st.session_state:
    st.session_state.call_turn = 0

# ==========================================
# MINIMALIST DARK GEMINI CSS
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
    .block-container { max-width: 760px; padding-top: 2rem; padding-bottom: 6rem; }

    .hero-wrap { text-align: center; margin-top: 2.8rem; margin-bottom: 2rem; }
    .hero-title {
        font-size: 2.35rem; font-weight: 500; color: #F1F3F4;
        letter-spacing: -0.5px; margin-top: 0.6rem;
    }
    .hero-sub { font-size: 0.92rem; color: #8E9196; margin-top: 0.25rem; }

    div.stButton > button[kind="secondary"] {
        background-color: transparent !important;
        color: #D2D5D9 !important;
        border: 1px solid rgba(255,255,255,0.08) !important;
        border-radius: 14px !important;
        text-align: left !important;
        justify-content: flex-start !important;
        padding: 0.72rem 1.1rem !important;
        font-size: 0.96rem !important;
        transition: all 0.2s ease;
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
        font-size: 0.88rem !important;
    }

    .live-call-box {
        background: linear-gradient(180deg, rgba(24,38,68,0.85) 0%, rgba(13,17,23,0.95) 100%);
        border: 1px solid rgba(138, 180, 248, 0.35);
        border-radius: 26px;
        padding: 24px 20px;
        text-align: center;
        margin: 14px 0;
        box-shadow: 0 0 35px rgba(66, 133, 244, 0.18);
    }
    .pulse-ring {
        display: inline-block;
        width: 64px; height: 64px;
        border-radius: 50%;
        background: radial-gradient(circle, #4285F4 0%, #1a73e8 70%);
        box-shadow: 0 0 0 0 rgba(66, 133, 244, 0.7);
        animation: pulse 1.8s infinite;
        line-height: 64px;
        font-size: 1.7rem;
        margin-bottom: 10px;
    }
    @keyframes pulse {
        0% { box-shadow: 0 0 0 0 rgba(66, 133, 244, 0.7); }
        70% { box-shadow: 0 0 0 20px rgba(66, 133, 244, 0); }
        100% { box-shadow: 0 0 0 0 rgba(66, 133, 244, 0); }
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
top_l, top_c, top_r = st.columns([2.2, 2.6, 2.2])
with top_l:
    st.markdown("<span style='color:#9AA0A6; font-size:1.05rem;'><b>TZCO</b> <span style='color:#6E7278;'>AI Agent</span></span>", unsafe_allow_html=True)
with top_r:
    r1, r2 = st.columns(2)
    if r1.button("📝 New", help="Start a clean session", use_container_width=True):
        st.session_state.messages = []
        st.session_state.live_call_active = False
        st.session_state.last_audio_hash = ""
        save_history([])
        st.rerun()
    with r2.popover("⚙️", use_container_width=True):
        st.session_state.selected_model = st.selectbox("Model", ["auto", "gemini-3.5-flash-lite", "gemini-3.8-flash"])
        st.session_state.voice_reply = st.toggle("🔊 Voice Reply", value=st.session_state.voice_reply)
        if st.session_state.messages:
            st.download_button(
                "📥 Export (.md)",
                data=export_markdown(st.session_state.messages),
                file_name=f"tzco_chat_{datetime.datetime.now().strftime('%Y%m%d_%H%M')}.md",
                mime="text/markdown",
                use_container_width=True
            )

# ==========================================
# TWO-WAY VOICE CALL SCREEN
# ==========================================
if st.session_state.live_call_active:
    st.markdown("""
        <div class="live-call-box">
            <div class="pulse-ring">🎙️</div>
            <h3 style="margin:0; color:#F1F3F4;">TZCO Voice Call</h3>
            <p style="color:#9AA0A6; font-size:0.9rem; margin-top:6px;">
                Bonyeza alama ya <b>Mic</b> hapo chini, ongea swali au amri yako, kisha bonyeza <b>Stop</b> — TZCO itakujibu kwa sauti mara moja!
            </p>
        </div>
    """, unsafe_allow_html=True)

    call_audio = st.audio_input("Bonyeza Mic kuongea na TZCO", key=f"live_mic_{st.session_state.call_turn}")

    c_end1, c_end2, c_end3 = st.columns([1.5, 2, 1.5])
    with c_end2:
        if st.button("🔴 Kata Simu (End Call)", use_container_width=True):
            st.session_state.live_call_active = False
            components.html("<script>window.speechSynthesis.cancel();</script>", height=0)
            st.rerun()

    if call_audio is not None:
        audio_bytes = call_audio.getvalue()
        current_hash = hashlib.md5(audio_bytes).hexdigest()
        if current_hash != st.session_state.last_audio_hash:
            st.session_state.last_audio_hash = current_hash
            with st.spinner("TZCO inakusikiliza na kutekeleza..."):
                try:
                    user_said, ai_reply = generate_voice_call_reply_from_audio(audio_bytes, st.session_state.messages)
                    if user_said:
                        st.session_state.messages.append({"role": "user", "content": f"📞 {user_said}"})
                    st.session_state.messages.append({"role": "assistant", "content": ai_reply})
                    save_history(st.session_state.messages)
                    speak_text_browser(ai_reply)
                    st.session_state.call_turn += 1
                    st.rerun()
                except Exception as e:
                    st.error(f"Hitilafu ya sauti: {e}")

# ==========================================
# CLEAN HOME SCREEN
# ==========================================
quick_prompt = None
if not st.session_state.messages and not st.session_state.live_call_active:
    st.markdown('<div class="hero-wrap">', unsafe_allow_html=True)
    if os.path.exists(LOGO_PATH):
        c_l, c_m, c_r = st.columns([2.6, 1, 2.6])
        with c_m:
            st.image(LOGO_PATH, width=72)
    st.markdown('<div class="hero-title">Let’s jump in, Baraka</div>', unsafe_allow_html=True)
    st.markdown('<div class="hero-sub">Software Architecture • IT Diagnostics • Cyber Defense</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

    _, mid_col, _ = st.columns([0.5, 4, 0.5])
    with mid_col:
        if st.button("🛡️   Audit & harden my workspace security", use_container_width=True):
            quick_prompt = "Run a full multi-system security audit on the current workspace, classify vulnerabilities by severity, and recommend exact fixes."
        if st.button("💻   Check system health & open network ports", use_container_width=True):
            quick_prompt = "Check my local system health (CPU, RAM, Disk, OS) and scan open listening ports on localhost."
        if st.button("🔧   Auto-patch vulnerable code files safely", use_container_width=True):
            quick_prompt = "Scan the workspace for vulnerable files, explain each weakness, and automatically apply hardened patches with .bak backups."

        st.markdown("<div style='height: 1.2rem;'></div>", unsafe_allow_html=True)
        m1, m2, m3, m4 = st.columns([1.4, 1.1, 1.1, 1.4])
        if m2.button("💬 Chat", use_container_width=True):
            st.session_state.mode_tab = "Chat"
        if m3.button("⚡ Task", use_container_width=True):
            st.session_state.mode_tab = "Task"

# ==========================================
# CONVERSATION HISTORY
# ==========================================
for msg in st.session_state.messages:
    avatar = "🧑‍💻" if msg["role"] == "user" else (LOGO_PATH if os.path.exists(LOGO_PATH) else "✨")
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(msg["content"])

# ==========================================
# COMPACT BOTTOM MEDIA TOOLS (+ | MIC | LIVE CALL | CAM)
# ==========================================
uploaded_media = None
recorded_audio = None
camera_frame = None

tool_c1, tool_c2, tool_c3, tool_c4, tool_c5 = st.columns([0.75, 0.75, 1.35, 0.75, 3.4])
with tool_c1:
    with st.popover("➕", help="Attach file, code, image, or video"):
        uploaded_media = st.file_uploader(
            "Attach",
            type=["png", "jpg", "jpeg", "webp", "mp4", "mov", "avi", "mp3", "wav", "py", "js", "html", "json", "txt", "log", "db", "sqlite"],
            label_visibility="collapsed"
        )
with tool_c2:
    with st.popover("🎙️", help="Record voice note"):
        recorded_audio = st.audio_input("Voice", label_visibility="collapsed")
with tool_c3:
    if st.button("📞 Live Call", help="Ongea na TZCO kwa sauti", use_container_width=True):
        st.session_state.live_call_active = not st.session_state.live_call_active
        st.rerun()
with tool_c4:
    with st.popover("📹", help="Capture camera snapshot"):
        camera_frame = st.camera_input("Camera", label_visibility="collapsed")
with tool_c5:
    tags = []
    if uploaded_media: tags.append(f"📎 `{uploaded_media.name}`")
    if recorded_audio: tags.append("🎙️ `Voice ready`")
    if camera_frame: tags.append("📹 `Camera ready`")
    if tags:
        st.caption("Attached: " + " • ".join(tags))

placeholder_text = "Ask TZCO AI Agent..." if st.session_state.mode_tab == "Chat" else "Give TZCO an autonomous task to execute..."
typed_prompt = st.chat_input(placeholder_text)
final_prompt = typed_prompt or quick_prompt

if not final_prompt and (recorded_audio or camera_frame or uploaded_media):
    if st.button("🚀 Send Attachment", type="primary"):
        final_prompt = "Analyze the attached media or file and respond thoroughly."

if final_prompt:
    user_display_text = final_prompt
    if uploaded_media: user_display_text += f"\n\n*(📎 {uploaded_media.name})*"
    if recorded_audio: user_display_text += "\n\n*(🎙️ Voice Note)*"
    if camera_frame: user_display_text += "\n\n*(📹 Camera Snapshot)*"

    st.session_state.messages.append({"role": "user", "content": user_display_text})
    with st.chat_message("user", avatar="🧑‍💻"):
        st.markdown(user_display_text)

    assistant_avatar = LOGO_PATH if os.path.exists(LOGO_PATH) else "✨"
    with st.chat_message("assistant", avatar=assistant_avatar):
        try:
            contents = [final_prompt]
            if uploaded_media is not None:
                file_bytes = uploaded_media.getvalue()
                mime = uploaded_media.type or "application/octet-stream"
                if mime.startswith(("image/", "video/", "audio/", "application/pdf")):
                    contents.append(types.Part.from_bytes(data=file_bytes, mime_type=mime))
                else:
                    contents.append(f"\n--- FILE ({uploaded_media.name}) ---\n{file_bytes.decode('utf-8', errors='ignore')}")
            if recorded_audio is not None:
                contents.append(types.Part.from_bytes(data=recorded_audio.getvalue(), mime_type="audio/wav"))
            if camera_frame is not None:
                contents.append(types.Part.from_bytes(data=camera_frame.getvalue(), mime_type="image/jpeg"))

            if len(st.session_state.messages) > 1:
                recent = st.session_state.messages[-7:-1]
                history_context = "Recent history:\n" + "\n".join([f"{m['role'].upper()}: {m['content']}" for m in recent]) + "\n\nCurrent Request:\n"
                contents[0] = history_context + final_prompt

            with st.spinner("Thinking..."):
                reply_text = st.write_stream(
                    stream_agent_response(
                        model_choice=st.session_state.selected_model,
                        contents=contents,
                        system_instruction=SYSTEM_INSTRUCTION,
                    )
                )

            if not reply_text:
                reply_text = "Done."
                st.markdown(reply_text)

            st.session_state.messages.append({"role": "assistant", "content": reply_text})
            save_history(st.session_state.messages)

            if st.session_state.voice_reply:
                speak_text_browser(reply_text)

        except Exception as e:
            st.error(f"Error: {e}")