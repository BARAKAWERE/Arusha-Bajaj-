# Autonomous Senior Software Architecture, IT Systems & Cybersecurity Research Agent

A local Python-based AI agent powered by the Google Gemini SDK (`google-genai`), built to assist with software architecture analysis, local workspace management, Git/GitHub workflows, IT system diagnostics, and defensive cybersecurity auditing.

## Setup Instructions

1. **Extract the ZIP archive** into your desired workspace folder and open it in **VS Code**.
2. **Create and activate a virtual environment** (recommended):
   ```powershell
   python -m venv .venv
   .venv\Scripts\activate
   ```
3. **Install dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```
4. **Configure your API key**:
   - Open the `.env` file and replace `your_gemini_api_key_here` with your actual Google Gemini API key.
5. **Run the agent**:
   ```powershell
   python agent.py
   ```

## Included Capabilities
- **Local File Operations**: Read, write, and list project files and directories.
- **VS Code Integration**: Launch files or folders directly in Visual Studio Code.
- **Git & GitHub Automation**: Execute Git commands and initialize/push repositories via GitHub CLI (`gh`) with explicit user confirmation.
- **IT System Diagnostics**: Monitor OS details, CPU load, RAM utilization, and disk capacity.
- **Web Research Grounding**: Enabled via Gemini's Google Search tool integration for up-to-date vulnerability advisories and architectural best practices.
