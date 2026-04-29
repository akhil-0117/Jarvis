#!/usr/bin/env python3
"""
Comprehensive Mac fixes for Jarvis MK37:
1. Opera GX - open URLs via macOS open command, no Playwright
2. Volume/Brightness/Sleep - fix action routing
3. File open on Mac - use 'open' command
4. Folder creation/deletion
5. Prompt fixes
"""

import os

BASE = "/Users/akhil/Desktop/Jarvis-MK37-main"

# ── 1. FIX computer_settings.py ──────────────────────────────────────────────
# Add missing action aliases for volume, brightness, sleep
settings_fix = '''
    # Mac-specific aliases
    "volume":              volume_up,   # will be overridden below by value check
    "volume_unmute":       volume_mute,
    "brightness":          brightness_up,  # will be overridden below
    "sleep":               sleep_display,
    "display_sleep":       sleep_display,
'''

settings_path = f"{BASE}/actions/computer_settings.py"
with open(settings_path, 'r', encoding='utf-8') as f:
    content = f.read()

# Add volume/brightness/sleep with value handling to computer_settings function
old_volume_set = '''    if action == "volume_set":
        try:
            volume_set(int(value or 50))
            return f"Volume set to {value}%."
        except Exception as e:
            return f"Could not set volume: {e}"'''

new_volume_set = '''    if action in ("volume_set", "volume"):
        if value is not None:
            try:
                volume_set(int(value))
                return f"Volume set to {value}%."
            except Exception as e:
                return f"Could not set volume: {e}"
        # No value = toggle mute
        volume_mute()
        return "Volume toggled."

    if action in ("brightness_set", "brightness"):
        if value is not None:
            try:
                v = int(value)
                if v > 50:
                    brightness_up()
                else:
                    brightness_down()
                return f"Brightness adjusted."
            except Exception as e:
                return f"Could not set brightness: {e}"

    if action in ("sleep", "display_sleep", "screen_off", "sleep_display"):
        sleep_display()
        return "Display sleeping."'''

content = content.replace(old_volume_set, new_volume_set)

# Add more aliases to ACTION_MAP
old_map_end = '    "shutdown":            shutdown_computer,\n}'
new_map_end = '''    "shutdown":            shutdown_computer,
    "sleep":               sleep_display,
    "display_sleep":       sleep_display,
    "volume":              volume_mute,
    "brightness":          brightness_up,
    "volume_up":           volume_up,
    "volume_down":         volume_down,
    "brightness_up":       brightness_up,
    "brightness_down":     brightness_down,
}'''
content = content.replace(old_map_end, new_map_end)

with open(settings_path, 'w', encoding='utf-8') as f:
    f.write(content)
print("✅ Fixed computer_settings.py")


# ── 2. FIX file_controller.py - open files/folders on Mac ───────────────────
file_ctrl_path = f"{BASE}/actions/file_controller.py"
with open(file_ctrl_path, 'r', encoding='utf-8') as f:
    content = f.read()

# Check if open_file function exists
if 'def open_file(' not in content:
    open_file_fn = '''

def open_file(path: str, name: str = "") -> str:
    """Open a file or folder using the OS default application."""
    import subprocess
    try:
        base   = _resolve_path(path)
        target = (base / name) if name else base
        if not _is_safe_path(target):
            return f"Access denied: {target}"
        if not target.exists():
            return f"Path not found: {target}"
        if _OS == "Darwin":
            subprocess.Popen(["open", str(target)])
        elif _OS == "Windows":
            os.startfile(str(target))
        else:
            subprocess.Popen(["xdg-open", str(target)])
        return f"Opened: {target.name}"
    except Exception as e:
        return f"Could not open: {e}"

'''
    # Insert before the last function or at end
    content = content + open_file_fn
    with open(file_ctrl_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print("✅ Added open_file() to file_controller.py")
else:
    print("ℹ️  open_file() already exists in file_controller.py")


# ── 3. FIX browser_control.py - Opera GX via open command ───────────────────
browser_path = f"{BASE}/actions/browser_control.py"
with open(browser_path, 'r', encoding='utf-8') as f:
    content = f.read()

# Update the Opera GX intercept to also handle 'search' action and not fall through to chrome
old_intercept = '''    # Opera GX: use macOS open command directly
    if browser in ("operagx", "opera gx", "opera") and _OS == "Darwin":
        url = params.get("url", "") or ("https://www.google.com/search?q=" + params.get("query", "").replace(" ", "+"))
        if url and not url.startswith("http"):
            url = "https://" + url
        if url:
            import subprocess
            subprocess.Popen(["open", "-a", "Opera GX", url])
            result = f"Opened {url} in Opera GX."
        else:
            result = "No URL provided."
        _log(player, result)
        return result'''

new_intercept = '''    # Opera GX: use macOS open command directly (Playwright can't control Opera GX)
    if browser in ("operagx", "opera gx", "opera") and _OS == "Darwin":
        import subprocess as _sp
        url = params.get("url", "")
        query = params.get("query", "")
        if not url and query:
            url = "https://www.google.com/search?q=" + query.replace(" ", "+")
        if url and not url.startswith("http"):
            url = "https://" + url
        if action == "close":
            _sp.run(["osascript", "-e", 'quit app "Opera GX"'], capture_output=True)
            result = "Closed Opera GX."
        elif url:
            _sp.Popen(["open", "-a", "Opera GX", url])
            result = f"Opened {url} in Opera GX."
        else:
            _sp.Popen(["open", "-a", "Opera GX"])
            result = "Opened Opera GX."
        _log(player, result)
        return result'''

if old_intercept in content:
    content = content.replace(old_intercept, new_intercept)
    with open(browser_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print("✅ Updated Opera GX intercept in browser_control.py")
elif new_intercept in content:
    print("ℹ️  Opera GX intercept already updated")
else:
    print("⚠️  Could not find Opera GX intercept to update - check manually")


# ── 4. FIX prompt.txt ────────────────────────────────────────────────────────
prompt_path = f"{BASE}/core/prompt.txt"
with open(prompt_path, 'r', encoding='utf-8') as f:
    prompt = f.read()

# Remove any Chrome rule
prompt = prompt.replace(
    "\n\nBROWSER RULE (macOS): Always use 'chrome' as the browser parameter for browser_control. Never use 'opera', 'operagx', or other browsers — they are not supported on this Mac.",
    ""
)

# Remove old opera rule if exists
prompt = prompt.replace(
    "\n\nBROWSER RULE (macOS): Always use 'opera' as the browser parameter for browser_control. Never use chrome or any other browser unless explicitly asked.",
    ""
)

# Add correct rules
new_rules = """

MAC RULES:
- BROWSER: Default to 'opera' for browser_control. Only use other browsers if user explicitly asks.
- VOLUME: Use computer_settings with action='volume_up', 'volume_down', 'mute', or 'volume_set' with value 0-100.
- BRIGHTNESS: Use computer_settings with action='brightness_up' or 'brightness_down'.
- SLEEP: Use computer_settings with action='sleep_display'.
- FILES: Use file_controller for creating, deleting, listing, opening files and folders.
- OPEN FILE/FOLDER: Use file_controller with action='open_file', path=<path>.
- Never use browser_control for non-browser tasks."""

if "MAC RULES:" not in prompt:
    prompt = prompt + new_rules

with open(prompt_path, 'w', encoding='utf-8') as f:
    f.write(prompt)
print("✅ Fixed prompt.txt")


# ── 5. FIX open_app.py - add Opera GX ───────────────────────────────────────
open_app_path = f"{BASE}/actions/open_app.py"
with open(open_app_path, 'r', encoding='utf-8') as f:
    content = f.read()

if '"opera gx"' not in content.lower():
    old_opera = '    "opera":              {"Windows": "opera",                  "Darwin": "Opera",                "Linux": "opera"},'
    new_opera = '''    "opera":              {"Windows": "opera",                  "Darwin": "Opera",                "Linux": "opera"},
    "opera gx":           {"Windows": "opera",                  "Darwin": "Opera GX",             "Linux": "opera"},
    "operagx":            {"Windows": "opera",                  "Darwin": "Opera GX",             "Linux": "opera"},'''
    content = content.replace(old_opera, new_opera)
    with open(open_app_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print("✅ Added Opera GX to open_app.py")
else:
    print("ℹ️  Opera GX already in open_app.py")


print("\n🎉 All fixes applied! Run: python main.py")
