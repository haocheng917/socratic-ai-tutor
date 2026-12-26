import copy

from socratic_ai_tutor.services.oss import StorageService


def _get(msg, key, default=None):
    if isinstance(msg, dict):
        return msg.get(key, default)
    return getattr(msg, key, default)


def resolve_messages_urls(messages: list, is_for_model: bool) -> list[dict]:
    new_messages = []

    for msg in messages:
        item = {
            "role": _get(msg, "role"),
        }

        content = _get(msg, "content")
        if content:
            content = copy.deepcopy(content)

            if isinstance(content, list):
                for part in content:
                    if part.get("type") != "image_url":
                        continue
                    part["image_url"]["url"] = StorageService.get_cached_url(
                        part["image_url"]["url"]
                    )

            item["content"] = content

        if is_for_model:
            if _get(msg, "tool_calls"):
                item["tool_calls"] = _get(msg, "tool_calls")
            if _get(msg, "tool_call_id"):
                item["tool_call_id"] = _get(msg, "tool_call_id")
            if _get(msg, "reasoning_content"):
                item["reasoning_content"] = _get(msg, "reasoning_content")
        else:
            if _get(msg, "event"):
                item["event"] = _get(msg, "event")

        new_messages.append(item)

    return new_messages
