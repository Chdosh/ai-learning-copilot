import pytest

from app.services.history_store import HistoryStore
from app.services.settings import SettingsService


def test_contexts_seeded_and_crud(tmp_path) -> None:
    store = HistoryStore(tmp_path / "app.db")

    contexts = store.list_contexts()
    assert any(context.builtin and context.name == "通用" for context in contexts)

    context_id = store.save_context(
        name="生物论文",
        domain="生物",
        scene="学术论文",
        summary="CRISPR 基因编辑 / 细胞生物学",
        instruction="专业名词给中文对照和通俗解释",
    )
    saved = store.get_context(context_id)
    assert saved is not None
    assert saved.name == "生物论文"
    assert saved.domain == "生物"
    assert saved.scene == "学术论文"
    assert saved.summary == "CRISPR 基因编辑 / 细胞生物学"
    assert not saved.builtin

    updated = store.save_context(
        name="生物论文",
        domain="生物",
        scene="学术论文",
        summary="CRISPR 基因编辑 / 细胞生物学 / 转录",
        instruction="专业名词给中文对照和通俗解释",
        context_id=context_id,
    )
    assert updated == context_id
    assert store.get_context(context_id).summary.endswith("转录")

    assert store.delete_context(context_id) is True
    assert store.get_context(context_id) is None


def test_builtin_context_cannot_be_deleted(tmp_path) -> None:
    store = HistoryStore(tmp_path / "app.db")
    builtin = next(context for context in store.list_contexts() if context.builtin)
    assert store.delete_context(builtin.id) is False
    assert store.get_context(builtin.id) is not None


def test_builtin_context_cannot_be_updated(tmp_path) -> None:
    store = HistoryStore(tmp_path / "app.db")
    builtin = next(context for context in store.list_contexts() if context.builtin)
    with pytest.raises(ValueError):
        store.save_context(name="改了", context_id=builtin.id)
    assert store.get_context(builtin.id).name == "通用"


def test_settings_service_quick_context_is_not_a_saved_custom_direction(tmp_path) -> None:
    store = HistoryStore(tmp_path / "app.db")
    service = SettingsService(store)
    service.set_quick_context("医学", "学术论文")

    settings = service.load()
    assert settings.current_context_id is None
    assert service.get_quick_context() == ("医学", "学术论文")
    assert "领域：医学" in settings.context_block
    assert "场景：学术论文" in settings.context_block
    assert not [context for context in store.list_contexts() if not context.builtin]


def test_settings_roundtrip_result_font_size(tmp_path) -> None:
    store = HistoryStore(tmp_path / "app.db")
    service = SettingsService(store)
    settings = service.load()
    settings.result_font_size = 15
    service.save(settings)

    assert service.load().result_font_size == 15


def test_settings_service_bridges_context_record_to_block(tmp_path) -> None:
    store = HistoryStore(tmp_path / "app.db")
    service = SettingsService(store)
    context_id = store.save_context(
        name="生物论文",
        domain="生物",
        scene="学术论文",
        summary="CRISPR 基因编辑",
        instruction="术语给中文对照",
    )
    service.set_current_context(context_id)

    settings = service.load()
    assert settings.current_context_id == context_id
    assert "领域：生物" in settings.context_block
    assert "场景：学术论文" in settings.context_block
    assert "CRISPR 基因编辑" in settings.context_block
    assert "术语给中文对照" in settings.context_block


def test_settings_service_falls_back_to_stored_block(tmp_path) -> None:
    store = HistoryStore(tmp_path / "app.db")
    service = SettingsService(store)
    store.set_setting("context_block", "领域：法律\n场景：合同")

    settings = service.load()
    assert settings.context_block == "领域：法律\n场景：合同"


def test_settings_service_falls_back_when_context_deleted(tmp_path) -> None:
    store = HistoryStore(tmp_path / "app.db")
    service = SettingsService(store)
    context_id = store.save_context(name="临时", domain="法律", scene="合同")
    service.set_current_context(context_id)
    store.delete_context(context_id)

    settings = service.load()
    assert settings.context_block == ""


def test_history_store_saves_and_searches_capture(tmp_path) -> None:
    store = HistoryStore(tmp_path / "app.db")

    capture_id = store.save_capture(
        image_path="capture.png",
        source_text="Token limit exceeded",
        translation="超过 token 限制",
        explanation="内容太长，需要分段。",
        tags=["AI", "报错"],
    )

    record = store.get_capture(capture_id)
    assert record is not None
    assert record.source_text == "Token limit exceeded"
    assert record.tags == ["AI", "报错"]

    results = store.search_captures("token")
    assert len(results) == 1


def test_history_store_conversation_messages(tmp_path) -> None:
    store = HistoryStore(tmp_path / "app.db")
    capture_id = store.save_capture(
        image_path="capture.png",
        source_text="API key",
        translation="API 密钥",
        explanation="用于调用接口的密钥。",
    )

    conversation_id = store.create_conversation(capture_id, title="API key")
    same_id = store.create_conversation(capture_id, title="ignored")
    store.add_message(conversation_id, "user", "这个是什么意思？", mode="custom")
    store.add_message(conversation_id, "assistant", "这是接口密钥。", mode="custom")

    assert same_id == conversation_id
    assert store.get_conversation_id_for_capture(capture_id) == conversation_id
    messages = store.list_messages(conversation_id)
    assert [message.role for message in messages] == ["user", "assistant"]


def test_capture_domain_filter_and_counts(tmp_path) -> None:
    store = HistoryStore(tmp_path / "app.db")
    store.save_capture(
        image_path="",
        source_text="患者临床治疗",
        translation="",
        explanation="",
        domain="医学",
    )
    store.save_capture(
        image_path="",
        source_text="Python exception",
        translation="",
        explanation="",
        domain="编程",
    )
    store.save_capture(
        image_path="",
        source_text="另一个 Python error",
        translation="",
        explanation="",
        domain="编程",
    )

    medical = store.search_captures_advanced(domain="医学")
    assert [record.source_text for record in medical] == ["患者临床治疗"]
    assert store.capture_domain_counts() == [("编程", 2), ("医学", 1)]


