"""
claude_browser.py  –  Open Claude.ai in Opera GX and interact with it.
Jarvis uses this to send prompts to Claude and read responses.
Uses screen vision (Gemini) to find input box, type, and read response.
"""
from __future__ import annotations
import base64
import io
import json
import re
import subprocess
import time
from pathlib import Path

import pyautogui
import pyperclip
import mss
from PIL import Image

try:
    from google import genai
    from google.genai import types as gtypes
    _GENAI = True
except ImportError:
    _GENAI = False

_BASE   = Path(__file__).resolve().parent.parent
_CONFIG = _BASE / "config" / "api_keys.json"
_CLAUDE_URL = "https://claude.ai/new"


def _api_key() -> str:
    return json.loads(_CONFIG.read_text())["gemini_api_key"]


def _screenshot_b64(region=None) -> str:
    with mss.mss() as sct:
        mon = region or sct.monitors[1]
        shot = sct.grab(mon)
        img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
        w, h = img.size
        if w > 1280:
            img = img.resize((1280, int(h * 1280 / w)))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return base64.b64encode(buf.getvalue()).decode()


def _ask_vision(prompt: str, b64: str) -> str:
    client = genai.Client(api_key=_api_key())
    resp = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=[
            gtypes.Part.from_bytes(data=base64.b64decode(b64), mime_type="image/png"),
            prompt
        ]
    )
    return resp.text.strip()


def _open_claude():
    subprocess.Popen(["open", "-a", "Opera GX", _CLAUDE_URL])
    time.sleep(4)


def _find_and_click(description: str) -> bool:
    b64 = _screenshot_b64()
    prompt = f"""Find this element on the screen: {description}
Return ONLY JSON: {{"found": true/false, "x": <0-100>, "y": <0-100>}}
x and y are percentages of screen width/height. No other text."""
    try:
        resp = _ask_vision(prompt, b64)
        resp = re.sub(r"```(?:json)?", "", resp).strip().rstrip("`").strip()
        data = json.loads(resp)
        if data.get("found"):
            sw, sh = pyautogui.size()
            x = int(sw * float(data["x"]) / 100)
            y = int(sh * float(data["y"]) / 100)
            pyautogui.click(x, y)
            return True
    except Exception as e:
        print(f"[Claude] Vision error: {e}")
    return False


def _type_prompt(text: str):
    pyperclip.copy(text)
    time.sleep(0.2)
    pyautogui.hotkey("command", "v")
    time.sleep(0.3)
    pyautogui.hotkey("shift", "enter") if "\n" in text else pyautogui.press("enter")


def _read_response() -> str:
    """Wait for Claude to respond and read the text."""
    time.sleep(2)  # Wait for response to start
    # Wait up to 30s for response
    for _ in range(15):
        time.sleep(2)
        b64 = _screenshot_b64()
        prompt = """Is Claude still generating a response (loading/thinking)?
Return ONLY JSON: {"still_loading": true/false}"""
        try:
            resp = _ask_vision(prompt, b64)
            resp = re.sub(r"```(?:json)?", "", resp).strip().rstrip("`").strip()
            data = json.loads(resp)
            if not data.get("still_loading", True):
                break
        except Exception:
            break

    # Read the response text
    b64 = _screenshot_b64()
    prompt = """Read the most recent Claude AI response visible on screen.
Return the full text of Claude\'s response. If no response visible, return empty string.
Return ONLY the response text, nothing else."""
    try:
        return _ask_vision(prompt, b64)
    except Exception:
        return ""


def claude_browser(parameters: dict = None, player=None) -> str:
    """
    Open Claude.ai in Opera GX and send a prompt.

    Parameters:
      action:  open | send_prompt | read_response | new_chat
      prompt:  text to send to Claude
    """
    params  = parameters or {}
    action  = params.get("action", "send_prompt").lower().strip()
    prompt  = params.get("prompt", "").strip()
    context = params.get("context", "").strip()

    if action == "open":
        _open_claude()
        return "Opened Claude.ai in Opera GX."

    if action == "new_chat":
        subprocess.Popen(["open", "-a", "Opera GX", _CLAUDE_URL])
        time.sleep(3)
        return "Started new Claude chat."

    if action in ("send_prompt", "ask", "chat"):
        if not prompt:
            return "No prompt provided."

        # Add context if provided
        full_prompt = prompt
        if context:
            full_prompt = f"{context}\n\n{prompt}"

        # Open Claude if needed
        b64 = _screenshot_b64()
        check = _ask_vision(
            "Is claude.ai open in the browser? Return ONLY JSON: {\"open\": true/false}",
            b64
        )
        try:
            is_open = json.loads(re.sub(r"```(?:json)?", "", check).strip().rstrip("`")).get("open", False)
        except Exception:
            is_open = False

        if not is_open:
            _open_claude()

        # Find and click the input box
        time.sleep(1)
        clicked = _find_and_click("the Claude chat input text box at the bottom of the page")
        if not clicked:
            # Try clicking center-bottom area
            sw, sh = pyautogui.size()
            pyautogui.click(sw // 2, int(sh * 0.85))
            time.sleep(0.5)

        _type_prompt(full_prompt)
        response = _read_response()

        if response:
            return f"Claude said: {response[:500]}{'...' if len(response) > 500 else ''}"
        return "Sent prompt to Claude. Response may still be loading."

    if action == "read_response":
        response = _read_response()
        return response if response else "No response visible yet."

    return f"Unknown action: {action}"
