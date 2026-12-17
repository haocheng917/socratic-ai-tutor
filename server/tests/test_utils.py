from datetime import UTC, datetime, timedelta

import pytest

from socratic_ai_tutor.schema.auth import validate_phone_number
from socratic_ai_tutor.services.membership import convert_membership_time
from socratic_ai_tutor.utils.stream import StreamMetadataParser
from socratic_ai_tutor.utils.time import get_next_reset_time


def test_stream_parser_extracts_metadata_across_chunks():
    parser = StreamMetadataParser()
    content = "你好<metadata>{\"subject\": \"数学\"}</metadata>世界"

    visible = "".join(parser.feed(content[i:i + 3]) for i in range(0, len(content), 3))

    assert visible == "你好世界"
    assert parser.flush() == ""
    assert parser.get_metadata() == {"subject": "数学"}


def test_stream_parser_flushes_pending_prefix():
    parser = StreamMetadataParser()

    assert parser.feed("a<") == "a"
    assert parser.flush() == "<"


def test_stream_parser_returns_empty_metadata_on_invalid_json():
    parser = StreamMetadataParser()
    parser.feed("<metadata>not json</metadata>")

    assert parser.get_metadata() == {}


def test_get_next_reset_time_uses_shanghai_midnight():
    now = datetime(2026, 1, 1, 16, 30, tzinfo=UTC)

    # 上海时间 2026-01-02 00:30，下一次重置是 1/3 零点
    assert get_next_reset_time(now) == datetime(2026, 1, 2, 16, 0, tzinfo=UTC)


def test_convert_membership_time_uses_price_ratio():
    remaining = timedelta(days=10)

    converted = convert_membership_time(remaining, 1000, 10, 1000, 20)

    assert converted == timedelta(days=20)


@pytest.mark.parametrize(
    ("value", "expected"),
    [("13800138000", "13800138000"), ("23800138000", None), ("1380013800", None)],
)
def test_validate_phone_number(value, expected):
    if expected is None:
        with pytest.raises(ValueError):
            validate_phone_number(value)
    else:
        assert validate_phone_number(value) == expected
