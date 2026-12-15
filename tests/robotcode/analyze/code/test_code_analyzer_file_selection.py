"""Which files `robotcode analyze code` reads and reports when it gets paths or filter patterns (spec
`code-analysis-file-selection`).

Each test writes a project and runs the analyzer on a part of it. A file counts as read when the workspace's documents
manager holds a document for it after the run: the analyzer and the imports manager open there every file they read.
"""

from pathlib import Path
from typing import Dict, List, NamedTuple, Sequence, Set

from robotcode.analyze.code.code_analyzer import CodeAnalyzer, DocumentDiagnosticReport
from robotcode.analyze.code.robot_framework_language_provider import RobotFrameworkLanguageProvider
from robotcode.plugin import Application
from robotcode.robot.config.model import RobotBaseProfile
from robotcode.robot.diagnostics.workspace_config import WorkspaceAnalysisConfig
from tests.robotcode.language_server.robotframework.tools import write_project

COMMON = "*** Keywords ***\nShared Keyword\n    No Operation\n\nUnused Keyword\n    No Operation\n"


def _suite(body: str, settings: str = "") -> str:
    return f"*** Settings ***\n{settings}\n\n*** Test Cases ***\nT\n    {body}\n"


IMPORT_COMMON = "Resource    ../../resources/common.resource"


class _Run(NamedTuple):
    reported: Dict[str, List[str]]  # the messages of each reported file, by file name
    read: Set[str]  # the names of the files the run read


def _run(
    root: Path, paths: Sequence[str] = (), filter_patterns: Sequence[str] = (), collect_unused: bool = False
) -> _Run:
    analyzer = CodeAnalyzer(
        app=Application(),
        analysis_config=WorkspaceAnalysisConfig(),
        robot_profile=RobotBaseProfile(),
        root_folder=root,
        collect_unused=collect_unused,
    )
    reported: Dict[str, List[str]] = {}
    try:
        for report in analyzer.run(paths=[root / p for p in paths], filter_patterns=filter_patterns):
            if isinstance(report, DocumentDiagnosticReport):
                reported.setdefault(report.document.uri.to_path().name, []).extend(d.message for d in report.items)
        read = {document.uri.to_path().name for document in analyzer.workspace.documents.documents}
    finally:
        provider = next(h for h in analyzer.language_handlers if isinstance(h, RobotFrameworkLanguageProvider))
        folder = analyzer.workspace.workspace_folders[0]
        provider.document_cache.get_imports_manager_for_workspace_folder(folder).data_cache.close()
    return _Run(reported, read)


# Only selected files are read


def test_run_on_one_folder(tmp_path: Path) -> None:
    write_project(
        tmp_path,
        {"tests/area_a/a.robot": _suite("No Operation"), "tests/area_b/b.robot": _suite("No Operation")},
    )

    result = _run(tmp_path, paths=["tests/area_a"])

    assert list(result.reported) == ["a.robot"]
    assert "b.robot" not in result.read


def test_imported_resource_outside_the_path(tmp_path: Path) -> None:
    write_project(
        tmp_path,
        {
            "resources/common.resource": COMMON,
            "tests/area_a/a.robot": _suite("Shared Keyword", IMPORT_COMMON),
        },
    )

    result = _run(tmp_path, paths=["tests/area_a"])

    assert "common.resource" in result.read
    assert result.reported == {"a.robot": []}


def test_filter_pattern(tmp_path: Path) -> None:
    write_project(
        tmp_path,
        {"tests/area_a/a.robot": _suite("No Operation"), "tests/area_b/b.robot": _suite("No Operation")},
    )

    result = _run(tmp_path, filter_patterns=["**/area_a/**"])

    assert list(result.reported) == ["a.robot"]
    assert "b.robot" not in result.read


# Unused checks see every use


def test_keyword_used_only_outside_the_paths(tmp_path: Path) -> None:
    write_project(
        tmp_path,
        {
            "resources/common.resource": COMMON,
            "tests/area_b/b.robot": _suite("Shared Keyword", IMPORT_COMMON),
        },
    )

    result = _run(tmp_path, paths=["resources"], collect_unused=True)

    assert "Keyword 'Shared Keyword' is not used." not in result.reported["common.resource"]


def test_diagnostics_of_files_outside_the_paths(tmp_path: Path) -> None:
    write_project(
        tmp_path,
        {"tests/area_a/a.robot": _suite("No Operation"), "tests/area_b/b.robot": _suite("Unknown Keyword")},
    )

    result = _run(tmp_path, paths=["tests/area_a"], collect_unused=True)

    assert list(result.reported) == ["a.robot"]


def test_keyword_that_no_file_uses(tmp_path: Path) -> None:
    write_project(
        tmp_path,
        {
            "resources/common.resource": COMMON,
            "tests/area_b/b.robot": _suite("Shared Keyword", IMPORT_COMMON),
        },
    )

    result = _run(tmp_path, paths=["resources"], collect_unused=True)

    assert "Keyword 'Unused Keyword' is not used." in result.reported["common.resource"]
