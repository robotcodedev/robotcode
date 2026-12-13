# Proposal: analyze-code-reads-selected-files

## Why

`robotcode analyze code tests/area_a` reads every Robot Framework file of the project before it picks the files under `tests/area_a`. On a large project, most of the time and memory of such a run goes into files it never analyzes. On a project with 44,000 files, a run on a folder of 718 files took 18.5 s and 816 MB at peak. With a prototype that picks the files first, the same run took 8.2 s and 206 MB, with the same diagnostics (measured 2026-12-12). `--filter` has the same cost.

The unused checks get such a run wrong. With `--collect-unused` and paths, a keyword that only files outside the paths use is reported as `KeywordNotUsed`, because only the analyzed files count as uses (checked on a small project).

## What Changes

- `robotcode analyze code` decides from the path of each file whether the given paths and `--filter` patterns select it, and reads only the selected files.
- A file that a selected file imports is still read through that import, as today.
- With the unused checks on, a run with paths or `--filter` analyzes every file of the project, so that uses anywhere count, but reports only the selected files. Such a run costs as much as a run on the whole project.
- Otherwise the diagnostics of a run do not change. A run without paths or filters reads and analyzes every file, as today.
- Both analysis paths. The language server does not use this code and does not change.

## Capabilities

### New Capabilities

- `code-analysis-file-selection`: which files `robotcode analyze code` analyzes, which files it reads for that, and which files it reports.

### Modified Capabilities

_None._

## Impact

- **Code**: `CodeAnalyzer.collect_documents` and `CodeAnalyzer.run` in `packages/analyze/src/robotcode/analyze/code/code_analyzer.py`.
- **Tests**: a new module next to `tests/robotcode/analyze/code/test_code_analyzer.py`.
- Not breaking.
