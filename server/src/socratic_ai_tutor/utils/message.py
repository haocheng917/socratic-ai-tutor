import copy

from socratic_ai_tutor.services.oss import StorageService


def resolve_messages_urls(messages: list) -> list[dict]:
    new_messages = []

    for msg in messages:
        if hasattr(msg, 'content'):
            content = copy.deepcopy(msg.content)

            if isinstance(content, list):
                for item in content:
                    if item.get("type") != "image_url":
                        continue

                    item["image_url"]["url"] = StorageService.get_cached_url(
                        item["image_url"]["url"]
                    )

            new_messages.append({
                "role": msg.role,
                "content": content,
            })
        else:
            new_messages.append(msg)

    return new_messages
