# Proposal: vscode-terminal-consolidation

## Why

The VS Code extension handles terminals in places that do the same thing twice or depend on each other without showing it:

- **The environment of VS Code's terminals.** It was set in two files. `index.ts` cleared the extension's environment variable collection and set `PATH` and three variables. `terminalPython.ts` (from `vscode-terminal-python`) wrote `ROBOTCODE_PYTHON` into the same collection. The clear in `index.ts` had to run before `terminalPython.ts` started, which neither file showed.
- **RobotCode's own terminals.** The terminals for runs and debug sessions (`runTerminals.ts`) and the REPL terminal (`languageToolsManager.ts`) both start `bundled/tool/utils/run_terminal.py`. Each builds the script's path itself (`debugmanager.ts` and `languageToolsManager.ts`), and each creates the terminal with the same options. Both rely on one rule: the terminal is created hidden and shown at once, so that the Python extensions type no activation into it. That rule is written down twice, and a change to one terminal can miss the other.

## What Changes

- **Terminal environment in one place (already done).** `terminalPython.ts` became `terminalEnvironment.ts`. It owns the whole collection: `bundled/scripts` on the `PATH`, `ROBOTCODE_DISABLE_ANSI_LINKS`, `ROBOTCODE_BUNDLED_ROBOTCODE_MAIN`, `ROBOTCODE_CACHE_DIR` and `ROBOTCODE_PYTHON`. `index.ts` only creates it.
- **One function creates RobotCode's own terminals.** A function in `runTerminals.ts` creates the terminal that runs `run_terminal.py`: hidden, shown at once, with RobotCode's icon, transient, with the interpreter as its process and the folder as working directory. `RunTerminals` and the REPL use it. What they do with the terminal stays apart: run terminals take several runs over a socket, the REPL runs once with `--wait-on-error`.
- **The script's path from one place.** `PythonManager` gives the path of `run_terminal.py`, as it gives `robotCodeMain`. `DebugManager` and the REPL use it.
- No behavior changes: the terminals, their environment and what users see stay the same.

## Capabilities

### New Capabilities

<!-- none -->

### Modified Capabilities

<!-- none: no behavior changes, the change sets skip_specs -->

## Impact

- `vscode-client/extension/terminalEnvironment.ts` (renamed from `terminalPython.ts`), `index.ts`.
- `vscode-client/extension/runTerminals.ts`, `languageToolsManager.ts`, `debugmanager.ts`, `pythonmanger.ts`.
- The tests in `vscode-client/test/runTerminals.test.ts` keep working unchanged; `RunTerminals` keeps its constructor.
