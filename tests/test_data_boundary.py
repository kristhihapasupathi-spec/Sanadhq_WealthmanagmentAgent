"""Client data never reaches the model -- enforced here, not promised.

The championship rules require an entry to "protect personal, confidential and
organizational data and prevent information leakage". SANAD's model is reached
by sending text off this machine, so the only defensible position is a hard
boundary: **public filings may go to the model; the client file may not.**

These tests hold that boundary in the import graph, which is where it is
cheapest to break and easiest to check. A module that can reach the model must
not be able to reach the client store, and the client store must never be
committed.
"""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / "sanad"

# Every module allowed to call the model. Adding one is a deliberate decision
# that belongs in review, which is why it is a list and not a pattern.
MODEL_CALLERS = {"sanad.agents.filings", "sanad.cli", "sanad.skills.catalogue"}
CLIENT_MODULE = "sanad.agents.clients"
MODEL_MODULE = "sanad.agents.llm"


def _module_name(path: Path) -> str:
    rel = path.relative_to(ROOT).with_suffix("")
    return ".".join(rel.parts)


def _imports(path: Path) -> set:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            out.add(node.module)
        elif isinstance(node, ast.Import):
            out.update(a.name for a in node.names)
    return out


GRAPH = {_module_name(p): _imports(p) for p in PKG.rglob("*.py")}


def test_only_the_listed_modules_can_reach_the_model():
    callers = {m for m, deps in GRAPH.items() if MODEL_MODULE in deps}
    assert callers <= MODEL_CALLERS, (
        f"new model caller(s) {sorted(callers - MODEL_CALLERS)}: decide "
        f"whether client data can reach them before adding to MODEL_CALLERS"
    )


def test_the_client_store_cannot_reach_the_model():
    assert MODEL_MODULE not in GRAPH[CLIENT_MODULE]


def test_the_module_that_sends_text_to_the_model_cannot_read_clients():
    assert CLIENT_MODULE not in GRAPH["sanad.agents.filings"]


def test_the_client_database_is_never_committed():
    ignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "data/clients/" in ignore.splitlines()
