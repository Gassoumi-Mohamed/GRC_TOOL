from datetime import datetime
from decimal import Decimal
from io import BytesIO

import pytest
from openpyxl import load_workbook
from rest_framework import status
from rest_framework.test import APIClient

from iam.models import User
from quiz.models import Quiz, QuizAttempt, QuizChoice, QuizQuestion
from quiz.services import publish_quiz


def create_quiz(title="Security basics", version="1.0", multiple=False):
    quiz = Quiz.objects.create(title=title, version=version, passing_score=50)
    question = QuizQuestion.objects.create(
        quiz=quiz,
        text="Which option is secure?",
        question_type=(
            QuizQuestion.QuestionType.MULTIPLE
            if multiple
            else QuizQuestion.QuestionType.SINGLE
        ),
        order=0,
        points=2,
        explanation="Use the approved secure options.",
    )
    correct = QuizChoice.objects.create(
        question=question, text="Use MFA", order=0, is_correct=True
    )
    second = QuizChoice.objects.create(
        question=question,
        text="Use encryption" if multiple else "Share passwords",
        order=1,
        is_correct=multiple,
    )
    wrong = QuizChoice.objects.create(
        question=question, text="Disable updates", order=2, is_correct=False
    )
    publish_quiz(quiz)
    return quiz, question, correct, second, wrong


@pytest.mark.django_db
class TestQuizParticipantApi:
    def test_active_quiz_requires_authentication(self, app_config):
        response = APIClient().get("/api/quiz/active/")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_active_quiz_never_exposes_correct_answers(self, authenticated_client):
        create_quiz()
        response = authenticated_client.get("/api/quiz/active/")
        assert response.status_code == status.HTTP_200_OK
        content = response.json()
        assert content["quiz"]["questions"]
        serialized = str(content["quiz"]["questions"])
        assert "is_correct" not in serialized
        assert "explanation" not in serialized

    def test_start_resumes_the_same_attempt(self, authenticated_client):
        quiz, *_ = create_quiz()
        first = authenticated_client.post(
            "/api/quiz/attempts/start/", {"quiz": str(quiz.id)}, format="json"
        )
        second = authenticated_client.post(
            "/api/quiz/attempts/start/", {"quiz": str(quiz.id)}, format="json"
        )
        assert first.status_code == status.HTTP_201_CREATED
        assert second.status_code == status.HTTP_200_OK
        assert first.json()["id"] == second.json()["id"]

    def test_saved_answers_are_restored(self, authenticated_client):
        quiz, question, correct, *_ = create_quiz()
        attempt = authenticated_client.post(
            "/api/quiz/attempts/start/", {"quiz": str(quiz.id)}, format="json"
        ).json()
        saved = authenticated_client.patch(
            f"/api/quiz/attempts/{attempt['id']}/answers/",
            {
                "answers": [
                    {
                        "question": str(question.id),
                        "selected_choices": [str(correct.id)],
                    }
                ]
            },
            format="json",
        )
        resumed = authenticated_client.get("/api/quiz/active/")

        assert saved.status_code == status.HTTP_200_OK
        assert resumed.status_code == status.HTTP_200_OK
        assert resumed.json()["attempt"]["answers"] == [
            {
                "question": str(question.id),
                "selected_choices": [str(correct.id)],
            }
        ]

    def test_third_party_user_can_access_the_same_quiz(self, app_config):
        quiz, *_ = create_quiz()
        third_party = User.objects.create_user(
            "quiz-third-party@example.com", is_third_party=True
        )
        client = APIClient()
        client.force_authenticate(user=third_party)

        active = client.get("/api/quiz/active/")
        started = client.post(
            "/api/quiz/attempts/start/", {"quiz": str(quiz.id)}, format="json"
        )

        assert active.status_code == status.HTTP_200_OK
        assert active.json()["quiz"]["id"] == str(quiz.id)
        assert started.status_code == status.HTTP_201_CREATED

    def test_backend_scores_single_choice_and_locks_submission(
        self, authenticated_client
    ):
        quiz, question, correct, *_ = create_quiz()
        start = authenticated_client.post(
            "/api/quiz/attempts/start/", {"quiz": str(quiz.id)}, format="json"
        ).json()
        payload = {
            "answers": [
                {
                    "question": str(question.id),
                    "selected_choices": [str(correct.id)],
                }
            ]
        }
        response = authenticated_client.post(
            f"/api/quiz/attempts/{start['id']}/submit/", payload, format="json"
        )
        assert response.status_code == status.HTTP_200_OK
        assert Decimal(response.json()["score"]) == Decimal("2.00")
        assert Decimal(response.json()["percentage"]) == Decimal("100.00")
        assert response.json()["passed"] is True
        assert response.json()["result"]["questions"][0]["is_correct"] is True

        duplicate = authenticated_client.post(
            f"/api/quiz/attempts/{start['id']}/submit/", {}, format="json"
        )
        modification = authenticated_client.patch(
            f"/api/quiz/attempts/{start['id']}/answers/",
            {"answers": []},
            format="json",
        )
        assert duplicate.status_code == status.HTTP_400_BAD_REQUEST
        assert modification.status_code == status.HTTP_400_BAD_REQUEST

    def test_multiple_choice_requires_the_exact_correct_set(self, authenticated_client):
        quiz, question, correct, second, _ = create_quiz(multiple=True)
        start = authenticated_client.post(
            "/api/quiz/attempts/start/", {"quiz": str(quiz.id)}, format="json"
        ).json()
        response = authenticated_client.post(
            f"/api/quiz/attempts/{start['id']}/submit/",
            {
                "answers": [
                    {
                        "question": str(question.id),
                        "selected_choices": [str(correct.id), str(second.id)],
                    }
                ]
            },
            format="json",
        )
        assert response.status_code == status.HTTP_200_OK
        assert Decimal(response.json()["percentage"]) == Decimal("100.00")

    def test_user_cannot_read_or_modify_another_attempt(self, authenticated_client):
        quiz, question, correct, *_ = create_quiz()
        owner = User.objects.create_user("quiz-owner@example.com")
        attempt = QuizAttempt.objects.create(quiz=quiz, user=owner)

        result = authenticated_client.get(
            f"/api/quiz/attempts/{attempt.id}/result/"
        )
        save = authenticated_client.patch(
            f"/api/quiz/attempts/{attempt.id}/answers/",
            {
                "answers": [
                    {
                        "question": str(question.id),
                        "selected_choices": [str(correct.id)],
                    }
                ]
            },
            format="json",
        )
        assert result.status_code == status.HTTP_404_NOT_FOUND
        assert save.status_code == status.HTTP_404_NOT_FOUND

    def test_in_progress_attempt_remains_available_after_archiving(
        self, authenticated_client
    ):
        first_quiz, *_ = create_quiz(version="1.0")
        start = authenticated_client.post(
            "/api/quiz/attempts/start/",
            {"quiz": str(first_quiz.id)},
            format="json",
        )
        second_quiz = Quiz.objects.create(title="New version", version="1.1")
        question = QuizQuestion.objects.create(
            quiz=second_quiz, text="A new question", order=0
        )
        QuizChoice.objects.create(
            question=question, text="Correct", order=0, is_correct=True
        )
        QuizChoice.objects.create(
            question=question, text="Wrong", order=1, is_correct=False
        )
        publish_quiz(second_quiz)

        active = authenticated_client.get("/api/quiz/active/")
        assert start.status_code == status.HTTP_201_CREATED
        assert active.json()["quiz"]["id"] == str(first_quiz.id)

    def test_user_can_list_and_open_own_quiz_history(self, authenticated_client):
        first_quiz, *_ = create_quiz(version="1.0")
        started = authenticated_client.post(
            "/api/quiz/attempts/start/",
            {"quiz": str(first_quiz.id)},
            format="json",
        ).json()
        authenticated_client.post(
            f"/api/quiz/attempts/{started['id']}/submit/",
            {},
            format="json",
        )
        second_quiz = Quiz.objects.create(title="New version", version="1.1")
        question = QuizQuestion.objects.create(
            quiz=second_quiz, text="Updated question", order=0
        )
        QuizChoice.objects.create(
            question=question, text="Correct", order=0, is_correct=True
        )
        QuizChoice.objects.create(
            question=question, text="Wrong", order=1, is_correct=False
        )
        publish_quiz(second_quiz)

        quiz_list = authenticated_client.get("/api/quiz/mine/")
        history = authenticated_client.get(
            f"/api/quiz/active/?quiz={first_quiz.id}"
        )

        assert quiz_list.status_code == status.HTTP_200_OK
        entries = quiz_list.json()["results"]
        assert [entry["quiz"]["id"] for entry in entries] == [
            str(second_quiz.id),
            str(first_quiz.id),
        ]
        assert entries[0]["attempt"] is None
        assert entries[1]["attempt"]["status"] == QuizAttempt.Status.COMPLETED
        assert history.status_code == status.HTTP_200_OK
        assert history.json()["quiz"]["id"] == str(first_quiz.id)
        assert history.json()["result"]["status"] == QuizAttempt.Status.COMPLETED

    def test_user_cannot_open_another_users_quiz_attempt(
        self, authenticated_client
    ):
        quiz, *_ = create_quiz()
        owner = User.objects.create_user("another-quiz-owner@example.com")
        QuizAttempt.objects.create(quiz=quiz, user=owner)

        response = authenticated_client.get(f"/api/quiz/active/?quiz={quiz.id}")

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["quiz"]["id"] == str(quiz.id)
        assert response.json()["attempt"] is None


@pytest.mark.django_db
class TestQuizAdministrationApi:

    def test_administrator_can_create_a_quiz(self, authenticated_client):
        response = authenticated_client.post(
            "/api/quiz/admin/quizzes/",
            {"title": "Security awareness", "version": "1.0"},
            format="json",
        )
        assert response.status_code == status.HTTP_201_CREATED
        assert response.json()["status"] == Quiz.Status.DRAFT

    def test_regular_user_cannot_manage_quizzes(self, app_config):
        user = User.objects.create_user("quiz-user@example.com")
        client = APIClient()
        client.force_authenticate(user=user)
        response = client.post(
            "/api/quiz/admin/quizzes/", {"title": "Forbidden"}, format="json"
        )
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_empty_quiz_cannot_be_published(self, authenticated_client):
        quiz = Quiz.objects.create(title="Empty quiz")
        response = authenticated_client.post(
            f"/api/quiz/admin/quizzes/{quiz.id}/publish/", {}, format="json"
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        quiz.refresh_from_db()
        assert quiz.status == Quiz.Status.DRAFT

    def test_administrator_can_clear_all_questions_from_an_editable_quiz(
        self, authenticated_client
    ):
        quiz = Quiz.objects.create(title="Quiz to clear", version="1.0")
        first = QuizQuestion.objects.create(quiz=quiz, text="First", order=0)
        second = QuizQuestion.objects.create(quiz=quiz, text="Second", order=1)
        QuizChoice.objects.create(
            question=first, text="First answer", order=0, is_correct=True
        )
        QuizChoice.objects.create(
            question=second, text="Second answer", order=0, is_correct=True
        )

        response = authenticated_client.delete(
            f"/api/quiz/admin/quizzes/{quiz.id}/clear-questions/"
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["id"] == str(quiz.id)
        assert response.json()["title"] == "Quiz to clear"
        assert response.json()["questions"] == []
        assert Quiz.objects.filter(pk=quiz.pk).exists()
        assert not QuizQuestion.objects.filter(quiz=quiz).exists()
        assert not QuizChoice.objects.filter(question__quiz=quiz).exists()

    def test_questions_cannot_be_cleared_from_a_published_quiz(
        self, authenticated_client
    ):
        quiz, question, *_ = create_quiz()

        response = authenticated_client.delete(
            f"/api/quiz/admin/quizzes/{quiz.id}/clear-questions/"
        )

        assert response.status_code == status.HTTP_409_CONFLICT
        assert QuizQuestion.objects.filter(pk=question.pk).exists()

    def test_publishing_a_version_archives_the_previous_one(
        self, authenticated_client
    ):
        first, *_ = create_quiz(version="1.0")
        second = Quiz.objects.create(title="Security basics", version="1.1")
        question = QuizQuestion.objects.create(quiz=second, text="Updated", order=0)
        QuizChoice.objects.create(
            question=question, text="Correct", order=0, is_correct=True
        )
        QuizChoice.objects.create(
            question=question, text="Wrong", order=1, is_correct=False
        )
        response = authenticated_client.post(
            f"/api/quiz/admin/quizzes/{second.id}/publish/", {}, format="json"
        )
        first.refresh_from_db()
        second.refresh_from_db()
        assert response.status_code == status.HTTP_200_OK
        assert first.status == Quiz.Status.ARCHIVED
        assert second.status == Quiz.Status.PUBLISHED

    def test_administrator_can_see_all_participation_statuses(
        self, authenticated_client
    ):
        quiz, *_ = create_quiz()
        participant = User.objects.create_user("participant@example.com")
        QuizAttempt.objects.create(quiz=quiz, user=participant)
        User.objects.create_user("not-started@example.com")

        response = authenticated_client.get(
            f"/api/quiz/admin/quizzes/{quiz.id}/participants/?limit=100"
        )

        assert response.status_code == status.HTTP_200_OK
        rows = {row["user"]["email"]: row for row in response.json()["results"]}
        assert rows["participant@example.com"]["status"] == "in_progress"
        assert rows["not-started@example.com"]["status"] == "not_started"

    def test_administrator_can_search_quiz_participants(
        self, authenticated_client
    ):
        quiz, *_ = create_quiz()
        User.objects.create_user(
            "alice.security@example.com", first_name="Alice", last_name="Martin"
        )
        User.objects.create_user(
            "bob.operations@example.com", first_name="Bob", last_name="Dupont"
        )

        response = authenticated_client.get(
            f"/api/quiz/admin/quizzes/{quiz.id}/participants/",
            {"participant_search": "  MARTIN  ", "limit": 100},
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["count"] == 1
        assert response.json()["results"][0]["user"]["email"] == (
            "alice.security@example.com"
        )

    def test_quiz_results_export_omits_roles_and_formats_dates(
        self, authenticated_client
    ):
        quiz, *_ = create_quiz()
        participant = User.objects.create_user("export-participant@example.com")
        started_at = datetime.fromisoformat("2026-08-13T13:56:34+00:00")
        QuizAttempt.objects.create(
            quiz=quiz,
            user=participant,
            started_at=started_at,
            last_saved_at=started_at,
            submitted_at=started_at,
            status=QuizAttempt.Status.COMPLETED,
        )

        response = authenticated_client.get(
            f"/api/quiz/admin/quizzes/{quiz.id}/export-results/"
        )

        assert response.status_code == status.HTTP_200_OK
        workbook = load_workbook(BytesIO(response.content))
        sheet = workbook["Quiz results"]
        headers = [cell.value for cell in sheet[1]]
        assert "Roles" not in headers

        email_column = headers.index("Email") + 1
        participant_row = next(
            row
            for row in range(2, sheet.max_row + 1)
            if sheet.cell(row, email_column).value == "export-participant@example.com"
        )
        for header in ("Started at", "Last activity", "Submitted at"):
            cell = sheet.cell(participant_row, headers.index(header) + 1)
            assert isinstance(cell.value, datetime)
            assert cell.number_format == "dd/mm/yyyy hh:mm:ss"

    def test_published_quiz_is_immutable_and_result_snapshot_is_preserved(
        self, authenticated_client
    ):
        quiz, question, correct, *_ = create_quiz()
        start = authenticated_client.post(
            "/api/quiz/attempts/start/", {"quiz": str(quiz.id)}, format="json"
        ).json()
        submitted = authenticated_client.post(
            f"/api/quiz/attempts/{start['id']}/submit/",
            {
                "answers": [
                    {
                        "question": str(question.id),
                        "selected_choices": [str(correct.id)],
                    }
                ]
            },
            format="json",
        )
        update = authenticated_client.patch(
            f"/api/quiz/admin/questions/{question.id}/",
            {"text": "Changed after submission"},
            format="json",
        )
        result = authenticated_client.get(
            f"/api/quiz/attempts/{start['id']}/result/"
        )

        assert submitted.status_code == status.HTTP_200_OK
        assert update.status_code == status.HTTP_400_BAD_REQUEST
        assert result.json()["result"]["questions"][0]["text"] == (
            "Which option is secure?"
        )
