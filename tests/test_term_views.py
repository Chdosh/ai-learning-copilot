"""P1 高价值知识视图：查询契约与真实排序样本（方案 docs/personal_knowledge_base_plan.md §6）。

只锁生产真正走得到的查询路径：术语本用的是 ``view="all", sort="latest"``。
focus / current_direction / ranked / oldest 等分支当前没有任何 UI 入口，
它们的排序与折叠契约不再由测试锁定。
"""
from __future__ import annotations

from pathlib import Path

import pytest

from app.services.history_store import HistoryStore
from app.services.knowledge_base import (
    KnowledgeBase,
    KnowledgeIngest,
    TermPage,
    TermQuery,
    TermViewItem,
)

TOPIC = {
    "Polymorphism": "多态",
    "Vector": "向量",
    "HTTP": "超文本传输协议",
    "ORM": "对象关系映射",
}


def _kb(tmp_path: Path) -> KnowledgeBase:
    return KnowledgeBase(HistoryStore(db_path=tmp_path / "test.db"))


def _capture(kb: KnowledgeBase, context_id: int | None = None) -> int:
    return kb.store.save_capture(
        image_path="/t.png",
        source_text="text",
        translation="翻译",
        explanation="解释",
        context_id=context_id,
    )


def _set_capture_time(kb: KnowledgeBase, capture_id: int, created_at: str) -> None:
    with kb.store._connect() as conn:
        conn.execute(
            "UPDATE captures SET created_at = ? WHERE id = ?",
            (created_at, capture_id),
        )


def _ingest_term(
    kb: KnowledgeBase,
    term: str,
    domain: str = "通用",
    capture_id: int | None = None,
    chinese_name: str = "",
) -> int:
    result = kb.ingest(
        KnowledgeIngest(
            capture_id=capture_id,
            terms=[{"term": term, "chinese_name": chinese_name or term}],
            domain=domain,
        )
    )
    return result.term_ids[0]


def _ingest_basic_many_times(kb: KnowledgeBase, term: str, times: int) -> int:
    term_id = 0
    for _ in range(times):
        capture_id = _capture(kb)
        term_id = _ingest_term(kb, term, domain="通用", capture_id=capture_id)
    return term_id


def test_query_terms_returns_term_page(tmp_path: Path) -> None:
    kb = _kb(tmp_path)
    _ingest_term(kb, "Vector", domain="编程", capture_id=_capture(kb))
    page = kb.query_terms(TermQuery(view="all"))
    assert isinstance(page, TermPage)
    assert len(page.items) == 1
    item = page.items[0]
    assert isinstance(item, TermViewItem)
    assert item.source_count == 1
    assert item.reasons


def test_time_sort_defaults_latest_and_can_switch_to_oldest(tmp_path: Path) -> None:
    kb = _kb(tmp_path)
    old_capture = _capture(kb)
    _ingest_term(kb, "OldTerm", domain="编程", capture_id=old_capture)
    _set_capture_time(kb, old_capture, "2026-01-01T00:00:00")
    new_capture = _capture(kb)
    _ingest_term(kb, "NewTerm", domain="编程", capture_id=new_capture)
    _set_capture_time(kb, new_capture, "2026-02-01T00:00:00")

    latest = kb.query_terms(TermQuery(view="all"))
    oldest = kb.query_terms(TermQuery(view="all", sort="oldest"))

    assert [item.term.term for item in latest.items] == ["NewTerm", "OldTerm"]
    assert [item.term.term for item in oldest.items] == ["OldTerm", "NewTerm"]


def test_time_range_filters_by_latest_real_learning_time(tmp_path: Path) -> None:
    kb = _kb(tmp_path)
    old_capture = _capture(kb)
    _ingest_term(kb, "OldTerm", domain="编程", capture_id=old_capture)
    _set_capture_time(kb, old_capture, "2026-01-01T00:00:00")
    new_capture = _capture(kb)
    _ingest_term(kb, "NewTerm", domain="编程", capture_id=new_capture)
    _set_capture_time(kb, new_capture, "2026-02-01T00:00:00")

    page = kb.query_terms(
        TermQuery(view="all", since_at="2026-01-15T00:00:00")
    )

    assert [item.term.term for item in page.items] == ["NewTerm"]
    assert page.total == 1


def test_all_view_returns_basic_words_without_signals(tmp_path: Path) -> None:
    kb = _kb(tmp_path)
    _ingest_basic_many_times(kb, "if", times=3)

    page = kb.query_terms(TermQuery(view="all"))
    assert {item.term.term for item in page.items} == {"if"}


def test_pagination_stable_and_complete(tmp_path: Path) -> None:
    kb = _kb(tmp_path)
    for name in sorted(TOPIC):
        _ingest_term(kb, name, domain="编程")

    first = kb.query_terms(TermQuery(view="all", limit=2, offset=0))
    second = kb.query_terms(TermQuery(view="all", limit=2, offset=2))
    third = kb.query_terms(TermQuery(view="all", limit=2, offset=4))
    paged = first.items + second.items + third.items
    ids = [item.term.id for item in paged]
    assert len(ids) == len(set(ids))  # 无重复
    assert len(paged) == 4  # 无跳项


def test_domain_counts_ignore_domain_filter_while_items_do_not(tmp_path: Path) -> None:
    kb = _kb(tmp_path)
    _ingest_term(kb, "Vector", domain="编程")
    _ingest_term(kb, "ORM", domain="数据库")

    page = kb.query_terms(TermQuery(view="all", domain="编程"))
    assert [item.term.term for item in page.items] == ["Vector"]
    assert page.total == 1
    counts = dict(page.domain_counts)
    assert counts == {"编程": 1, "数据库": 1}


@pytest.mark.parametrize(
    "query",
    [
        TermQuery(view="bogus"),
        TermQuery(sort="bogus"),
        TermQuery(since_at="not-a-time"),
        TermQuery(limit=0),
        TermQuery(limit=-1),
        TermQuery(offset=-1),
    ],
)
def test_query_terms_rejects_invalid_parameters(tmp_path: Path, query: TermQuery) -> None:
    kb = _kb(tmp_path)
    with pytest.raises(ValueError):
        kb.query_terms(query)
