from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Dict, FrozenSet, List, Optional

from .enums import NodeKind, TokenKind
from .nodes import (
    DefinitionBlock,
    DefinitionStatement,
    KeywordCallStatement,
    RunKeywordCallStatement,
    SemanticBlock,
    SemanticNode,
    SemanticStatement,
    SemanticToken,
    _set_slot_values,
    _slot_values,
)
from .variable_tokenizer import _MATCH_EXTENDED

_SECTION_KINDS: FrozenSet[NodeKind] = frozenset(
    {
        NodeKind.SETTING_SECTION,
        NodeKind.TESTCASE_SECTION,
        NodeKind.KEYWORD_SECTION,
        NodeKind.VARIABLE_SECTION,
        NodeKind.COMMENT_SECTION,
        NodeKind.INVALID_SECTION,
    }
)

# The namespace and the name of a keyword reference; the span from the first to the
# last of them also covers the "." between. An inner call of a Run Keyword variant
# carries its name as KEYWORD_INNER.
_KEYWORD_REFERENCE_KINDS: FrozenSet[TokenKind] = frozenset(
    {TokenKind.NAMESPACE, TokenKind.KEYWORD, TokenKind.KEYWORD_INNER}
)

if TYPE_CHECKING:
    from ...utils.variables import VariableMatcher
    from ..entities import VariableDefinition
    from ..variable_scope import VariableScope


@dataclass(slots=True)
class SemanticModel:
    """Pre-computed semantic tree for a Robot Framework file.

    Built by SemanticAnalyzer during analysis.
    Dual representation:
    - Tree structure (`root`) mirrors the document hierarchy for structural
      queries (outline, folding, breadcrumbs, scoping).
    - Flat list (`statements`) provides O(1) indexed access via `statement_at()`.

    Optimized for queries:
    - line/position based: statement_at(), token_at(), token_path_at(),
      block_at(), enclosing_definition(), find_variable(), get_variables_at()
    - node-based parent walks: enclosing_definition_block(),
      enclosing_block_of_kind(), enclosing_section(), path_from_root()

    Replaces ScopeTree by integrating variable scope tracking:
    - File-level variables are in `file_scope` (VariableScope)
    - Block-local variables are in each `DefinitionBlock.local_variables`
    - `find_variable(name, line)` provides position-aware lookup
    """

    # Tree structure: root is a SemanticBlock(kind=FILE) containing sections,
    # which contain definitions and statements. None before analysis completes.
    root: Optional[SemanticBlock] = None

    # Flat list of all statements for indexed access. Built during analysis.
    statements: List[SemanticStatement] = field(default_factory=list)

    # File-level variable scope (command-line, own, imported, builtin).
    # Replaces ScopeTree.file_scope.
    file_scope: Optional["VariableScope"] = None

    # Position indexes for O(1) lookups (built once by build_index()).
    _line_index: Dict[int, SemanticStatement] = field(default_factory=dict, repr=False)
    _definition_index: List[DefinitionBlock] = field(default_factory=list, repr=False)
    _block_line_index: Dict[int, SemanticBlock] = field(default_factory=dict, repr=False)

    # Legacy: DefinitionStatements from flat list when no tree is built yet.
    _legacy_definition_index: List[DefinitionStatement] = field(default_factory=list, repr=False)

    def __getstate__(self) -> Dict[str, Any]:
        # The namespace disk cache stores the model without the variable scope, which holds the variables of all
        # imports, and without the indexes: `Namespace.from_data()` gives a restored model the scope of the
        # restored namespace and builds the indexes again.
        state = _slot_values(self)
        state["file_scope"] = None
        state["_line_index"] = {}
        state["_definition_index"] = []
        state["_block_line_index"] = {}
        state["_legacy_definition_index"] = []
        return state

    def __setstate__(self, state: Dict[str, Any]) -> None:
        _set_slot_values(self, state)

    def build_index(self) -> None:
        """Build all position indexes. Called once after construction by SemanticAnalyzer.

        After this call, the model is considered immutable — no further mutations
        to statements, tokens, or indexes should occur.

        When multiple statements cover the same line (e.g. a DefinitionStatement
        block and a body statement within it), the statement with the **smallest
        line range** wins. This ensures `statement_at()` returns the most specific
        statement for any given line.
        """
        self._line_index.clear()
        self._definition_index.clear()
        self._block_line_index.clear()
        self._legacy_definition_index.clear()

        # Index flat statement list
        for stmt in self.statements:
            stmt_size = stmt.line_end - stmt.line_start
            for line in range(stmt.line_start, stmt.line_end + 1):
                existing = self._line_index.get(line)
                if existing is None or stmt_size < (existing.line_end - existing.line_start):
                    self._line_index[line] = stmt
            # Legacy: track DefinitionStatements from flat list
            if isinstance(stmt, DefinitionStatement):
                self._legacy_definition_index.append(stmt)

        # Index tree structure (blocks)
        if self.root is not None:
            self._index_block(self.root)

    def _index_block(self, block: SemanticBlock) -> None:
        """Recursively index a block and its children."""
        # Index block by lines (most specific / smallest range wins)
        block_size = block.line_end - block.line_start
        for line in range(block.line_start, block.line_end + 1):
            existing = self._block_line_index.get(line)
            if existing is None or block_size < (existing.line_end - existing.line_start):
                self._block_line_index[line] = block

        if isinstance(block, DefinitionBlock):
            self._definition_index.append(block)

        # Recurse into child blocks
        for child in block.body:
            if isinstance(child, SemanticBlock):
                self._index_block(child)

    def statement_at(self, line: int) -> Optional[SemanticStatement]:
        """Get the statement at a given line (1-indexed). O(1).

        Returns the most specific (smallest range) statement covering the line.
        For lines between statements (empty lines, comment-only lines), returns
        the definition header if the line falls within a test case or keyword block,
        or None if the line is outside any block.
        """
        stmt = self._line_index.get(line)
        if stmt is not None:
            return stmt

        defn = self.enclosing_definition(line)
        if defn is None:
            return None
        if isinstance(defn, DefinitionBlock):
            return defn.header
        # Legacy: DefinitionStatement is itself a statement
        return defn

    def token_at(self, line: int, col: int) -> Optional[SemanticToken]:
        """Get the deepest (most granular) token at a given position.

        Recursively descends into sub_tokens to find the most specific match.
        O(n) in tokens per statement, O(d) in sub_token depth.
        """
        stmt = self.statement_at(line)
        if stmt is None:
            return None
        for token in stmt.tokens:
            if token.line == line and token.col_offset <= col < token.col_offset + token.length:
                return self._deepest_token_at(token, line, col)
        return None

    def token_path_at(self, line: int, col: int) -> List[SemanticToken]:
        """Get the full path from outermost to innermost token at a position.

        Useful when consumers need parent context (e.g., hover on VARIABLE_BASE
        needs the parent VARIABLE token to call model.find_variable()).
        Returns empty list if no token matches.
        """
        stmt = self.statement_at(line)
        if stmt is None:
            return []
        for token in stmt.tokens:
            if token.line == line and token.col_offset <= col < token.col_offset + token.length:
                path = [token]
                self._collect_token_path(token, line, col, path)
                return path
        return []

    @staticmethod
    def _deepest_token_at(token: SemanticToken, line: int, col: int) -> SemanticToken:
        """Recursively find the deepest sub_token matching the position."""
        if token.sub_tokens:
            for sub in token.sub_tokens:
                if sub.line == line and sub.col_offset <= col < sub.col_offset + sub.length:
                    return SemanticModel._deepest_token_at(sub, line, col)
        return token

    @staticmethod
    def _collect_token_path(
        token: SemanticToken,
        line: int,
        col: int,
        path: List[SemanticToken],
    ) -> None:
        """Recursively collect the token path from parent to deepest child."""
        if token.sub_tokens:
            for sub in token.sub_tokens:
                if sub.line == line and sub.col_offset <= col < sub.col_offset + sub.length:
                    path.append(sub)
                    SemanticModel._collect_token_path(sub, line, col, path)
                    return

    def keyword_call_at(self, line: int, col: int) -> Optional[KeywordCallStatement]:
        """Get the keyword call whose keyword reference covers a position.

        The keyword reference is the namespace and the keyword name with the
        "." between them, without a BDD prefix; its end counts as covered, as
        in the legacy check of a keyword token. Besides the call that
        `statement_at()` returns, this finds the calls in the body of an
        inline IF, which are statements of their own on the line, and the
        inner calls of a Run Keyword variant, searched recursively.
        O(n) in statements.
        """
        for stmt in self.statements:
            if isinstance(stmt, KeywordCallStatement) and stmt.line_start <= line <= stmt.line_end:
                call = self._keyword_call_covering(stmt, line, col)
                if call is not None:
                    return call
        return None

    @staticmethod
    def _keyword_call_covering(stmt: KeywordCallStatement, line: int, col: int) -> Optional[KeywordCallStatement]:
        reference = [token for token in stmt.tokens if token.kind in _KEYWORD_REFERENCE_KINDS]
        if reference and reference[0].line == line:
            if reference[0].col_offset <= col <= reference[-1].col_offset + reference[-1].length:
                return stmt
        if isinstance(stmt, RunKeywordCallStatement):
            for inner in stmt.inner_calls:
                call = SemanticModel._keyword_call_covering(inner, line, col)
                if call is not None:
                    return call
        return None

    def enclosing_definition(self, line: int) -> Optional["DefinitionBlock | DefinitionStatement"]:
        """Find the enclosing definition (Keyword/TestCase) containing the given line.

        Returns a DefinitionBlock if the tree is built, or falls back to
        DefinitionStatement from the flat list during the migration period.

        O(d) where d = number of definitions (typically 10-50 per file).
        """
        for defn in self._definition_index:
            if defn.line_start <= line <= defn.line_end:
                return defn
        # Legacy fallback: DefinitionStatement from flat list
        for defn_stmt in self._legacy_definition_index:
            if defn_stmt.line_start <= line <= defn_stmt.line_end:
                return defn_stmt
        return None

    def _enclosing_legacy_definition(self, line: int) -> Optional[DefinitionStatement]:
        """Legacy fallback: find DefinitionStatement from flat list.

        Used during the transition period before blocks are created by the analyzer.
        """
        for defn in self._legacy_definition_index:
            if defn.line_start <= line <= defn.line_end:
                return defn
        return None

    def block_at(self, line: int) -> Optional[SemanticBlock]:
        """Get the most specific (smallest range) block at a given line. O(1)."""
        return self._block_line_index.get(line)

    # --- Node-based parent walks (use SemanticNode.parent back-pointer) ---

    @staticmethod
    def enclosing_block_of_kind(
        node: SemanticNode,
        kinds: FrozenSet[NodeKind],
    ) -> Optional[SemanticBlock]:
        """Walk parent chain from `node` upward and return the first
        SemanticBlock whose kind is in `kinds`, or None if no match exists
        before reaching the root.

        Use this for control-flow / section lookups when you already have a
        node (e.g. from `statement_at()`) and don't want to round-trip
        through a line-based query.
        """
        current = node.parent
        while current is not None:
            if isinstance(current, SemanticBlock) and current.kind in kinds:
                return current
            current = current.parent
        return None

    @staticmethod
    def enclosing_definition_block(node: SemanticNode) -> Optional[DefinitionBlock]:
        """Walk parent chain and return the enclosing DefinitionBlock
        (TestCase / Keyword), or None if `node` is at file level (e.g. an
        import statement or a section-header).

        Cheaper than `enclosing_definition(line)` when you already have the
        node — no line-range scan, just parent pointer hops.
        """
        current = node.parent
        while current is not None:
            if isinstance(current, DefinitionBlock):
                return current
            current = current.parent
        return None

    @staticmethod
    def enclosing_section(node: SemanticNode) -> Optional[SemanticBlock]:
        """Walk parent chain and return the enclosing section block
        (SETTING / TESTCASE / KEYWORD / VARIABLE / COMMENT / INVALID),
        or None if `node` is outside any section (i.e. on the FILE root)."""
        return SemanticModel.enclosing_block_of_kind(node, _SECTION_KINDS)

    @staticmethod
    def path_from_root(node: SemanticNode) -> List[SemanticNode]:
        """Return the chain `[root, ..., node]` by walking parents.

        Useful for breadcrumb UI, debugging, and tests asserting structural
        placement without depending on line ranges.
        """
        chain: List[SemanticNode] = [node]
        current = node.parent
        while current is not None:
            chain.append(current)
            current = current.parent
        chain.reverse()
        return chain

    def find_variable(
        self,
        name: str,
        line: int,
        col: Optional[int] = None,
        skip_commandline_variables: bool = False,
        skip_local_variables: bool = False,
        extended: bool = True,
    ) -> Optional["VariableDefinition"]:
        """Position-aware variable lookup. Replaces ScopeTree.find_variable().

        Handles Extended Variable Syntax and Index Access automatically:
        - ``${obj.attr}`` → strips ``.attr`` → looks up ``${obj}``
        - ``${var}[0]`` → strips ``[0]`` → looks up ``${var}``
        - ``${SPACE * 5}`` → strips `` * 5`` → looks up ``${SPACE}``
        - ``${{expr}}`` → inline Python expression, no variable lookup

        ``extended=False`` disables the extended-syntax stripping — the raw
        lookup the legacy resolution performs before its extended fallback.

        When ``col`` is given, visibility on the *defining* line is
        column-aware like the legacy scope tree: arguments become visible
        after their defining cell, assign targets from the start of their
        defining name.

        Search order:
        1. Environment variables (``%{NAME}``, ``%{NAME=default}``)
        2. Block-local variables (visible_from_line <= line) in enclosing definition
        3. File-scope variables (command-line, own, imported, builtin)
        """
        from ..entities import (
            ArgumentDefinition,
            EmbeddedArgumentDefinition,
            EnvironmentVariableDefinition,
        )

        if name[:2] == "%{" and name[-1:] == "}":
            var_name, sep, default_value = name[2:-1].partition("=")
            return EnvironmentVariableDefinition(
                0,
                0,
                0,
                0,
                "",
                f"%{{{var_name}}}",
                None,
                default_value=default_value if sep else None,
            )

        base_name = self._normalize_variable_name(name, extended=extended)
        if base_name is None:
            return None

        if not skip_local_variables:
            definition = self.enclosing_definition(line)
            if definition is not None:
                for var_def, visible_from in reversed(definition.local_variables):
                    if visible_from > line:
                        continue
                    if col is not None and visible_from == line and var_def.line_no == line:
                        if isinstance(var_def, ArgumentDefinition) and not isinstance(
                            var_def, EmbeddedArgumentDefinition
                        ):
                            # Legacy registers `[Arguments]` definitions
                            # visible from the end of their defining cell;
                            # everything else (assigns, embedded arguments)
                            # from the start of the defining name.
                            boundary = self._defining_cell_end(var_def, line)
                        else:
                            boundary = var_def.col_offset or 0
                        if col < boundary:
                            continue
                    if var_def.matcher == base_name:
                        return var_def

        if self.file_scope is not None:
            for var_def in self.file_scope.iter_all():
                if skip_commandline_variables and var_def in self.file_scope.command_line_variables:
                    continue
                if var_def.matcher == base_name:
                    return var_def

        return None

    def _defining_cell_end(self, var_def: "VariableDefinition", line: int) -> int:
        """End column of the statement cell containing a definition's name —
        the column from which legacy makes an argument visible on its own
        defining line."""
        stmt = self.statement_at(line)
        if stmt is not None and var_def.col_offset is not None:
            for token in stmt.tokens:
                if token.line == line and token.col_offset <= var_def.col_offset < token.col_offset + token.length:
                    return token.col_offset + token.length
        # Fallback: end of the stripped name plus its closing brace.
        return (var_def.end_col_offset or 0) + 1

    @staticmethod
    def _normalize_variable_name(name: str, extended: bool = True) -> Optional[str]:
        """Strip Extended Syntax, Index Access, and Expression syntax
        to recover the base variable name for lookup.

        Returns None for inline Python expressions (``${{...}}``).
        """
        if not name:
            return None

        # Inline Python expression — no variable to look up
        if name.startswith("${{") and name.endswith("}}"):
            return None

        # Strip index access: ${var}[0][key] → ${var}
        base = name
        while base.endswith("]"):
            bracket_start = base.rfind("[")
            if bracket_start < 0:
                break
            base = base[:bracket_start]

        # Strip extended syntax inside braces: ${obj.attr} → ${obj}. Like the
        # legacy matcher, extended syntax starts at the first character that is
        # neither a word character nor whitespace — a space alone is part of
        # the name (`${name with space}`).
        if extended and base.startswith(("${", "@{", "&{", "%{")):
            inner = base[2:-1]
            extended_match = _MATCH_EXTENDED.match(inner)
            if extended_match is not None:
                prefix = base[:2]
                return f"{prefix}{extended_match.group(1).strip()}}}"
        return base

    def get_variables_at(
        self,
        line: int,
        skip_commandline_variables: bool = False,
    ) -> Dict["VariableMatcher", "VariableDefinition"]:
        """Get all available variables at a position. Replaces ScopeTree.get_variable_matchers()."""
        result: Dict["VariableMatcher", "VariableDefinition"] = {}

        # File-scope variables first (lower precedence)
        if self.file_scope is not None:
            for var_def in self.file_scope.iter_all():
                if skip_commandline_variables and var_def in self.file_scope.command_line_variables:
                    continue
                result[var_def.matcher] = var_def

        # Block-local variables override (higher precedence)
        definition = self.enclosing_definition(line)
        if definition is not None:
            for var_def, visible_from in definition.local_variables:
                if visible_from <= line:
                    result[var_def.matcher] = var_def

        return result
