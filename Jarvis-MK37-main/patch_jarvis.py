#!/usr/bin/env python3
"""
patch_jarvis.py  –  Run from inside Jarvis-MK37-main:
    python patch_jarvis.py

Fixes:
  1. youtube_video.py  – Nth/latest/oldest/random/channel video selection
  2. Adds claude_browser.py – Open Claude.ai in Opera GX, type prompt, get response
  3. Wires claude_browser into main.py
"""

from pathlib import Path
import shutil

BASE = Path(__file__).parent

# ══════════════════════════════════════════════════════════════════════════════
# 1. PATCH youtube_video.py
# ══════════════════════════════════════════════════════════════════════════════

yt_path = BASE / "actions" / "youtube_video.py"
with open(yt_path, "r", encoding="utf-8") as f:
    yt = f.read()

# Replace the old _scrape_first_video_url with one that returns N results
old_scrape = '''def _scrape_first_video_url(query: str) -> str | None:

    if not _REQUESTS_OK:
        return None

    search_url = (
        f"https://www.youtube.com/results"
        f"?search_query={quote_plus(query)}"
        f"&sp={_YT_VIDEO_FILTER}"
    )

    try:
        r    = requests.get(search_url, headers=HEADERS, timeout=10)
        html = r.text

        video_ids = re.findall(r\'"\\"videoId\\":\\"([A-Za-z0-9_-]{11})\\""\', html)

        seen = set()
        for vid in video_ids:
            if vid in seen:
                continue
            seen.add(vid)

            if f\'/shorts/{vid}\' in html:
                continue
            return f"https://www.youtube.com/watch?v={vid}"

    except Exception as e:
        print(f"[YouTube] ⚠️ scrape_first_video_url failed: {e}")

    return None'''

new_scrape = '''def _scrape_video_urls(query: str, sort: str = "relevance", max_results: int = 15) -> list[str]:
    """Scrape multiple video URLs from YouTube search. sort: relevance|date|rating|viewCount"""
    if not _REQUESTS_OK:
        return []

    sort_param = {
        "relevance":  "",
        "date":       "&sp=CAI%3D",      # Upload date (newest first)
        "rating":     "&sp=CAM%3D",      # Rating
        "viewCount":  "&sp=CAM%3D",      # View count
    }.get(sort, "")

    search_url = (
        f"https://www.youtube.com/results"
        f"?search_query={quote_plus(query)}"
        f"&sp={_YT_VIDEO_FILTER}{sort_param.lstrip('&sp=')}"
    )
    if sort_param:
        search_url = (
            f"https://www.youtube.com/results"
            f"?search_query={quote_plus(query)}"
            f"{sort_param}"
        )

    try:
        r    = requests.get(search_url, headers=HEADERS, timeout=10)
        html = r.text
        video_ids = re.findall(r\'"videoId":"([A-Za-z0-9_-]{11})"\', html)
        seen, results = set(), []
        for vid in video_ids:
            if vid in seen:
                continue
            seen.add(vid)
            if f\'/shorts/{vid}\' in html:
                continue
            results.append(f"https://www.youtube.com/watch?v={vid}")
            if len(results) >= max_results:
                break
        return results
    except Exception as e:
        print(f"[YouTube] ⚠️ scrape_video_urls failed: {e}")
        return []

def _scrape_first_video_url(query: str) -> str | None:
    urls = _scrape_video_urls(query, max_results=1)
    return urls[0] if urls else None

def _scrape_channel_url(query: str) -> str | None:
    """Find channel URL for a given channel name."""
    if not _REQUESTS_OK:
        return None
    search_url = f"https://www.youtube.com/results?search_query={quote_plus(query)}&sp=EgIQAg%3D%3D"
    try:
        r    = requests.get(search_url, headers=HEADERS, timeout=10)
        html = r.text
        # Find channel handles like @MrBeast
        handles = re.findall(r\'"canonicalBaseUrl":"(/@[^"]+)"\', html)
        if handles:
            return f"https://www.youtube.com{handles[0]}"
        # Fallback: channel IDs
        channel_ids = re.findall(r\'"channelId":"(UC[A-Za-z0-9_-]{22})"\', html)
        if channel_ids:
            return f"https://www.youtube.com/channel/{channel_ids[0]}"
    except Exception as e:
        print(f"[YouTube] ⚠️ channel search failed: {e}")
    return None'''

# The old function has escaped quotes — let's do a simpler string search
if "_scrape_video_urls" not in yt:
    # Find the function by its def line and replace up to next def
    import re
    yt = re.sub(
        r'def _scrape_first_video_url\(query: str\) -> str \| None:.*?(?=\ndef )',
        new_scrape + "\n\n",
        yt,
        flags=re.DOTALL
    )
    print("✅ Replaced _scrape_first_video_url with multi-result version")
else:
    print("ℹ️  _scrape_video_urls already exists")

# Replace _handle_play to support Nth/latest/oldest/random/channel
old_handle_play = '''def _handle_play(parameters: dict, player) -> str:
    query = parameters.get("query", "").strip()
    if not query:
        return "Please tell me what you'd like to watch, sir."

    if player:
        player.write_log(f"[YouTube] Searching: {query}")

    print(f"[YouTube] 🔍 Scraping first non-Shorts video for: {query}")

    video_url = _scrape_first_video_url(query)

    if video_url:
        print(f"[YouTube] ▶️ Opening: {video_url}")
        _open_url(video_url)
        return f"Playing: {query}"

    print(f"[YouTube] ⚠️ Scrape failed, opening filtered search page")
    fallback_url = (
        f"https://www.youtube.com/results"
        f"?search_query={quote_plus(query)}"
        f"&sp={_YT_VIDEO_FILTER}"
    )
    _open_url(fallback_url)
    return f"Opened YouTube search for: {query} (manual selection required)"'''

new_handle_play = '''def _handle_play(parameters: dict, player) -> str:
    import random as _random
    query  = parameters.get("query", "").strip()
    target = parameters.get("target", "first").lower().strip()
    video_n = parameters.get("video_n", None)

    # Channel open
    if target == "channel":
        if player: player.write_log(f"[YouTube] Opening channel: {query}")
        channel_url = _scrape_channel_url(query)
        if channel_url:
            print(f"[YouTube] 📺 Opening channel: {channel_url}")
            _open_url(channel_url)
            return f"Opening {query}\'s channel."
        _open_url(f"https://www.youtube.com/results?search_query={quote_plus(query)}&sp=EgIQAg%3D%3D")
        return f"Opened channel search for: {query}"

    if not query:
        return "Please tell me what you\'d like to watch, sir."

    if player: player.write_log(f"[YouTube] Searching: {query} [{target}]")

    # Determine sort order
    sort = "relevance"
    if target in ("latest", "newest", "recent", "new"):
        sort = "date"
    elif target in ("oldest", "old", "first_ever"):
        sort = "date"  # we\'ll pick last result for oldest

    print(f"[YouTube] 🔍 Scraping videos for: {query} (target={target}, sort={sort})")
    urls = _scrape_video_urls(query, sort=sort, max_results=15)

    if not urls:
        print(f"[YouTube] ⚠️ Scrape failed, opening search page")
        _open_url(f"https://www.youtube.com/results?search_query={quote_plus(query)}&sp={_YT_VIDEO_FILTER}")
        return f"Opened YouTube search for: {query}"

    # Pick the right video
    if target in ("first", "top", "1st") or (not target):
        url = urls[0]
    elif target in ("second", "2nd"):
        url = urls[1] if len(urls) > 1 else urls[0]
    elif target in ("third", "3rd"):
        url = urls[2] if len(urls) > 2 else urls[-1]
    elif target in ("fourth", "4th"):
        url = urls[3] if len(urls) > 3 else urls[-1]
    elif target in ("fifth", "5th"):
        url = urls[4] if len(urls) > 4 else urls[-1]
    elif target in ("latest", "newest", "recent", "new"):
        url = urls[0]  # already sorted by date desc
    elif target in ("oldest", "old", "first_ever"):
        url = urls[-1]  # last in date-sorted list = oldest
    elif target == "random":
        url = _random.choice(urls)
    elif target == "last":
        url = urls[-1]
    elif video_n is not None:
        n = max(1, int(video_n)) - 1
        url = urls[n] if n < len(urls) else urls[-1]
    else:
        # Try to parse ordinals like "3rd", "4th" from target
        import re as _re
        m = _re.search(r\'(\d+)\', target)
        if m:
            n = max(1, int(m.group(1))) - 1
            url = urls[n] if n < len(urls) else urls[-1]
        else:
            url = urls[0]

    print(f"[YouTube] ▶️ Opening ({target}): {url}")
    _open_url(url)
    return f"Playing {target} result for: {query}"'''

if "_handle_play" in yt and "target" not in yt.split("def _handle_play")[1].split("def ")[0]:
    yt = yt.replace(old_handle_play, new_handle_play)
    if "target" in yt.split("def _handle_play")[1].split("def ")[0]:
        print("✅ Patched _handle_play with Nth/latest/oldest/random/channel support")
    else:
        # Try regex replacement
        import re
        yt = re.sub(
            r'def _handle_play\(parameters: dict, player\) -> str:.*?(?=\ndef _handle_)',
            new_handle_play + "\n\n",
            yt,
            flags=re.DOTALL
        )
        print("✅ Patched _handle_play via regex")
else:
    print("ℹ️  _handle_play already patched or not found")

# Make sure youtube_video tool in main.py has target + video_n params
with open(yt_path, "w", encoding="utf-8") as f:
    f.write(yt)

print("✅ youtube_video.py patched")


# ══════════════════════════════════════════════════════════════════════════════
# 2. CREATE claude_browser.py
# ══════════════════════════════════════════════════════════════════════════════

claude_browser_code = '''"""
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
    pyautogui.hotkey("shift", "enter") if "\\n" in text else pyautogui.press("enter")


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
Return the full text of Claude\\'s response. If no response visible, return empty string.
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
            full_prompt = f"{context}\\n\\n{prompt}"

        # Open Claude if needed
        b64 = _screenshot_b64()
        check = _ask_vision(
            "Is claude.ai open in the browser? Return ONLY JSON: {\\"open\\": true/false}",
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
'''

claude_path = BASE / "actions" / "claude_browser.py"
with open(claude_path, "w", encoding="utf-8") as f:
    f.write(claude_browser_code)
print("✅ Created claude_browser.py")


# ══════════════════════════════════════════════════════════════════════════════
# 3. WIRE claude_browser into main.py
# ══════════════════════════════════════════════════════════════════════════════

main_path = BASE / "main.py"
with open(main_path, "r", encoding="utf-8") as f:
    main = f.read()

# Add import
if "claude_browser" not in main:
    main = main.replace(
        "from actions.browser_control   import browser_control",
        "from actions.browser_control   import browser_control\nfrom actions.claude_browser    import claude_browser"
    )
    print("✅ Added claude_browser import to main.py")

# Add tool definition
if '"claude_browser"' not in main:
    tool_def = '''        {
            "name": "claude_browser",
            "description": (
                "Open Claude.ai in Opera GX browser and send prompts. Use for: "
                "asking Claude to write code, create files, explain things, debug errors. "
                "Actions: open | send_prompt | new_chat | read_response."
            ),
            "parameters": {
                "action":  {"type": "STRING", "description": "open | send_prompt | new_chat | read_response"},
                "prompt":  {"type": "STRING", "description": "The prompt/question to send to Claude"},
                "context": {"type": "STRING", "description": "Additional context to prepend to the prompt"},
            },
        },'''
    # Insert before browser_control tool
    main = main.replace(
        '"name": "browser_control"',
        tool_def + '\n        "name": "browser_control"',
        1
    )
    print("✅ Added claude_browser tool definition to main.py")

# Add handler
if "claude_browser" not in main.split("elif name ==")[0] and "claude_browser" in main:
    handler = '            elif name == "claude_browser":\n                r = await loop.run_in_executor(None, lambda: claude_browser(parameters=args, player=self.ui))\n'
    main = main.replace(
        'elif name == "browser_control":',
        handler + '            elif name == "browser_control":'
    )
    print("✅ Added claude_browser handler to main.py")

with open(main_path, "w", encoding="utf-8") as f:
    f.write(main)


# ══════════════════════════════════════════════════════════════════════════════
# 4. UPDATE prompt.txt
# ══════════════════════════════════════════════════════════════════════════════

prompt_path = BASE / "core" / "prompt.txt"
with open(prompt_path, "r", encoding="utf-8") as f:
    prompt_txt = f.read()

additions = """
YOUTUBE TARGETS: When user says play Nth/latest/oldest/random video, use youtube_video with:
  - target: first | second | third | fourth | fifth | latest | oldest | random | last | channel
  - video_n: number if user says "play 6th video" etc.
  - Always pass query even for follow-up commands like "play the second one"

CLAUDE BROWSER: Use claude_browser to open Claude.ai in Opera GX and send prompts.
  - "ask Claude to write me a shopping list" → claude_browser(action=send_prompt, prompt=...)
  - "open Claude" → claude_browser(action=open)
  - "new Claude chat" → claude_browser(action=new_chat)
  - When Claude hits limit, user will handle account switching manually."""

if "YOUTUBE TARGETS" not in prompt_txt:
    with open(prompt_path, "w", encoding="utf-8") as f:
        f.write(prompt_txt + additions)
    print("✅ Updated prompt.txt")

print("\n🎉 All patches applied!")
print("Run: python main.py")
print("\nYou can now say:")
print("  'Play the 3rd MrBeast video'")
print("  'Play the latest video about AI'") 
print("  'Play a random cat video'")
print("  'Open MrBeast channel'")
print("  'Ask Claude to write me a shopping list app'")
