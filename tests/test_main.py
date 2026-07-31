import asyncio

import main


def test_health_endpoint():
    response = asyncio.run(main.health())
    assert response == {
        "status": "ok",
        "service": "hermes-bridge",
        "version": "3.0.0",
    }


def test_verify_ak_fails_closed_without_real_key(monkeypatch):
    monkeypatch.setattr(main, "ROKID_AK", "your-ak-here")
    assert main.verify_ak(None, None, {}) is False
    assert main.verify_ak("Bearer your-ak-here", None, {}) is False


def test_verify_ak_accepts_supported_locations(monkeypatch):
    key = "a-secure-test-key-with-enough-length"
    monkeypatch.setattr(main, "ROKID_AK", key)
    assert main.verify_ak(f"Bearer {key}", None, {}) is True
    assert main.verify_ak(None, key, {}) is True
    assert main.verify_ak(None, None, {"ak": key}) is True
    assert main.verify_ak("Bearer wrong", None, {}) is False


def test_sse_format_matches_lingzhu_protocol():
    result = main.format_lingzhu_sse({"answer_stream": "你好", "is_finish": False})
    assert result.startswith("event:message\ndata:")
    assert '"answer_stream": "你好"' in result
    assert result.endswith("\n\n")


def test_voice_markdown_cleanup():
    cleaned = main.strip_markdown_for_voice("## 标题\n- **第一项**\n- [第二项](https://example.com)")
    assert "#" not in cleaned
    assert "**" not in cleaned
    assert "https://" not in cleaned
    assert "第一项" in cleaned
    assert "第二项" in cleaned


def test_metadata_context_uses_available_fields():
    result = main.build_context_from_metadata(
        {"current_time": "2026-08-01 12:00", "weather": "晴", "battery": "80"}
    )
    assert "当前时间: 2026-08-01 12:00" in result
    assert "天气: 晴" in result
    assert "电量: 80%" in result
