# Proposal: vscode-terminal-python

## Why

The VS Code extension adds `bundled/scripts` to the `PATH` of its terminals, so that `robotcode` works there without being installed. The scripts don't know which Python to start, so they guess a command name by the operating system: `python3` in `sh`, `fish` and PowerShell on Linux and macOS, `python` in `cmd` and PowerShell on Windows. No name exists everywhere:
- Linux and macOS often have no `python` outside a virtual environment.
- On Windows, `python3` exists only with the Store Python or in environments made by `virtualenv`. Otherwise it reaches the Store shortcut, which prints "Python was not found".

Getting the operating system wrong already broke the command in Windows PowerShell 5.1 (#708, fixed in f7f8e4a99).

Even when the guess finds a Python, it is the one active in the terminal, not the one RobotCode uses for the folder. In a terminal without an activated environment, `robotcode` runs with the system Python, where Robot Framework and the project's libraries are usually missing. Agents such as GitHub Copilot Chat run their commands in such terminals. So `robotcode` in the terminal can analyze, discover and run with another environment than the editor.

## What Changes

- The extension sets the variable `ROBOTCODE_PYTHON` in its terminals to the interpreter that RobotCode uses for the terminal's workspace folder: the setting `robotcode.python`, or what the Python Environments extension or the Python extension reports, as for the language server, discovery and runs.
- Each workspace folder gets its own value. A terminal that starts outside every workspace folder gets the value of the folder that VS Code assigns it, the last active one, as it does for every extension's folder variables. Only in a window without a folder do terminals get the interpreter that the Python side reports without a folder.
- When the interpreter of a folder changes, new terminals get the new value. Open terminals keep theirs until they are restarted; VS Code marks them.
- The four scripts (`robotcode`, `robotcode.fish`, `robotcode.bat`, `robotcode.ps1`) start `$ROBOTCODE_PYTHON` and no longer check the operating system or guess a name. When the variable is missing, they say that RobotCode has no Python environment for the terminal, and they end with an error.
- The AI agents guide says that the bundled `robotcode` runs with the interpreter selected for the workspace folder, instead of the terminal's active one.
- Unchanged: a `robotcode` installed in the terminal's active environment still comes first on the `PATH` and runs instead of the bundled one. The scripts are used only by the VS Code extension; the PyCharm plugin doesn't use them.

## Capabilities

### New Capabilities

- `vscode-terminal-command`: the `robotcode` command that the VS Code extension adds to its terminals, and which Python it runs with.

### Modified Capabilities

<!-- none -->

## Impact

- `vscode-client/extension/index.ts`: the environment variable collection, per workspace folder, kept up to date on interpreter, setting and workspace folder changes.
- `bundled/scripts/robotcode`, `robotcode.fish`, `robotcode.bat`, `robotcode.ps1`.
- `docs/src/content/docs/guides/ai-agents/setting-up.md`.
- Users who activate another environment by hand in a terminal and rely on the bundled `robotcode` using it get the folder's interpreter instead.
