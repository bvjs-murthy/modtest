import os, socket, subprocess, time, shlex, logging, sys

def loginit() -> logging.Logger:
    log = logging.getLogger()
    erhandle = logging.StreamHandler(sys.stderr)

    fmt = logging.Formatter(
        "%(asctime)s.%(msecs)03d | %(levelname)s: %(message)s", datefmt="%H:%M:%S"
    )

    erhandle.setFormatter(fmt)
    log.addHandler(erhandle)
    log.propagate = False

    return log

def getcmd(spec: any) -> list:

    if isinstance(spec, str): return shlex.split(spec)
    
    if isinstance(spec, list): return [str(x) for x in spec]

    raise ValueError(f"Invalid command: {spec!r}")

def run_cmd(spec: dict, root: str, check=True):
    cmd = getcmd(spec["cmd"])

    env = os.environ.copy()
    env.update({ str(k): str(v) for k, v in spec.get("env", {}).items() })

    result = subprocess.run(cmd, cwd=root, env=env, text=True, capture_output=True)

    if check and result.returncode != 0:

        raise RuntimeError(
            f"Prerequisite command failed ({result.returncode}): {' '.join(cmd)}\n"
            f"{result.stdout}\n{result.stderr}"
        )
    
    return result

def wait_for_port(host, port, timeout):
    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:

        try:
            with socket.create_connection((host, port), timeout=0.4):
                return
            
        except OSError: time.sleep(0.15) # A small timeout helps to not constantly ping for port

    raise TimeoutError(f"{host}:{port} did not become ready in {timeout:.1f}s")

def read_text(path: str) -> str:

    with open(path, "r", encoding="utf-8") as f: return f.read()

def write_text(path: str, text: str) -> str:

    with open(path, "w", encoding="utf-8") as f: f.write(text)
