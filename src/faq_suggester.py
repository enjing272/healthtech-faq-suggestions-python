from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Iterable

from openai import OpenAI


BASE_URL = "https://api.infrai.cc/v1"


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"Infrai request rejected ({status}): {code}")
        self.code = code
        self.detail = detail
        self.status = status


class InfraiHttp:
    def __init__(self, api_key: str):
        self.api_key = api_key

    def post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        for attempt in range(3):
            request = urllib.request.Request(
                BASE_URL + path,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(request, timeout=20) as response:
                    status = response.status
                    envelope = json.loads(response.read().decode("utf-8"))
                    retry_after = None
            except urllib.error.HTTPError as error:
                status = error.code
                envelope = json.loads(error.read().decode("utf-8"))
                retry_after = error.headers.get("Retry-After")
            except urllib.error.URLError as error:
                raise RuntimeError(f"Infrai transport error: {error.reason}") from error
            if status == 429 and attempt < 2:
                delay = float(retry_after) if retry_after and retry_after.isdigit() else 2**attempt
                time.sleep(delay)
                continue
            if not envelope.get("ok"):
                detail = envelope.get("error", {})
                raise InfraiError(str(detail.get("code", "REQUEST_REJECTED")), detail, status)
            return envelope["data"]
        raise RuntimeError("Infrai request did not complete")


@dataclass(frozen=True)
class FaqEntry:
    question: str
    answer: str
    category: str
    safety_level: str = "routine"


@dataclass(frozen=True)
class Suggestion:
    question: str
    answer: str
    category: str
    safety_level: str


class FaqSuggester:
    def __init__(self, entries: Iterable[FaqEntry], api_key: str | None = None):
        self.entries = tuple(entries)
        self.api_key = api_key or os.environ["INFRAI_API_KEY"]
        self.http = InfraiHttp(self.api_key)
        self.openai = OpenAI(api_key=self.api_key, base_url="https://api.infrai.cc/v1")

    def suggest(self, typed_text: str, top_k: int = 3) -> list[Suggestion]:
        if not typed_text.strip():
            return []
        vector_response = self.openai.embeddings.create(model="text-embedding-3-small", input=typed_text)
        embedding = vector_response.data[0].embedding
        candidates = self.http.post(
            "/vector/query",
            {"collection": "healthtech-faq", "embedding": embedding, "top_k": top_k * 2, "filter": {}, "include_metadata": True},
        )
        raw_candidates = candidates.get("matches", candidates if isinstance(candidates, list) else [])
        texts = [item.get("metadata", {}).get("question", "") for item in raw_candidates]
        ranked = self.http.post(
            "/ai/rerank",
            {"query": typed_text, "candidates": texts, "top_k": top_k, "model": "auto", "vendor": "cohere"},
        )
        order = ranked.get("results", ranked if isinstance(ranked, list) else [])
        chosen: list[Suggestion] = []
        for result in order:
            index = int(result.get("index", 0))
            if 0 <= index < len(raw_candidates):
                metadata = raw_candidates[index].get("metadata", {})
                chosen.append(Suggestion(metadata["question"], metadata["answer"], metadata["category"], metadata.get("safety_level", "routine")))
        return prioritize_safety(chosen, top_k)


def prioritize_safety(items: Iterable[Suggestion], limit: int) -> list[Suggestion]:
    ordered = list(items)
    urgent = [item for item in ordered if item.safety_level == "urgent"]
    routine = [item for item in ordered if item.safety_level != "urgent"]
    return (urgent + routine)[:limit]


def main() -> None:
    question = os.environ.get("FAQ_TEXT", "How do I reschedule my appointment?")
    entries = [FaqEntry("How do I reschedule my appointment?", "Open the appointment page and choose a new time.", "appointments")]
    result = FaqSuggester(entries).suggest(question)
    print(json.dumps([item.__dict__ for item in result], indent=2))


if __name__ == "__main__":
    main()
