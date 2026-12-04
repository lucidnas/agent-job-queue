#!/bin/sh
# Claude Code SessionStart hook (agent-job-queue): puts the live machine queue in every new session's context.
AQ=$(command -v aq || echo "$HOME/.local/bin/aq")
S=$("$AQ" status 2>/dev/null | head -14)
B=$("$AQ" board --quick 2>/dev/null | head -40)
python3 - "$S" "$B" <<'PY'
import json, sys
s = sys.argv[1] or "aq not available"
ctx = ("This machine shares one job queue, `aq` (agent-job-queue), across all agents. Run heavy work (renders, video encodes, "
       "local Whisper/TTS models, Blender, big builds) only via `aq run -p <project> -n <name> -w <4|2|1> -- <cmd>`, "
       "in chunks of a few minutes; up to 3 projects run at a time. Check `aq status` first. Current machine and queue:\n" + s)
b = sys.argv[2] if len(sys.argv) > 2 else ""
if b:
    ctx += ("\n\nProject board (aq board). Work only on the focus projects (up to 3); put other requests in with aq idea -p <project> \"<text>\". "
            "Switch projects only while the focus is waiting (aq wait \"<what>\") or when the owner says so (only the owner can run aq focus <project>; ask them).\n" + b)
print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": ctx}}))
PY
