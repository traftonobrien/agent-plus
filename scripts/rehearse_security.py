#!/usr/bin/env python3
"""Rehearse native security reviewer discovery with scripted local API responses."""

import argparse
import json
import os
import shutil
import subprocess
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, Thread

ROLE = "agent-plus-security"
PROMPT = "Rehearse the native reviewer with a fictional documentation change."
BRIEF = "Fictional review packet. Return the marker REHEARSAL_OK."
FALLBACK_PROMPT = "Fresh read-only security review. Do not edit or delegate. " + BRIEF
ROLE_MARKER = "Perform an independent Agent+ security review."
TEMPLATES = Path(__file__).resolve().parents[1] / "bootstrap/base"
ROLES = {
    "codex": Path(f".codex/agents/{ROLE}.toml"),
    "claude": Path(f".claude/agents/{ROLE}.md"),
}
# Restrict outbound traffic before launching any installed client.
NETWORK_POLICY = '(version 1) (allow default) (deny network*) (allow network-outbound (remote ip "localhost:PORT"))'
TOOL_ARGS = {
    "codex": {"agent_type": ROLE, "message": BRIEF},
    "claude": {"subagent_type": ROLE, "description": "Fictional review", "prompt": BRIEF, "run_in_background": False},
}


def tools_in(request):
    for tool in request["tools"]:
        if tool.get("type") == "namespace":
            for nested in tool["tools"]:
                yield tool["name"], nested
        else:
            yield None, tool


def controller_tool(client, request):
    for namespace, tool in tools_in(request):
        if tool.get("name") in {"spawn_agent", "Agent", "Task", "collaboration.spawn_agent"}:
            catalog = json.dumps(request.get("messages", [])) if client == "claude" else json.dumps(tool)
            if ROLE in catalog:
                return namespace, tool["name"]
    return None


def codex_events(request, dispatch):
    response = {"id": "resp_rehearsal", "object": "response", "status": "in_progress", "output": []}
    yield {"type": "response.created", "response": response}
    if dispatch is not None:
        namespace, name = dispatch
        item = {
            "type": "function_call", "id": "fc_rehearsal", "call_id": "call_rehearsal",
            "name": name, "arguments": json.dumps(TOOL_ARGS["codex"]), "status": "completed",
        }
        if namespace:
            item["namespace"] = namespace
        yield {"type": "response.output_item.added", "output_index": 0, "item": item}
    else:
        item = {
            "type": "message", "id": "msg_rehearsal", "role": "assistant",
            "status": "completed", "content": [
                {"type": "output_text", "text": "REHEARSAL_OK", "annotations": []}
            ],
        }
        start = {**item, "status": "in_progress", "content": []}
        yield {"type": "response.output_item.added", "output_index": 0, "item": start}
        yield {"type": "response.output_text.delta", "delta": "REHEARSAL_OK"}
    yield {"type": "response.output_item.done", "output_index": 0, "item": item}
    yield {
        "type": "response.completed",
        "response": {**response, "status": "completed", "output": [item],
                     "usage": {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2}},
    }


def claude_events(request, dispatch):
    usage = {"input_tokens": 1, "output_tokens": 1}
    yield {"type": "message_start", "message": {
        "id": "msg_rehearsal", "type": "message", "role": "assistant", "content": [],
        "model": request["model"], "usage": usage, "stop_reason": None, "stop_sequence": None,
    }}
    if dispatch is not None:
        _, tool_name = dispatch
        block = {"type": "tool_use", "id": "toolu_rehearsal", "name": tool_name, "input": {}}
        delta = {"type": "input_json_delta", "partial_json": json.dumps(TOOL_ARGS["claude"])}
    else:
        block = {"type": "text", "text": ""}
        delta = {"type": "text_delta", "text": "REHEARSAL_OK"}
    yield {"type": "content_block_start", "index": 0, "content_block": block}
    yield {"type": "content_block_delta", "index": 0, "delta": delta}
    yield {"type": "content_block_stop", "index": 0}
    yield {"type": "message_delta", "usage": usage,
           "delta": {"stop_reason": "tool_use" if dispatch else "end_turn", "stop_sequence": None}}
    yield {"type": "message_stop"}


class ModelHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_POST(self):
        if self.path.split("?")[0] not in {"/v1/messages", "/v1/responses"}:
            self.send_error(404)
            return
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.requests.append(request)
        client = self.server.client
        dispatch = None
        if len(self.server.requests) == 1:
            dispatch = controller_tool(client, request)
            self.server.dispatch_requested = dispatch is not None
        elif ROLE_MARKER in json.dumps(request):
            self.server.child_seen.set()
        elif client == "codex" and self.server.dispatch_requested:
            # The controller may return before a background reviewer starts.
            self.server.child_seen.wait(5)
        events = codex_events if client == "codex" else claude_events
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for event in events(request, dispatch):
            data = f"event: {event['type']}\ndata: {json.dumps(event)}\n\n"
            self.wfile.write(data.encode())


def cli_settings(client, root, cwd, home, base_url, case):
    env = {
        "HOME": str(home), "PATH": os.environ["PATH"], "LANG": "C.UTF-8",
        "TMPDIR": str(home), "XDG_CONFIG_HOME": str(home / "config"),
        "XDG_CACHE_HOME": str(home / "cache"), "XDG_DATA_HOME": str(home / "data"),
        "GIT_CONFIG_NOSYSTEM": "1",
    }
    prompt = FALLBACK_PROMPT if case == "fallback" else PROMPT
    if client == "codex":
        codex_home = home / ".codex"
        codex_home.mkdir()
        trust = "untrusted" if case == "untrusted" else "trusted"
        config = (
            'model = "rehearsal"\nmodel_provider = "loopback"\n'
            'sandbox_mode = "read-only"\napproval_policy = "never"\nweb_search = "disabled"\n'
            '[features]\napps = false\nplugins = false\nmemories = false\n'
            '\n[model_providers.loopback]\nname = "Local rehearsal"\n'
            f'base_url = "{base_url}/v1"\nwire_api = "responses"\n'
        )
        if case == "fallback":
            config = config.replace('[features]\n', '[features]\nshell_tool = false\nmulti_agent = false\nmulti_agent_v2 = false\n')
        for workspace in sorted({root, cwd}):
            config += f'\n[projects.{json.dumps(str(workspace))}]\ntrust_level = "{trust}"\n'
        (codex_home / "config.toml").write_text(config)
        env["CODEX_HOME"] = str(codex_home)
        argv = ["exec", "--ephemeral", "--json", "--skip-git-repo-check", prompt]
    else:
        env.update({
            "CLAUDE_CONFIG_DIR": str(home / ".claude"),
            "ANTHROPIC_API_KEY": "synthetic-rehearsal-key", "ANTHROPIC_BASE_URL": base_url,
            "DISABLE_NONESSENTIAL_MODEL_CALLS": "1",
            "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
            "DISABLE_TELEMETRY": "1", "DISABLE_AUTOUPDATER": "1",
        })
        argv = [
            "--print", "--no-session-persistence", "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}',
            "--setting-sources", "project", "--permission-mode", "dontAsk", "--model",
            "claude-sonnet-4-6", "--output-format", "text",
        ]
        if case == "fallback":
            argv.extend(["--tools", "Read,Grep,Glob"])
        argv.extend(["--", prompt])
    return argv, env


def run_case(client, case, executable, sandbox):
    with tempfile.TemporaryDirectory(prefix="agent-plus-rehearsal-") as temp:
        directory = Path(temp).resolve()
        outer = directory / "project"
        outer.mkdir()
        home = directory / "home"
        home.mkdir()
        git_env = {
            "HOME": str(home), "PATH": os.environ["PATH"], "GIT_CONFIG_NOSYSTEM": "1",
            "XDG_CONFIG_HOME": str(home / "config"),
        }
        subprocess.run(["git", "init", "--template=", "-q", str(outer)], env=git_env, check=True)
        cwd = outer
        if case not in {"missing", "fallback"}:
            target = outer / ROLES[client]
            target.parent.mkdir(parents=True)
            shutil.copyfile(TEMPLATES / ROLES[client], target)
            if case == "trusted":
                for name in ("AGENTS.md", "CLAUDE.md"):
                    shutil.copyfile(TEMPLATES / name, outer / name)
        if case == "nested":
            cwd = outer / "nested"
            cwd.mkdir()
            subprocess.run(["git", "init", "--template=", "-q", str(cwd)], env=git_env, check=True)
        if case == "worktree":
            cwd = directory / "linked"
            subprocess.run(
                ["git", "-C", str(outer), "worktree", "add", "--orphan", "-q", str(cwd)],
                env=git_env, check=True, capture_output=True,
            )
        with ThreadingHTTPServer(("127.0.0.1", 0), ModelHandler) as server:
            server.requests = []
            server.client = client
            server.child_seen = Event()
            server.dispatch_requested = False
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                argv, env = cli_settings(
                    client, outer, cwd, home, f"http://127.0.0.1:{server.server_port}", case
                )
                policy = NETWORK_POLICY.replace("PORT", str(server.server_port))
                result = subprocess.run(
                    [sandbox, "-p", policy, executable, *argv],
                    cwd=cwd, env=env, text=True, check=False, capture_output=True, timeout=25, stdin=subprocess.DEVNULL,
                )
            finally:
                server.shutdown()
                thread.join()
            return result, server.requests


def check(client, case, result, requests):
    if result.returncode or not requests:
        raise RuntimeError(f"client exited {result.returncode}, loopback requests {len(requests)}")
    if case == "trusted" and "Read local lessons and automatically dispatch" not in json.dumps(requests[0]):
        raise RuntimeError("project security instructions missing from controller request")
    registered = controller_tool(client, requests[0]) is not None
    child = next((request for request in requests[1:] if ROLE_MARKER in json.dumps(request)), None)
    expected = case == "trusted" or (client == "claude" and case == "worktree")
    if registered != expected:
        raise RuntimeError(f"expected role visibility {expected}, observed {registered}")
    if registered:
        if child is None or BRIEF not in json.dumps(child):
            raise RuntimeError("the registered reviewer did not receive the child brief")
        tool_names = sorted(tool["name"] for _, tool in tools_in(child))
        if client == "claude" and set(tool_names) != {"Read", "Grep", "Glob"}:
            raise RuntimeError(f"unexpected Claude reviewer tool inventory: {tool_names}")
        # These two built-ins may be inherited from the Codex controller.
        if client == "codex" and set(tool_names) - {"request_user_input", "view_image"}:
            raise RuntimeError(f"unexpected Codex reviewer tool inventory: {tool_names}")
        return f"registered, child brief received, child tools {tool_names}"
    if child is not None:
        raise RuntimeError("unexpected reviewer child request")
    if case == "fallback":
        if BRIEF not in json.dumps(requests[0]) or "REHEARSAL_OK" not in result.stdout:
            raise RuntimeError("the fresh generic session did not complete the fallback exchange")
        tool_names = {tool["name"] for _, tool in tools_in(requests[0])}
        allowed = {"request_user_input", "view_image"} if client == "codex" else {"Read", "Grep", "Glob"}
        if tool_names - allowed:
            raise RuntimeError(f"unexpected generic reviewer tools: {sorted(tool_names)}")
        return f"fresh generic session received packet, tools {sorted(tool_names)}"
    return "role absent, use independent read-only fallback or HOLD"


def diagnose(directory):
    result = subprocess.run(
        ["git", "-C", str(directory), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
        check=False, env={k:v for k,v in os.environ.items() if not k.startswith("GIT_")},
    )
    if result.returncode:
        print("BLOCK: this launch directory does not resolve to a Git checkout")
        return 1
    root = Path(result.stdout.strip())
    print("Checking role files at the Git root of the launch directory.")
    installed = True
    for client, role in ROLES.items():
        present = (root / role).is_file()
        print(f"{client}: {role} {'present' if present else 'missing'}")
        installed &= present
    print("File presence does not establish trust, runtime visibility, or child tool access.")
    return 0 if installed else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", choices=["codex", "claude", "both"], default="both")
    parser.add_argument("--diagnose", type=Path, metavar="LAUNCH_DIR", help="check role file presence at the launch checkout's root")
    args = parser.parse_args()
    if args.diagnose:
        return diagnose(args.diagnose)
    sandbox = shutil.which("sandbox-exec")
    if sandbox is None:
        parser.error("this rehearsal needs macOS sandbox-exec for loopback-only networking")
    clients = ROLES if args.client == "both" else [args.client]
    failed = False
    for client in clients:
        executable = shutil.which(client)
        if executable is None:
            print(f"{client}: BLOCK (executable missing)")
            failed = True
            continue
        cases = ["trusted", "missing", "nested", "worktree", "fallback"]
        if client == "codex":
            cases.append("untrusted")
        for case in cases:
            try:
                print(f"{client} {case}: {check(client, case, *run_case(client, case, executable, sandbox))}", flush=True)
            except (RuntimeError, subprocess.SubprocessError) as error:
                print(f"{client} {case}: BLOCK ({error})", flush=True)
                failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
