# Tasks: project-cache-folder

## 1. The setting `[tool.robotcode] cache-dir`

- [ ] 1.1 Add tests for the requirement "The cache setting for all of RobotCode":
  - `RobotCodeConfig` reads `cache-dir` from `[tool.robotcode]` of a `robot.toml` and of a `pyproject.toml` through `load_robot_config_from_path(..., extra_tools=BUILTIN_TOOL_CONFIG_CLASSES)` and `get_robotcode_config`, and a later file wins;
  - `robotcode config info list "tool.*"` lists `tool.robotcode.cache-dir`;
  - `robotcode config show` prints the section.

  Put the loader tests in `tests/robotcode/robot/config/test_loader.py` and the command tests in a new `tests/robotcode/cli/test_config_tool_sections.py`; the `config` command has no tests yet. Patch `PluginManager` and `get_user_config_file` where they are used. Run them with `hatch run test.rf75:test` and verify that they fail.
- [ ] 1.2 Implement design D1: `packages/robot/src/robotcode/robot/config/robotcode_config.py`, `BUILTIN_TOOL_CONFIG_CLASSES` and `get_robotcode_config` in `loader.py`, and the merging in `src/robotcode/cli/commands/config.py`. Add the section to `scripts/create_robot_toml_json_schema.py` and `scripts/create_config_doc.py`. Verify that the tests from 1.1 pass.

## 2. The folder and its `.gitignore`

- [ ] 2.1 Add `tests/robotcode/robot/config/test_cache_folder.py` for the functions of design D3:
  - `cache_folder` returns `<base>/.robotcode_cache`, or `<variable>/.robotcode_cache` with `ROBOTCODE_CACHE_DIR` set; an empty value counts as unset;
  - `create_cache_folder` creates the folder with a `.gitignore` whose lines include `*`;
  - it writes a missing `.gitignore` into a folder that exists;
  - it leaves a `.gitignore` with other content unchanged.

  Run them and verify that they fail.
- [ ] 2.2 Implement design D3. Make `build_cache_dir` use `cache_folder`, and remove `CACHE_DIR_NAME`, `PROJECT_CACHE_DIR_NAME`, `resolve_cache_base_path` and `get_cache_dir`. Switch their users: `imports_manager.py`, `document_cache_helper.py`, `analyze/cache/cli.py`, `tests/robotcode/analyze/test_cache_cli.py`. Verify:
  - the tests from 2.1 and `tests/robotcode/analyze/test_cache_cli.py` pass;
  - `git grep -n -e CACHE_DIR_NAME -e resolve_cache_base_path -e get_cache_dir -- packages src tests` finds nothing.
- [ ] 2.3 Implement design D4: `ImportsManager.__init__` creates the cache folder with `create_cache_folder` before the data cache, and `SqliteDataCache.__init__` creates its folder with `exist_ok=True` and writes no `.gitignore`.
  - In `tests/robotcode/robot/diagnostics/test_data_cache.py`, turn `test_creates_cache_dir_and_gitignore` into a test that the folder is created.
  - Add a test that runs the analysis like `test_code_analyzer_cache_cleanup.py` on a project in `tmp_path` and finds `.robotcode_cache/.gitignore`, also when `.robotcode_cache/` existed before with only `repl_history` in it (scenarios "A folder created by the analysis" and "A folder of an earlier version"). It runs with `ROBOTCODE_CACHE_DIR` removed, outside `tests/robotcode/analyze/code/`, whose conftest sets a shared one.

  Verify that these tests and `tests/robotcode/robot/diagnostics/test_data_cache.py` pass.

## 3. The analysis reads the new setting

- [ ] 3.1 Add tests for the requirement "The deprecated cache setting of the analysis" to `tests/robotcode/analyze/test_cache_cli.py`, through `_resolve_cache`:
  - `[tool.robotcode] cache-dir` alone moves the folder;
  - the deprecated setting alone still moves it;
  - with both set, the new one wins;
  - `ROBOTCODE_CACHE_DIR` wins over both.

  Run them and verify that the ones for the new setting fail.
- [ ] 3.2 Implement design D2 in the four loading places and `cache_dir_setting` in `robotcode.robot.config.utils`. Mark the description of `[tool.robotcode-analyze.cache] cache-dir` in `packages/analyze/src/robotcode/analyze/config.py` as deprecated, with a `TODO:` comment for its removal. Verify:
  - the tests from 3.1 pass;
  - `robotcode config info desc tool.robotcode-analyze.cache.cache-dir` shows the deprecation;
  - in a project with `[tool.robotcode] cache-dir = "build"`, `robotcode analyze code` creates `build/.robotcode_cache`.
- [ ] 3.3 Regenerate `docs/src/content/docs/reference/config.md` and `docs/public/schemas/robot.toml.json` with `hatch run create-config-docs` and `hatch run create-json-schema`. Verify that the diff shows only the new section and the deprecated description.

## 4. The REPL history

- [ ] 4.1 Change and add tests in `tests/robotcode/repl/test_history.py`:
  - change `test_history_path_env_override_wins` to expect `<variable>/.robotcode_cache/repl_history`;
  - `[tool.robotcode] cache-dir = "build"` gives `<root>/build/.robotcode_cache/repl_history` and no `<root>/.robotcode_cache`;
  - the deprecated `[tool.robotcode-analyze.cache] cache-dir` doesn't move the history;
  - `ROBOTCODE_CACHE_DIR` wins over `cache-dir`;
  - `--root` (through `app.config.root`), from a folder outside the project, gives that project's folder;
  - outside a project without the variable, the history stays in the per-user cache folder;
  - the folder created for the history has a `.gitignore` (scenario "A folder created by the REPL").

  Run `hatch run test.rf75:test tests/robotcode/repl/test_history.py` and verify that the new and changed tests fail.
- [ ] 4.2 Implement design D5 and D6: `history_path(app)` and the call in `PromptToolkitConsoleInterpreter`. Verify that the tests from 4.1 and `tests/robotcode/repl/` pass.
- [ ] 4.3 In "History across sessions" of `docs/src/content/docs/guides/cli/repl.md`, describe the places of the history file:
  - `{project_root}/.robotcode_cache/repl_history`,
  - below `[tool.robotcode] cache-dir` when it is set,
  - `${ROBOTCODE_CACHE_DIR}/.robotcode_cache/repl_history` when the variable is set,
  - the per-user cache folder outside a project.

  Also say that `robotcode cache prune` deletes it. Check the page in `npm run docs:dev`.

## 5. The `cache` command and the deprecated analysis commands

- [ ] 5.1 Add tests for the requirements "The `cache` command" and "The deprecated `analyze cache path` and `prune`", run in-process with click's test runner:
  - `robotcode cache path` with `[tool.robotcode] cache-dir`;
  - `robotcode cache prune` removes a folder holding an analysis cache and `repl_history`;
  - `prune` refuses while a `cache.lock` below the folder is held, and deletes it with `--force`;
  - the help of `robotcode cache prune` names the REPL history;
  - `analyze cache prune` still removes the folder and writes the deprecation with `robotcode cache prune` to stderr;
  - `analyze cache path` still prints the folder per version and names `robotcode cache path`;
  - `analyze cache --help` marks only `path` and `prune` as deprecated.

  Run them and verify that the ones for the new command and the deprecation fail.
- [ ] 5.2 Implement design D7 and D8: `src/robotcode/cli/commands/cache.py`, its registration in `src/robotcode/cli/__init__.py`, the shared deletion in `data_cache.py`, and `deprecated=` with `TODO:` comments on `analyze cache path` and `prune`. Verify that the tests from 5.1 and `tests/robotcode/analyze/test_cache_cli.py` pass. Regenerate `docs/src/content/docs/reference/cli.md` with `hatch run create-cmd-line-docs` and check that it lists `robotcode cache` and marks the two old commands as deprecated.

## 6. Guides

- [ ] 6.1 Update the guides (requirement "The guides describe the cache folder"):
  - In "Managing the analysis cache" of `docs/src/content/docs/guides/cli/analyzing-code.md`:
    - name `[tool.robotcode] cache-dir`, which also moves the REPL history, and call the analysis's `cache-dir` deprecated;
    - say that the folder has its own `.gitignore`;
    - point to `robotcode cache path` and `robotcode cache prune` for the whole folder, the history included.
  - In `docs/src/content/docs/guides/robot-toml/settings.md`, add `[tool.robotcode]` to "Settings that only RobotCode has" and "Settings of other commands".
  - In "The analysis cache" of `docs/src/content/docs/guides/vscode/diagnostics-and-linting.mdx`, link `[tool.robotcode] cache-dir` instead of the deprecated setting.

  Check the pages in `npm run docs:dev`; `npm run docs:build` passes without broken links.

## 7. Verification

- [ ] 7.1 Run `hatch run test:test` and `hatch run lint:all` and confirm that both pass; confirm with `git status` that no file under `_regtest_outputs` changed.
- [ ] 7.2 Check by hand in a new Git repository with a `robot.toml` in the scratchpad, without `ROBOTCODE_CACHE_DIR`:
  - start `robotcode repl`, enter a statement and exit, then run `robotcode analyze code`;
  - `git status --porcelain --untracked-files=all` lists nothing in `.robotcode_cache`;
  - `.robotcode_cache/` holds `.gitignore`, `repl_history` and the folder per version.

  Then repeat:
  - with `[tool.robotcode] cache-dir = "build"`: only `build/.robotcode_cache` exists, and `robotcode cache path` prints it;
  - with `ROBOTCODE_CACHE_DIR` set: the history is in `$ROBOTCODE_CACHE_DIR/.robotcode_cache/repl_history`.

  Finally, `robotcode cache prune` removes the folder.

## Workflow follow-up

- Before `analyze-config-in-robot` is applied, update its plan with `openspec-update-change`: `BUILTIN_TOOL_CONFIG_CLASSES` and its merging in `config show`/`info` exist after this change, so it only adds its `"robotcode-analyze"` entry (design D1).
