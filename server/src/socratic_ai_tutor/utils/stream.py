import json
import logging

logger = logging.getLogger(__name__)


class StreamMetadataParser:
    START = "<metadata>"
    END = "</metadata>"

    def __init__(self):
        self.p = -1
        self.in_metadata = False
        self.metadata = ""

    def feed(self, content: str) -> str:
        res = ""
        for c in content:
            if self.in_metadata:
                if c == self.END[self.p + 1]:
                    self.p += 1
                    if self.p == len(self.END) - 1:
                        self.in_metadata = False
                        self.p = -1
                else:
                    if self.p >= 0:
                        self.metadata += self.END[:self.p + 1]
                    self.p = -1

                    if c == self.END[0]:
                        self.p += 1
                    else:
                        self.metadata += c

            else:
                if c == self.START[self.p + 1]:
                    self.p += 1
                    if self.p == len(self.START) - 1:
                        self.in_metadata = True
                        self.p = -1
                else:
                    if self.p >= 0:
                        res += self.START[:self.p + 1]
                    self.p = -1

                    if c == self.START[0]:
                        self.p += 1
                    else:
                        res += c

        return res

    def flush(self) -> str:
        """流结束时调用：把还卡在缓冲区里等前缀的字符交还出去。"""
        if self.p < 0:
            return ""
        if self.in_metadata:
            self.metadata += self.END[:self.p + 1]
            self.p = -1
            return ""
        pending = self.START[:self.p + 1]
        self.p = -1
        return pending

    def get_metadata(self) -> dict:
        if self.metadata:
            try:
                return json.loads(self.metadata)
            except (json.JSONDecodeError, TypeError):
                logger.warning("metadata 解析失败: %r", self.metadata)
                return {}
        else:
            return {'knowledge_gaps': []}
