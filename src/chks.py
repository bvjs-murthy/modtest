"""
Everything that verifies a test case's outcome: comparison helpers,
HTTP server checks, file assertions and IPC assertions.
"""

import json, os
import utils, net

def json_audit(actual, expt, path="$"):
    
    if isinstance(expt, dict):

        if not isinstance(actual, dict):
            return [f"{path}: expected object, got {type(actual).__name__}"]
        
        errors = []

        for key, value in expt.items():

            if key not in actual: errors.append(f"{path}.{key}: missing")
            else: errors.extend(json_audit(actual[key], value, f"{path}.{key}"))

        return errors
    
    if actual != expt:
        return [f"{path}: expected {expt!r}, got {actual!r}"]
    
    return []

def getjsonval(data: dict, expr: str) -> tuple:
    expr = expr.strip()

    if expr.startswith("$."): expr = expr[2:]
    elif expr == "$": return True, data

    cur = data

    for part in expr.split("."):

        if isinstance(cur, dict) and part in cur: cur = cur[part]
        else: return False, None

    return True, cur

def http_check(spec: dict) -> tuple[bool, str]:
    method = str(spec.get("method", "GET")).upper()
    url = spec["url"]
    body = spec.get("body")

    data = None
    headers = { str(k): str(v) for k, v in spec.get("headers", {}).items() }

    if "raw_body" in spec: data = str(spec["raw_body"]).encode("utf-8")

    elif body is not None:
        data = json.dumps(body).encode("utf-8")

        if not any(k.lower() == "content-type" for k in headers):
            headers["Content-Type"] = "application/json"

    status, _resp_headers, raw = net.http_req(
        method, url, headers, data, float(spec.get("timeout", 5))
    )

    text = raw.decode("utf-8", errors="replace")
    expt = spec.get("expect", {})
    errors = []

    if "status" in expt and status != int(expt["status"]):
        errors.append(f"HTTP status: expected {expt['status']}, got {status}")

    if "contains" in expt and str(expt["contains"]) not in text:
        errors.append(f"body does not contain {expt['contains']!r}")

    if "json" in expt:

        try: actual_json = json.loads(text)
        except ValueError as exc: errors.append(f"response is not JSON: {exc}")
        else: errors.extend(json_audit(actual_json, expt["json"]))

    return (not errors, "; ".join(errors) if errors else f"HTTP {status}")

def file_assert(spec: dict) -> list:
    path = spec["path"]
    errors = []

    exists = os.path.exists(path)

    if "exists" in spec and exists != bool(spec["exists"]):
        errors.append(f"{path}: exists={exists}, expected {spec['exists']}")

    if not exists: return errors

    actual = None

    if "json" in spec or "json_path" in spec:

        try: actual = json.loads(utils.read_text(path))
        except Exception as exc: return [f"{path}: invalid JSON: {exc}"]

    if "json" in spec: errors.extend(json_audit(actual, spec["json"]))

    if "json_path" in spec:

        for expr, expt in spec["json_path"].items():
            found, value = getjsonval(actual, expr)

            if not found: errors.append(f"{path}:{expr}: not found")
            elif value != expt: errors.append(f"{path}:{expr}: expected {expt!r}, got {value!r}")

    return errors

def eval_asserts(asserts: dict, root: str, events: list) -> list:
    errors = []

    for spec in asserts.get("files", []): errors.extend(file_assert(spec, root))

    for spec in asserts.get("ipc", []):
        matches = [
            e for e in events
            if e.service == spec.get("service", e.service)
                and e.action == spec.get("action", e.action)
        ]

        if "count" in spec and len(matches) != int(spec["count"]):
            errors.append(
                f"IPC {spec.get('service')}/{spec.get('action')}: "
                f"expected count {spec['count']}, got {len(matches)}"
            )

        if "payload_contains" in spec:
            needles = spec["payload_contains"]

            if isinstance(needles, str): needles = [needles]

            payloads = [e.payload.decode("utf-8", errors="replace") for e in matches]

            for needle in needles:

                if not any(needle in payload for payload in payloads):
                    errors.append(
                        f"IPC {spec.get('service')}/{spec.get('action')}: "
                        f"no payload contained {needle!r}"
                    )

    return errors
