#!/usr/bin/env python3
"""
install_extensions.py
Run from inside Jarvis-MK37-main folder:
  python install_extensions.py

Installs:
  1. youtube_action.py  -> actions/
  2. claude_code_bridge.py -> actions/
  3. Wires both into main.py as callable tools
  4. Updates prompt.txt with instructions
"""

import re
import shutil
from pathlib import Path

BASE = Path(__file__).parent

# ── Copy action files ─────────────────────────────────────────────────────────
for fname in ["youtube_action.py", "claude_code_bridge.py"]:
    src = BASE / fname
    dst = BASE / "actions" / fname
    if src.exists():
        shutil.copy(src, dst)
        print(f"✅ Copied {fname} -> actions/")
    else:
        print(f"⚠️  {fname} not found in {BASE} — make sure it's there")

# ── Wire into main.py ─────────────────────────────────────────────────────────
main_path = BASE / "main.py"
with open(main_path, "r", encoding="utf-8") as f:
    main = f.read()

# Add imports after existing action imports
import_marker = "from actions.browser_control   import browser_control"
new_imports = """from actions.browser_control   import browser_control
from actions.youtube_action    import youtube_action
from actions.claude_code_bridge import claude_code_bridge"""

if "youtube_action" not in main:
    main = main.replace(import_marker, new_imports)
    print("✅ Added imports to main.py")
else:
    print("ℹ️  Imports already present in main.py")

# Add tool definitions — find where browser_control tool is defined
tool_search = '"name": "browser_control"'
youtube_tool = '''        {
            "name": "youtube_action",
            "description": (
                "Control YouTube in Opera GX. Use for: playing videos, searching, "
                "clicking first/second/Nth/latest/oldest/random video, opening channels. "
                "Actions: search | play | click_video | open_channel | scroll_down | scroll_up. "
                "Target: first | second | third | Nth | latest | oldest | random | channel."
            ),
            "parameters": {
                "action":   {"type": "STRING", "description": "search | play | click_video | open_channel | scroll_down | scroll_up"},
                "query":    {"type": "STRING", "description": "Search query or video/channel name"},
                "target":   {"type": "STRING", "description": "first | second | third | 4th | latest | oldest | random | channel"},
                "video_n":  {"type": "INTEGER", "description": "Video number for Nth selection (1-based)"},
            },
        },
        {
            "name": "claude_code_bridge",
            "description": (
                "Send tasks to Claude Code in VS Code. Use for: creating new coding projects, "
                "running Claude Code prompts, fixing terminal errors, opening projects. "
                "Always creates a NEW project unless action=open_project or run_prompt. "
                "Automatically includes Mac system info (macOS 12.7.6) in the prompt."
            ),
            "parameters": {
                "action":       {"type": "STRING", "description": "new_project | run_prompt | fix_error | open_project"},
                "task":         {"type": "STRING", "description": "What to build or what prompt to send to Claude Code"},
                "project_name": {"type": "STRING", "description": "Name for the new project folder"},
                "error":        {"type": "STRING", "description": "Terminal error text to fix"},
                "project_path": {"type": "STRING", "description": "Path to existing project"},
            },
        },'''

if "youtube_action" not in main and tool_search in main:
    main = main.replace(
        f'            "{{"name": "browser_control"',
        youtube_tool + f'\n        {{"name": "browser_control"'
    )
    print("✅ Added tool definitions to main.py")

# Add handler calls — find where browser_control is called
handler_search = 'elif name == "browser_control":'
youtube_handler = '''            elif name == "youtube_action":
                r = await loop.run_in_executor(None, lambda: youtube_action(parameters=args, player=self.ui))
            elif name == "claude_code_bridge":
                r = await loop.run_in_executor(None, lambda: claude_code_bridge(parameters=args, player=self.ui))
'''

if "youtube_action" not in main and handler_search in main:
    main = main.replace(handler_search, youtube_handler + "            " + handler_search)
    print("✅ Added handler calls to main.py")
else:
    print("ℹ️  Handlers already present or browser_control handler not found")

with open(main_path, "w", encoding="utf-8") as f:
    f.write(main)

# ── Update prompt.txt ─────────────────────────────────────────────────────────
prompt_path = BASE / "core" / "prompt.txt"
with open(prompt_path, "r", encoding="utf-8") as f:
    prompt = f.read()

extra = """
YOUTUBE RULE: For ANY YouTube task (play, search, click video), use 'youtube_action' tool — NOT browser_control.
  - "play the first video" → youtube_action(action=play, target=first)
  - "play latest video about cats" → youtube_action(action=play, query=cats, target=latest)  
  - "play 3rd result" → youtube_action(action=play, target=third, video_n=3)
  - "open MrBeast channel" → youtube_action(action=open_channel, query=MrBeast)
  - "play random video" → youtube_action(action=play, query=<last query>, target=random)

CLAUDE CODE RULE: For coding tasks (create app, build project, fix error), use 'claude_code_bridge'.
  - "create a shopping list app" → claude_code_bridge(action=new_project, task=<full description>)
  - "fix this error: ..." → claude_code_bridge(action=fix_error, error=<error text>)
  - Always create NEW project unless user says "continue" or "same project"."""

if "YOUTUBE RULE" not in prompt:
    with open(prompt_path, "w", encoding="utf-8") as f:
        f.write(prompt + extra)
    print("✅ Updated prompt.txt")
else:
    print("ℹ️  prompt.txt already updated")

print("\n🎉 Installation complete!")
print("Next steps:")
print("  1. Make sure Claude Code CLI is installed: npm install -g @anthropic-ai/claude-code")
print("  2. Make sure 'code' CLI is installed in VS Code: Cmd+Shift+P → 'Shell Command: Install code'")  
print("  3. Run: python main.py")
