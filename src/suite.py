import os, subprocess, time, logging, sys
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

    def __init__(self, name: str, pas: bool, elaps: float, actexit, exptexit, exitmean: str, errs: list):
        self.name = name
        self.passed = pas
        self.elapsed = elaps
        self.actexit = actexit
        self.exptexit = exptexit
        self.exitmean = exitmean
        self.errors = errs if errs is not None else []

class Suite:

    def run_prereqs(self):

        for pre in self.config.get("prereqs", []):
            self.log.info("Running prerequisite: %s", {pre.get('name', 'unknown prerequisite')})

            if pre.get("cmd"):

                if pre.get("persistent"):
                    cmd = utils.getcmd(pre["cmd"])

                    env = os.environ.copy()
                    env.update({ str(k): str(v) for k, v in pre.get("env", {}).items() })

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
        # This needs to be modified to accomodate multiple server/persistent processes.

        if self.ser_proc is not None and self.ser_proc.poll() is None:
            self.ser_proc.terminate()

            try: self.ser_proc.wait(timeout=3)
            except subprocess.TimeoutExpired: self.ser_proc.kill()

        if self.ser_log_han is not None:
            self.ser_log_han.close()
            self.ser_log_han = None

    def run_case(self, case: dict) -> Result:
        start = time.perf_counter()

        name = case["name"]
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

            else: self.log.info("Process execution disabled; HTTP/server checks only.")

            for check in case.get("server_checks", []):
                passed, msg = chks.http_check(check, self.root)

                if not passed: errors.append(f"server: {msg}")

            for cleanup in case.get("cleanup", []): utils.run_cmd(cleanup, self.root, check=True)

        except Exception as exc:
            errors.append(f"harness error: {type(exc).__name__}: {exc}")

        finally:

            if process is not None and process.poll() is None:
                process.kill()
                process.wait()

        elapsed = time.perf_counter() - start
        actual_exit = process.returncode if process is not None else None

        return Result(
            name=name,
            pas=not errors,
            elaps=elapsed,
            actexit=actual_exit,
            exptexit=int(expt_exit) if expt_exit is not None else None,
            exitmean=STATUS.get(actual_exit, "UNKNOWN"),
            errs=errors,
        )

    def run(self) -> int:
        """
        Performs prerequisites, sets up the environment for the test, runs the cases and reports
        errors to stderr, returns exit status.
        """

        suite = self.config.get("suite", self.config.get("name", "Test Suite"))
        self.log.info("Initializing %s...", suite)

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
                    self.log.info(
                        f" PASS {result.elapsed:.3f}s exit={result.actual_exit} {result.exit_meaning}"
                    )

                else:
                    self.log.info(f" FAIL {result.elapsed:.3f}s")

                    for error in result.errors: self.log.error(f"\t- {error}")
        
        finally: self.stop_prereqs()

        return self._report()

    def _report(self) -> int:
        passed = sum(1 for r in self.results if r.passed)
        failed = len(self.results) - passed
        total = len(self.results)
        time_s = round(sum(r.elapsed for r in self.results), 6)
        
        # report = {
        #     "suite": suite_name,
        #     "passed": passed,
        #     "failed": failed,
        #     "total": len(self.results),
        #     "time_s": round(sum(r.elapsed for r in self.results), 6),
        #     "tests": [
        #         {
        #             "name": r.name,
        #             "passed": r.passed,
        #             "elapsed_seconds": round(r.elapsed, 6),
        #             "actual_exit_code": r.actual_exit,
        #             "actual_exit_meaning": r.exit_meaning,
        #             "expected_exit_code": r.expected_exit,
        #             "errors": r.errors,
        #         } for r in self.results
        #     ],
        # }

        out = sys.stdout

        sys.stdout(f"\nTests: {total}\tPassed: {passed}\tFailed: {failed}\n")
        out.write(f"Duration: {time_s:.6f}s\n")

        out.flush()

        return 0 if failed == 0 else 1

    def __init__(self, config: dict, log: logging.Logger):
        self.config = config
        self.log = log

        # Commands for all the cases and prereqs will be executed wrt cwd.
        self.root = os.path.realpath(os.getcwd())

        self.results = []

        # For current version, it is expected that there will be a single server process (or the
        # process that need to be alive throughout the testing). This needs to be changed later
        # to accomodate multiple server processes. (Just make it a list dude...)
        self.ser_proc = None
