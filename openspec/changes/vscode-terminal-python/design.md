# Design: vscode-terminal-python

## Context

See proposal.md for why.

- **The terminal setup today.** At activation, `vscode-client/extension/index.ts` clears the extension's global environment variable collection. It then fills it again:
  - it appends `bundled/scripts` to `PATH` (`applyAtShellIntegration`);
  - it sets `ROBOTCODE_DISABLE_ANSI_LINKS`, `ROBOTCODE_BUNDLED_ROBOTCODE_MAIN` and `ROBOTCODE_CACHE_DIR`.

  Nothing in it depends on a workspace folder.
- **The scripts.** The four scripts in `bundled/scripts` start `python` or `python3` with `$ROBOTCODE_BUNDLED_ROBOTCODE_MAIN`. Nothing else calls them. The PyCharm plugin packs `bundled/**` but never refers to the scripts, and the Python side deliberately doesn't read `ROBOTCODE_BUNDLED_ROBOTCODE_MAIN` (`wrappable.py`).
- **The folder's interpreter.** `PythonManager.resolveEnvironment(folder)` gives a folder's interpreter: `robotcode.python`, otherwise the Python Environments extension, otherwise the Python extension. It starts no Python: `completeEnvironment` only checks that the file exists and adds what an earlier query cached. So it can be asked for every workspace folder, also one that RobotCode hasn't taken up, without breaking the rule that only Robot Framework projects get anything that runs Python (#676).
- **Change events.** `PythonManager.onDidChangeEnvironment` fires with a folder, or without one for all folders, when the Python side's selection or environments change.
- **Scoped collections.** `GlobalEnvironmentVariableCollection.getScoped({ workspaceFolder })` gives a collection for the terminals of one folder. VS Code applies it after the global collection, so its value wins there. Collections are persistent by default, so terminals restored after a reload get the last values at once.
- **Which folder a terminal belongs to.** VS Code decides it when the terminal starts, from its start directory (`getWorkspaceForTerminal` in `terminalEnvironment.ts`). A start directory outside every folder gets the last active folder (`getLastActiveWorkspaceRoot`): the only folder, otherwise the folder of the last active editor, otherwise the first folder. So in a window with folders, every terminal gets some folder's collection. The extension isn't asked and can't change it.

## Goals / Non-Goals

**Goals:**
- The scripts no longer choose a Python themselves.
- The value follows the same source as the language server, discovery and runs.

**Non-Goals:**
- Activating the folder's environment in the terminal. Only the bundled `robotcode` uses the interpreter; `python`, `pip` and other commands stay as the terminal has them.
- Changing which `robotcode` comes first on the `PATH`.
- Removing the scripts from the PyCharm package.

## Decisions

### D1: The variable holds the interpreter, the scripts only start it

`ROBOTCODE_PYTHON` holds the interpreter path, or the command as `robotcode.python` gives it. Each script starts it with `$ROBOTCODE_BUNDLED_ROBOTCODE_MAIN` and the arguments, quoted so that paths with spaces work:

| Script | Command |
|---|---|
| `robotcode` | `exec "$ROBOTCODE_PYTHON" "$ROBOTCODE_BUNDLED_ROBOTCODE_MAIN" "$@"` |
| `robotcode.fish` | `command $ROBOTCODE_PYTHON $ROBOTCODE_BUNDLED_ROBOTCODE_MAIN $argv` (fish doesn't split variables) |
| `robotcode.bat` | `"%ROBOTCODE_PYTHON%" "%ROBOTCODE_BUNDLED_ROBOTCODE_MAIN%" %*` |
| `robotcode.ps1` | `& $env:ROBOTCODE_PYTHON $env:ROBOTCODE_BUNDLED_ROBOTCODE_MAIN $args` |

Alternatives:
- Keep choosing the name by the operating system, as after f7f8e4a99. Rejected: it remains a guess, and it runs with the terminal's Python, not the folder's.
- Activate the folder's environment in the terminal. Rejected: that is the Python extensions' job, and it would change `python` and `pip` in the terminal too.

### D2: One value per workspace folder, the folderless one in the global collection

- **Per folder:** each workspace folder's scoped collection gets the folder's interpreter.
- **Global:** the global collection gets the interpreter that `resolveEnvironment(undefined)` gives. Alone, it applies only in a window without a folder.
- **Outside every folder:** a terminal that starts outside every folder gets the value of the folder that VS Code assigns it, the last active one (maintainer decision). It belongs to no project, so no interpreter is the right one there. The folder the user works in is the closest choice. The Python Environments extension sets its terminal variables per folder through `getScoped` too (those of the `.env` file and the shell startup activation), so such a terminal gets theirs from the same folder. Seen in the harness: a terminal outside both folders and one in a folder removed from the workspace got the first folder's value.

Alternatives:
- Only a global value with the first folder's interpreter. Rejected: it is wrong for every other folder of a multi-root workspace.
- A check in the scripts: the folder's collection also passes the folder's path, and the script uses `ROBOTCODE_PYTHON` only when the current directory lies in that folder. Rejected:
  - It counts the directory at the call, not where the terminal started. After `cd` out of folder `a`, `robotcode` would fail. After `cd` into folder `b`, it would fail as well, although `b` has an interpreter.
  - It needs path comparisons in four shells, with symlinks, case-insensitive paths on Windows and both separators, which is error-prone in `.bat` and Windows PowerShell 5.1.

### D3: Set only an interpreter that exists

- **Set:** the variable is set when `resolveEnvironment` gives an executable without the problems `noInterpreter` and `interpreterMissing`.
- **Delete:** otherwise it is deleted from that collection. A folder whose own value is deleted gets the global value, if the global collection has one.
- **Still set:** an interpreter without Robot Framework is still set. `robotcode` then reports the missing Robot Framework itself, as an installed one would.

### D4: Keep the values current

The values are set again on these events:
- at activation, for every workspace folder and the global collection;
- on `PythonManager.onDidChangeEnvironment`: for the event's folder, or for all folders and the global collection when it has none;
- on configuration changes that affect `robotcode.python`, for the affected folders and the global collection;
- on `workspace.onDidChangeWorkspaceFolders`: an added folder gets its value, a removed folder's scoped collection is cleared.

A value is only replaced when it differs from the collection's current one. VS Code marks open terminals when their collection changes, and an unchanged value must not do that.

Alternative: set the variable when a terminal opens (`onDidOpenTerminal`). Rejected: the environment of a terminal is fixed before the event fires.

### D5: A missing variable stops the script with a message

- **Message:** when `ROBOTCODE_PYTHON` is missing or empty, the script prints this to stderr: "RobotCode has no Python environment for this terminal. Select a Python environment for the workspace folder in VS Code and open a new terminal."
- **Exit code:** it ends with exit code 1, without starting a Python.

Alternative: fall back to `python`/`python3` by the operating system. Rejected: that brings back the guess this change removes, and it would run with a Python that RobotCode doesn't use for the folder.

## Risks / Trade-offs

- [A user activates another environment by hand and expects the bundled `robotcode` to use it] → The AI agents guide says that the bundled `robotcode` uses the folder's interpreter. A `robotcode` installed in the activated environment still comes first.
- [Open terminals keep the old interpreter after a change] → New terminals get the new one. VS Code marks terminals whose collection changed and offers to relaunch them; the harness check confirms that for this collection.
- [The Python side answers late at activation, so a terminal opened right after the start has no value yet] → The persistent collection gives restored and early terminals the last session's values. The values are set as soon as the interpreter is known.
- [`robotcode.python` holds a command, not a path] → The variable holds it as is, and the shell finds it on the `PATH`, as the language server does.
