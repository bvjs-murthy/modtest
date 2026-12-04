# ModTest

> A configurable test execution framework for automating application testing through process
> orchestration, IPC simulation and assertions.

---

## Overview

### Features
- JSON-based test suite configuration
- Automated application execution
- Environment and prerequisite management
- IPC request interception and response simulation
- File and process assertions
- HTTP endpoint testing
- Test result aggregation and reporting

## Architecture
Refer to [Architecture Overview](docs/arch.md).

## Getting Started
Refer to [Setup](docs/setup.md).

## Configuration
ModTest uses JSON configuration files to define test suites, prerequisites, test cases, mock
responses and expected results.

Refer to [Configuration Overview](docs/config.md)

## Project Status
Current development and maintenance status.

---

# ModTest

> A configurable system testing framework for automating application execution, simulating external
> interactions, and validating application behaviour.

---

## Overview
ModTest is a testing framework designed to execute and evaluate applications in a controlled
environment.

It allows developers to define test suites using JSON configuration files, specifying how an
application should be launched, what external interactions it should receive, and what outcomes are
expected.

Rather than embedding testing logic inside the application, ModTest operates externally. It launches
the application as a separate process, communicates with it through the MDCS Stream IPC protocol,
simulates responses from external services, and evaluates the application's observable behaviour.

This makes it possible to test application workflows without requiring the actual external
dependencies or modifying the application's implementation specifically for testing.

This actually uses IPC protocol of MDCS (Refer [IPC Protocol](/docs/ipc.md)). If you expect other
format, you need to change it accordingly in: `/src/ipc.py`

## Key Features
- **JSON-based test configuration:** Define test suites, prerequisites, test cases, mock responses
and expected outcomes declaratively.
- **Process orchestration:** Launch applications as subprocesses, configure their environments and 
enforce execution timeouts.
- **Prerequisite management:** Execute setup commands and start persistent processes required during
testing.
- **IPC simulation:** Intercept application requests over the MDCS Stream protocol and provide 
predefined responses.
- **File assertions:** Inspect application-generated files and validate their JSON contents.
- **IPC assertions:** Verify application communication by inspecting requests, matching service/action identifiers, counting events and checking payload contents.
- **HTTP checks:** Send HTTP requests to services and validate response status codes, contents and
JSON structures.
- **Result aggregation:** Collect test outcomes, execution durations and failure information into a
suite-level result.

## How It Works
ModTest follows an external test orchestration approach.

A developer provides a JSON test suite describing the application, its prerequisites and the test
cases to execute.

For each test case, ModTest:
1. Prepares the required environment and executes setup commands.
2. Launches the application as a subprocess, when process execution is enabled.
3. Intercepts application requests through the IPC interface.
4. Responds to requests using predefined mock responses.
5. Waits for application termination or execution timeout.
6. Evaluates the expected exit code and configured assertions.
7. Performs additional HTTP checks, if configured.
8. Executes cleanup commands and records the result.

The test runner manages the execution lifecycle, while the individual components handle communication,
validation and supporting operations.

Refer to `Execution FLow` in [arch.md](docs/arch.md) for the complete workflow.

## Architecture
ModTest is organized into independent components, each responsible for a specific part of the testing 
process.

| Component | Responsibility |
|---|---|
| Main | Entry point, command-line argument handling and configuration loading |
| Suite | Test suite orchestration, prerequisite management, test execution and result aggregation |
| IPC | Application communication, request parsing and mock response handling |
| Checks | Validation of application behaviour through assertions and HTTP checks |
| Network | Low-level HTTP request and response handling |
| Utilities | Logging, subprocess command execution, readiness checks and file operations |

Refer to `Design` in [arch.md](docs/arch.md) for component interactions and design details.

## Getting Started
ModTest requires Python 3 and a JSON test suite describing the application and its test cases.

Run the application using:

- Linux:
```bash
path/to/modtest path/to/test-suite.json
```

- Windows:
```bash
path/to/modtest.exe path/to/test-suite.json
```

Run the source using:

- Linux:
```bash
python3 path/to/main.py path/to/test-suite.json
```

- Windows:
```bash
python path/to/main.py path/to/test-suite.json
```

> The supplied JSON path is resolved relative to the current working directory.

*Use the help option (-h | --help) to view command-line usage*

## Configuration
ModTest uses JSON files to describe test suites.

A test suite consists of:
- Application configuration
- Prerequisites
- Individual test cases
- Mock IPC responses
- Expected outcomes and assertions
- HTTP server checks
- Setup and cleanup commands

The configuration is designed to separate test definitions from the implementation of the application
being tested.

Refer to the [config.md](docs/config.md) for the complete configuration reference.

## Documentation
- [Architecture Overview](docs/arch.md)
- [Folder Structure](docs/folder-structure.md)
- [Configuration Overview](docs/config.md)

## Project Status
Basic implementation is done and is under maintanence right now.

The core testing workflow and supporting components are implemented, with further work required on
process management, output handling, error handling and integration between components.

Refer to the project documentation and source code for the current implementation details.

## Future Improvements
- Support multiple persistent prerequisite processes.
- Improve subprocess output handling and logging separation.
- Strengthen configuration validation and error reporting.
- Improve test result reporting.
- Extend assertion capabilities and testing flexibility.
- Improve overall reliability and execution management.

---