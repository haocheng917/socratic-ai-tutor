import json


class StreamMetadataParser:
    START = "<metadata>"
    END = "</metadata>"

    def __init__(self):
        self.p = -1
        self.in_metadata = False
        self.metadata = ""

    def feed(self, content: str) -> str:
        res = ""
        print(content)
        for c in content:
            if self.in_metadata:
                if c == self.END[self.p + 1]:
                    self.p += 1
                    if self.p == len(self.END) - 1:
                        self.in_metadata = False
                        self.p = -1
                else:
                    if self.p >= 0:
                        self.metadata += self.END[:self.p]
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
                        res += self.START[:self.p]
                    self.p = -1

                    if c == self.START[0]:
                        self.p += 1
                    else:
                        res += c

        return res

    def get_metadata(self) -> dict:
        if self.metadata:
            print("metadata:", repr(self.metadata))
            return json.loads(self.metadata)
        else:
            return {'knowledge_gaps': []}
