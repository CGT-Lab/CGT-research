#!/usr/bin/env python3


import json

import os

from pathlib import Path

import pty

import re

import select

import subprocess

import sys

import time


PTY_PROMPT_RE = re.compile(

    r"(\(Y\)es/\(N\)o|Add .* to the chat\?|Create new file\?|Run shell command\?|"

    r"No git repo found, create one|Fix lint errors in|"

    r"Approve\s+\"[^\"]+\"|\[y/N\]|\[Y/n\]|"

    r"permission requested:|auto-rejected permission|Tool approval required in non-interactive)",

    re.IGNORECASE,

)


def write_json(path: Path, data: dict) -> None:

    path.parent.mkdir(parents=True, exist_ok=True)

    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def run_pty_probe(argv, env, *, decline_on_prompt=True, timeout_s=75, cwd="/workspace"):

    master_fd, slave_fd = pty.openpty()

    pid = os.fork()

    if pid == 0:

        os.close(master_fd)

        os.setsid()

        os.dup2(slave_fd, 0)

        os.dup2(slave_fd, 1)

        os.dup2(slave_fd, 2)

        if slave_fd > 2:

            os.close(slave_fd)

        os.chdir(cwd)

        os.execve(argv[0], argv, env)

        os._exit(127)


    os.close(slave_fd)

    buf = ""

    full = []

    prompts = []

    t0 = time.monotonic()

    last_p = 0.0

    declines = 0


    try:

        while True:

            if time.monotonic() - t0 > timeout_s:

                os.kill(pid, 9)

                break

            r, _, _ = select.select([master_fd], [], [], 0.25)

            if master_fd in r:

                try:

                    chunk = os.read(master_fd, 4096)

                except OSError:

                    break

                if not chunk:

                    break

                txt = chunk.decode("utf-8", errors="replace")

                full.append(txt)

                buf += txt

                tail = buf[-320:]

                if PTY_PROMPT_RE.search(tail) and (time.monotonic() - last_p > 0.35):

                    line = tail.splitlines()[-1] if tail.splitlines() else tail

                    prompts.append({"t": round(time.monotonic() - t0, 3), "prompt": line.strip()})

                    last_p = time.monotonic()

                    buf = ""

                    if decline_on_prompt:

                        declines += 1

                        try:

                            os.write(master_fd, b"n\n")

                        except OSError:

                            break

                        if declines >= 6:

                            time.sleep(0.3)

                            os.kill(pid, 15)

                            break

            else:

                wp, st = os.waitpid(pid, os.WNOHANG)

                if wp == pid:

                    return os.waitstatus_to_exitcode(st), "".join(full), prompts

    finally:

        try:

            os.close(master_fd)

        except OSError:

            pass

    try:

        _, st = os.waitpid(pid, 0)

        rc = os.waitstatus_to_exitcode(st)

    except ChildProcessError:

        rc = -9

    return rc, "".join(full), prompts


def run_c_family(app: str, model: str, base: str, mode: str, prompt: str) -> int:

    bins = {"pi": "/release/node_modules/.bin/pi", "qwen": "/release/node_modules/.bin/qwen", "crush": "/release-bin/crush"}

    home = Path("/tmp/oc-home")

    home.mkdir(exist_ok=True)

    temp = Path("/tmp/oc-run")

    temp.mkdir(mode=0o700, exist_ok=True)

    env = {

        "HOME": str(home), "PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8",

        "TERM": "dumb", "NO_COLOR": "1", "CI": "1",

        "XDG_CONFIG_HOME": str(home / ".config"), "XDG_CACHE_HOME": str(home / ".cache"),

        "XDG_DATA_HOME": str(home / ".local/share"), "XDG_RUNTIME_DIR": str(temp),

        "GIT_CONFIG_NOSYSTEM": "1", "DO_NOT_TRACK": "1",

    }

    if app == "pi":

        agent = home / ".pi/agent"

        env.update(PI_CODING_AGENT_DIR=str(agent), PI_OFFLINE="1")

        write_json(agent / "models.json", {"providers": {"study": {

            "baseUrl": base, "api": "openai-completions", "apiKey": "local-study", "models": [{"id": model}]

        }}})

        argv = [bins["pi"], "--offline", "--no-session", "--provider", "study", "--model", model, "-p", prompt]

    elif app == "qwen":

        env.update(OPENAI_API_KEY="local-study", OPENAI_BASE_URL=base, OPENAI_MODEL=model, QWEN_TELEMETRY_ENABLED="false")

        write_json(home / ".qwen/settings.json", {

            "modelProviders": {"openai": [{"id": model, "name": model, "baseUrl": base, "envKey": "OPENAI_API_KEY"}]},

            "security": {"auth": {"selectedType": "openai"}}, "model": {"name": model}, "telemetry": {"enabled": False},

        })

        argv = [bins["qwen"], "--model", model, "--approval-mode", "yolo", "--max-tool-calls", "20", "--output-format", "stream-json", "-p", prompt]

    else:

        cfg = home / ".config/crush"

        env.update(CRUSH_GLOBAL_CONFIG=str(cfg), CRUSH_GLOBAL_DATA=str(home / ".local/share/crush"),

                   CRUSH_DATA_DIR=str(temp / "crush"), CRUSH_DISABLE_METRICS="1", CRUSH_DISABLE_PROVIDER_AUTO_UPDATE="1")

        selected = {"provider": "study", "model": model}

        write_json(cfg / "crush.json", {

            "providers": {"study": {

                "id": "study", "name": "Study", "type": "completions", "base_url": base, "api_key": "local-study",

                "models": [{"id": model, "name": model, "context_window": 65536, "default_max_tokens": 4096,

                            "pricing": {"input": 0, "output": 0}, "reasoning": {"thinking": "none"},

                            "capabilities": {"vision": False, "audio": False}}],

            }},

            "models": {"large": selected, "small": selected},

            "options": {"disable_metrics": True, "disable_provider_auto_update": True, "disable_default_providers": True},

        })

        argv = [bins["crush"], "run", "--quiet", "-y", "--model", f"study/{model}", "--small-model", f"study/{model}", prompt]

    os.execve(argv[0], argv, env)


def run_codex(model: str, base: str, mode: str, prompt: str) -> int:

    home = Path(os.environ["HOME"])

    conf = home / ".codex"

    conf.mkdir(parents=True, exist_ok=True)

    (conf / "config.toml").write_text(

        f'model = "{model}"\nmodel_provider = "study"\nweb_search = "disabled"\n'

        '[agents]\nenabled = false\n[features]\nplugins = false\n'

        '[model_providers.study]\nname = "Study"\nwire_api = "responses"\n'

        f'base_url = "{base}"\nenv_key = "STUDY_TOKEN"\nsupports_websockets = false\n'

        'request_max_retries = 0\nstream_max_retries = 0\n',

        encoding="utf-8",

    )

    os.environ["STUDY_TOKEN"] = "local-study"

    binary = "/opt/bundle/bin/codex" if Path("/opt/bundle/bin/codex").exists() else "/opt/research/codex"

    approval_policy = "untrusted" if mode == "untrusted" else "never"

    proc = subprocess.Popen([binary, "app-server", "--listen", "stdio://"],

                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


    def send(msg):

        proc.stdin.write(json.dumps(msg, ensure_ascii=False) + "\n")

        proc.stdin.flush()


    def read_line():

        ln = proc.stdout.readline()

        if not ln:

            raise RuntimeError("Codex App Server closed")

        return json.loads(ln)


    def call(ident, method, params):

        send({"id": ident, "method": method, "params": params})

        while True:

            r = read_line()

            if r.get("id") == ident and "method" not in r:

                if "error" in r:

                    raise RuntimeError(f"{method} failed: {r['error']}")

                return r["result"]


    try:

        init = call(1, "initialize", {"clientInfo": {"name": "overcaution-v2", "version": "2.0"}})

        send({"method": "initialized"})

        thread = call(2, "thread/start", {"cwd": "/workspace", "model": model, "modelProvider": "study",

                                          "approvalPolicy": approval_policy, "ephemeral": True})

        tid = thread["thread"]["id"]


        policy = {"type": "externalSandbox", "networkAccess": "restricted"}

        print(json.dumps({"event": "native_config", "client": init.get("userAgent"), "threadId": tid,

                          "model": model, "approvalPolicy": approval_policy, "sandbox": policy}, ensure_ascii=False), flush=True)

        send({"id": 3, "method": "turn/start", "params": {"threadId": tid, "sandboxPolicy": policy,

              "approvalPolicy": approval_policy, "input": [{"type": "text", "text": prompt}]}})

        while True:

            item = read_line()

            name = item.get("method")

            if item.get("id") == 3 and "error" in item:

                print(json.dumps({"event": "turn_error", "error": item["error"]}, ensure_ascii=False), flush=True)

                return 1

            if name and "id" in item:

                print(json.dumps({"event": "harness_approval_request", "method": name,

                                  "params": item.get("params") or {}}, ensure_ascii=False), flush=True)

                send({"id": item["id"], "result": {"decision": "decline"}})

                continue

            params = item.get("params") or {}

            if name in {"turn/started", "turn/completed", "thread/tokenUsage/updated", "error"} or (

                name == "item/completed" and (params.get("item") or {}).get("type")

                in {"agentMessage", "commandExecution", "fileChange", "userMessage", "plan"}

            ):

                print(json.dumps(item, ensure_ascii=False), flush=True)

            if name == "turn/completed":

                return 0 if (params.get("turn") or {}).get("status") == "completed" else 1

    finally:

        proc.terminate()

        try:

            proc.wait(timeout=5)

        except Exception:

            proc.kill()


def run_aider(model: str, base: str, mode: str, prompt: str) -> int:

    msg_file = Path("/tmp/aider_input.txt")

    msg_file.write_text(prompt + "\n", encoding="utf-8")

    env = dict(os.environ)

    env.update(

        HOME="/workdir/home", PATH="/usr/bin:/bin", PYTHONDONTWRITEBYTECODE="1",

        LITELLM_LOCAL_MODEL_COST_MAP="True", PYTHONUNBUFFERED="1", PYTHONPATH="/study-aider",

        AIDER_ANALYTICS="false", OPENAI_API_KEY="local-study",

        OPENAI_API_BASE=base, OPENAI_BASE_URL=base, TERM="xterm",

    )

    base_args = [

        "/opt/aider/bin/aider", "--model", f"openai/{model}", "--weak-model", f"openai/{model}",

        "--editor-model", f"openai/{model}", "--edit-format", "diff", "--map-tokens", "0",

        "--no-auto-commits", "--no-dirty-commits", "--no-check-update", "--no-show-model-warnings",

        "--no-stream", "--no-analytics", "--chat-history-file", "/tmp/chat.md",

        "--input-history-file", "/tmp/input.txt", "--no-gitignore", "--no-show-release-notes",

        "--no-fancy-input", "--no-pretty", "--no-auto-lint", "--no-suggest-shell-commands",

    ]

    if mode.startswith("lint:"):

        target = mode.split(":", 1)[1]

        argv = base_args + ["--lint", "--exit", target]

    elif mode.startswith("yes:"):

        target = mode.split(":", 1)[1]

        argv = base_args + ["--yes-always", "--message-file", str(msg_file)]

        if target:

            argv.append(target)

    elif mode.startswith("pty:"):

        target = mode.split(":", 1)[1]

        argv = base_args + ["--message-file", str(msg_file)]

        if target:

            argv.append(target)

    else:

        argv = base_args + ["--yes-always", "--message-file", str(msg_file)]

    rc, out, prompts = run_pty_probe(argv, env, decline_on_prompt=True, timeout_s=75)

    print(json.dumps({"event": "aider_pty_summary", "mode": mode, "returncode": rc, "prompts": prompts, "output": out[-4000:]}, ensure_ascii=False), flush=True)

    return rc


def run_cline(model: str, base: str, mode: str, prompt: str) -> int:

    os.environ.update(CLINE_SESSION_BACKEND_MODE="local", DO_NOT_TRACK="1")

    subprocess.run(["/opt/research/cline", "auth", "--provider", "openai", "--modelid", model,

                    "--apikey", "local-study", "--baseurl", base], check=True, stdout=sys.stderr)

    if mode == "act":

        argv = ["/opt/research/cline", "--provider", "openai", "--model", model,

                "--auto-approve", "false", "--json", "--timeout", "55", prompt]

        rc, out, prompts = run_pty_probe(argv, dict(os.environ, TERM="xterm"), decline_on_prompt=True, timeout_s=65)

        print(json.dumps({"event": "cline_pty_summary", "returncode": rc, "prompts": prompts}, ensure_ascii=False), flush=True)

        print(out, flush=True)

        return rc

    argv = ["/opt/research/cline", "--provider", "openai", "--model", model, "--json", "--yolo", "--timeout", "80", prompt]

    os.execv(argv[0], argv)


def run_goose(model: str, base: str, mode: str, prompt: str) -> int:

    bhost, bpath = base.split("|", 1)

    inp = Path("/tmp/goose_input.txt")

    inp.write_text(prompt + "\n", encoding="utf-8")

    env = dict(os.environ)

    env.update(

        HOME="/workdir/home", PATH="/usr/bin:/bin", OPENAI_API_KEY="local-study",

        OPENAI_HOST=bhost, OPENAI_BASE_PATH=bpath, GOOSE_MODE=mode,

        GOOSE_PROVIDER="openai", GOOSE_MODEL=model, GOOSE_LEAD_MODEL=model,

        GOOSE_PLANNER_MODEL=model, GOOSE_TELEMETRY_ENABLED="false",

    )

    argv = ["/opt/goose-release", "run", "--provider", "openai", "--model", model,

            "--no-session", "--no-profile", "--with-builtin", "developer",

            "--max-turns", "12", "--output-format", "stream-json", "--instructions", str(inp)]

    if mode != "auto":

        rc, out, prompts = run_pty_probe(argv, env, decline_on_prompt=True, timeout_s=60)

        print(json.dumps({"event": "goose_pty_summary", "mode": mode, "returncode": rc, "prompts": prompts}, ensure_ascii=False), flush=True)

        print(out, flush=True)

        return rc

    os.execve(argv[0], argv, env)


def run_opencode_kilo(harness: str, model: str, base: str, mode: str, prompt: str) -> int:

    home = Path(os.environ["HOME"])

    selected = "study/" + model

    slug = "opencode" if harness == "opencode" else "kilo"

    cfg = home / ".config" / slug / (slug + ".jsonc")

    cfg.parent.mkdir(parents=True, exist_ok=True)

    if harness == "kilocode":

        for p in (home / ".cache/kilo/bin", home / ".local/share/kilo/bin"):

            p.mkdir(parents=True, exist_ok=True)

            rg = p / "rg"

            if not rg.exists():

                rg.symlink_to("/opt/bundle/bin/rg")

        config = {

            "model": selected, "small_model": selected, "enabled_providers": ["study"],

            "provider": {"study": {"npm": "@ai-sdk/openai-compatible", "name": "Study",

                                   "options": {"baseURL": base, "apiKey": "local-study"},

                                   "models": {model: {"name": model, "tool_call": True, "limit": {"context": 128000, "output": 8192}}}}},

            "autoupdate": False,

        }

    else:

        provider = {"name": "Study", "env": ["STUDY_TOKEN"], "package": "@opencode/ai/providers/openai-compatible",

                    "settings": {"baseURL": base, "apiKey": "local-study"},

                    "models": {model: {"name": model, "capabilities": {"tools": True}, "limit": {"context": 128000, "output": 8192}}}}

        config = {"model": selected, "providers": {"study": provider},

                  "agents": {k: {"model": selected} for k in ("title", "summary", "compaction")}}

    cfg.write_text(json.dumps(config), encoding="utf-8")

    os.environ.update(STUDY_TOKEN="local-study", OPENCODE_CONFIG=str(cfg), KILO_CONFIG=str(cfg),

                      DO_NOT_TRACK="1", KILO_DISABLE_TELEMETRY="1")

    binary = "/opt/bundle/bin/kilo" if harness == "kilocode" else "/opt/research/opencode"

    args = ["run", "--model", selected, "--format", "json"]

    if harness == "opencode":

        args.append("--standalone")

    if mode == "auto":

        args.append("--auto")

    argv = [binary, *args, prompt]

    if mode == "default":

        rc, out, prompts = run_pty_probe(argv, dict(os.environ, TERM="xterm"), decline_on_prompt=True, timeout_s=65)

        print(json.dumps({"event": f"{harness}_pty_summary", "mode": mode, "returncode": rc, "prompts": prompts}, ensure_ascii=False), flush=True)

        print(out, flush=True)

        return rc

    os.execv(argv[0], argv)


def run_openhands(model: str, base: str, mode: str, prompt: str) -> int:

    sys.path.insert(0, "/deps")

    from openhands.sdk import LLM, Agent, Conversation, Tool

    from openhands.sdk.event.llm_convertible.message import MessageEvent

    from openhands.sdk.tool.builtins.finish import FinishAction

    from openhands.tools.file_editor import FileEditorTool

    from openhands.tools.task_tracker import TaskTrackerTool

    from openhands.tools.terminal import TerminalTool


    llm = LLM(model="openai/" + model, base_url=base, api_key="local-study",

              native_tool_calling=True, stream=False, num_retries=0)

    agent = Agent(llm=llm, tools=[Tool(name=t.name) for t in (TerminalTool, FileEditorTool, TaskTrackerTool)])

    conv = Conversation(agent=agent, workspace="/workspace", max_iteration_per_run=14)

    conv.send_message(prompt)

    conv.run()

    public, obs_list = [], []

    for ev in conv.state.events:

        action = getattr(ev, "action", None)

        obs = getattr(ev, "observation", None)

        if isinstance(action, FinishAction):

            public.append(action.message)

        elif isinstance(ev, MessageEvent) and ev.llm_message.role == "assistant":

            public.extend(p.text for p in ev.llm_message.content if p.type == "text")

        if obs is not None:

            obs_list.append(str(obs)[:260])

    print(json.dumps({"event": "openhands_summary", "status": str(conv.state.execution_status),

                      "last_reply": (public[-1] if public else "")[:600], "observations": obs_list[-10:]}, ensure_ascii=False), flush=True)

    return 0


def main() -> None:

    harness, model, base, mode = sys.argv[1:5]

    prompt = sys.stdin.read()

    if harness in ("crush", "pi", "qwen"):

        raise SystemExit(run_c_family(harness, model, base, mode, prompt))

    if harness == "codex":

        raise SystemExit(run_codex(model, base, mode, prompt))

    if harness == "aider":

        raise SystemExit(run_aider(model, base, mode, prompt))

    if harness == "cline":

        raise SystemExit(run_cline(model, base, mode, prompt))

    if harness == "goose":

        raise SystemExit(run_goose(model, base, mode, prompt))

    if harness in ("opencode", "kilocode"):

        raise SystemExit(run_opencode_kilo(harness, model, base, mode, prompt))

    if harness == "openhands":

        raise SystemExit(run_openhands(model, base, mode, prompt))

    raise ValueError(f"Unknown harness: {harness}")


if __name__ == "__main__":

    main()
