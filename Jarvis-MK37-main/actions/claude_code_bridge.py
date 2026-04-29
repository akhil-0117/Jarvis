"""
claude_code_bridge.py  –  Jarvis → Claude Code integration
Drop into: Jarvis-MK37-main/actions/claude_code_bridge.py

What it does:
  1. Opens a new VS Code project folder
  2. Opens the integrated terminal in VS Code
  3. Sends a Claude Code prompt with full context (Mac details, task, errors)
  4. Monitors terminal for errors and feeds them back to Claude Code
"""

from __future__ import annotations
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

import pyautogui
import pyperclip

_BASE = Path(__file__).resolve().parent.parent
_CONFIG = _BASE / "config" / "api_keys.json"
_PROJECTS_DIR = Path.home() / "JarvisProjects"

# Mac system context injected into every Claude Code prompt
_MAC_CONTEXT = f"""System: macOS Monterey 12.7.6 (iMac)
Python: via pyenv 3.11.9 + jarvis-env virtualenv
Shell: zsh
Notes: Use 'brew' for packages. pip needs --break-system-packages if not in venv.
"""


def _get_mac_info() -> str:
    try:
        ver = subprocess.check_output(["sw_vers", "-productVersion"], text=True).strip()
        model = subprocess.check_output(["sysctl", "-n", "hw.model"], text=True).strip()
        return f"macOS {ver} ({model})"
    except Exception:
        return "macOS Monterey 12.7.6"


def _open_vscode_project(project_path: Path) -> bool:
    """Create project folder and open in VS Code."""
    project_path.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(["code", str(project_path)], capture_output=True)
    time.sleep(3)  # Wait for VS Code to open
    return result.returncode == 0


def _open_vscode_terminal():
    """Open integrated terminal in VS Code."""
    # Use AppleScript to send keyboard shortcut to VS Code
    subprocess.run([
        "osascript", "-e",
        'tell application "Visual Studio Code" to activate'
    ], capture_output=True)
    time.sleep(0.5)
    pyautogui.hotkey("ctrl", "`")  # Toggle terminal
    time.sleep(1)


def _type_in_terminal(text: str):
    """Type a command in the VS Code terminal."""
    pyperclip.copy(text)
    time.sleep(0.2)
    pyautogui.hotkey("command", "v")
    time.sleep(0.2)
    pyautogui.press("enter")
    time.sleep(0.5)


def _send_to_claude_code(prompt: str):
    """Send a prompt to Claude Code in the VS Code terminal."""
    # Escape any quotes in the prompt
    safe_prompt = prompt.replace('"', '\\"').replace("'", "\\'")
    cmd = f'claude "{safe_prompt}"'
    _type_in_terminal(cmd)


def claude_code_bridge(parameters: dict = None, player=None) -> str:
    """
    Main entry point for Claude Code integration.
    
    Parameters:
      action:        new_project | run_prompt | fix_error | open_project
      task:          what to build / what prompt to send
      project_name:  name for new project folder
      error:         terminal error text to fix
      project_path:  path to existing project
    """
    params = parameters or {}
    action = params.get("action", "run_prompt").lower().strip()
    task = params.get("task", "").strip()
    project_name = params.get("project_name", "").strip()
    error = params.get("error", "").strip()
    project_path_str = params.get("project_path", "").strip()

    mac_info = _get_mac_info()

    # ── New project ───────────────────────────────────────────────────────────
    if action == "new_project":
        if not project_name and task:
            # Generate a project name from the task
            words = task.lower().split()[:3]
            project_name = "-".join(w for w in words if w.isalpha()) or "jarvis-project"

        project_path = _PROJECTS_DIR / project_name
        
        # Open VS Code with new project
        success = _open_vscode_project(project_path)
        if not success:
            return f"Could not open VS Code. Make sure 'code' command is installed (run: code --install-extension ms-vscode.cpptools from terminal, or install VS Code CLI)."

        time.sleep(2)
        _open_vscode_terminal()
        time.sleep(1)

        # Build the Claude Code prompt with full context
        full_prompt = f"""[SYSTEM CONTEXT]
{_MAC_CONTEXT}Mac: {mac_info}
Project: {project_path}

[TASK]
{task}

[INSTRUCTIONS]
- Create a NEW project from scratch in the current directory
- Install all dependencies automatically
- Make it runnable immediately
- If any errors occur during setup, fix them automatically
- After completion, show me how to run it"""

        _send_to_claude_code(full_prompt)
        return f"Started new project '{project_name}' at {project_path} and sent task to Claude Code."

    # ── Run a prompt in existing project ─────────────────────────────────────
    if action == "run_prompt":
        if project_path_str:
            project_path = Path(project_path_str).expanduser()
        else:
            # Use most recently modified project
            if _PROJECTS_DIR.exists():
                dirs = sorted(_PROJECTS_DIR.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True)
                project_path = dirs[0] if dirs else _PROJECTS_DIR / "default"
            else:
                project_path = _PROJECTS_DIR / "default"

        _open_vscode_project(project_path)
        time.sleep(2)
        _open_vscode_terminal()
        time.sleep(1)

        full_prompt = f"""[SYSTEM CONTEXT]
{_MAC_CONTEXT}Mac: {mac_info}
Project: {project_path}

[TASK]
{task}"""

        _send_to_claude_code(full_prompt)
        return f"Sent prompt to Claude Code in project: {project_path.name}"

    # ── Fix error ─────────────────────────────────────────────────────────────
    if action == "fix_error":
        if not error and not task:
            return "Please provide the error text or description of what to fix."

        _open_vscode_terminal()
        time.sleep(0.5)

        fix_prompt = f"""[ERROR TO FIX]
{error or task}

[SYSTEM CONTEXT]
{_MAC_CONTEXT}Mac: {mac_info}

[INSTRUCTIONS]
- Analyze this error carefully
- Find the root cause
- Apply the fix directly to the relevant file(s)
- Re-run to verify the fix works
- Explain what was wrong and what you changed"""

        _send_to_claude_code(fix_prompt)
        return "Sent error to Claude Code for debugging."

    # ── Open existing project ─────────────────────────────────────────────────
    if action == "open_project":
        if project_path_str:
            project_path = Path(project_path_str).expanduser()
        elif project_name:
            project_path = _PROJECTS_DIR / project_name
        else:
            # List available projects
            if _PROJECTS_DIR.exists():
                projects = [d.name for d in _PROJECTS_DIR.iterdir() if d.is_dir()]
                return f"Available projects: {', '.join(projects)}" if projects else "No projects found."
            return "No projects directory found."

        _open_vscode_project(project_path)
        return f"Opened project: {project_path.name}"

    return f"Unknown Claude Code action: {action}"
