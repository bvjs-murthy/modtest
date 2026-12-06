# Architecture

## Overview
ModTest follows an external test orchestration architecture. It executes applications as independent
subprocesses, simulates their external interactions, and validates their observable behaviour against
predefined expectations.

The framework separates test orchestration, application communication, validation and supporting
operations into distinct components.

A test suite is defined through a JSON configuration file. This configuration determines the
application to execute, the prerequisites required, the individual test cases, mock responses and
expected outcomes.

The architecture is organized around the following responsibilities:
- **Entry Point:** Accepts execution arguments and loads the test configuration.
- **Orchestration:** Manages the test suite lifecycle and coordinates individual test cases.
- **Communication:** Handles application communication through the MDCS Stream* IPC protocol.
- **Validation:** Evaluates application behaviour against configured expectations.
- **Networking:** Provides low-level HTTP communication for server checks.
- **Utilities:** Provides common functionality used across the framework.

## Architecture Overview
```mermaid
flowchart TD
    A["main.py<br/>Entry Point"] --> B["suite.py<br/>Suite Orchestrator"]

    B --> C["Prerequisite Management"]
    B --> D["Application Process"]
    B --> E["chks.py<br/>Validation"]

    D <-->|"stdin / stdout"| F["ipc.py<br/>IPC Handler"]
    F --> G["IPC Events"]
    G --> E

    E --> H["net.py<br/>HTTP Communication"]
    E --> I["utils.py<br/>File Utilities"]

    B --> J["utils.py<br/>Process Utilities"]

    E --> K["Test Results"]
    B --> K
```

## Design
The source code is organized into six Python modules under `src/`. Each module has a distinct
responsibility.

| Component | Responsibility |
|---|---|
| Main | Entry point, command-line argument handling and configuration loading |
| Suite | Test suite orchestration, prerequisite management, test execution and result aggregation |
| IPC | Application communication, request parsing and mock response handling |
| Checks | Validation of application behaviour through assertions and HTTP checks |
| Network | Low-level HTTP request and response handling |
| Utilities | Logging, subprocess command execution, readiness checks and file operations |

## Execution Flow
ModTest follows an external test orchestration approach.

A developer provides a JSON test suite describing the application, its prerequisites and the test
cases to execute.

For each test case, ModTest:
1. Prepares the required environment and executes setup commands or prereqiuisites.
2. Launches the application as a subprocess, when process execution is enabled.
3. Intercepts application requests through the IPC interface.
4. Responds to requests using predefined mock responses.
5. Waits for application termination or execution timeout.
6. Evaluates the expected exit code and configured assertions.
7. Performs additional HTTP checks, if configured.
8. Executes cleanup commands and records the result.

Cases marked `wip`, `skip` or `skipped` are excluded from execution and result aggregation.

The intended suite exit status is:

| Exit Code | Meaning |
|---|---|
| `0` | All executed test cases passed |
| `1` | One or more test cases failed |
| `2` | Suite initialization or configuration error |

## Design Considerations

### External Test Orchestration
ModTest operates independently of the application being tested. The application is launched as a
subprocess, and the framework interacts with it through operating system process streams and
external services.

This approach avoids embedding test-specific behaviour into the application itself.

### Configuration-Driven Testing
Test definitions are maintained separately from the testing framework's implementation. JSON
configuration determines the execution environment, application inputs, mock responses and expected
outcomes.

This allows developers to create additional test cases without modifying the runner's source code,
provided the required capabilities are already supported.

### Protocol-Based Communication
Application communication is handled through the MDCS Stream* IPC protocol. If this is intended to
be changed, you should modify `src/ipc.py`.

The IPC component is responsible for interpreting messages and constructing responses, while the
suite runner remains responsible for process orchestration.

This separation keeps protocol handling independent of the overall test lifecycle.

## Current Implementation Constraints
- The suite runner currently maintains a single persistent prerequisite process.
- Persistent prerequisite output draining is unfinished.
- The IPC response lookup uses the action identifier rather than a service/action combination.
- HTTP communication currently supports only plain HTTP.
- File and HTTP assertion path handling has implementation inconsistencies that need correction.
- The result aggregation and reporting code contains attribute and output-call inconsistencies.

---
