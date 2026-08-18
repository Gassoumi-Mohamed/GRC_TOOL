import json
from types import SimpleNamespace
from unittest.mock import Mock, patch

import httpx
import pytest

from quiz.ai import OllamaQuizGenerator, QuizAIError
from quiz.models import Quiz, QuizChoice, QuizQuestion
from quiz.serializers import QuizAIDraftQuestionSaveSerializer
from quiz.views import QuizAIGenerateView


def response_with_json(payload, status_code=200):
    response = Mock()
    response.status_code = status_code
    response.json.return_value = payload
    response.raise_for_status.return_value = None
    return response


def generated_question(index=1, question_type="single"):
    question_texts = [
        "Which control best limits excessive user privileges?",
        "How should digital evidence be preserved after an incident?",
        "What verifies that a supplier meets contractual security obligations?",
        "Which practice demonstrates that backups can be recovered?",
        "How should an employee escalate a suspected phishing message?",
    ]
    choices = [
        {"text": f"Correct option {index}", "is_correct": True},
        {"text": f"Incorrect option {index}", "is_correct": False},
    ]
    if question_type == "multiple":
        choices.insert(
            1, {"text": f"Second correct option {index}", "is_correct": True}
        )
    return {
        "text": question_texts[index % len(question_texts)],
        "question_type": question_type,
        "points": 1,
        "explanation": f"Explanation for security question {index}.",
        "choices": choices,
    }


def configured_generator(max_retries=0):
    return OllamaQuizGenerator(
        base_url="http://ollama.test:11434",
        model="qwen3:4b",
        timeout_seconds=10,
        max_retries=max_retries,
    )


def tags_response(*names):
    return response_with_json({"models": [{"name": name} for name in names]})


@pytest.mark.parametrize("count", [1, 5])
@patch("quiz.ai.httpx.post")
@patch("quiz.ai.httpx.get")
def test_generate_requested_number_of_questions(mock_get, mock_post, count):
    mock_get.return_value = tags_response("qwen3:4b")
    mock_post.return_value = response_with_json(
        {
            "message": {
                "content": json.dumps(
                    {"questions": [generated_question(index) for index in range(count)]}
                )
            }
        }
    )

    result = configured_generator().generate_questions(
        topic="Access control",
        difficulty="medium",
        number_of_questions=count,
        question_type="single",
    )

    assert len(result["questions"]) == count
    assert mock_post.call_args.kwargs["json"]["stream"] is False
    assert mock_post.call_args.kwargs["json"]["model"] == "qwen3:4b"
    assert mock_post.call_args.kwargs["json"]["think"] is False
    assert mock_post.call_args.kwargs["json"]["keep_alive"] == "10m"
    assert mock_post.call_args.kwargs["json"]["format"] == "json"
    assert mock_post.call_args.kwargs["json"]["options"]["temperature"] == 0.3


@patch("quiz.ai.httpx.post")
@patch("quiz.ai.httpx.get")
def test_timeout_is_not_retried(mock_get, mock_post):
    mock_get.return_value = tags_response("qwen3:4b")
    mock_post.side_effect = httpx.ReadTimeout("too slow")

    with pytest.raises(QuizAIError) as error:
        configured_generator(max_retries=1).generate_questions(
            topic="Access control",
            difficulty="medium",
            number_of_questions=1,
            question_type="single",
        )

    assert error.value.code == "timeout"
    assert mock_post.call_count == 1


@pytest.mark.parametrize("difficulty", ["easy", "medium", "hard"])
@patch("quiz.ai.httpx.post")
@patch("quiz.ai.httpx.get")
def test_prompt_contains_requested_difficulty(mock_get, mock_post, difficulty):
    mock_get.return_value = tags_response("qwen3:4b")
    mock_post.return_value = response_with_json(
        {"message": {"content": json.dumps({"questions": [generated_question()]})}}
    )

    configured_generator().generate_questions(
        topic="Incident response",
        difficulty=difficulty,
        number_of_questions=1,
        question_type="single",
    )

    prompt = mock_post.call_args.kwargs["json"]["messages"][1]["content"]
    assert f"Difficulty: {difficulty}" in prompt


@pytest.mark.parametrize("question_type", ["single", "multiple"])
@patch("quiz.ai.httpx.post")
@patch("quiz.ai.httpx.get")
def test_supported_question_types_are_validated(mock_get, mock_post, question_type):
    mock_get.return_value = tags_response("qwen3:4b")
    mock_post.return_value = response_with_json(
        {
            "message": {
                "content": json.dumps(
                    {"questions": [generated_question(question_type=question_type)]}
                )
            }
        }
    )

    result = configured_generator().generate_questions(
        topic="Risk management",
        difficulty="easy",
        number_of_questions=1,
        question_type=question_type,
    )

    assert result["questions"][0]["question_type"] == question_type


@patch("quiz.ai.httpx.post")
@patch("quiz.ai.httpx.get")
def test_multiple_choice_prompt_and_schema_require_several_correct_answers(
    mock_get, mock_post
):
    mock_get.return_value = tags_response("qwen3:4b")
    mock_post.return_value = response_with_json(
        {
            "message": {
                "content": json.dumps(
                    {"questions": [generated_question(question_type="multiple")]}
                )
            }
        }
    )

    result = configured_generator().generate_questions(
        topic="Risk management",
        difficulty="medium",
        number_of_questions=1,
        question_type="multiple",
    )

    request_payload = mock_post.call_args.kwargs["json"]
    prompt = request_payload["messages"][1]["content"]
    assert "exactly two correct choices" in prompt
    assert '"question_type": "multiple"' in prompt
    assert '"correct_choice_indexes": [' in prompt
    assert request_payload["format"] == "json"
    assert sum(
        choice["is_correct"] for choice in result["questions"][0]["choices"]
    ) == 2


def test_correct_choice_indexes_are_converted_to_checked_choices():
    payload = {
        "questions": [
            {
                "text": "Which practices reduce access-control risk?",
                "question_type": "multiple",
                "points": 1,
                "explanation": "Least privilege and periodic reviews reduce risk.",
                "choices": [
                    {"text": "Apply least privilege"},
                    {"text": "Share administrator accounts"},
                    {"text": "Review access periodically"},
                    {"text": "Disable audit logs"},
                ],
                "correct_choice_indexes": [0, 2],
            }
        ]
    }

    from quiz.ai import _validate_generated_payload

    result = _validate_generated_payload(payload, 1, "multiple", [])

    assert [
        choice["is_correct"] for choice in result["questions"][0]["choices"]
    ] == [True, False, True, False]


@patch("quiz.ai.httpx.post")
@patch("quiz.ai.httpx.get")
def test_mixed_prompt_describes_answer_count_for_each_question_type(
    mock_get, mock_post
):
    mock_get.return_value = tags_response("qwen3:4b")
    mock_post.return_value = response_with_json(
        {
            "message": {
                "content": json.dumps(
                    {
                        "questions": [
                            generated_question(0, "single"),
                            generated_question(1, "multiple"),
                        ]
                    }
                )
            }
        }
    )

    configured_generator().generate_questions(
        topic="Access control",
        difficulty="medium",
        number_of_questions=2,
        question_type="mixed",
    )

    request_payload = mock_post.call_args.kwargs["json"]
    prompt = request_payload["messages"][1]["content"]
    assert request_payload["format"] == "json"
    assert '"question_type": "single"' in prompt
    assert '"question_type": "multiple"' in prompt
    assert "multiple question must have exactly two correct choices" in prompt


@patch("quiz.ai.httpx.post")
@patch("quiz.ai.httpx.get")
def test_response_type_must_match_requested_type(mock_get, mock_post):
    mock_get.return_value = tags_response("qwen3:4b")
    mock_post.return_value = response_with_json(
        {
            "message": {
                "content": json.dumps(
                    {"questions": [generated_question(question_type="multiple")]}
                )
            }
        }
    )

    with pytest.raises(QuizAIError) as error:
        configured_generator().generate_questions(
            topic="Risk management",
            difficulty="easy",
            number_of_questions=1,
            question_type="single",
        )

    assert error.value.code == "invalid_question_type"


@patch("quiz.ai.httpx.post")
@patch("quiz.ai.httpx.get")
def test_invalid_response_is_retried_once(mock_get, mock_post):
    mock_get.return_value = tags_response("qwen3:4b")
    mock_post.side_effect = [
        response_with_json({"message": {"content": "not-json"}}),
        response_with_json(
            {
                "message": {
                    "content": json.dumps({"questions": [generated_question()]})
                }
            }
        ),
    ]

    result = configured_generator(max_retries=1).generate_questions(
        topic="MFA",
        difficulty="easy",
        number_of_questions=1,
        question_type="single",
    )

    assert len(result["questions"]) == 1
    assert mock_post.call_count == 2
    retry_prompt = mock_post.call_args_list[1].kwargs["json"]["messages"][1][
        "content"
    ]
    assert "previous response failed validation" in retry_prompt
    assert "invalid JSON" in retry_prompt


@patch("quiz.ai.httpx.post")
@patch("quiz.ai.httpx.get")
def test_empty_response_is_reported_cleanly(mock_get, mock_post):
    mock_get.return_value = tags_response("qwen3:4b")
    mock_post.return_value = response_with_json({"message": {"content": ""}})

    with pytest.raises(QuizAIError) as error:
        configured_generator().generate_questions(
            topic="MFA",
            difficulty="easy",
            number_of_questions=1,
            question_type="single",
        )

    assert error.value.code == "empty_response"


@patch("quiz.ai.httpx.get")
def test_unavailable_ollama_is_reported_cleanly(mock_get):
    mock_get.side_effect = httpx.ConnectError("offline")

    with pytest.raises(QuizAIError) as error:
        configured_generator().generate_questions(
            topic="MFA",
            difficulty="easy",
            number_of_questions=1,
            question_type="single",
        )

    assert error.value.code == "service_unavailable"


@patch("quiz.ai.httpx.get")
def test_missing_model_is_reported_cleanly(mock_get):
    mock_get.return_value = tags_response("another-model:latest")

    with pytest.raises(QuizAIError) as error:
        configured_generator().generate_questions(
            topic="MFA",
            difficulty="easy",
            number_of_questions=1,
            question_type="single",
        )

    assert error.value.code == "model_unavailable"


@patch("quiz.ai.httpx.post")
@patch("quiz.ai.httpx.get")
def test_single_choice_rejects_multiple_correct_choices(mock_get, mock_post):
    mock_get.return_value = tags_response("qwen3:4b")
    question = generated_question()
    question["choices"][1]["is_correct"] = True
    mock_post.return_value = response_with_json(
        {"message": {"content": json.dumps({"questions": [question]})}}
    )

    with pytest.raises(QuizAIError) as error:
        configured_generator().generate_questions(
            topic="MFA",
            difficulty="easy",
            number_of_questions=1,
            question_type="single",
        )

    assert error.value.code == "invalid_response"


@patch("quiz.ai.httpx.post")
@patch("quiz.ai.httpx.get")
def test_multiple_choice_rejects_only_one_correct_choice(mock_get, mock_post):
    mock_get.return_value = tags_response("qwen3:4b")
    question = generated_question(question_type="multiple")
    question["choices"][1]["is_correct"] = False
    mock_post.return_value = response_with_json(
        {"message": {"content": json.dumps({"questions": [question]})}}
    )

    with pytest.raises(QuizAIError) as error:
        configured_generator().generate_questions(
            topic="MFA",
            difficulty="easy",
            number_of_questions=1,
            question_type="multiple",
        )

    assert error.value.code == "invalid_response"


@pytest.mark.parametrize(
    ("choices", "question_type"),
    [
        ([], "single"),
        (
            [
                {"text": "Option A", "is_correct": False},
                {"text": "Option B", "is_correct": False},
            ],
            "single",
        ),
        (
            [
                {"text": "Option A", "is_correct": False},
                {"text": "Option B", "is_correct": False},
            ],
            "multiple",
        ),
    ],
)
@patch("quiz.ai.httpx.post")
@patch("quiz.ai.httpx.get")
def test_questions_without_answer_options_are_rejected(
    mock_get, mock_post, choices, question_type
):
    mock_get.return_value = tags_response("qwen3:4b")
    question = generated_question(question_type=question_type)
    question["choices"] = choices
    mock_post.return_value = response_with_json(
        {"message": {"content": json.dumps({"questions": [question]})}}
    )

    with pytest.raises(QuizAIError) as error:
        configured_generator().generate_questions(
            topic="Access control",
            difficulty="medium",
            number_of_questions=1,
            question_type=question_type,
        )

    assert error.value.code == "invalid_response"


@patch("quiz.ai.httpx.post")
@patch("quiz.ai.httpx.get")
def test_regeneration_prompt_includes_existing_questions(mock_get, mock_post):
    mock_get.return_value = tags_response("qwen3:4b")
    mock_post.return_value = response_with_json(
        {"message": {"content": json.dumps({"questions": [generated_question(2)]})}}
    )

    configured_generator().generate_questions(
        topic="Access control",
        difficulty="hard",
        number_of_questions=1,
        question_type="single",
        existing_questions=["Which access control model is role based?"],
    )

    prompt = mock_post.call_args.kwargs["json"]["messages"][1]["content"]
    assert "Which access control model is role based?" in prompt


def test_generation_endpoint_does_not_save_questions():
    generator = Mock()
    generator.generate_questions.return_value = {
        "questions": [
            {
                **generated_question(),
                "order": 0,
                "points": "1.00",
                "choices": [
                    {**choice, "order": order}
                    for order, choice in enumerate(generated_question()["choices"])
                ],
            }
        ]
    }
    with (
        patch("quiz.views.get_quiz_ai_generator", return_value=generator),
        patch("quiz.models.QuizQuestion.objects.create") as create_question,
    ):
        request = SimpleNamespace(
            data={
                "topic": "Access control",
                "difficulty": "medium",
                "number_of_questions": 1,
                "question_type": "single",
                "existing_questions": [],
            }
        )
        response = QuizAIGenerateView().post(request)

    assert response.status_code == 200
    create_question.assert_not_called()


@pytest.mark.django_db
def test_explicit_save_keeps_manual_and_ai_questions():
    quiz = Quiz.objects.create(title="Mixed quiz")
    manual = QuizQuestion.objects.create(quiz=quiz, text="Manual question", order=0)
    QuizChoice.objects.create(
        question=manual, text="Manual correct", order=0, is_correct=True
    )
    QuizChoice.objects.create(
        question=manual, text="Manual wrong", order=1, is_correct=False
    )
    ai_question = generated_question()

    serializer = QuizAIDraftQuestionSaveSerializer(
        data=ai_question, context={"quiz": quiz}
    )
    serializer.is_valid(raise_exception=True)
    serializer.save()

    assert list(quiz.questions.order_by("order").values_list("text", flat=True)) == [
        "Manual question",
        ai_question["text"],
    ]
    assert quiz.questions.get(text=ai_question["text"]).choices.count() == 2
