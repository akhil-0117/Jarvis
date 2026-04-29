"""
youtube_action.py  –  Smart YouTube control for Jarvis MK37 (macOS / Opera GX)
Drop this file into: Jarvis-MK37-main/actions/youtube_action.py

Handles:
  - play_video  : first, latest, oldest, random, Nth result, channel page
  - search      : open YouTube search in Opera GX
  - Passes screen to Gemini vision to find & click the right element
"""

from __future__ import annotations
import base64
import json
import re
import subprocess
import sys
import time
from pathlib import Path

import pyautogui
import mss
import mss.tools
from PIL import Image
import io

try:
    import google.generativeai as genai
    _GENAI = True
except ImportError:
    _GENAI = False

_BASE = Path(__file__).resolve().parent.parent
_CONFIG = _BASE / "config" / "api_keys.json"


def _api_key() -> str:
    return json.loads(_CONFIG.read_text())["gemini_api_key"]


def _screenshot_b64() -> str:
    """Take a screenshot and return as base64 PNG."""
    with mss.mss() as sct:
        mon = sct.monitors[1]
        shot = sct.grab(mon)
        img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
        # Resize to max 1280px wide
        w, h = img.size
        if w > 1280:
            img = img.resize((1280, int(h * 1280 / w)))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return base64.b64encode(buf.getvalue()).decode()


def _ask_vision(prompt: str, b64: str) -> str:
    """Ask Gemini vision a question about the screenshot."""
    genai.configure(api_key=_api_key())
    model = genai.GenerativeModel("gemini-2.5-flash")
    resp = model.generate_content([
        {"mime_type": "image/png", "data": b64},
        prompt
    ])
    return resp.text.strip()


def _open_in_opera(url: str):
    subprocess.Popen(["open", "-a", "Opera GX", url])
    time.sleep(3)  # Wait for page to load


def _click_at_percent(x_pct: float, y_pct: float):
    """Click at a position given as percentage of screen."""
    sw, sh = pyautogui.size()
    x = int(sw * x_pct / 100)
    y = int(sh * y_pct / 100)
    pyautogui.moveTo(x, y, duration=0.3)
    time.sleep(0.2)
    pyautogui.click()


def _find_and_click_element(description: str, screenshot_b64: str) -> bool:
    """
    Ask Gemini to find an element and return its coordinates as percentage,
    then click it.
    """
    prompt = f"""Look at this screenshot of a YouTube page.
Find this element: {description}

Return ONLY a JSON object with the element's center position as screen percentage:
{{"x": <0-100>, "y": <0-100>, "found": true/false, "description": "what you found"}}

If not found, return {{"found": false}}
Return ONLY the JSON, no other text."""

    try:
        resp = _ask_vision(prompt, screenshot_b64)
        # Clean up response
        resp = re.sub(r"```(?:json)?", "", resp).strip().rstrip("`").strip()
        data = json.loads(resp)
        if data.get("found") and "x" in data and "y" in data:
            _click_at_percent(float(data["x"]), float(data["y"]))
            return True
    except Exception as e:
        print(f"[YouTube] Vision error: {e}")
    return False


def youtube_action(parameters: dict = None, player=None) -> str:
    """
    Main entry point for YouTube control.
    
    Parameters:
      action:   search | play | click_video | open_channel | scroll
      query:    search query
      target:   first | last | oldest | latest | random | Nth (e.g. "3rd") | channel
      video_n:  video number (1-based) for Nth selection
    """
    params = parameters or {}
    action = params.get("action", "play").lower().strip()
    query  = params.get("query", "").strip()
    target = params.get("target", "first").lower().strip()
    video_n = params.get("video_n", 1)

    # ── Search ────────────────────────────────────────────────────────────────
    if action == "search" or (action == "play" and query and not target):
        search_url = f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}"
        _open_in_opera(search_url)
        time.sleep(2)
        return f"Searched YouTube for: {query}"

    # ── Play / Click video ────────────────────────────────────────────────────
    if action in ("play", "click_video", "open"):
        # First open the search if we have a query
        if query:
            search_url = f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}"
            _open_in_opera(search_url)
            time.sleep(3)  # Wait for results

        # Now take screenshot and find the right video
        b64 = _screenshot_b64()

        # Determine what to click based on target
        if target in ("first", "top", "1st"):
            click_desc = "the FIRST video thumbnail/title in the YouTube search results (not an ad)"
        elif target in ("second", "2nd"):
            click_desc = "the SECOND video thumbnail/title in the YouTube search results"
        elif target in ("third", "3rd"):
            click_desc = "the THIRD video thumbnail/title in the YouTube search results"
        elif target in ("latest", "newest", "recent"):
            # Sort by date first
            sort_url = f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}&sp=CAI%253D"
            _open_in_opera(sort_url)
            time.sleep(3)
            b64 = _screenshot_b64()
            click_desc = "the FIRST (most recent) video in the results"
        elif target in ("oldest", "old"):
            sort_url = f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}&sp=CAI%253D"
            _open_in_opera(sort_url)
            time.sleep(3)
            # Scroll to bottom to find oldest - use date upload filter ascending
            # YouTube doesn't easily sort oldest first, so we note this
            b64 = _screenshot_b64()
            click_desc = "the last video in the search results list"
        elif target == "random":
            click_desc = "a random video thumbnail in the middle of the YouTube search results"
        elif target == "channel":
            click_desc = f"the channel name or avatar link for the first result about {query}"
        elif re.match(r'\d+', str(video_n)):
            n = int(video_n)
            ordinals = {1:"first", 2:"second", 3:"third", 4:"fourth", 5:"fifth",
                        6:"sixth", 7:"seventh", 8:"eighth", 9:"ninth", 10:"tenth"}
            ord_str = ordinals.get(n, f"{n}th")
            click_desc = f"the {ord_str} video thumbnail/title in the YouTube search results"
        else:
            click_desc = f"the {target} video in the YouTube search results"

        success = _find_and_click_element(click_desc, b64)
        if success:
            return f"Clicked: {click_desc}"
        else:
            return f"Could not find video to click. Try saying more specifically which video."

    # ── Open channel ──────────────────────────────────────────────────────────
    if action == "open_channel":
        if query:
            channel_url = f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}+channel&sp=EgIQAg%253D%253D"
            _open_in_opera(channel_url)
            time.sleep(3)
            b64 = _screenshot_b64()
            _find_and_click_element(f"the channel page link for {query}", b64)
            return f"Opening channel: {query}"
        return "Please specify a channel name."

    # ── Scroll ────────────────────────────────────────────────────────────────
    if action == "scroll_down":
        pyautogui.scroll(-500)
        return "Scrolled down."
    if action == "scroll_up":
        pyautogui.scroll(500)
        return "Scrolled up."

    return f"Unknown YouTube action: {action}"
