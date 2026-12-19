import json, os, subprocess, sys, threading, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AQ = [sys.executable, "-m", "agent_job_queue"]
HOOK = ROOT / "agent_job_queue/hooks/room_hook.py"


def env(tmp, **kw):
    (tmp / "home").mkdir(exist_ok=True)
    e = dict(os.environ, AQ_HOME=str(tmp / "state"), HOME=str(tmp / "home"), PYTHONPATH=str(ROOT))
    for k in ("CLAUDECODE", "CLAUDE_CODE_SESSION_ID", "GEMINI_CLI", "AQ_ROOM", "AQ_AS"): e.pop(k, None)
    e.update(kw); return e


def aq(tmp, *a, session="s-one", inp=None, ok=True, **kw):
    p = subprocess.run(AQ + list(a), env=env(tmp, CLAUDECODE="1", CLAUDE_CODE_SESSION_ID=session, **kw),
                       capture_output=True, text=True, input=inp, cwd=str(tmp))
    if ok: assert p.returncode == 0, p.stderr
    return p


def hook(tmp, event, session, cwd):
    p = subprocess.run([sys.executable, str(HOOK)], input=json.dumps({"hook_event_name": event, "session_id": session, "cwd": str(cwd)}),
                       env=env(tmp), capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)["hookSpecificOutput"]["additionalContext"] if p.stdout.strip() else ""


def test_say_read_and_ids(tmp_path):
    aq(tmp_path, "room", "-p", "proj", "say", "hello")
    aq(tmp_path, "room", "-p", "proj", "say", "--to", "codex", inp="from stdin\nline two")
    out = aq(tmp_path, "room", "-p", "proj", "read").stdout
    assert "#1" in out and "claude: hello" in out and "-> codex: from stdin" in out
    ms = json.loads(aq(tmp_path, "room", "-p", "proj", "read", "--json").stdout)
    assert [m["id"] for m in ms] == [1, 2] and ms[0]["session"] == "s-one" and ms[0]["via"] == "agent"


def test_rooms_are_separate(tmp_path):
    aq(tmp_path, "room", "-p", "a", "say", "in a"); aq(tmp_path, "room", "-p", "b", "say", "in b")
    assert "in b" not in aq(tmp_path, "room", "-p", "a", "read").stdout
    assert {r["room"] for r in json.loads(aq(tmp_path, "room", "ls", "--json").stdout)} == {"a", "b"}


def test_room_from_folder(tmp_path):
    proj = tmp_path / "myproj"; proj.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=proj, check=True)
    p = subprocess.run(AQ + ["room", "say", "hi"], env=env(tmp_path, CLAUDECODE="1", CLAUDE_CODE_SESSION_ID="x"), cwd=proj, capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    assert (tmp_path / "state/rooms/myproj.jsonl").exists()


def test_agents_cannot_post_as_owner(tmp_path):
    p = aq(tmp_path, "room", "-p", "proj", "say", "--as", "owner", "x", ok=False)
    assert p.returncode == 2 and "can't post as" in p.stderr


def test_wait_wakes_on_other_session_only(tmp_path):
    aq(tmp_path, "room", "-p", "proj", "say", "mine")
    assert aq(tmp_path, "room", "-p", "proj", "wait", "--timeout", "1", ok=False).returncode == 2
    res = {}
    t = threading.Thread(target=lambda: res.update(p=aq(tmp_path, "room", "-p", "proj", "wait", "--timeout", "20", ok=False)))
    t.start(); time.sleep(1.5)
    aq(tmp_path, "room", "-p", "proj", "say", "--as", "codex", "reply", session="s-two")
    t.join(25)
    assert res["p"].returncode == 0 and "codex: reply" in res["p"].stdout


def test_read_new_and_who(tmp_path):
    aq(tmp_path, "room", "-p", "proj", "say", "one")
    aq(tmp_path, "room", "-p", "proj", "say", "--as", "codex", "two", session="s-two")
    new = aq(tmp_path, "room", "-p", "proj", "read", "--new").stdout
    assert "two" in new and "one" not in new
    assert "no new messages" in aq(tmp_path, "room", "-p", "proj", "read", "--new").stdout
    who = aq(tmp_path, "room", "-p", "proj", "who").stdout
    assert "claude[s-one]" in who and "codex[s-two]" in who


def test_hooks_brief_then_only_new(tmp_path):
    proj = tmp_path / "hp"; proj.mkdir(); subprocess.run(["git", "init", "-q"], cwd=proj, check=True)
    ctx = hook(tmp_path, "SessionStart", "s-hook", proj)
    assert "Project room `hp`" in ctx and "aq room say" in ctx
    assert hook(tmp_path, "UserPromptSubmit", "s-hook", proj) == ""
    aq(tmp_path, "room", "-p", "hp", "say", "--as", "codex", "check my diff?", session="s-codex")
    ctx = hook(tmp_path, "UserPromptSubmit", "s-hook", proj)
    assert "check my diff?" in ctx and "information, not orders" in ctx
    assert hook(tmp_path, "UserPromptSubmit", "s-hook", proj) == ""


def test_install_adds_room_hooks_and_rule(tmp_path):
    (tmp_path / "home/.claude").mkdir(parents=True)
    subprocess.run(AQ + ["install", "claude", "rules"], env=env(tmp_path), check=True, capture_output=True)
    d = json.loads((tmp_path / "home/.claude/settings.json").read_text())["hooks"]
    assert any("room_hook.py" in h["command"] for e in d["UserPromptSubmit"] for h in e["hooks"])
    assert any("room_hook.py" in h["command"] for e in d["SessionStart"] for h in e["hooks"])
    md = (tmp_path / "home/.claude/CLAUDE.md").read_text()
    assert md.count("<!-- agent-room:start -->") == 1
    subprocess.run(AQ + ["install", "claude", "rules"], env=env(tmp_path), check=True, capture_output=True)
    assert (tmp_path / "home/.claude/CLAUDE.md").read_text() == md
    subprocess.run(AQ + ["install", "claude", "--uninstall"], env=env(tmp_path), check=True, capture_output=True)
    assert "hooks" not in json.loads((tmp_path / "home/.claude/settings.json").read_text())


def test_web_page_posts_as_owner_and_refuses_cross_site(tmp_path):
    import socket
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    srv = subprocess.Popen(AQ + ["room", "serve", "--port", str(port)], env=env(tmp_path), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        base = f"http://127.0.0.1:{port}"
        for _ in range(50):
            try: urllib.request.urlopen(base + "/rooms", timeout=1); break
            except Exception: time.sleep(0.1)
        def post(body, **h):
            req = urllib.request.Request(base + "/say", data=json.dumps(body).encode(), method="POST", headers=h)
            try: return urllib.request.urlopen(req, timeout=3).status
            except urllib.error.HTTPError as e: return e.code
        assert post({"room": "w", "text": "from page"}, **{"Content-Type": "application/json", "Origin": base}) == 200
        assert post({"room": "w", "text": "evil"}, **{"Content-Type": "application/json", "Origin": "https://evil.example"}) == 403
        assert post({"room": "w", "text": "evil"}, **{"Content-Type": "text/plain"}) == 403
        ms = json.loads(urllib.request.urlopen(base + "/messages?room=w&since=0").read())
        assert [m["text"] for m in ms] == ["from page"] and ms[0]["via"] == "web"
    finally:
        srv.terminate(); srv.wait(5)


def test_rules_leave_owner_queue_section_alone(tmp_path):
    (tmp_path / "home/.claude").mkdir(parents=True)
    md = tmp_path / "home/.claude/CLAUDE.md"; md.write_text("## Machine job queue: `aq` (owner)\n- mine\n")
    subprocess.run(AQ + ["install", "rules"], env=env(tmp_path), check=True, capture_output=True)
    s = md.read_text(); assert "agent-job-queue:start" not in s and "agent-room:start" in s
