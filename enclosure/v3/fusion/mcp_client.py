"""Small local client for Fusion's built-in MCP endpoint; no third-party packages."""
import argparse
import base64
import json
from pathlib import Path
import urllib.request


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("read", "script", "stage", "execute"))
    parser.add_argument("value", help="JSON tool arguments, a script filename, or a build_native function name")
    parser.add_argument("--read-only", action="store_true")
    parser.add_argument("--output", help="Save the complete response as JSON")
    parser.add_argument("--url", default="http://127.0.0.1:27182/mcp")
    args = parser.parse_args()
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}

    def rpc(method, params=None, ident=1):
        payload = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            payload["params"] = params
        if ident is not None:
            payload["id"] = ident
        request = urllib.request.Request(args.url, json.dumps(payload).encode(), headers)
        with urllib.request.urlopen(request, timeout=600) as response:
            session = response.headers.get("Mcp-Session-Id")
            if session:
                headers["Mcp-Session-Id"] = session
            raw = response.read().decode()
        if not raw:
            return {}
        if raw.lstrip().startswith(("data:", "event:")):
            events = [json.loads(line[5:].strip()) for line in raw.splitlines() if line.startswith("data:")]
            return events[-1]
        return json.loads(raw)

    init = rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                              "clientInfo": {"name": "l8-fusion", "version": "1.0"}})
    headers["MCP-Protocol-Version"] = init["result"]["protocolVersion"]
    rpc("notifications/initialized", ident=None)
    if args.mode == "read":
        name, arguments = "fusion_mcp_read", json.loads(args.value)
    elif args.mode == "execute":
        name, arguments = "fusion_mcp_execute", json.loads(args.value)
    else:
        name = "fusion_mcp_execute"
        if args.mode == "stage":
            stages = {"setup", "build_base", "build_lid", "import_hardware", "check_parameter_updates",
                      "finish_view", "export_model", "inspect_model"}
            if args.value not in stages:
                parser.error("Unknown native build stage")
            module = str(Path(__file__).resolve().with_name("build_native.py"))
            script = ("import importlib.util\n\ndef run(_context: str):\n"
                      f"    spec = importlib.util.spec_from_file_location('l8_native', {module!r})\n"
                      "    mod = importlib.util.module_from_spec(spec)\n"
                      "    spec.loader.exec_module(mod)\n"
                      f"    mod.{args.value}()\n")
        else:
            script = Path(args.value).read_text()
        arguments = {"featureType": "script", "object": {
            "script": script, "readOnly": args.read_only}}
    response = rpc("tools/call", {"name": name, "arguments": arguments}, 2)
    if args.output:
        Path(args.output).write_text(json.dumps(response, ensure_ascii=False, indent=2))
    failed = bool(response.get("error") or response.get("result", {}).get("isError"))
    if response.get("error"):
        print(json.dumps(response["error"]))
    for block in response.get("result", {}).get("content", []):
        if block.get("type") == "image":
            target = Path(args.output or "/tmp/l8-fusion-screenshot.json").with_suffix(".png")
            target.write_bytes(base64.b64decode(block["data"]))
            print("Screenshot:", target)
        elif block.get("type") == "text":
            raw = block["text"]
            try:
                item = json.loads(raw)
            except json.JSONDecodeError:
                print(raw)
                continue
            failed |= item.get("success") is False
            if "base64Data" in item:
                target = Path(args.output or "/tmp/l8-fusion-screenshot.json").with_suffix(".png")
                target.write_bytes(base64.b64decode(item.pop("base64Data")))
                item["imageFile"] = str(target)
            print(json.dumps(item, ensure_ascii=False, indent=2))
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
