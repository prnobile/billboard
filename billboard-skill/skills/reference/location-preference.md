---
purpose: Handling "ask" and "not_set" default_location values
load_when: default_location is "ask" or "not_set"
---

## When default_location is "ask"

1. Ask user **once per session**: "Terminal or browser for this session?"
2. Remember response for all subsequent charts in session
3. Always pass `--location <choice>` to billboard
4. Do NOT update config.json — session-only preference

## When default_location is "not_set"

1. Ask user with save option: "Terminal or browser? I can save this as your default."
2. If user wants to save: update `.billboard/config.json`:
   ```python
   import json
   from pathlib import Path
   config_path = Path(".billboard/config.json")
   config = json.loads(config_path.read_text())
   config["default_location"] = "terminal"  # or "browser"
   config_path.write_text(json.dumps(config, indent=2))
   ```
3. If session-only: remember and pass `--location` flag
4. Always pass `--location <choice>` to billboard

## Rules

- Ask only once per session
- If user explicitly requests a different location mid-session, honor it for that command only
