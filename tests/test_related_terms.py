"""P1.5-C 证据型相关知识契约测试（docs/personal_knowledge_base_plan.md §7.3）。

锁定同 capture 共现的行为契约：证据只来自真实来源事实，不物化 term_pairs，
共同 capture 删除后共享计数同步下降，理由格式冻结。
"""
from __future__ import annotations

from pathlib import Path

from app.services.knowledge_base import KnowledgeBase, RelatedTermQuery
from support import (
    ingest_term as _ingest,
    make_capture as _capture,
    make_store as _store,
    term_id_of as _term_id,
)


def test_shared_capture_links_terms_with_reasons(tmp_path: Path) -> None:
    store = _store(tmp_path)
    kb = KnowledgeBase(store)
    capture_id = _capture(store, "overfitting and regularization", domain="AI概念")
    _ingest(store, capture_id, "overfitting", domain="AI概念")
    _ingest(store, capture_id, "regularization", domain="AI概念")

    page = kb.query_related_terms(
        RelatedTermQuery(term_id=_term_id(store, "overfitting"), limit=5)
    )
    assert [item.term.term for item in page.items] == ["regularization"]
    item = page.items[0]
    assert item.shared_source_count == 1
    assert "AI概念" in item.shared_domains
    assert "共同出现在 1 条学习记录" in item.reasons


def test_shared_count_orders_and_counts_across_captures(tmp_path: Path) -> None:
    store = _store(tmp_path)
    kb = KnowledgeBase(store)
    first = _capture(store, "first shared source", domain="编程")
    second = _capture(store, "second shared source", domain="编程")
    third = _capture(store, "weak link only", domain="编程")
    _ingest(store, first, "target", domain="编程")
    _ingest(store, second, "target", domain="编程")
    _ingest(store, third, "target", domain="编程")
    _ingest(store, first, "strong", domain="编程")
    _ingest(store, second, "strong", domain="编程")
    _ingest(store, third, "weak", domain="编程")

    page = kb.query_related_terms(RelatedTermQuery(term_id=_term_id(store, "target")))
    names = [item.term.term for item in page.items]
    assert names == ["strong", "weak"]
    assert page.items[0].shared_source_count == 2
    assert page.items[1].shared_source_count == 1
    # 多方向事实进入 shared_domains（这里同为编程）
    assert page.items[0].shared_domains == ("编程",)


def test_deleting_shared_capture_reduces_count(tmp_path: Path) -> None:
    store = _store(tmp_path)
    kb = KnowledgeBase(store)
    first = _capture(store, "first shared source", domain="编程")
    second = _capture(store, "second shared source", domain="编程")
    _ingest(store, first, "target", domain="编程")
    _ingest(store, second, "target", domain="编程")
    _ingest(store, first, "peer", domain="编程")
    _ingest(store, second, "peer", domain="编程")

    store.delete_capture(second)
    page = kb.query_related_terms(RelatedTermQuery(term_id=_term_id(store, "target")))
    assert len(page.items) == 1
    assert page.items[0].shared_source_count == 1

    store.delete_capture(first)
    page = kb.query_related_terms(RelatedTermQuery(term_id=_term_id(store, "target")))
    assert page.items == []  # 共同来源归零即消失


