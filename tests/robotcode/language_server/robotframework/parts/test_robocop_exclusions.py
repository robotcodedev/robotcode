from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from robotcode.core.lsp.types import FormattingOptions, Position, Range
from robotcode.core.text_document import TextDocument
from robotcode.core.uri import Uri
from robotcode.core.utils.version import create_version_from_str
from robotcode.core.workspace import WorkspaceFolder
from robotcode.language_server.common.parts.diagnostics import DiagnosticsCollectType
from robotcode.language_server.robotframework.configuration import RoboCopConfig
from robotcode.language_server.robotframework.parts.formatting import RobotFormattingProtocolPart
from robotcode.language_server.robotframework.parts.robocop_diagnostics import RobotRoboCopDiagnosticsProtocolPart
from robotcode.language_server.robotframework.parts.robocop_helper import RoboCopHelper
from robotcode.robot.diagnostics.document_cache_helper import DocumentsCacheHelper
from robotcode.robot.diagnostics.workspace_config import RobotConfig

robocop = pytest.importorskip("robocop")
ROBOCOP_VERSION = create_version_from_str(robocop.__version__)

SOURCE = "*** Test Cases ***\nExample\n  Log    Hello\n"


@pytest.mark.skipif(ROBOCOP_VERSION < (9, 5, 1), reason="requires Robocop with configurable force_exclude")
@pytest.mark.parametrize(
    ("force_exclude", "directory", "expected_checked"),
    [(True, "Legacy", False), (True, "Active", True), (False, "Legacy", True)],
)
def test_lsp_honors_robocop_force_exclude(
    tmp_path: Path, force_exclude: bool, directory: str, expected_checked: bool
) -> None:
    config_path = tmp_path / "robot.toml"
    config_path.write_text(
        f'[tool.robocop]\nforce_exclude = {str(force_exclude).lower()}\nexclude = ["robot/Legacy/*"]\n',
        encoding="utf-8",
    )
    source = tmp_path / "robot" / directory / "example.robot"
    source.parent.mkdir(parents=True)
    source.write_text(SOURCE, encoding="utf-8")
    document = TextDocument(
        document_uri=str(Uri.from_path(source).normalized()), language_id="robotframework", version=1, text=SOURCE
    )
    folder = WorkspaceFolder(name="test", uri=Uri.from_path(tmp_path))

    parent: Any = MagicMock()
    parent.workspace.get_workspace_folder.return_value = folder
    parent.workspace.get_configuration.side_effect = lambda cls, _: (
        RoboCopConfig() if cls is RoboCopConfig else RobotConfig()
    )
    parent.documents_cache = DocumentsCacheHelper(
        workspace=parent.workspace,
        documents_manager=MagicMock(),
        file_watcher_manager=MagicMock(),
        robot_profile=None,
        analysis_config=None,
    )
    parent.robocop_helper = RoboCopHelper(parent)
    diagnostics = RobotRoboCopDiagnosticsProtocolPart(parent)
    formatting = RobotFormattingProtocolPart(parent)

    lint = diagnostics.collect_diagnostics(parent, document, DiagnosticsCollectType.SLOW)
    options = FormattingOptions(tab_size=4, insert_spaces=True)
    edits = formatting.format(parent, document, options)
    range_edits = formatting.format_range(parent, document, Range(start=Position(0, 0), end=Position(2, 14)), options)
    assert lint is not None
    assert bool(lint.diagnostics) is expected_checked
    assert bool(edits) is expected_checked
    if not expected_checked:
        assert range_edits is None
