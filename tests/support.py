"""测试共享的最小搭建工具：避免各契约测试文件复制同一份 helper。"""
from __future__ import annotations

from pathlib import Path

from app.services.history_store import HistoryStore
from app.services.knowledge_base import KnowledgeBase, KnowledgeIngest


def make_store(tmp_path: Path, db_name: str = "test.db") -> HistoryStore:
    return HistoryStore(db_path=tmp_path / db_name)


def make_capture(
    store: HistoryStore,
    source_text: str,
    domain: str = "通用",
    context_id: int | None = None,
) -> int:
    return store.save_capture(
        image_path="",
        source_text=source_text,
        translation="",
        explanation="",
        domain=domain,
        context_id=context_id,
    )


def ingest_term(
    store: HistoryStore, capture_id: int, term: str, domain: str = "通用"
) -> None:
    KnowledgeBase(store).ingest(
        KnowledgeIngest(
            capture_id=capture_id,
            terms=[{"term": term, "chinese_name": f"{term} 中文", "domain": domain}],
            domain=domain,
        )
    )


def term_id_of(store: HistoryStore, term: str) -> int:
    match = next(item for item in store.list_terms() if item.term == term)
    return match.id
