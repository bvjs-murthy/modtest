# Test Suite Configuration
ModTest uses JSON configuration files to define test suites, prerequisites, test cases, mock IPC 
responses, and expected outcomes.

A configuration file describes **what to execute, how to interact with the application, and how to 
verify its behaviour**. The testing logic itself remains external to the application.

---

## Configuration Structure
A test suite is represented by a JSON object with the following structure:

```json
{
    "suite": "Example Test Suite",
    "timeout": 20,

    "application": {
        "command": ["python3", "app.py"]
    },

    "prereqs": [],

    "cases": [
        {
            "name": "Example Test Case",
            "timeout": 10,
            "env": {},
            "input": {
                "responses": {}
            },
            "expected": {},
            "server_checks": [],
            "setup": [],
            "cleanup": []
        }
    ]
}
```

The configuration consists of two levels:

- **Suite-level configuration:** Defines properties shared across the test suite, such as the 
application command, default timeout, and prerequisites.
- **Case-level configuration:** Defines the execution and verification details of an individual test 
case.

A case can override certain suite-level properties where supported.

The top-level configuration must be a JSON object. A JSON array containing exactly one suite object
is also accepted.

## Suite-Level Properties

| Property | Type | Default | Description |
|---|---|---|---|
| `suite` or `name` | String | `name` or `"Test Suite"` | Name of the test suite. |
| `timeout` | Number | `20` | Default execution timeout, in seconds, for test cases. |
| `application` | Object | — | Default application definition used by test cases. |
| `prereqs` | Array | `[]` | Prerequisite commands and persistent processes. |
| `cases` | Array | `[]` | Test cases belonging to the suite. |

A suite must contain at least one test case to execute successfully.

### Application
The `application` object defines the default command used to launch the application under test.

| Property | Type | Description |
|---|---|---|
| `command` | String or Array | Command used to launch the application. |

The command can be specified either as a string or as an array of arguments.

**Example:**

```json
"application": {
    "command": "python3 app.py"
}
```

Equivalent array representation:

```json
"application": {
    "command": ["python3", "app.py"]
}
```

The array representation is useful when arguments contain spaces or need to be passed without
shell-style parsing.

## Prerequisites
Prerequisites define commands or processes that must be executed before the test cases begin. They
are configured using the `prereqs` array.

Each prerequisite supports the following properties:

| Property | Type | Default | Description |
|---|---|---|---|
| `name` | String | `"unknown prerequisite"` | Descriptive name of the prerequisite. |
| `cmd` | String or Array | — | Command to execute. |
| `env` | Object | `{}` | Environment variables supplied to the command. |
| `persistent` | Boolean | `false` | Whether the command should remain running during the test suite. |
| `ready` | Object | — | Readiness condition for a persistent process. |
| `wait` | Number | — | Additional delay, in seconds, after processing the prerequisite. |

### One-shot prerequisites
By default, prerequisite commands are executed as ordinary subprocesses. ModTest waits for their 
completion before proceeding.

A non-zero exit code causes the prerequisite execution to fail.

```json
{
    "name": "Initialize database",
    "cmd": ["python3", "scripts/init_db.py"],
    "env": {
        "DB_ENV": "test"
    }
}
```

### Persistent prerequisites
A prerequisite can be marked as persistent when it represents a process that must remain alive
throughout testing.

```json
{
    "name": "Start test server",
    "cmd": ["python3", "server.py"],
    "persistent": true
}
```

ModTest starts the process before executing the test cases and terminates it after the suite finishes.

**Current limitation:** The implementation supports one persistent prerequisite process at a time.

### Readiness condition
A persistent prerequisite can specify a readiness condition to ensure that a service is available
before testing proceeds.

Currently, the supported readiness type is `port`.

| Property | Type | Default | Description |
|---|---|---|---|
| `type` | String | — | Readiness condition type. Currently supports `"port"`. |
| `host` | String | `"127.0.0.1"` | Host address to check. |
| `port` | Integer | — | Port to check for availability. |
| `timeout` | Number | `10` | Maximum time to wait, in seconds. |

**Example:**

```json
{
    "name": "Start API server",
    "cmd": ["python3", "server.py"],
    "persistent": true,
    "ready": {
        "type": "port",
        "host": "127.0.0.1",
        "port": 8080,
        "timeout": 10
    }
}
```

ModTest repeatedly attempts to establish a connection to the specified host and port until the
connection succeeds or the timeout expires.

---

## Test Cases
Individual test cases are defined inside the suite's `cases` array. Each case represents one execution 
and verification cycle.

| Property | Type | Default | Description |
|---|---|---|---|
| `name` | String | — | Name of the test case. |
| `status` | String | — | Controls whether the case is skipped. |
| `timeout` | Number | Suite-level timeout or `20` | Maximum application execution time, in seconds. |
| `process` | Boolean | `true` | Whether to launch the application process. |
| `application` | Object | Suite-level application | Application definition for this case. |
| `command` | String or Array | Application command | Overrides the application command for this case. |
| `env` | Object | `{}` | Environment variables supplied to the application. |
| `setup` | Array | `[]` | Commands executed before the application starts. |
| `input` | Object | `{}` | Input configuration, including mock IPC responses. |
| `expected` | Object | `{}` | Expected exit code and assertions. |
| `server_checks` | Array | `[]` | HTTP checks performed during the case. |
| `cleanup` | Array | `[]` | Commands executed after the case's checks. |

### Case status
The `status` property can be used to skip cases that are not ready to execute. The following values are 
treated as skipped (case-insensitive):

- `wip`
- `skip`
- `skipped`

For example:

```json
{
    "name": "Feature under development",
    "status": "wip"
}
```

Cases without one of these statuses are executed normally.

### Application and command overrides
A case can override the suite-level application definition or command.

```json
{
    "name": "Run alternative application command",
    "command": ["python3", "app.py", "--test-mode"],
    "expected": {
        "exit_code": 0
    }
}
```

The case-level `command` takes precedence over the command inside its selected application definition.

The case-level `application` takes precedence over the suite-level `application`.

### Process execution
By default, every test case launches an application process. Setting `process` to `false` disables 
application execution.

```json
{
    "name": "API availability check",
    "process": false,
    "server_checks": [
        {
            "url": "http://127.0.0.1:8080/health",
            "expect": {
                "status": 200
            }
        }
    ]
}
```

This is useful for test cases that only need to verify an already-running service through HTTP checks.

### Environment variables
The `env` property defines environment variables passed to the application.

```json
"env": {
    "APP_ENV": "test",
    "LOG_LEVEL": "DEBUG"
}
```

These variables are added to the existing environment inherited by the subprocess.

---

## IPC Mock Responses
ModTest uses the MDCS IPC Stream Protocol by default to communicate with the application under test.

Mock responses are configured through:

```json
"input": {
    "responses": {}
}
```

The `responses` object maps IPC action names to predefined responses.

```json
"input": {
    "responses": {
        "GET_PROFILE": {
            "status": "OK",
            "status_code": 0,
            "headers": {
                "Content-Type": "application/json"
            },
            "payload": {
                "username": "test_user",
                "role": "user"
            }
        }
    }
}
```

When the application sends a request with the configured action, ModTest uses the corresponding
response to reply.

### Response formats
A response can be specified as either a string or an object.

**Simple response:**

```json
"responses": {
    "PING": "PONG"
}
```

This sends the string as the response payload with the default status `OK` and status code `0`.

**Structured response:**

```json
"responses": {
    "GET_DATA": {
        "status": "OK",
        "status_code": 0,
        "headers": {
            "Content-Type": "application/json"
        },
        "payload": {
            "value": 42
        }
    }
}
```

| Property | Type | Default | Description |
|---|---|---|---|
| `status` | String | `"OK"` | Response status. |
| `status_code` | Integer | `0` | Response status code. |
| `headers` | Object | `{}` | Response headers. |
| `payload` | Any | `""` | Response payload. |

Payload handling:
- Objects and arrays are serialized into JSON.
- `null` produces an empty payload.
- Other values are converted to strings and encoded as UTF-8.

### Multiple responses for an action
An action can be assigned an array of responses. Each occurrence of that action consumes the next 
response in the array.

```json
"responses": {
    "GET_STATUS": [
        {
            "payload": "INITIALIZING"
        },
        {
            "payload": "READY"
        }
    ]
}
```

This allows different responses to be supplied when the application sends the same action multiple
times.

**Note:** Response lookup currently uses the action name as its key. The service name is not part of
the response mapping.

## Expected Outcomes and Assertions
The `expected` object defines the outcomes expected from a test case.

| Property | Type | Default | Description |
|---|---|---|---|
| `exit_code` | Integer | — | Expected application exit code. |
| `assert` | Object | `{}` | Assertions evaluated against observed application behaviour. |

### Expected exit code

```json
"expected": {
    "exit_code": 0
}
```

The actual process exit code is compared against the configured value.

If `exit_code` is omitted, ModTest does not perform an exit-code comparison.

### Assertions
Assertions are configured through the `assert` object.

Currently, ModTest supports:
- File assertions
- IPC assertions

```json
"expected": {
    "exit_code": 0,
    "assert": {
        "files": [],
        "ipc": []
    }
}
```

### File assertions
File assertions verify the existence and JSON contents of files generated by the application.

Each assertion supports:

| Property | Type | Description |
|---|---|---|
| `path` | String | Path of the file to inspect. |
| `exists` | Boolean | Expected file existence. |
| `json` | Object or Array | Expected JSON structure and values. |
| `json_path` | Object | Expected values at specified JSON paths. |

**File existence:**

```json
{
    "path": "data/config.json",
    "exists": true
}
```

Setting `exists` to `false` verifies that the file does not exist.

**JSON content:**

```json
{
    "path": "data/config.json",
    "json": {
        "username": "test_user",
        "settings": {
            "theme": "dark"
        }
    }
}
```

For JSON object assertions, ModTest checks that the expected keys exist and their values match. 
Additional keys in the actual JSON object are permitted.

**JSON path assertions:**

```json
{
    "path": "data/config.json",
    "json_path": {
        "$.username": "test_user",
        "$.settings.theme": "dark"
    }
}
```

The supported path syntax uses dot-separated object keys. The root can be represented using `$`, or
the expression can begin with `$.`.

This is a simple JSON object traversal mechanism, not a full JSONPath implementation.

### IPC assertions
IPC assertions verify the requests sent by the application.

Each assertion supports:

| Property | Type | Description |
|---|---|---|
| `service` | String | Service name to match. |
| `action` | String | Action name to match. |
| `count` | Integer | Expected number of matching requests. |
| `payload_contains` | String or Array | Text that must appear in at least one matching request payload. |

**Example:**

```json
"ipc": [
    {
        "service": "USER",
        "action": "GET_PROFILE",
        "count": 1,
        "payload_contains": "user_id"
    }
]
```

The `service` and `action` properties are optional filters. If omitted, they do not restrict
matching by that field.

`payload_contains` accepts either a single string or an array of strings. Every specified string must 
appear in at least one of the matching request payloads.

## HTTP Server Checks
HTTP checks allow ModTest to send requests to services and verify their responses.

They are configured through the `server_checks` array of a test case.

Each check supports:

| Property | Type | Default | Description |
|---|---|---|---|
| `method` | String | `"GET"` | HTTP request method. |
| `url` | String | — | Target URL. |
| `headers` | Object | `{}` | Request headers. |
| `body` | Any | — | JSON request body. |
| `raw_body` | String | — | Raw request body. Takes precedence over `body`. |
| `timeout` | Number | `5` | Request timeout, in seconds. |
| `expect` | Object | `{}` | Expected response properties. |

### Request example

```json
{
    "method": "POST",
    "url": "http://127.0.0.1:8080/api/login",
    "headers": {
        "Authorization": "Bearer test-token"
    },
    "body": {
        "username": "test_user",
        "password": "test_password"
    },
    "timeout": 5,
    "expect": {
        "status": 200
    }
}
```

When `body` is provided, it is serialized as JSON. If no `Content-Type` header is explicitly supplied, 
ModTest adds `application/json`.

Alternatively, `raw_body` can be used to send a string without JSON serialization.

### Expected response
The `expect` object supports:

| Property | Type | Description |
|---|---|---|
| `status` | Integer | Expected HTTP status code. |
| `contains` | String | Text that must appear in the response body. |
| `json` | Object or Array | Expected JSON structure and values. |

**Example:**

```json
{
    "method": "GET",
    "url": "http://127.0.0.1:8080/api/profile",
    "expect": {
        "status": 200,
        "contains": "test_user",
        "json": {
            "username": "test_user",
            "active": true
        }
    }
}
```

JSON response assertions use the same recursive comparison behaviour as file JSON assertions:
expected object keys and values must match, but additional actual keys are permitted.

**Current limitation:** The HTTP implementation supports `http://` URLs only. HTTPS is not currently 
supported.

## Setup and Cleanup Commands
Each test case can define commands to prepare its environment and perform cleanup.

Both `setup` and `cleanup` accept arrays of command specifications.

A command specification supports:

| Property | Type | Description |
|---|---|---|
| `cmd` | String or Array | Command to execute. |
| `env` | Object | Additional environment variables for the command. |

### Setup
Setup commands execute before the application process is launched.

```json
"setup": [
    {
        "cmd": ["python3", "scripts/reset_state.py"]
    },
    {
        "cmd": "mkdir -p data"
    }
]
```

### Cleanup
Cleanup commands execute after the application's execution and server checks.

```json
"cleanup": [
    {
        "cmd": ["python3", "scripts/cleanup.py"]
    }
]
```

A command that exits with a non-zero status causes an error during test execution.

## Complete Configuration Example
The following example combines the main configuration features into a single test suite.

```json
{
    "suite": "User Service Tests",
    "timeout": 20,

    "application": {
        "command": ["python3", "app.py"]
    },

    "prereqs": [
        {
            "name": "Start test API",
            "cmd": ["python3", "server.py"],
            "persistent": true,
            "ready": {
                "type": "port",
                "host": "127.0.0.1",
                "port": 8080,
                "timeout": 10
            }
        }
    ],

    "cases": [
        {
            "name": "Fetch user profile",

            "timeout": 10,

            "env": {
                "APP_ENV": "test"
            },

            "setup": [
                {
                    "cmd": ["python3", "scripts/reset_state.py"]
                }
            ],

            "input": {
                "responses": {
                    "GET_PROFILE": {
                        "status": "OK",
                        "status_code": 0,
                        "payload": {
                            "username": "test_user",
                            "role": "user"
                        }
                    }
                }
            },

            "expected": {
                "exit_code": 0,

                "assert": {
                    "files": [
                        {
                            "path": "data/profile.json",
                            "exists": true,
                            "json": {
                                "username": "test_user"
                            }
                        }
                    ],

                    "ipc": [
                        {
                            "service": "USER",
                            "action": "GET_PROFILE",
                            "count": 1
                        }
                    ]
                }
            },

            "server_checks": [
                {
                    "method": "GET",
                    "url": "http://127.0.0.1:8080/health",
                    "expect": {
                        "status": 200
                    }
                }
            ],

            "cleanup": [
                {
                    "cmd": ["python3", "scripts/cleanup.py"]
                }
            ]
        }
    ]
}
```

## Execution and Path Resolution
ModTest executes prerequisite commands, setup commands, cleanup commands, and application processes 
relative to its current working directory.

File assertion paths are also resolved relative to the current working directory.

The JSON configuration file path, on the other hand, is supplied separately as a command-line argument.

For example:

```bash
python3 src/main.py tests/user-service.json
```

The paths inside the configuration are not automatically resolved relative to `tests/user-service.json`.

For additional information about application communication and message formats, refer to [IPC Messaging Protocol](ipc.md).

For the overall execution lifecycle and component responsibilities, refer to [Architecture](arch.md).

---
