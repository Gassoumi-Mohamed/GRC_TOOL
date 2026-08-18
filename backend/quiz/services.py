from decimal import Decimal

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Prefetch, Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import Quiz, QuizAnswer, QuizAttempt, QuizChoice, QuizQuestion


def find_available_quiz():
    now = timezone.now()
    return (
        Quiz.objects.filter(status=Quiz.Status.PUBLISHED)
        .filter(
            (Q(available_from__isnull=True) | Q(available_from__lte=now))
            & (Q(available_until__isnull=True) | Q(available_until__gte=now))
        )
        .prefetch_related(
            Prefetch(
                "questions",
                queryset=QuizQuestion.objects.prefetch_related("choices"),
            )
        )
        .first()
    )


def validate_quiz_for_publication(quiz):
    questions = list(quiz.questions.prefetch_related("choices").all())
    errors = []
    if not questions:
        errors.append("A quiz must contain at least one question before publication.")

    for question in questions:
        choices = list(question.choices.all())
        correct_count = sum(choice.is_correct for choice in choices)
        if len(choices) < 2:
            errors.append(f"Question {question.order + 1} must have at least two choices.")
        if question.question_type == QuizQuestion.QuestionType.SINGLE and correct_count != 1:
            errors.append(
                f"Question {question.order + 1} must have exactly one correct choice."
            )
        if question.question_type == QuizQuestion.QuestionType.MULTIPLE and correct_count < 1:
            errors.append(
                f"Question {question.order + 1} must have at least one correct choice."
            )
    if errors:
        raise ValidationError({"quiz": errors})


@transaction.atomic
def publish_quiz(quiz):
    quiz = Quiz.objects.select_for_update().get(pk=quiz.pk)
    validate_quiz_for_publication(quiz)
    Quiz.objects.filter(status=Quiz.Status.PUBLISHED).exclude(pk=quiz.pk).update(
        status=Quiz.Status.ARCHIVED, is_published=False
    )
    quiz.status = Quiz.Status.PUBLISHED
    quiz.is_published = True
    quiz.save(update_fields=["status", "is_published", "updated_at"])
    return quiz


def next_version(version):
    parts = version.split(".")
    try:
        parts[-1] = str(int(parts[-1]) + 1)
        return ".".join(parts)
    except (ValueError, IndexError):
        return f"{version}.1"


@transaction.atomic
def clone_quiz(quiz):
    clone = Quiz.objects.create(
        title=quiz.title,
        description=quiz.description,
        version=next_version(quiz.version),
        status=Quiz.Status.DRAFT,
        available_from=None,
        available_until=None,
        passing_score=quiz.passing_score,
        success_message=quiz.success_message,
        failure_message=quiz.failure_message,
    )
    for question in quiz.questions.prefetch_related("choices").all():
        cloned_question = QuizQuestion.objects.create(
            quiz=clone,
            text=question.text,
            question_type=question.question_type,
            order=question.order,
            points=question.points,
            explanation=question.explanation,
        )
        QuizChoice.objects.bulk_create(
            [
                QuizChoice(
                    question=cloned_question,
                    text=choice.text,
                    order=choice.order,
                    is_correct=choice.is_correct,
                )
                for choice in question.choices.all()
            ]
        )
    return clone


@transaction.atomic
def save_attempt_answers(attempt, answers_payload):
    attempt = QuizAttempt.objects.select_for_update().get(pk=attempt.pk)
    if attempt.status == QuizAttempt.Status.COMPLETED:
        raise ValidationError("Completed attempts cannot be modified.")
    if not isinstance(answers_payload, list):
        raise ValidationError({"answers": "Expected a list of answers."})

    seen_questions = set()
    for item in answers_payload:
        question_id = str(item.get("question", ""))
        if not question_id or question_id in seen_questions:
            raise ValidationError({"answers": "Each question must appear at most once."})
        seen_questions.add(question_id)

        try:
            question = QuizQuestion.objects.get(pk=question_id, quiz=attempt.quiz)
        except (QuizQuestion.DoesNotExist, ValueError):
            raise ValidationError({"answers": "A question does not belong to this quiz."})

        choice_ids = item.get("selected_choices", [])
        if not isinstance(choice_ids, list):
            raise ValidationError({"answers": "selected_choices must be a list."})
        choices = list(question.choices.filter(pk__in=choice_ids))
        if len(choices) != len(set(map(str, choice_ids))):
            raise ValidationError({"answers": "A selected choice is invalid."})
        if question.question_type == QuizQuestion.QuestionType.SINGLE and len(choices) > 1:
            raise ValidationError({"answers": "Only one choice is allowed for this question."})

        answer, _ = QuizAnswer.objects.get_or_create(
            attempt=attempt, question=question
        )
        answer.selected_choices.set(choices)

    attempt.last_saved_at = timezone.now()
    attempt.save(update_fields=["last_saved_at", "updated_at"])
    return attempt


@transaction.atomic
def submit_attempt(attempt):
    attempt = QuizAttempt.objects.select_for_update().get(pk=attempt.pk)
    if attempt.status == QuizAttempt.Status.COMPLETED:
        raise ValidationError("This quiz has already been submitted.")

    questions = list(
        attempt.quiz.questions.prefetch_related("choices").order_by("order")
    )
    if not questions:
        raise ValidationError("An empty quiz cannot be submitted.")

    answers = {
        answer.question_id: answer
        for answer in attempt.answers.prefetch_related("selected_choices")
    }
    score = Decimal("0")
    max_score = sum((question.points for question in questions), Decimal("0"))
    snapshot_questions = []

    for question in questions:
        choices = list(question.choices.all())
        correct_ids = {str(choice.id) for choice in choices if choice.is_correct}
        answer = answers.get(question.id)
        selected_ids = (
            {str(choice.id) for choice in answer.selected_choices.all()}
            if answer
            else set()
        )
        is_correct = bool(selected_ids) and selected_ids == correct_ids
        awarded = question.points if is_correct else Decimal("0")
        score += awarded
        snapshot_questions.append(
            {
                "id": str(question.id),
                "text": question.text,
                "question_type": question.question_type,
                "order": question.order,
                "points": str(question.points),
                "awarded_points": str(awarded),
                "is_correct": is_correct,
                "explanation": question.explanation,
                "choices": [
                    {
                        "id": str(choice.id),
                        "text": choice.text,
                        "order": choice.order,
                        "is_correct": choice.is_correct,
                        "is_selected": str(choice.id) in selected_ids,
                    }
                    for choice in choices
                ],
            }
        )

    percentage = (
        (score / max_score * Decimal("100")).quantize(Decimal("0.01"))
        if max_score > 0
        else Decimal("0")
    )
    passed = (
        percentage >= attempt.quiz.passing_score
        if attempt.quiz.passing_score is not None
        else None
    )
    submitted_at = timezone.now()
    attempt.status = QuizAttempt.Status.COMPLETED
    attempt.submitted_at = submitted_at
    attempt.last_saved_at = submitted_at
    attempt.score = score
    attempt.max_score = max_score
    attempt.percentage = percentage
    attempt.passed = passed
    attempt.result_snapshot = {
        "quiz": {
            "id": str(attempt.quiz_id),
            "title": attempt.quiz.title,
            "description": attempt.quiz.description,
            "version": attempt.quiz.version,
            "passing_score": (
                str(attempt.quiz.passing_score)
                if attempt.quiz.passing_score is not None
                else None
            ),
            "success_message": attempt.quiz.success_message,
            "failure_message": attempt.quiz.failure_message,
        },
        "questions": snapshot_questions,
    }
    try:
        attempt.full_clean()
    except DjangoValidationError as exc:
        raise ValidationError(exc.message_dict)
    attempt.save()
    return attempt
