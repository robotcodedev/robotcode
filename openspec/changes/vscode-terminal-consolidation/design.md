# Design: vscode-terminal-consolidation

## Context

See proposal.md for why.

- **The terminal environment** (D1) is already moved: `terminalEnvironment.ts` holds what `index.ts` and `terminalPython.ts` did, in the same order.
- **Run terminals.** `RunTerminals.create` (`runTerminals.ts`) creates a terminal whose process is the interpreter with `-I run_terminal.py`. It passes the address and key of its socket in the terminal's environment and shows the terminal without taking the focus (`show(true)`). The script connects back and takes runs until the terminal closes. `RunTerminals` gets the script's path in its constructor, from `DebugManager`, and so do the tests in `vscode-client/test/runTerminals.test.ts`.
- **REPL terminal.** `LanguageToolsManager.startTerminalRepl` creates a terminal whose process is the interpreter with `-I run_terminal.py --wait-on-error <interpreter> … robotcode repl`. It passes the folder's `robotcode.robot.env` as the environment and shows the terminal with the focus (`show()`). It builds the script's path itself.
- **Common options.** Both set the interpreter as `shellPath`, the folder as `cwd`, the icon `robotcode-robot`, `hideFromUser` and `isTransient`. Both explain the hidden start in a comment, the run terminal by pointing to the REPL's.

## Goals / Non-Goals

**Goals:**
- The rule for creating RobotCode's own terminals is written once.
- The path of `run_terminal.py` is built once.

**Non-Goals:**
- Running the REPL through `RunTerminals`.
- Changing `run_terminal.py`, the terminals' names, environments or focus.
- The terminal link provider for `Log:` and `Report:` lines in `index.ts`: it doesn't create terminals and needs the language client manager.

## Decisions

### D1: The terminal environment lives in `terminalEnvironment.ts` (done)

`TerminalEnvironment` takes the extension context and owns `context.environmentVariableCollection`. It clears it, appends `bundled/scripts` to `PATH`, and sets `ROBOTCODE_DISABLE_ANSI_LINKS`, `ROBOTCODE_BUNDLED_ROBOTCODE_MAIN` and `ROBOTCODE_CACHE_DIR`. Then it keeps `ROBOTCODE_PYTHON` current, as `vscode-terminal-python` D2 to D4 describe. Because the clear and the writes are in one constructor, their order is visible.

### D2: One function creates the terminal for `run_terminal.py`

`runTerminals.ts` exports a function that creates RobotCode's own terminal and shows it:
- **Inputs:** name, workspace folder, interpreter, the script's arguments, environment and whether the focus stays where it is.
- **What it sets:**
  - the interpreter as `shellPath`;
  - `-I`, the script and the arguments as `shellArgs`;
  - the folder as `cwd`;
  - the environment;
  - the icon `robotcode-robot`, `hideFromUser` and `isTransient`.
- **Showing:** it calls `show(preserveFocus)` right after creating the terminal.
- **Comment:** it carries the two existing comments. The terminal is created hidden and shown at once, so that the Python extensions type no activation into it. `-I` isolates the script from `PYTHONPATH`, the user's site packages and the working directory.

`RunTerminals.create` calls it with the socket's variables and `preserveFocus: true`. `startTerminalRepl` calls it with `--wait-on-error` and the REPL's command line, `robotcode.robot.env` and `preserveFocus: false`.

Alternatives:
- A method of `RunTerminals`. Rejected: the REPL would need the `RunTerminals` instance of `DebugManager` only to create a terminal.
- Running the REPL as a run of `RunTerminals`. Rejected: a run terminal stays open for the next run and waits for its script's connection, while the REPL's terminal ends with the REPL (`vscode-terminal-repl`, "The REPL terminal ends with the REPL").

### D3: `PythonManager` gives the script's path

`PythonManager` gets a getter for the path of `bundled/tool/utils/run_terminal.py`, next to `robotCodeMain` and `checkRobotVersionMain`. `DebugManager` passes it to the `RunTerminals` constructor, and `startTerminalRepl` passes it to the function of D2. `RunTerminals` keeps the path as a constructor argument, so the tests stay as they are.

## Risks / Trade-offs

- [A parameter for the focus is easy to get wrong, and the REPL would no longer take the focus] → The harness check of the REPL confirms that its terminal has the focus after the start.
