from __future__ import annotations

import pytest

from app.services.categorizer import auto_categorize
from app.services.history_store import HistoryStore


@pytest.mark.parametrize(
    ("text", "tags", "expected"),
    [
        ("Error: Connection refused by host", [], "报错"),
        ("This is about LLM training and neural networks", [], "AI概念"),
        ("import pandas as pd\ndf = pd.DataFrame()", [], "Python"),
        ("MySQL query failed with SQL syntax error", [], "数据库"),
        ("HTTP 404 Not Found from REST API endpoint", [], "网络"),
        ("README tutorial for installation guide", [], "文档"),
        ("random text", ["Python"], "Python"),
        ("", [], ""),
    ],
)
def test_auto_categorize(text: str, tags: list[str], expected: str) -> None:
    assert auto_categorize(text, tags) == expected


def _store(tmp_path) -> HistoryStore:
    return HistoryStore(db_path=tmp_path / "test.db")


def test_history_store_save_capture_with_category(tmp_path) -> None:
    store = _store(tmp_path)
    capture_id = store.save_capture(
        image_path="/tmp/test.png",
        source_text="test source",
        translation="测试翻译",
        explanation="test explanation",
        tags=["Python", "test"],
        category="Python",
    )
    record = store.get_capture(capture_id)
    assert record is not None
    assert record.category == "Python"
    assert record.tags == ["Python", "test"]


def test_history_store_statistics(tmp_path) -> None:
    store = _store(tmp_path)
    store.save_capture(
        image_path="/tmp/test.png",
        source_text="Error occurred",
        translation="发生错误",
        explanation="解释",
        tags=["报错"],
        category="报错",
    )
    store.save_term(term="Error", chinese_name="错误")

    stats = store.get_statistics()
    assert stats["total_captures"] == 1
    assert stats["total_terms"] >= 1
    assert "报错" in stats["category_distribution"]


def test_history_store_update_capture(tmp_path) -> None:
    store = _store(tmp_path)
    capture_id = store.save_capture(
        image_path="/tmp/fail.png",
        source_text="hello",
        translation="",
        explanation="",
        tags=["待处理"],
        category="",
    )
    ok = store.update_capture(
        capture_id,
        translation="你好",
        explanation="解释",
        tags=["AI"],
        category="AI概念",
    )
    assert ok is True
    record = store.get_capture(capture_id)
    assert record is not None
    assert record.translation == "你好"
    assert record.explanation == "解释"
    assert record.tags == ["AI"]
    assert record.category == "AI概念"
    assert record.image_path == "/tmp/fail.png"
    assert store.update_capture(99999, translation="", explanation="", tags=[], category="") is False


def test_history_store_delete_captures_before(tmp_path) -> None:
    store = _store(tmp_path)
    store.save_capture(
        image_path="/tmp/test.png",
        source_text="test",
        translation="测试",
        explanation="解释",
    )
    assert store.delete_captures_before("2099-01-01") == 1
    assert store.delete_captures_before("2099-01-01") == 0


def test_advanced_search_by_query(tmp_path) -> None:
    store = _store(tmp_path)
    store.save_capture(
        image_path="/tmp/test.png",
        source_text="test query content",
        translation="测试",
        explanation="解释",
        tags=["test"],
        category="Python",
    )
    assert len(store.search_captures_advanced(query="test")) == 1
    assert len(store.search_captures_advanced(query="nonexistent")) == 0


def test_advanced_search_has_category(tmp_path) -> None:
    store = _store(tmp_path)
    store.save_capture(
        image_path="/tmp/test.png",
        source_text="Error occurred",
        translation="错误",
        explanation="解释",
        tags=["error"],
        category="报错",
    )
    store.save_capture(
        image_path="/tmp/test2.png",
        source_text="No category text",
        translation="无分类",
        explanation="解释",
        tags=["test"],
        category="",
    )
    results = store.search_captures_advanced(has_category=True)
    assert len(results) == 1
    assert results[0].category == "报错"


def test_advanced_search_has_followup(tmp_path) -> None:
    store = _store(tmp_path)
    capture_id = store.save_capture(
        image_path="/tmp/test.png",
        source_text="test",
        translation="测试",
        explanation="解释",
    )
    conv_id = store.create_conversation(capture_id, title="test")
    store.add_message(conv_id, "user", "question")
    store.add_message(conv_id, "assistant", '{"answer": "test"}')

    assert len(store.search_captures_advanced(has_followup=True)) == 1


def test_advanced_search_has_followup_excludes_capture_message(tmp_path) -> None:
    store = _store(tmp_path)
    capture_id = store.save_capture(
        image_path="/tmp/test.png",
        source_text="test",
        translation="测试",
        explanation="解释",
    )
    conversation_id = store.create_conversation(capture_id, title="test")
    store.add_message(conversation_id, "user", "test", mode="capture")

    assert store.search_captures_advanced(has_followup=True) == []
