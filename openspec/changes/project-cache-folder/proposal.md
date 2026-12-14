# Proposal: project-cache-folder

## Why

The `.robotcode_cache` folder holds the analysis cache of `robotcode analyze` and the language server and, since the REPL keeps a history, the file `repl_history`. Git ignores only a part of it. The analysis cache writes its `.gitignore` into the folder of one Python and Robot Framework version (`.robotcode_cache/3.14.10/7.5.1/.gitignore`), not into `.robotcode_cache/` itself. The REPL creates the folder on its own, without a `.gitignore`. So `git status` lists `.robotcode_cache/repl_history` in every project whose own `.gitignore` has no entry for the folder.

The REPL also finds the folder by other rules than the analysis:
- `ROBOTCODE_CACHE_DIR` names the folder that holds `.robotcode_cache` for the analysis (`$ROBOTCODE_CACHE_DIR/.robotcode_cache/…`), but the cache folder itself for the REPL (`$ROBOTCODE_CACHE_DIR/repl_history`).
- The only setting for the place is `cache-dir` in `[tool.robotcode-analyze.cache]`. That is a setting of the analysis, which the REPL doesn't read, so the REPL still creates `.robotcode_cache/` in the project root.
- `robotcode analyze cache prune` deletes the whole folder, the REPL history with it, although it is a command of the analysis.

## What Changes

- **A setting for all of RobotCode.** A new section `[tool.robotcode]` in `robot.toml`, `.robot.toml` and `pyproject.toml` with `cache-dir`. It names the folder that holds `.robotcode_cache`; a relative path counts from the project root. `robotcode analyze`, the language server and the REPL read it. `robotcode config show` and `robotcode config info` know the section, and the configuration reference and the JSON schema describe it.
- **The old setting stays, deprecated.** `cache-dir` in `[tool.robotcode-analyze.cache]` still moves the analysis cache when `[tool.robotcode] cache-dir` is not set. Its description and the guides call it deprecated and point to the new setting. The REPL and `robotcode cache` don't read it (maintainer decision).
- **One rule for where the folder lies.** The base folder is the project root, joined with `cache-dir`, and holds `.robotcode_cache`. `ROBOTCODE_CACHE_DIR` replaces the base folder, as it does for the analysis today. The REPL follows this rule now. So with `ROBOTCODE_CACHE_DIR` set, the history is `$ROBOTCODE_CACHE_DIR/.robotcode_cache/repl_history` instead of `$ROBOTCODE_CACHE_DIR/repl_history`. In the integrated terminal of VS Code, which sets the variable to the workspace storage, it now lies in the same `.robotcode_cache` as the analysis cache. An existing history at the old place is not moved and not read (maintainer decision). Outside a project, and without the variable, the history stays in the per-user cache folder. The REPL honors `--root`, `--config` and `--no-vcs` when it looks for the project.
- **One `.gitignore` for the whole folder.** Whatever part of RobotCode creates or uses `.robotcode_cache` (the analysis, the language server, the REPL) writes a `.gitignore` with `*` into `.robotcode_cache/` itself when it is missing. A folder of an earlier version gets it the next time one of them runs. The analysis cache no longer writes a `.gitignore` into the folder of each version.
- **A command for the whole folder.**
  - `robotcode cache path` prints the `.robotcode_cache` folder of the project.
  - `robotcode cache prune` deletes the folder: the caches of all Python and Robot Framework versions and the REPL history. Like the old `prune`, it refuses while another process uses the cache, unless `--force` is given.
  - `robotcode analyze cache info`, `list` and `clear` stay, because they look only at the analysis cache.
- **The old commands stay, deprecated.** `robotcode analyze cache prune` and `robotcode analyze cache path` keep what they do today and are marked as deprecated, with a pointer to `robotcode cache prune` and `robotcode cache path` (maintainer decision). `analyze cache path` keeps printing the analysis cache's folder for the current Python and Robot Framework version.
- **Docs.** The REPL guide's "History across sessions", the analysis guide's "Managing the analysis cache", the robot.toml guide's lists of settings and the VS Code guide's "The analysis cache" describe the new setting, the folder, its `.gitignore`, the history in it and the new command. The CLI reference, the configuration reference and the JSON schema are regenerated.
- Not breaking: existing settings, commands and the place of the analysis cache keep working (maintainer decision).

## Capabilities

### New Capabilities

- `cache-folder`: where RobotCode keeps its files for a project (`.robotcode_cache`). It covers:
  - the folder's place from the project root, `[tool.robotcode] cache-dir`, the deprecated analysis setting and `ROBOTCODE_CACHE_DIR`;
  - the REPL history in it;
  - the `.gitignore` that keeps it out of Git;
  - the `robotcode cache` command and the deprecated `analyze cache path` and `prune`.

### Modified Capabilities

<!-- none -->

## Impact

- `packages/robot/src/robotcode/robot/config/`:
  - a new module with the model of `[tool.robotcode]`;
  - `loader.py`: the built-in tool sections;
  - `utils.py`: the name of the folder, finding it and creating it with its `.gitignore`.
- `packages/robot/src/robotcode/robot/diagnostics/data_cache.py`, `imports_manager.py`, `document_cache_helper.py`: the analysis cache uses the shared functions; `SqliteDataCache` no longer writes a `.gitignore`.
- The readers of the analysis configuration also read `[tool.robotcode] cache-dir`: `packages/language_server/src/robotcode/language_server/cli.py` and, in `packages/analyze/src/robotcode/analyze/`, `code/cli.py`, `dump_model.py` and `cache/cli.py`. `analyze/config.py` gets the deprecated description; `cache/cli.py` also gets the deprecated `path` and `prune`.
- `src/robotcode/cli/commands/`: the new `cache` command; `config.py` knows `[tool.robotcode]`.
- `packages/repl/src/robotcode/repl/_pt/history.py`, `prompt_toolkit_interpreter.py`: the history path from the configuration.
- `scripts/create_robot_toml_json_schema.py`, `scripts/create_config_doc.py`: the new section.
- Docs:
  - in `docs/src/content/docs/guides/`: `cli/repl.md`, `cli/analyzing-code.md`, `robot-toml/settings.md` and `vscode/diagnostics-and-linting.mdx`;
  - regenerated: `reference/cli.md`, `reference/config.md` and `docs/public/schemas/robot.toml.json`.
- Tests:
  - changed: `tests/robotcode/repl/test_history.py`, `tests/robotcode/robot/diagnostics/test_data_cache.py`, `tests/robotcode/analyze/test_cache_cli.py`;
  - new: tests for the shared functions and for `robotcode cache`.
- The planned change `analyze-config-in-robot` also plans `BUILTIN_TOOL_CONFIG_CLASSES` and touches the same loading code. Whichever of the two is implemented second adapts to the other (design D2).
- Users who ran the REPL with `ROBOTCODE_CACHE_DIR` set, above all in the VS Code terminal, start with an empty history after the update; the old file stays where it was.
