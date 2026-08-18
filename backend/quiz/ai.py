import json
import re
import unicodedata
from difflib import SequenceMatcher
from typing import Any

import httpx
import structlog
from django.conf import settings

from .serializers import GeneratedQuizPayloadSerializer

logger = structlog.get_logger(__name__)


class QuizAIError(Exception):
    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(message)


class QuizAIResponseError(QuizAIError):
    pass


def _normalized_text(value: str) -> str:
    value = unicodedata.normalize("NFKD", value.casefold())
    value = "".join(char for char in value if not unicodedata.combining(char))
    return " ".join(re.findall(r"[a-z0-9]+", value))


def questions_are_similar(first: str, second: str) -> bool:
    normalized_first = _normalized_text(first)
    normalized_second = _normalized_text(second)
    if not normalized_first or not normalized_second:
        return False
    if normalized_first == normalized_second:
        return True

    first_tokens = set(normalized_first.split())
    second_tokens = set(normalized_second.split())
    union = first_tokens | second_tokens
    jaccard = len(first_tokens & second_tokens) / len(union) if union else 0
    sequence_ratio = SequenceMatcher(
        None, normalized_first, normalized_second
    ).ratio()
    return jaccard >= 0.82 or sequence_ratio >= 0.9


def _question_type(value: Any) -> str:
    normalized = str(value or "").strip().casefold().replace("-", "_")
    aliases = {
        "single": "single",
        "single_choice": "single",
        "singlechoice": "single",
        "multiple": "multiple",
        "multiple_choice": "multiple",
        "multiplechoice": "multiple",
    }
    return aliases.get(normalized, normalized)


def _normalize_payload(payload: Any) -> dict:
    if not isinstance(payload, dict) or not isinstance(payload.get("questions"), list):
        raise QuizAIResponseError(
            "invalid_response",
            "The AI service returned an invalid question structure.",
        )

    questions = []
    for question_order, raw_question in enumerate(payload["questions"]):
        if not isinstance(raw_question, dict):
            raise QuizAIResponseError(
                "invalid_response",
                "The AI service returned an invalid question structure.",
            )
        raw_choices = raw_question.get("choices")
        if not isinstance(raw_choices, list):
            raw_choices = []
        raw_correct_indexes = raw_question.get("correct_choice_indexes")
        correct_indexes = (
            {
                index
                for index in raw_correct_indexes
                if isinstance(index, int) and not isinstance(index, bool)
            }
            if isinstance(raw_correct_indexes, list)
            else None
        )
        choices = []
        for choice_order, raw_choice in enumerate(raw_choices):
            if not isinstance(raw_choice, dict):
                raise QuizAIResponseError(
                    "invalid_response",
                    "The AI service returned an invalid choice structure.",
                )
            choices.append(
                {
                    "text": raw_choice.get("text"),
                    "is_correct": (
                        choice_order in correct_indexes
                        if correct_indexes is not None
                        else raw_choice.get(
                            "is_correct", raw_choice.get("correct")
                        )
                    ),
                    "order": choice_order,
                }
            )
        questions.append(
            {
                "text": raw_question.get(
                    "text", raw_question.get("questionText")
                ),
                "question_type": _question_type(
                    raw_question.get(
                        "question_type", raw_question.get("questionType")
                    )
                ),
                "points": raw_question.get("points"),
                "explanation": raw_question.get("explanation"),
                "order": question_order,
                "choices": choices,
            }
        )
    return {"questions": questions}


def _validate_generated_payload(
    payload: Any,
    expected_count: int,
    requested_type: str,
    existing_questions: list[str],
) -> dict:
    serializer = GeneratedQuizPayloadSerializer(data=_normalize_payload(payload))
    if not serializer.is_valid():
        logger.warning(
            "quiz_ai_payload_validation_failed",
            validation_errors=serializer.errors,
        )
        raise QuizAIResponseError(
            "invalid_response",
            "One or more generated questions had missing fields or an invalid number of correct choices.",
        )
    validated = serializer.validated_data
    if len(validated["questions"]) != expected_count:
        raise QuizAIResponseError(
            "invalid_question_count",
            f"The AI service returned {len(validated['questions'])} questions instead of {expected_count}.",
        )

    if requested_type != "mixed" and any(
        question["question_type"] != requested_type
        for question in validated["questions"]
    ):
        raise QuizAIResponseError(
            "invalid_question_type",
            "The AI service returned a question with an unexpected type.",
        )

    accepted_texts = [text for text in existing_questions if text.strip()]
    for question in validated["questions"]:
        if any(
            questions_are_similar(question["text"], previous)
            for previous in accepted_texts
        ):
            raise QuizAIResponseError(
                "duplicate_questions",
                "The AI service returned duplicate or overly similar questions.",
            )
        accepted_texts.append(question["text"])

    return GeneratedQuizPayloadSerializer(validated).data


def _strip_thinking(content: str) -> str:
    return re.sub(
        r"^\s*<think>.*?</think>\s*",
        "",
        content,
        count=1,
        flags=re.DOTALL | re.IGNORECASE,
    ).strip()


class OllamaQuizGenerator:
    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        timeout_seconds: float | None = None,
        max_retries: int | None = None,
        keep_alive: str | None = None,
    ):
        self.base_url = (
            base_url or settings.OLLAMA_BASE_URL
        ).strip().rstrip("/")
        self.model = (model or settings.OLLAMA_MODEL).strip()
        self.timeout_seconds = timeout_seconds or settings.OLLAMA_TIMEOUT_SECONDS
        self.keep_alive = keep_alive or settings.OLLAMA_KEEP_ALIVE
        self.max_retries = (
            settings.OLLAMA_MAX_RETRIES if max_retries is None else max_retries
        )

    def health_check(self) -> dict:
        try:
            response = httpx.get(
                f"{self.base_url}/api/tags",
                timeout=min(self.timeout_seconds, 5),
            )
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError, TypeError):
            return {
                "service_available": False,
                "model_available": False,
                "model": self.model,
                "code": "service_unavailable",
            }

        models = payload.get("models", []) if isinstance(payload, dict) else []
        names = {
            str(model.get("name") or model.get("model") or "").strip()
            for model in models
            if isinstance(model, dict)
        }
        model_available = self.model in names
        return {
            "service_available": True,
            "model_available": model_available,
            "model": self.model,
            "code": "ok" if model_available else "model_unavailable",
        }

    def generate_questions(
        self,
        *,
        topic: str,
        difficulty: str,
        number_of_questions: int,
        question_type: str,
        existing_questions: list[str] | None = None,
    ) -> dict:
        existing_questions = existing_questions or []
        health = self.health_check()
        if not health["service_available"]:
            raise QuizAIError(
                "service_unavailable",
                "AI generation service is temporarily unavailable. You can continue creating the quiz manually.",
            )
        if not health["model_available"]:
            raise QuizAIError(
                "model_unavailable",
                f"The configured AI model '{self.model}' is not available.",
            )

        prompt = self._build_prompt(
            topic=topic,
            difficulty=difficulty,
            number_of_questions=number_of_questions,
            question_type=question_type,
            existing_questions=existing_questions,
        )
        last_error: QuizAIError | None = None
        for attempt in range(self.max_retries + 1):
            try:
                payload = self._request(
                    prompt,
                    attempt=attempt,
                    expected_count=number_of_questions,
                    requested_type=question_type,
                    retry_reason=last_error.message if last_error else "",
                )
                return _validate_generated_payload(
                    payload,
                    number_of_questions,
                    question_type,
                    existing_questions,
                )
            except QuizAIResponseError as error:
                last_error = error
                logger.warning(
                    "quiz_ai_invalid_response",
                    code=error.code,
                    attempt=attempt + 1,
                )
            except QuizAIError as error:
                logger.warning(
                    "quiz_ai_request_failed",
                    code=error.code,
                    attempt=attempt + 1,
                )
                # Retrying a local network timeout doubles the wait without fixing
                # malformed output, which is the only recoverable failure here.
                raise

        raise last_error or QuizAIError(
            "generation_failed", "The AI service could not generate questions."
        )

    def _request(
        self,
        prompt: str,
        *,
        attempt: int,
        expected_count: int,
        requested_type: str,
        retry_reason: str = "",
    ) -> dict:
        retry_instruction = ""
        if attempt:
            retry_instruction = (
                "\nYour previous response failed validation for this reason: "
                f"{retry_reason} Generate the complete payload again and correct this "
                "specific problem while strictly following every schema rule."
            )
        try:
            response = httpx.post(
                f"{self.base_url}/api/chat",
                json={
                    "model": self.model,
                    "stream": False,
                    "think": False,
                    "keep_alive": self.keep_alive,
                    # Ollama's full JSON-schema constrained decoding is
                    # noticeably slower for arrays of questions. JSON mode
                    # guarantees parseable output; the stricter question
                    # rules are enforced by _validate_generated_payload.
                    "format": "json",
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "You are a cybersecurity and GRC training quiz generator. "
                                "Return only valid JSON and never include Markdown or text outside the JSON."
                            ),
                        },
                        {"role": "user", "content": prompt + retry_instruction},
                    ],
                    "options": {"temperature": 0.3},
                },
                timeout=self.timeout_seconds,
            )
            response.raise_for_status()
            response_payload = response.json()
        except httpx.TimeoutException as error:
            raise QuizAIError(
                "timeout", "The AI generation request timed out. Please try again."
            ) from error
        except (httpx.HTTPError, ValueError, TypeError) as error:
            raise QuizAIError(
                "service_unavailable",
                "AI generation service is temporarily unavailable. You can continue creating the quiz manually.",
            ) from error

        content = (
            response_payload.get("message", {}).get("content", "")
            if isinstance(response_payload, dict)
            else ""
        )
        if not isinstance(content, str) or not content.strip():
            raise QuizAIResponseError(
                "empty_response", "The AI service returned an empty response."
            )
        try:
            return json.loads(_strip_thinking(content))
        except json.JSONDecodeError as error:
            raise QuizAIResponseError(
                "invalid_json", "The AI service returned invalid JSON."
            ) from error

    def _build_prompt(
        self,
        *,
        topic: str,
        difficulty: str,
        number_of_questions: int,
        question_type: str,
        existing_questions: list[str],
    ) -> str:
        requested_type = {
            "single": "Every question must use question_type 'single'.",
            "multiple": (
                "Every question must use question_type 'multiple' and must have "
                "exactly two correct choices plus exactly two incorrect choices."
            ),
            "mixed": (
                "Each question may use question_type 'single' or 'multiple'. "
                "Every multiple question must have exactly two correct choices."
                if number_of_questions == 1
                else (
                    "Use a useful mix of 'single' and 'multiple' questions. Every "
                    "multiple question must have exactly two correct choices."
                )
            ),
        }[question_type]
        example_types = (
            ["single", "multiple"] if question_type == "mixed" else [question_type]
        )
        schema_example = json.dumps(
            {
                "questions": [
                    {
                        "text": f"Example {example_type} question",
                        "question_type": example_type,
                        "points": 1,
                        "explanation": "Concise explanation of the correct answer",
                        "choices": [
                            {"text": "First choice"},
                            {"text": "Second choice"},
                            {"text": "Third choice"},
                            {"text": "Fourth choice"},
                        ],
                        "correct_choice_indexes": (
                            [0] if example_type == "single" else [0, 2]
                        ),
                    }
                    for example_type in example_types
                ]
            },
            ensure_ascii=False,
            indent=2,
        )
        existing_block = json.dumps(existing_questions, ensure_ascii=False)
        return f"""
Generate cybersecurity/GRC awareness quiz questions with these parameters:
- Topic: {json.dumps(topic, ensure_ascii=False)}
- Difficulty: {difficulty}
- Number of questions: {number_of_questions}
- Question type: {question_type}. {requested_type}

Questions must be factually correct, relevant, unambiguous, and appropriate for the requested difficulty.
Vary concepts, scenarios, and contexts. Do not rephrase the same idea. Incorrect choices must be plausible.
Be concise: use one sentence per question, short answer choices, and a one-sentence explanation.
Do not repeat or closely rephrase any question in this JSON list: {existing_block}

Return ONLY one valid JSON object. Do not return Markdown, code fences, comments, or explanations outside JSON.
Use exactly this schema and these field names:
{schema_example}

Validation rules:
- Return exactly {number_of_questions} questions.
- Every text and explanation must be non-empty.
- Points must be a non-negative number.
- Every question must contain exactly four unique, non-empty choices.
- correct_choice_indexes uses zero-based positions in the choices array, so 0 means the first choice.
- A 'single' question must have exactly one index in correct_choice_indexes.
- A 'multiple' question must have exactly two distinct indexes in correct_choice_indexes.
- Questions must be genuinely different, not minor reformulations.
""".strip()


def get_quiz_ai_generator() -> OllamaQuizGenerator:
    return OllamaQuizGenerator()
