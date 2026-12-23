"""P1.5-D 延伸推荐契约测试（docs/personal_knowledge_base_plan.md §7.3）。

锁定候选来源（只认真实来源事实）、证据强度排序、理由格式与持久忽略；
不接 embedding、不写入正式术语。
"""
from __future__ import annotations

from pathlib import Path

from app.services.history_store import HistoryStore
from app.services.knowledge_base import (
    KnowledgeBase,
    KnowledgeIngest,
    RecommendationQuery,
    TipQuery,
)
from support import (
    ingest_term as _ingest,
    make_capture as _capture,
    make_store as _store,
    term_id_of as _term_id,
)


def test_bridge_recommendation_via_second_hop(tmp_path: Path) -> None:
    """termA-termB 共现于 capture1，termB-termC 共现于 capture2，A-C 无直接共现 → 推荐 C。"""
    store = _store(tmp_path)
    kb = KnowledgeBase(store)
    first = _capture(store, "termA with termB", domain="AI概念")
    second = _capture(store, "termB with termC", domain="AI概念")
    _ingest(store, first, "termA", domain="AI概念")
    _ingest(store, first, "termB", domain="AI概念")
    _ingest(store, second, "termB", domain="AI概念")
    _ingest(store, second, "termC", domain="AI概念")

    page = kb.query_recommendations(
        RecommendationQuery(term_id=_term_id(store, "termA"), limit=5)
    )
    bridge_items = [item for item in page.items if item.kind == "bridge"]
    assert bridge_items
    assert bridge_items[0].term is not None
    assert bridge_items[0].term.term == "termC"
    assert "termB" in bridge_items[0].reason


def test_direct_co_occurrence_is_not_bridge_recommendation(tmp_path: Path) -> None:
    """直接共现属于"相关知识"，绝不能作为延伸推荐重复出现。"""
    store = _store(tmp_path)
    kb = KnowledgeBase(store)
    capture_id = _capture(store, "termA with termC directly", domain="AI概念")
    _ingest(store, capture_id, "termA", domain="AI概念")
    _ingest(store, capture_id, "termC", domain="AI概念")

    page = kb.query_recommendations(
        RecommendationQuery(term_id=_term_id(store, "termA"), limit=5)
    )
    assert all(item.kind != "bridge" for item in page.items)


def test_direction_recommendation_without_direct_link(tmp_path: Path) -> None:
    store = _store(tmp_path)
    kb = KnowledgeBase(store)
    context_id = store.save_context(name="生物", domain="生物", scene="通用")
    shared = _capture(store, "termA alone", domain="生物", context_id=context_id)
    other = _capture(store, "termD in same direction", domain="生物", context_id=context_id)
    _ingest(store, shared, "termA", domain="生物")
    _ingest(store, other, "termD", domain="生物")

    page = kb.query_recommendations(
        RecommendationQuery(
            term_id=_term_id(store, "termA"),
            current_context_id=context_id,
            effective_domain="生物",
            limit=10,
        )
    )
    direction_items = [item for item in page.items if item.kind == "direction"]
    assert direction_items
    assert direction_items[0].term.term == "termD"
    assert "同一学习方向" in direction_items[0].reason


def test_domain_recommendation_prefers_valuable_terms(tmp_path: Path) -> None:
    store = _store(tmp_path)
    kb = KnowledgeBase(store)
    capture_id = _capture(store, "termA source", domain="AI概念")
    _ingest(store, capture_id, "termA", domain="AI概念")
    # 同领域两个术语：收藏的优先
    low_id = store.save_term(term="plain", chinese_name="普通", domain="AI概念")
    high_id = store.save_term(term="premium", chinese_name="优质", domain="AI概念")
    kb.set_favorite(high_id, favorite=True)

    page = kb.query_recommendations(
        RecommendationQuery(term_id=_term_id(store, "termA"), limit=10)
    )
    domain_items = [item for item in page.items if item.kind == "domain"]
    assert domain_items
    assert domain_items[0].term.term == "premium"
    assert "同属 AI概念 领域" in domain_items[0].reason
    assert domain_items[0].term.id == high_id
    assert low_id != high_id


def test_tip_recommendation_from_pending_tips(tmp_path: Path) -> None:
    store = _store(tmp_path)
    kb = KnowledgeBase(store)
    capture_id = _capture(store, "termA source", domain="AI概念")
    _ingest(store, capture_id, "termA", domain="AI概念")
    kb.ingest(
        KnowledgeIngest(
            capture_id=capture_id,
            terms=[],
            learning_tip="延伸概念：正则化——防止过拟合",
            domain="AI概念",
        )
    )

    page = kb.query_recommendations(
        RecommendationQuery(term_id=_term_id(store, "termA"), limit=10)
    )
    tip_items = [item for item in page.items if item.kind == "tip"]
    assert tip_items
    assert "正则化" in tip_items[0].reason
    assert tip_items[0].tip_id is not None


def test_same_learning_tip_from_multiple_captures_is_recommended_once(
    tmp_path: Path,
) -> None:
    """模型在不同学习记录里给出同一建议时，推荐区不应重复展示。"""
    store = _store(tmp_path)
    kb = KnowledgeBase(store)
    first = _capture(store, "termA first source", domain="AI概念")
    second = _capture(store, "termA second source", domain="AI概念")
    _ingest(store, first, "termA", domain="AI概念")

    results = [
        kb.ingest(
            KnowledgeIngest(
                capture_id=capture_id,
                terms=[],
                learning_tip="延伸概念：正则化——防止过拟合",
                domain="AI概念",
            )
        )
        for capture_id in (first, second)
    ]

    assert results[0].tip_id == results[1].tip_id
    assert len(kb.list_tips(TipQuery(status="pending", domain="AI概念"))) == 1

    page = kb.query_recommendations(
        RecommendationQuery(term_id=_term_id(store, "termA"), limit=10)
    )
    matching = [
        item
        for item in page.items
        if item.kind == "tip" and "正则化" in item.reason
    ]
    assert len(matching) == 1


def test_legacy_duplicate_learning_tips_close_as_one_task(tmp_path: Path) -> None:
    """旧库已有重复行时，列表折叠且一次忽略会收口整组 pending 项。"""
    store = _store(tmp_path)
    kb = KnowledgeBase(store)
    first = _capture(store, "first source", domain="AI概念")
    second = _capture(store, "second source", domain="AI概念")
    content = "延伸概念：正则化——防止过拟合"
    with store._connect() as conn:
        conn.execute(
            """
            INSERT INTO learning_tips(capture_id, context_id, domain, content, tip_type, status, created_at)
            VALUES (?, NULL, 'AI概念', ?, 'followup', 'pending', '2026-08-01T10:00:00')
            """,
            (first, content),
        )
        newest_id = int(
            conn.execute(
                """
                INSERT INTO learning_tips(capture_id, context_id, domain, content, tip_type, status, created_at)
                VALUES (?, NULL, 'AI概念', ?, 'followup', 'pending', '2026-08-02T10:00:00')
                """,
                (second, content),
            ).lastrowid
            or 0
        )

    tips = kb.list_tips(TipQuery(status="pending", domain="AI概念"))
    assert [tip.id for tip in tips] == [newest_id]

    kb.ignore_recommendation(tip_id=newest_id)

    assert kb.list_tips(TipQuery(status="pending", domain="AI概念")) == []
    assert len(kb.list_tips(TipQuery(status="ignored", domain="AI概念"))) == 1


def test_same_learning_tip_in_different_domains_stays_separate(tmp_path: Path) -> None:
    store = _store(tmp_path)
    kb = KnowledgeBase(store)
    first = _capture(store, "AI source", domain="AI概念")
    second = _capture(store, "biology source", domain="生物")

    ai_tip = kb.ingest(
        KnowledgeIngest(
            capture_id=first,
            learning_tip="回看基础概念",
            domain="AI概念",
        )
    )
    biology_tip = kb.ingest(
        KnowledgeIngest(
            capture_id=second,
            learning_tip="回看基础概念",
            domain="生物",
        )
    )

    assert ai_tip.tip_id != biology_tip.tip_id
    assert len(kb.list_tips(TipQuery(status="pending"))) == 2


def test_ignored_recommendation_is_persistent(tmp_path: Path) -> None:
    store = _store(tmp_path)
    kb = KnowledgeBase(store)
    first = _capture(store, "termA with termB", domain="AI概念")
    second = _capture(store, "termB with termC", domain="AI概念")
    _ingest(store, first, "termA", domain="AI概念")
    _ingest(store, first, "termB", domain="AI概念")
    _ingest(store, second, "termB", domain="AI概念")
    _ingest(store, second, "termC", domain="AI概念")
    bridge_id = _term_id(store, "termC")

    before = kb.query_recommendations(
        RecommendationQuery(term_id=_term_id(store, "termA"), limit=10)
    )
    assert any(item.term and item.term.id == bridge_id for item in before.items)

    kb.ignore_recommendation(term_id=bridge_id)
    after = kb.query_recommendations(
        RecommendationQuery(term_id=_term_id(store, "termA"), limit=10)
    )
    assert all(
        item.term is None or item.term.id != bridge_id for item in after.items
    )

    # 新实例（模拟重启）依然生效
    reopened = KnowledgeBase(HistoryStore(db_path=store.db_path))
    page = reopened.query_recommendations(
        RecommendationQuery(term_id=_term_id(store, "termA"), limit=10)
    )
    assert all(
        item.term is None or item.term.id != bridge_id for item in page.items
    )


def test_evidence_order_bridge_before_direction_before_domain(tmp_path: Path) -> None:
    store = _store(tmp_path)
    kb = KnowledgeBase(store)
    context_id = store.save_context(name="生物", domain="生物", scene="通用")
    first = _capture(store, "termA with termB", domain="生物", context_id=context_id)
    second = _capture(store, "termB with termC", domain="生物", context_id=context_id)
    _ingest(store, first, "termA", domain="生物")
    _ingest(store, first, "termB", domain="生物")
    _ingest(store, second, "termB", domain="生物")
    _ingest(store, second, "termC", domain="生物")
    direction_capture = _capture(store, "termD alone", domain="生物", context_id=context_id)
    _ingest(store, direction_capture, "termD", domain="生物")

    page = kb.query_recommendations(
        RecommendationQuery(
            term_id=_term_id(store, "termA"),
            current_context_id=context_id,
            effective_domain="生物",
            limit=10,
        )
    )
    kinds = [item.kind for item in page.items]
    strength = {"bridge": 0, "direction": 1, "domain": 2, "tip": 3}
    assert kinds == sorted(kinds, key=lambda kind: strength[kind])
    assert "bridge" in kinds
    assert "direction" in kinds
