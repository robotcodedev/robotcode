# Spec Delta

## Purpose

Defines where RobotCode keeps the files it writes for a project, its analysis cache and the REPL history, in the `.robotcode_cache` folder, how that folder is configured and kept out of Git, and which commands show and delete it.

## ADDED Requirements

### Requirement: The cache setting for all of RobotCode

`cache-dir` in the section `[tool.robotcode]` of `robot.toml`, `.robot.toml` or `pyproject.toml` SHALL name the base folder that holds `.robotcode_cache`. A relative path SHALL count from the project root. `robotcode config show` SHALL print the section, and `robotcode config info` SHALL list and describe `tool.robotcode.cache-dir`.

#### Scenario: The setting in `config info`
- **WHEN** a user runs `robotcode config info list "tool.*"`
- **THEN** the list contains `tool.robotcode.cache-dir`

#### Scenario: The setting in `config show`
- **WHEN** the project's `robot.toml` sets `cache-dir = "build"` in `[tool.robotcode]` and a user runs `robotcode config show`
- **THEN** the output contains the section `[tool.robotcode]` with `cache-dir = "build"`

### Requirement: Where the cache folder lies

`robotcode analyze`, the language server, the REPL and `robotcode cache` SHALL use `.robotcode_cache` in the same base folder: the project root, joined with `[tool.robotcode] cache-dir` when it is set. When `ROBOTCODE_CACHE_DIR` is set to a value that is not empty, that folder SHALL replace the base folder.

#### Scenario: A project without settings
- **WHEN** a project with a `robot.toml` sets no `cache-dir` and `ROBOTCODE_CACHE_DIR` is not set, and `robotcode analyze code` and the REPL run in it
- **THEN** both use `<project root>/.robotcode_cache`

#### Scenario: `cache-dir` in `[tool.robotcode]`
- **WHEN** the project's `robot.toml` sets `cache-dir = "build"` in `[tool.robotcode]`, and `robotcode analyze code` and the REPL run in it
- **THEN** both use `<project root>/build/.robotcode_cache`
- **AND** neither creates `<project root>/.robotcode_cache`

#### Scenario: `ROBOTCODE_CACHE_DIR` set
- **WHEN** `ROBOTCODE_CACHE_DIR` names a folder and `robotcode analyze code` and the REPL run in a project that sets `[tool.robotcode] cache-dir`
- **THEN** both use `.robotcode_cache` in the folder that the variable names

#### Scenario: The root from the command line
- **WHEN** the REPL is started with `--root` naming a project folder whose `robot.toml` sets `[tool.robotcode] cache-dir`, from a folder outside that project
- **THEN** the REPL uses `.robotcode_cache` below that project's `cache-dir`

### Requirement: The deprecated cache setting of the analysis

When `[tool.robotcode] cache-dir` is not set, `robotcode analyze` and the language server SHALL use `cache-dir` from `[tool.robotcode-analyze.cache]` as the base folder, as before; when both are set, `[tool.robotcode] cache-dir` SHALL win. The REPL and `robotcode cache` SHALL NOT read the deprecated setting. Its description SHALL call it deprecated and name `[tool.robotcode] cache-dir`.

#### Scenario: Only the deprecated setting
- **WHEN** the project's `robot.toml` sets `cache-dir = "old"` only in `[tool.robotcode-analyze.cache]` and `robotcode analyze code` runs
- **THEN** the analysis cache is in `<project root>/old/.robotcode_cache`

#### Scenario: Both settings
- **WHEN** the project's `robot.toml` sets `cache-dir = "old"` in `[tool.robotcode-analyze.cache]` and `cache-dir = "new"` in `[tool.robotcode]`, and `robotcode analyze code` runs
- **THEN** the analysis cache is in `<project root>/new/.robotcode_cache`

#### Scenario: The description of the deprecated setting
- **WHEN** a user runs `robotcode config info desc tool.robotcode-analyze.cache.cache-dir`
- **THEN** the description says that the setting is deprecated and names `[tool.robotcode] cache-dir`

### Requirement: The REPL history in the cache folder

In a project, the REPL SHALL keep its history in the file `repl_history` in the cache folder. Outside a project, and without `ROBOTCODE_CACHE_DIR`, it SHALL keep the history in the per-user cache folder of the platform, as before. With `--no-history`, it SHALL write no history file.

#### Scenario: History in a project
- **WHEN** a statement is entered in the REPL with history, started in a project without `cache-dir` and without `ROBOTCODE_CACHE_DIR`
- **THEN** the statement is in `<project root>/.robotcode_cache/repl_history`

#### Scenario: History with `ROBOTCODE_CACHE_DIR`
- **WHEN** a statement is entered in the REPL with history while `ROBOTCODE_CACHE_DIR` names a folder
- **THEN** the statement is in `.robotcode_cache/repl_history` in that folder

#### Scenario: History outside a project
- **WHEN** a statement is entered in the REPL with history, started in a folder that belongs to no project, without `ROBOTCODE_CACHE_DIR`
- **THEN** the statement is in `repl_history` in the per-user cache folder, for example `~/.cache/robotcode/repl_history` on Linux

### Requirement: Git ignores the cache folder

Whenever `robotcode analyze`, the language server or the REPL creates the cache folder or writes into it, the folder SHALL contain a file `.gitignore` that makes Git ignore everything in the folder. A missing `.gitignore` SHALL be written again, also in a folder created by an earlier version; an existing one SHALL be left as it is.

#### Scenario: A folder created by the REPL
- **WHEN** the REPL with history is started in a Git repository that has no `.robotcode_cache` folder and no entry for it, and a statement is entered
- **THEN** `.robotcode_cache/.gitignore` exists
- **AND** `git status` lists nothing in `.robotcode_cache`

#### Scenario: A folder created by the analysis
- **WHEN** `robotcode analyze code` runs in a Git repository that has no `.robotcode_cache` folder and no entry for it
- **THEN** `.robotcode_cache/.gitignore` exists
- **AND** `git status` lists nothing in `.robotcode_cache`

#### Scenario: A folder of an earlier version
- **WHEN** `.robotcode_cache` holds `repl_history` and a cache in a folder per Python and Robot Framework version, but no `.gitignore` of its own, and `robotcode analyze code` or the REPL with history runs
- **THEN** `.robotcode_cache/.gitignore` exists afterwards
- **AND** `git status` no longer lists `.robotcode_cache/repl_history`

#### Scenario: A changed `.gitignore`
- **WHEN** `.robotcode_cache/.gitignore` exists with content the user wrote, and `robotcode analyze code` runs
- **THEN** the file keeps that content

### Requirement: The `cache` command

`robotcode cache path` SHALL print the project's cache folder. `robotcode cache prune` SHALL delete the whole cache folder, with the caches of all Python and Robot Framework versions and the REPL history. It SHALL refuse while another process uses the cache, unless `--force` is given. Its help SHALL say that the REPL history is deleted too.

#### Scenario: The path of the folder
- **WHEN** the project's `robot.toml` sets `[tool.robotcode] cache-dir = "build"` and a user runs `robotcode cache path` in the project
- **THEN** it prints `<project root>/build/.robotcode_cache`

#### Scenario: Prune with a REPL history
- **WHEN** the cache folder holds an analysis cache and `repl_history`, no other process uses the cache, and `robotcode cache prune` runs
- **THEN** the cache folder no longer exists

#### Scenario: Prune while the cache is in use
- **WHEN** another process holds the lock of the analysis cache and `robotcode cache prune` runs without `--force`
- **THEN** it deletes nothing and names the folder in use

#### Scenario: The help of prune
- **WHEN** a user runs `robotcode cache prune --help`
- **THEN** the help says that the command deletes the REPL history too

### Requirement: The deprecated `analyze cache path` and `prune`

`robotcode analyze cache path` and `robotcode analyze cache prune` SHALL keep their behavior with the folder of the analysis. `path` SHALL print the analysis cache's folder for the current Python and Robot Framework version. `prune` SHALL delete the `.robotcode_cache` folder of the analysis. Both SHALL be marked as deprecated in their help and SHALL name `robotcode cache path` or `robotcode cache prune` when they run.

#### Scenario: The deprecated prune
- **WHEN** a user runs `robotcode analyze cache prune` in a project whose cache folder no other process uses
- **THEN** the cache folder no longer exists
- **AND** the error output says that the command is deprecated and names `robotcode cache prune`

#### Scenario: The deprecated path
- **WHEN** a user runs `robotcode analyze cache path` in a project without settings
- **THEN** it prints `<project root>/.robotcode_cache/<Python version>/<Robot Framework version>`
- **AND** the error output names `robotcode cache path`

#### Scenario: The help of the analysis cache commands
- **WHEN** a user runs `robotcode analyze cache --help`
- **THEN** `path` and `prune` are marked as deprecated, and `info`, `list` and `clear` are not

### Requirement: The guides describe the cache folder

The REPL guide SHALL say where the history file lies, with `[tool.robotcode] cache-dir` and `ROBOTCODE_CACHE_DIR`, and that `robotcode cache prune` deletes it. The analysis guide and the robot.toml guide SHALL name `[tool.robotcode] cache-dir`, call the analysis's `cache-dir` deprecated, and say that Git ignores the folder through its own `.gitignore`. The analysis guide SHALL point to `robotcode cache` for the whole folder.

#### Scenario: Looking up the history file
- **WHEN** a reader of the REPL guide looks up where the history is kept while `ROBOTCODE_CACHE_DIR` is set
- **THEN** the guide names `${ROBOTCODE_CACHE_DIR}/.robotcode_cache/repl_history`

#### Scenario: Looking up how to move the cache
- **WHEN** a reader of the analysis guide looks up how to move the cache out of the project root
- **THEN** the guide names `[tool.robotcode] cache-dir` and says that it moves the REPL history too

#### Scenario: Looking up how to delete the whole folder
- **WHEN** a reader of the analysis guide looks up how to delete the cache of every Python and Robot Framework version
- **THEN** the guide names `robotcode cache prune` and says that it deletes the REPL history too
