# Tasks: vscode-terminal-consolidation

## 1. The terminal environment (done before this plan)

- [x] 1.1 Implement design D1: rename `vscode-client/extension/terminalPython.ts` to `terminalEnvironment.ts` with `git mv`. Its class `TerminalEnvironment` takes the extension context and owns the collection, and `index.ts` only creates it. Verify that `npm run compile` and `npm run lint` pass.
- [x] 1.2 In the VS Code harness, open a new terminal in the example project without an activated environment. Verify the following:
  - it gets `ROBOTCODE_PYTHON`, `ROBOTCODE_BUNDLED_ROBOTCODE_MAIN`, `ROBOTCODE_CACHE_DIR` and `ROBOTCODE_DISABLE_ANSI_LINKS`, and `bundled/scripts` at the end of its `PATH`;
  - `robotcode discover info` runs through the bundled script with the folder's `.venv`.

## 2. RobotCode's own terminals

- [ ] 2.1 Implement design D3: a getter in `PythonManager` for the path of `bundled/tool/utils/run_terminal.py`. `DebugManager` passes it to `RunTerminals`, and `startTerminalRepl` uses it. Verify the following:
  - `git grep -n "run_terminal.py" -- vscode-client/extension` finds the path only in `pythonmanger.ts`;
  - `npm run compile` and `npm run lint` pass.
- [ ] 2.2 Implement design D2: the function in `runTerminals.ts` with the comment about the hidden start and `-I`. `RunTerminals.create` (with `preserveFocus: true`) and `startTerminalRepl` (with `preserveFocus: false`) use it. Verify the following:
  - `npm run compile` and `npm run lint` pass;
  - the extension's tests pass with `xvfb-run -d npm test`, run without the session's `VSCODE_*`, `ELECTRON_RUN_AS_NODE` and agent variables. They include `vscode-client/test/runTerminals.test.ts`.
- [ ] 2.3 In the VS Code harness, start the REPL for the example project with `robotcode.startTerminalRepl`. Verify the following:
  - a terminal "Robot REPL" with RobotCode's icon opens and has the focus;
  - the REPL answers an input such as `Log    hi`.
