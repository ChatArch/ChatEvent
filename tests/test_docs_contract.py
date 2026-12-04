from pathlib import Path

from chatevent.cli import render_cli_tree


DOC_PATHS = [
    Path("README.md"),
    Path("README.en.md"),
    Path("docs/index.md"),
    Path("docs/index.en.md"),
    Path("docs/quickstart.md"),
    Path("docs/quickstart.en.md"),
    Path("docs/triggers.md"),
    Path("docs/triggers.en.md"),
    Path("docs/reference.md"),
    Path("docs/reference.en.md"),
    Path("docs/cli-tree.md"),
    Path("docs/cli-tree.en.md"),
]


def test_docs_use_chatarch_internal_defaults() -> None:
    combined = "\n".join(path.read_text(encoding="utf-8") for path in DOC_PATHS)

    assert "0.1.0.dev0" not in combined
    assert "--db ./events.db" not in combined
    assert "/home/zhihong/Playground/projects/08-18-chatevent/playground" not in combined
    assert "不提供唤醒派发" not in combined
    assert "does not dispatch wakeups" not in combined
    assert "$CHATARCH_HOME/chatevent/events.db" in combined
    assert "~/.chatarch/chatevent/events.db" in combined
    assert "chatevent paths --json" in combined
    assert "chatevent --tree" in combined
    assert "chatevent --tree-brief" in combined


def test_cli_tree_docs_match_executed_cli_tree() -> None:
    tree = render_cli_tree().strip()
    assert tree in Path("docs/cli-tree.md").read_text(encoding="utf-8")
    assert tree in Path("docs/cli-tree.en.md").read_text(encoding="utf-8")
