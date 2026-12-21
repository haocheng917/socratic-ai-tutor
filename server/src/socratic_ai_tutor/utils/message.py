import copy

from socratic_ai_tutor.services.oss import StorageService


def resolve_messages_urls(messages: list) -> list[dict]:
    new_messages = []

    for msg in messages:
        if not hasattr(msg, "content"):
            new_messages.append(msg)
            continue

        content = copy.deepcopy(msg.content)

        if isinstance(content, list):
            for item in content:
                if item.get("type") != "image_url":
                    continue
                item["image_url"]["url"] = StorageService.get_cached_url(
                    item["image_url"]["url"]
                )

        item = {
            "role": msg.role,
            "content": content,
        }

        if getattr(msg, "tool_calls", None):
            item["tool_calls"] = msg.tool_calls
        if getattr(msg, "tool_call_id", None):
            item["tool_call_id"] = msg.tool_call_id
        if getattr(msg, "reasoning_content", None):
            item["reasoning_content"] = msg.reasoning_content

        new_messages.append(item)

    return new_messages
