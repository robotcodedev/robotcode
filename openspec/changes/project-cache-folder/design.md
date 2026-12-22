# Design: project-cache-folder

## Context

See proposal.md for the problem. Verified facts (2026-12-14):

- **Two ways to the folder.**
  - *Analysis cache.* It uses `CACHE_DIR_NAME`, `resolve_cache_base_path()` and `build_cache_dir()` in `packages/robot/src/robotcode/robot/diagnostics/data_cache.py`.
    - `resolve_cache_base_path(base)` returns `ROBOTCODE_CACHE_DIR` when it is set, else `base`.
    - `build_cache_dir(base)` returns `base/.robotcode_cache/<python version>/<robot version>`.
  - *REPL.* It uses `PROJECT_CACHE_DIR_NAME` and `get_cache_dir(project_root)` in `packages/robot/src/robotcode/robot/config/utils.py`. That function creates the folder and returns:
    - `ROBOTCODE_CACHE_DIR` itself when it is set,
    - else `project_root/.robotcode_cache`,
    - else `platformdirs.user_cache_dir("robotcode")`.

    `get_cache_dir` has no other caller.
- **Where the `.gitignore` is written.** Only `SqliteDataCache.__init__` writes one (`# Created by robotcode\n*\n`).
  - It writes it into the folder it is given, and only when it creates that folder with `mkdir(parents=True)` without `exist_ok`.
  - Its only caller that creates a cache is `ImportsManager.__init__` (`imports_manager.py`, `DefaultDataCache(build_cache_dir(cache_base_path), …)`). So the file ends up in `.robotcode_cache/<python>/<robot>/`.
  - `analyze cache`'s `_resolve_cache` opens a `SqliteDataCache` only when `cache.db` exists.
- **Reproduced.** In a new Git repository with `robot.toml`, `robotcode analyze code` followed by a history entry from `history_path()` gives `.robotcode_cache/3.14.10/7.5.1/.gitignore`, and `git status` shows `?? .robotcode_cache/repl_history`. `robotcode analyze cache prune` then removes the whole folder, the history with it.
- **Who reads `cache-dir`.** `CacheConfig.cache_dir` (`[tool.robotcode-analyze.cache] cache-dir`) is in `packages/analyze/src/robotcode/analyze/config.py`. Four places load `[tool.robotcode-analyze]` with `extra_tools={"robotcode-analyze": AnalyzeConfig}`:
  - `language_server/cli.py`,
  - `analyze/code/cli.py`,
  - `analyze/dump_model.py`,
  - `analyze/cache/cli.py` (twice: `_resolve_cache` and `_resolve_cache_root`).

  The first three pass it on as `WorkspaceAnalysisConfig.cache_dir` through `to_workspace_analysis_config()`. `analyze cache` joins it to the root itself.
  - *Language server.* `calc_cache_path` in `language_server/…/parts/documents_cache.py` joins `cache_dir` to the workspace folder and lets it win over `robotcode.analysis.cache.saveLocation`. Without it, the language server uses the `storageUri` that VS Code passes (the default) or the workspace folder. The `calc_cache_path` in `document_cache_helper.py` applies `resolve_cache_base_path`.
  - *REPL.* `robotcode-repl` depends on `robotcode-runner` → `robotcode-robot`, not on `robotcode-analyze`. `history_path()` calls `find_project_root()` without arguments, so it ignores `--root`, `--config` and `--no-vcs`, and it reads no configuration.
- **Tool sections.**
  - *Reading.* `load_config_from_path` reads `[tool.<name>]` of every configuration file (`robot.toml`, `.robot.toml`, and the top level of `pyproject.toml`) for each class in `extra_tools`. It merges the sections with `add_options` and replaces `RobotConfig.tool` with the typed sections; any other `[tool.*]` section is dropped.
  - *One section alone.* `load_config_from_path(RobotCodeConfig, *config_files, pyproject_toml_tool_name="robotcode", robot_toml_tool_name="robotcode")` reads only `[tool.robotcode]` of each file. Checked in the scratchpad with the files from `get_config_files`:
    - the user's `robot.toml`, `pyproject.toml`, `robot.toml` and `.robot.toml` are merged in this order, and the last one wins;
    - the entry of the default configuration (`__no_user_config__.toml`) adds a `RobotConfig`, whose fields `add_options` skips, so it changes nothing.
  - *The `config` commands.* `robotcode config show` and `config info` (`src/robotcode/cli/commands/config.py`) take the classes from the plugin hook `register_tool_config_classes`. Only `robotcode-analyze` registers one. The root package has no entry point, so it can't register a class through the hook.
  - *Docs.* The JSON schema script (`scripts/create_robot_toml_json_schema.py`) lists `robotcode-analyze` by hand. The configuration reference script (`scripts/create_config_doc.py`) runs `robotcode config info desc`, so it follows `config info`.
- **The `analyze-config-in-robot` change** (planned, 0 of 11 tasks; re-planned on 2026-12-14) moves the analysis part of `[tool.robotcode-analyze]` to `robotcode-robot`. Its readers pass the base class themselves as `extra_tools`, and it adds the class to the same private function of `config.py` as this change (its D3, D4).
- **The root package.** `robotcode` depends on `robotcode-core`, `robotcode-plugin` and `robotcode-robot`. It adds its own commands `config` and `profiles` in `src/robotcode/cli/__init__.py`.
- **click.** The project requires `click>=8.2.0`.
  - `deprecated="<text>"` on a command adds `(DEPRECATED: <text>)` to its help.
  - It also prints `DeprecationWarning: The command '<name>' is deprecated. <text>` in red to stderr when the command runs.
  - The string form exists since click 8.2 (checked in the installed 8.5.1).
- **No mechanism for deprecated keys.** No key in `robot.toml` warns when it is read; deprecated ones are only named in their description (`foritem` in `model.py`).
- **VS Code terminal.** The extension sets `ROBOTCODE_CACHE_DIR` to `context.storageUri.fsPath` in its terminals (`vscode-client/extension/index.ts`). So `analyze` there shares `<storage>/.robotcode_cache` with the language server, while the REPL writes `<storage>/repl_history`. The PyCharm plugin doesn't set the variable.
- **No import cycle.** `robotcode.robot.config.utils` imports `loader` → `model`, which import only `robotcode.core` and third-party modules. `data_cache.py` imports nothing from `config`.
- **Precedents.** pytest (`.pytest_cache`), mypy (`.mypy_cache`) and ruff (`.ruff_cache`) write a `.gitignore` with `*` into the top level of their cache folder.
- **Tests.**
  - `tests/robotcode/repl/test_history.py` checks the project, user-cache and `ROBOTCODE_CACHE_DIR` paths of `history_path()`. The last one expects `override/repl_history`.
  - `tests/robotcode/robot/diagnostics/test_data_cache.py::test_creates_cache_dir_and_gitignore` expects the `.gitignore` in the folder given to `SqliteDataCache`.
  - `tests/robotcode/analyze/test_cache_cli.py` checks `cache-dir` and `ROBOTCODE_CACHE_DIR` for `analyze cache`.
  - `tests/robotcode/conftest.py` removes `ROBOTCODE_CACHE_DIR` for the test run. `tests/robotcode/analyze/code/conftest.py` sets a shared one for the analysis tests there.
  - No test calls the `git` program.

## Goals / Non-Goals

**Goals:**
- One setting and one rule for the place of `.robotcode_cache`, read by the analysis, the language server, the REPL and `robotcode cache` without `robotcode-analyze`.
- One function finds the folder, and one creates it with its `.gitignore`.

**Non-Goals:**
- Moving or reading a history from the old place `$ROBOTCODE_CACHE_DIR/repl_history` (maintainer decision: no migration).
- A warning when the deprecated `[tool.robotcode-analyze.cache] cache-dir` is read: there is no such mechanism, and only the description and the guides say it.
- The REPL or `robotcode cache` reading the deprecated setting (maintainer decision).
- Moving the other analysis settings (`ignored-libraries` and so on) or `info`, `list` and `clear` out of `analyze`.
- A `CACHEDIR.TAG` for backup tools, as pytest, mypy and ruff write it: not asked for.
- Removing the `.gitignore` files that earlier versions wrote into the folders per version: they are harmless and go with the next `prune`.
- The language server's `storageUri` and the editor setting `saveLocation`: unchanged. A REPL started outside the VS Code terminal doesn't know VS Code's storage and uses the project's folder, as today.
- Mercurial: it reads no `.gitignore` in subfolders; nothing changes for it.

## Decisions

### D1: `[tool.robotcode]` is read on its own

A new module `packages/robot/src/robotcode/robot/config/robotcode_config.py` holds:
- `RobotCodeConfig(BaseOptions)`, "General RobotCode settings", with `cache_dir: Optional[str]` (alias `cache-dir`);
- `load_robotcode_config(*config_files)`, which reads only `[tool.robotcode]` with `load_config_from_path` (Context, "One section alone").

Every reader of the setting calls `load_robotcode_config` with the configuration files it already has. These are the analysis (D2), the REPL (D5) and `robotcode cache` (D7). Nothing else of the loader changes, and the readers keep their `extra_tools` as they are.

`config show` needs the class in its `extra_tools`, or it drops the section, and `config info` needs it to list and describe the keys. `config.py` is in the root package, which depends on `robotcode-robot`. So a private function there returns `{"robotcode": RobotCodeConfig, **<the registered classes>}`. `config show` passes it in both of its loader calls, and `get_config_fields()` iterates over it. The JSON schema script gets the section next to `robotcode-analyze`. The configuration reference follows `config info` by itself.

Alternatives considered:
- A dictionary of the built-in sections in `loader.py` (maintainer decision against it, 2026-12-14). It would have two users, `config.py` and the readers. The readers need only their own section, and `config.py` can name the class itself.
- Adding `"robotcode": RobotCodeConfig` to the `extra_tools` of the four readers of the analysis. It saves reading the files a second time, but each reader then needs its own lookup with a fallback in `robot_config.tool`, and the REPL and `robotcode cache` would load a whole `RobotConfig` only for one key.
- Registering the class through the plugin hook. The root package has no entry point, and `config` should know the section in every installation.

Alternatives considered (maintainer decision):
- A key at the top level of `robot.toml`, next to `default-profiles`. Rejected for a section of RobotCode's own, apart from Robot Framework's options.
- A profile option. Rejected: every reader would have to select and evaluate profiles before it knows the folder.
- `[tool.robotcode.cache] dir` and `[tool.robotcode-cache] dir`. Rejected for the shorter `[tool.robotcode] cache-dir`, which keeps the old key's name and leaves room for other general settings.

Coordination with `analyze-config-in-robot`: both changes edit the private function in `config.py`. Whichever comes second adds its class there.

### D2: The analysis takes the new setting first

The four loading places call `load_robotcode_config(*config_files)` next to their loading of `[tool.robotcode-analyze]`. A function `cache_dir_setting(robotcode_config, deprecated)` in `robotcode.robot.config.utils` returns `[tool.robotcode] cache-dir` when it is set, else the deprecated value from `[tool.robotcode-analyze.cache]`.
- The language server, `analyze code` and `dump-model` set `WorkspaceAnalysisConfig.cache_dir` from it.
- `analyze cache` joins it to the root.

The rest of the path is unchanged, including the language server's rule that `cache-dir` wins over `saveLocation`.

The description of `[tool.robotcode-analyze.cache] cache-dir` starts with "Deprecated: use `cache-dir` in `[tool.robotcode]`." and says that it is used for the analysis only while that one is not set.

### D3: The folder's functions live in `robotcode.robot.config.utils`

`robotcode-robot` is the lowest package that the analysis, the language server, the REPL and the root package share. `config/utils.py` keeps the one name of the folder (`.robotcode_cache`) and gets these functions:
- `cache_base_path(base_path)`: `ROBOTCODE_CACHE_DIR` when it is set and not empty, else `base_path`. This is today's `resolve_cache_base_path`, moved.
- `cache_folder(base_path)`: `cache_base_path(base_path) / ".robotcode_cache"`, without touching the disk.
- `create_cache_folder(folder)`:
  - It creates the folder with `mkdir(parents=True, exist_ok=True)`.
  - It writes `.gitignore` (`# Created by robotcode\n*\n`) when it is missing, opened with mode `"x"`, so that two processes at once don't fail and an existing file is never overwritten.

`build_cache_dir(base_path)` stays in `data_cache.py`, because the folders per version belong to the analysis cache, and returns `cache_folder(base_path) / <python> / <robot>`. `CACHE_DIR_NAME`, `PROJECT_CACHE_DIR_NAME`, `resolve_cache_base_path` and `get_cache_dir` go, and their users switch to the new names.

Alternatives considered:
- `SqliteDataCache` writing the `.gitignore` two folders up. It would have to know the layout of the folders it is given.
- `build_cache_dir` creating the folder. `analyze cache info`, `list` and `path` call it only to look, and must not create anything.

### D4: The analysis creates the folder before its cache

`ImportsManager.__init__` calls `create_cache_folder(cache_folder(cache_base_path))` before it creates the data cache, and keeps the result as `cache_path`. `SqliteDataCache.__init__` only creates its own folder (`mkdir(parents=True, exist_ok=True)`) and no longer writes a `.gitignore`. The language server, `analyze code` and `dump-model` all create the cache through `ImportsManager`, so all of them write the `.gitignore`. A folder of an earlier version gets it at the next start.

`exist_ok=True` also removes a race in today's `if not exists: mkdir(parents=True)`. Two processes that create the cache for the first time at the same moment (the language server and `analyze code`) could fail with `FileExistsError`.

### D5: The REPL reads its base folder from the configuration

`history_path()` takes the application and calls `get_config_files(None, app.config.config_files, root_folder=app.config.root, no_vcs=app.config.no_vcs)`.
- When no project root is found (`DiscoverdBy.NOT_FOUND`) and `ROBOTCODE_CACHE_DIR` is not set, the history stays in `platformdirs.user_cache_dir("robotcode")`, as today, without a `.gitignore`.
- Otherwise it reads `cache-dir` with `load_robotcode_config(*config_files)`, joins it to the root and returns `create_cache_folder(cache_folder(base)) / "repl_history"`.

`PromptToolkitConsoleInterpreter` already has the application, so only the call changes. An invalid value in `[tool.robotcode]` stops the REPL with the loader's message, as it stops `analyze`; the REPL adds no handling of its own.

### D6: `ROBOTCODE_CACHE_DIR` names the folder that holds `.robotcode_cache`

The REPL follows the meaning that `analyze` and the language server have had since 2.5.0 (maintainer decision). Changing the analysis instead would break the shared cache in the VS Code terminal, where the language server uses `<storage>/.robotcode_cache` without the variable. It would also give every CI that sets the variable a new cache.

### D7: `robotcode cache` in the root package

`src/robotcode/cli/commands/cache.py` holds the group `cache` with `path` and `prune`. `src/robotcode/cli/__init__.py` adds it next to `config` and `profiles`.
- Both commands take optional `PATHS` like `analyze cache` and find the root with `get_config_files`; without a project, the current folder is the root, as for the analysis.
- They read only `[tool.robotcode] cache-dir` (with `load_robotcode_config`).
- `path` prints `cache_folder(base)`, without creating it.
- `prune` is today's `cache_prune`, moved:
  - it checks every `cache.lock` below the folder with `exclusive_cache_lock` and refuses while one is held, unless `--force` is given;
  - it deletes the folder with `shutil.rmtree` and prints `Removed <folder>`.

  The deletion becomes a function in `data_cache.py`, with the lock file's name made public. Both `prune` commands call it.

### D8: `analyze cache path` and `prune` stay, deprecated

Both keep their code paths (D2 for the folder) and get `deprecated="Use 'robotcode cache path' instead."` or `deprecated="Use 'robotcode cache prune' instead."`. A `TODO:` comment next to each marks them for removal. `analyze cache path` keeps printing `build_cache_dir(base)`. Users who need the folder of the current Python and Robot Framework version still find it in `analyze cache info`. The help of the group says that `robotcode cache` handles the whole folder.

Alternatives considered (maintainer decision):
- Deprecating only `prune` and keeping `path` as a command of the analysis.
- Keeping `prune` without deprecation, restricted to the folders of the analysis.

## Risks / Trade-offs

- [A user who used the REPL with `ROBOTCODE_CACHE_DIR` set, above all in the VS Code terminal, starts with an empty history; the old `repl_history` stays where it was] → Maintainer decision; the guide names the new place.
- [A project that sets only the deprecated `[tool.robotcode-analyze.cache] cache-dir` keeps its analysis cache there. The REPL history and `robotcode cache` then use `<root>/.robotcode_cache`, and `robotcode cache prune` doesn't delete the analysis cache.] → The description and the guides call the setting deprecated and name the new one. The deprecated `analyze cache prune` still deletes the analysis's folder.
- [`analyze cache path` and `robotcode cache path` print different folders] → The deprecation text names the new command; the guide says what each prints.
- [`prune` deletes the history, which is not a cache] → Maintainer decision; the help and the guide say so.
- [The REPL now loads the configuration files once more at start] → Only with history on; the files are small and read once.
- [The analysis readers read the configuration files twice, once for `[tool.robotcode-analyze]` and once for `[tool.robotcode]`] → The files are small and read once per start (D1, alternatives).
- [`analyze-config-in-robot` also edits the tool classes of `config.py`] → Whichever change comes second adds its class to the same function (D1).

## Migration Plan

None for users. A folder of an earlier version gets its `.gitignore` the next time the analysis or the REPL runs in it, and the `.gitignore` files in the folders per version stay until the next `prune`. The deprecated `analyze cache path` and `prune` and the deprecated setting carry `TODO:` comments for their removal.
