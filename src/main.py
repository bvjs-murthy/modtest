import json, os, sys
import utils
from suite import Suite

# Loads the provided JSON test suite and performs the provided cases, prerequisites and all. For
# all the formats this application expects, go through the documentation.

# Takes JSON path of test suite as command line argument.
# 
# Writes all kinds of output to stdout instead of creating a file automatically; which was the
# case previously. Writes logs to stderr. Raises exit code 0 in case of successful execution (
# without errors).

USAGE = """Run MDCS module as a black-box integration/system test suite.

usage: runner.py [-h] json_path

positional args:
    json_path      path to the test-suite JSON file

options:
    -h, --help     show this help message and exit
"""

def pargs(argv: list) -> str:

    # For now, only the json_path is expected as positional argument. the option: 'h' is answered
    # immediately.

    json_path, onlypos = None, False

    for arg in argv:
        # For every arg, check if it is an option. If it is not any expected option, it is
        # considered to be the json_path.
        
        if not onlypos and arg == "--": onlypos = True

        elif not onlypos and arg in ("-h", "--help"):
            sys.stdout.write(USAGE)
            raise SystemExit(0)

        elif not onlypos and arg.startswith("-") and arg != "-":
            raise ValueError(f"Unrecognized argument: {arg}")
        
        elif json_path is None: json_path = arg

        else: raise ValueError(f"Unexpected extra argument: {arg}")
        
    if json_path is None:
        raise ValueError("The following arguments are required: json_path")
    
    return json_path

def getconfig(path: str) -> dict:
    data = json.loads(utils.read_text(path))

    if isinstance(data, list):

        if len(data) != 1:
            raise ValueError("Top-level JSON array must contain exactly one suite")
        
        data = data[0]

    if not isinstance(data, dict):
        raise ValueError("Test configuration root must be a JSON object")
    
    return data

def main():
    log = utils.loginit()

    try: json_path = pargs(sys.argv[1:])

    except ValueError as exc:
        log.critical(exc)
        return 2

    path = os.path.realpath(json_path)

    if not os.path.exists(path):
        log.critical(f"Test file not found: {path}")
        return 2

    try: return Suite(config=getconfig(path), log=log).run()

    except Exception as e:
        log.critical("Failed to run test suite: %s", e)
        return 2

if __name__ == "__main__": raise SystemExit(main())
