# Tasks: vscode-terminal-python

## 1. The variable in the extension

- [x] 1.1 Implement design D2 and D3 in `vscode-client/extension/index.ts`:
  - the global collection gets `ROBOTCODE_PYTHON` from `pythonManager.resolveEnvironment(undefined)`;
  - each workspace folder's collection from `getScoped({ workspaceFolder })` gets the value from `resolveEnvironment(folder)`;
  - the variable is deleted where the result has no executable or the problem `noInterpreter` or `interpreterMissing`;
  - a value is only replaced when it differs from the collection's current mutator.

  Verify that `npm run compile` and `npm run lint` pass.
- [x] 1.2 Implement design D4: set the values again on `pythonManager.onDidChangeEnvironment` (the event's folder, or all folders and the global collection), on configuration changes that affect `robotcode.python`, and on `workspace.onDidChangeWorkspaceFolders` (added folders get their value, removed folders' scoped collections are cleared). Verify that `npm run compile` and `npm run lint` pass.

## 2. The scripts

- [x] 2.1 Implement design D1 and D5 in `bundled/scripts/robotcode`, `robotcode.fish`, `robotcode.bat` and `robotcode.ps1`:
  - each starts `ROBOTCODE_PYTHON` with `ROBOTCODE_BUNDLED_ROBOTCODE_MAIN` and the arguments, without the operating system check;
  - when the variable is missing or empty, each prints the D5 message to stderr and ends with exit code 1.

  Verify on Linux with a small script in the scratchpad that prints `sys.executable` and its arguments as `ROBOTCODE_BUNDLED_ROBOTCODE_MAIN`, and `ROBOTCODE_PYTHON` set to a Python whose path contains a space (a symlink):
  - `sh`, `fish` and `pwsh` start that Python and pass an argument with a space unchanged;
  - with `ROBOTCODE_PYTHON` unset and set to an empty string, all three print the message and end with exit code 1.

## 3. Documentation

- [x] 3.1 In `docs/src/content/docs/guides/ai-agents/setting-up.md` (line 19), replace "That copy runs with the terminal's active Python interpreter, so Robot Framework and your project's libraries must be installed there." with a sentence that says that the copy runs with the Python environment selected for the workspace folder, which needs Robot Framework and the project's libraries. Verify with `npm run docs:build`.

## 4. Checks in VS Code

- [x] 4.1 In the VS Code harness on Linux (`npm run compile` first), open a folder whose interpreter is a `.venv` with Robot Framework, and run `robotcode discover info` in a new bash terminal without an activated environment. Verify the following:
  - the executable shown is the `.venv`'s Python;
  - after selecting another interpreter for the folder, a new terminal shows that one, and the open terminal still shows the old one. Note whether VS Code marks the open terminal for a relaunch.
- [x] 4.2 In the harness, open a multi-root workspace with two folders and two `.venv`s. Verify the following:
  - a terminal of each folder shows its own `.venv` in `robotcode discover info`;
  - with a file of the second folder open in the editor, a new terminal that starts outside both folders shows the second folder's `.venv`;
  - after removing that folder from the workspace, a new terminal in it shows the `.venv` of the folder that VS Code assigns it.
- [x] 4.3 After asking the maintainer to start the Windows VM, install the built extension (`npm run package`) there. In a folder with a `.venv` whose path contains a space, run `robotcode discover info` in Windows PowerShell 5.1, PowerShell 7 and `cmd`. Verify that all three show the `.venv`'s Python and that none reports "Python was not found".
