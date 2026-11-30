from app.llm import QuotaExhausted


class FakeLLM:
    """Stand-in for app.llm.Gemini: records generate() calls, returns a fixed answer or raises."""

    def __init__(self, answer="Khanison built a fall-detection system.", error=None):
        self.answer, self.error = answer, error
        self.calls = []

    def generate(self, system, prompt):
        self.calls.append((system, prompt))
        if self.error:
            raise self.error
        return self.answer


class FakeIndex:
    def __init__(self):
        self.calls = []

    def search(self, query, section, lang, k=3):
        self.calls.append((query, section, lang))
        return [{"section": section or "projects", "text": "Fall detection: MediaPipe pose + time-series model"}]


def classifier(label, score=0.95):
    async def classify(text):
        return label, score
    return classify


QUOTA = QuotaExhausted("all out")
