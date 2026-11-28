import json, os, subprocess, time, logging
import utils, chks
from ipc import IPC

STATUS = {
    0: "SUCCESS", 1: "FAILURE", 2: "BAD_REQUEST", 3: "BAD_STATE",
    4: "NOT_FOUND", 5: "ALREADY_EXISTS", 6: "PERMISSION_DENIED",
    7: "UNAUTHORIZED", 8: "TIMEOUT", 9: "UNAVAILABLE", 10: "CONFLICT",
    11: "INTERRUPTED", 12: "CANCELLED", 13: "NOT_SUPPORTED",
    14: "RESOURCE_EXHAUSTED", 15: "DEPENDENCY_FAILURE", 16: "IO_ERROR",
    17: "CONFIGURATION_ERR", 18: "PROTOCOL_ERR", 19: "DATA_ERR",
    20: "INTERNAL_ERR", 21: "NOT_READY", 22: "BLOCKED", 23: "TERMINATED",
    24: "RESTART_REQUIRED",
}

class Result:

    def __init__(
        self,
        name: str,
        passed: bool,
        elapsed: float,
        actual_exit=None,
        expected_exit=None,
        exit_meaning="UNKNOWN",
        errors=None
    ):
        self.name = name
        self.passed = passed
        self.elapsed = elapsed
        self.actual_exit = actual_exit
        self.expected_exit = expected_exit
        self.exit_meaning = exit_meaning
        self.errors = errors if errors is not None else []

class Suite:

    def run_prereqs(self):

        for pre in self.config.get("prerequisites", []):
            self.log.info("Running prerequisite: %s", {pre.get('name', 'unknown prerequisite')})

            if pre.get("command"):

                if pre.get("persistent"):
                    cmd = utils.getcmd(pre["command"])

                    env = os.environ.copy()
                    env.update({str(k): str(v) for k, v in pre.get("env", {}).items()})

                    # We need somehing to drain the stdout pipe. We can't ignore them either. We
                    # can take them out and store in memory, if we don't want to clutter parent's
                    # pipes
                    self.ser_proc = subprocess.Popen(
                        cmd, cwd=self.root, env=env,
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                    ) # wip

                    ready = pre.get("ready")

                    if ready and ready.get("type") == "port":

                        utils.wait_for_port(
                            ready.get("host", "127.0.0.1"),
                            int(ready["port"]),
                            float(ready.get("timeout", 10)),
                        )

                else: utils.run_cmd(pre)

            if pre.get("wait"): time.sleep(float(pre["wait"]))

    def stop_prereqs(self):

        if self.ser_proc is not None and self.ser_proc.poll() is None:
            self.ser_proc.terminate()

            try: self.ser_proc.wait(timeout=3)
            except subprocess.TimeoutExpired: self.ser_proc.kill()

        if self.ser_log_han is not None:
            self.ser_log_han.close()
            self.ser_log_han = None

    def run_case(self, case):
        start = time.perf_counter()

        name = case["name"]

                ### from here

        expt = case.get("expected", {})
        expt_exit = expt.get("exit_code")
        timeout = float(case.get("timeout", self.config.get("timeout", 20)))

        errors = []
        process = None
        ipc = None

        try:
            env = os.environ.copy()
            env.update({ str(k): str(v) for k, v in case.get("env", {}).items() })

            for setup in case.get("setup", []): utils.run_cmd(setup, self.root)

            if case.get("process", True):
                app = case.get("application", self.config.get("application"))

                if not app: raise ValueError("No application definition found")

                cmd = utils.getcmd(case.get("command", app.get("command")))
                args_txt = " ".join(str(x) for x in case.get("args", []))

                process = subprocess.Popen(
                    cmd, cwd=self.root, env=env,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    bufsize=0,
                )

                inp = case.get("input", {})
                resp = inp.get("responses", dict()) if isinstance(inp, dict) else dict()

                ipc = IPC(process, resp)
                ipc.start()

                try: process.wait(timeout=timeout)

                except subprocess.TimeoutExpired:
                    errors.append(f"process exceeded timeout of {timeout:.2f}s")
                    process.kill()
                    process.wait(timeout=3)

                ipc.stop()
                ipc.join(1)

                errors.extend(f"IPC: {x}" for x in ipc.protocol_errors)
                actual_exit = process.returncode

                if expt_exit is not None and actual_exit != int(expt_exit):
                    errors.append(
                        f"exit code: expected {expt_exit} "
                        f"({STATUS.get(int(expt_exit), 'UNKNOWN')}), "
                        f"got {actual_exit} ({STATUS.get(actual_exit, 'UNKNOWN')})"
                    )

                errors.extend(chks.eval_asserts(expt.get("assert", {}), self.root, ipc.events))

            else:
                write_text(
                    log_path,
                    f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] "
                    "[HARNESS] process execution disabled; HTTP/server checks only.\n"
                )

            for check in case.get("server_checks", []):
                passed, message = http_check(check, self.root, case_dir, app_data)

                if not passed: errors.append(f"server: {message}")

            for cleanup in case.get("cleanup", []):
                run_command(cleanup, self.root, case_dir, app_data, check=True)

        except Exception as exc:
            errors.append(f"harness error: {type(exc).__name__}: {exc}")

        finally:

            if process is not None and process.poll() is None:
                process.kill()
                process.wait()

            remove_tree(case_dir)

        elapsed = time.perf_counter() - start
        actual_exit = process.returncode if process is not None else None

        return Result(
            name=name,
            passed=not errors,
            elapsed=elapsed,
            actual_exit=actual_exit,
            expected_exit=int(expected_exit) if expected_exit is not None else None,
            exit_meaning=STATUS.get(actual_exit, "UNKNOWN"),
            errors=errors,
        )

    def run(self):
        suite = self.config.get("test_name", self.config.get("name", "Test Suite"))

        self.log.info("Initializing %s", suite)

        try:
            self.run_prereqs()
            cases = self.config.get("cases", [])

            if not cases: raise ValueError("No test cases found")

            for i, case in enumerate(cases, start=1):
                
                if str(case.get("status", "")).lower() in ("wip", "skip", "skipped"):
                    self.log.warning(f"Skipping case [{i:03d}/{len(cases):03d}] {case['name']}")
                    continue

                self.log.info(f"Running case [{i:03d}/{len(cases):03d}] {case['name']}")
                result = self.run_case(case)
                self.results.append(result)

                if result.passed:
                    print(
                        " " + ok("PASS") + f"  {result.elapsed:.3f}s"
                        f"  exit={result.actual_exit} {result.exit_meaning}"
                    )

                else:
                    print(" " + fail("FAIL") + f"  {result.elapsed:.3f}s")

                    for error in result.errors: print("       " + fail("↳ " + error))

                if self.verbose:
                    print("       " + dim("log: " + os.path.join(self.res_dir, f"{case['name']}.log")))
        
        finally: self.stop_prereqs()

        return self._report(suite)

    def _report(self, suite_name):
        passed = sum(1 for r in self.results if r.passed)
        failed = len(self.results) - passed
        total_time = sum(r.elapsed for r in self.results)

        print(dim("─" * 72))
        print(
            f"Tests: {len(self.results)}   " + ok(f"Passed: {passed}") + "   "
            + (fail(f"Failed: {failed}") if failed else f"Failed: {failed}")
            + f"   Time: {total_time:.3f}s"
        )

        summary_path = os.path.join(self.res_dir, "summary.json")
        os.makedirs(self.res_dir, exist_ok=True)
        
        write_text(summary_path, json.dumps({
            "suite": suite_name,
            "passed": passed,
            "failed": failed,
            "total": len(self.results),
            "time_seconds": round(total_time, 6),
            "tests": [
                {
                    "name": r.name,
                    "passed": r.passed,
                    "elapsed_seconds": round(r.elapsed, 6),
                    "actual_exit_code": r.actual_exit,
                    "actual_exit_meaning": r.exit_meaning,
                    "expected_exit_code": r.expected_exit,
                    "errors": r.errors,
                }
                for r in self.results
            ],
        }, indent=2))

        print("Result: " + (ok("PASS") if failed == 0 else fail("FAIL")) + f"  {dim(summary_path)}")
        print()

        return 0 if failed == 0 else 1

    def __init__(self, config: dict, log: logging.Logger):
        self.config = config
        self.log = log

        # Commands for all the cases and prereqs will be executed wrt cwd.
        self.root = os.path.realpath(os.getcwd())

        self.results = []
        self.ser_proc = None # Need to make a list to accomodate multiple persistent processes.
