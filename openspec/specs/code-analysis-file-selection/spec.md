# code-analysis-file-selection Specification

## Purpose

`robotcode analyze code` analyzes the Robot Framework files of a project, or only those that its paths and `--filter` patterns select. The rules say which files a run analyzes, which files it reads for that and which files it reports, so that a run on a part of a large project costs only that part and the unused checks still see every use.

## Requirements

### Requirement: Only selected files are read

When `robotcode analyze code` is given paths or `--filter` patterns and the unused checks are off, it SHALL read only the files they select and the files that the analysis of these files imports. It SHALL NOT read the other files of the project. The diagnostics of the selected files SHALL be the same as when every file is read.

#### Scenario: Run on one folder
- **WHEN** a project has the suites `tests/area_a/a.robot` and `tests/area_b/b.robot`, and `robotcode analyze code tests/area_a` runs
- **THEN** it reports the diagnostics of `tests/area_a/a.robot` and does not read `tests/area_b/b.robot`

#### Scenario: Imported resource outside the path
- **WHEN** `tests/area_a/a.robot` imports `resources/common.resource` and calls one of its keywords, and `robotcode analyze code tests/area_a` runs
- **THEN** it reads `resources/common.resource` and reports no `KeywordNotFound` for the call

#### Scenario: Filter pattern
- **WHEN** `robotcode analyze code --filter "**/area_a/**"` runs in the same project
- **THEN** it reports the diagnostics of `tests/area_a/a.robot` and does not read `tests/area_b/b.robot`

### Requirement: Unused checks see every use

When the unused checks are on (`--collect-unused` or `collect-unused` in the configuration) and paths or `--filter` patterns are given, `robotcode analyze code` SHALL analyze every file of the project and report the diagnostics of the selected files only. A keyword or variable SHALL count as used when any file of the project uses it.

#### Scenario: Keyword used only outside the paths
- **WHEN** `resources/common.resource` defines `Shared Keyword`, only `tests/area_b/b.robot` calls it, and `robotcode analyze code --collect-unused resources` runs
- **THEN** it reports no `KeywordNotUsed` for `Shared Keyword`

#### Scenario: Diagnostics of files outside the paths
- **WHEN** `tests/area_b/b.robot` calls a keyword that does not exist, and `robotcode analyze code --collect-unused tests/area_a` runs
- **THEN** it reports no diagnostic of `tests/area_b/b.robot`

#### Scenario: Keyword that no file uses
- **WHEN** `resources/common.resource` also defines `Unused Keyword`, which no file calls, and `robotcode analyze code --collect-unused resources` runs
- **THEN** it reports `KeywordNotUsed` for `Unused Keyword`
