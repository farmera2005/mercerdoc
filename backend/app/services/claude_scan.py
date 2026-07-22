"""Classifies and summarizes extracted document text using the Claude API."""

import json

import anthropic

from app.config import get_settings

MAX_INPUT_CHARS = 20_000  # keep scan calls fast and inexpensive

SYSTEM_PROMPT = (
    "You are a document classification assistant for a company records filing system. "
    "Given the text extracted from an uploaded document, respond with ONLY a JSON object "
    '(no markdown fences, no commentary) with this exact shape:\n'
    '{"document_type": "short label, e.g. invoice, contract, HR record, meeting notes", '
    '"summary": "2-3 sentence plain-English summary", '
    '"tags": ["3-8 short lowercase keyword tags"], '
    '"key_entities": ["names, companies, dates, or amounts worth surfacing in search"]}'
)


class ScanResult:
    def __init__(self, document_type: str, summary: str, tags: list[str], key_entities: list[str]):
        self.document_type = document_type
        self.summary = summary
        self.tags = tags
        self.key_entities = key_entities

    def as_summary_text(self) -> str:
        parts = [f"Type: {self.document_type}", self.summary]
        if self.key_entities:
            parts.append("Key entities: " + ", ".join(self.key_entities))
        return "\n".join(p for p in parts if p)


def classify_document(extracted_text: str, filename: str) -> ScanResult:
    settings = get_settings()
    if not settings.anthropic_api_key:
        raise RuntimeError("ANTHROPIC_API_KEY is not configured; AI scanning is unavailable.")

    text_sample = extracted_text[:MAX_INPUT_CHARS]
    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

    message = client.messages.create(
        model=settings.anthropic_model,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": (
                    f"Filename: {filename}\n\n"
                    f"Extracted text:\n{text_sample if text_sample.strip() else '(no text could be extracted)'}"
                ),
            }
        ],
    )

    raw = "".join(block.text for block in message.content if block.type == "text")

    try:
        data = json.loads(raw)
        return ScanResult(
            document_type=str(data.get("document_type", "unknown")),
            summary=str(data.get("summary", "")),
            tags=[str(t).lower() for t in data.get("tags", [])][:8],
            key_entities=[str(e) for e in data.get("key_entities", [])][:10],
        )
    except (json.JSONDecodeError, TypeError):
        return ScanResult(document_type="unknown", summary=raw[:500], tags=[], key_entities=[])
