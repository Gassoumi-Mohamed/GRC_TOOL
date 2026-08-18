from datetime import UTC, datetime
from io import BytesIO
from uuid import UUID

from django.db import transaction
from django.db.models import F, Prefetch, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from iam.models import User

from .ai import QuizAIError, get_quiz_ai_generator
from .models import Quiz, QuizAttempt, QuizChoice, QuizQuestion
from .permissions import IsQuizAdministrator
from .serializers import (
    AdminAttemptSerializer,
    AdminChoiceSerializer,
    AdminQuestionSerializer,
    AdminQuizSerializer,
    AttemptResultSerializer,
    AttemptSerializer,
    PublicQuizSerializer,
    QuizAIDraftQuestionSaveSerializer,
    QuizAIGenerationRequestSerializer,
    SaveAnswersSerializer,
)
from .services import (
    clone_quiz,
    find_available_quiz,
    publish_quiz,
    save_attempt_answers,
    submit_attempt,
)


def quiz_with_content(queryset):
    return queryset.prefetch_related(
        Prefetch(
            "questions",
            queryset=QuizQuestion.objects.order_by("order").prefetch_related(
                "choices"
            ),
        )
    )


class ActiveQuizView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        selected_quiz_id = request.query_params.get("quiz")
        if selected_quiz_id:
            try:
                selected_quiz_id = UUID(selected_quiz_id)
            except (TypeError, ValueError):
                return Response(
                    {"quiz": "Quiz not found."}, status=status.HTTP_404_NOT_FOUND
                )

            attempt = (
                QuizAttempt.objects.filter(
                    user=request.user, quiz_id=selected_quiz_id
                )
                .prefetch_related("answers__selected_choices")
                .first()
            )
            if attempt:
                quiz = quiz_with_content(
                    Quiz.objects.filter(pk=attempt.quiz_id)
                ).first()
            else:
                quiz = find_available_quiz()
                if quiz is None or quiz.id != selected_quiz_id:
                    return Response(
                        {"quiz": "Quiz not found."},
                        status=status.HTTP_404_NOT_FOUND,
                    )

            payload = {
                "quiz": PublicQuizSerializer(quiz).data,
                "attempt": AttemptSerializer(attempt).data if attempt else None,
            }
            if attempt and attempt.status == QuizAttempt.Status.COMPLETED:
                payload["result"] = AttemptResultSerializer(attempt).data
            return Response(payload)

        in_progress = (
            QuizAttempt.objects.filter(
                user=request.user, status=QuizAttempt.Status.IN_PROGRESS
            )
            .select_related("quiz")
            .order_by("-started_at")
            .first()
        )
        quiz = None
        if in_progress:
            quiz = quiz_with_content(Quiz.objects.filter(pk=in_progress.quiz_id)).first()
        else:
            quiz = find_available_quiz()

        if quiz is None:
            return Response({"quiz": None, "attempt": None})

        attempt = (
            QuizAttempt.objects.filter(quiz=quiz, user=request.user)
            .prefetch_related("answers__selected_choices")
            .first()
        )
        payload = {
            "quiz": PublicQuizSerializer(quiz).data,
            "attempt": AttemptSerializer(attempt).data if attempt else None,
        }
        if attempt and attempt.status == QuizAttempt.Status.COMPLETED:
            payload["result"] = AttemptResultSerializer(attempt).data
        return Response(payload)


class MyQuizzesView(APIView):
    permission_classes = [IsAuthenticated]

    @staticmethod
    def quiz_summary(quiz):
        return {
            "id": str(quiz.id),
            "title": quiz.title,
            "description": quiz.description,
            "version": quiz.version,
            "question_count": quiz.questions.count(),
        }

    def get(self, request):
        attempts = list(
            QuizAttempt.objects.filter(user=request.user)
            .select_related("quiz")
            .prefetch_related("quiz__questions")
            .order_by("-last_saved_at")
        )
        entries = [
            {
                "quiz": self.quiz_summary(attempt.quiz),
                "attempt": {
                    "id": str(attempt.id),
                    "status": attempt.status,
                    "started_at": attempt.started_at,
                    "last_saved_at": attempt.last_saved_at,
                    "submitted_at": attempt.submitted_at,
                    "score": attempt.score,
                    "max_score": attempt.max_score,
                    "percentage": attempt.percentage,
                    "passed": attempt.passed,
                },
                "is_available": attempt.quiz.is_available,
            }
            for attempt in attempts
        ]

        available_quiz = find_available_quiz()
        attempted_quiz_ids = {attempt.quiz_id for attempt in attempts}
        if available_quiz and available_quiz.id not in attempted_quiz_ids:
            entries.insert(
                0,
                {
                    "quiz": self.quiz_summary(available_quiz),
                    "attempt": None,
                    "is_available": True,
                },
            )
        return Response({"results": entries})


class StartAttemptView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        quiz_id = request.data.get("quiz")
        quiz = find_available_quiz()
        if quiz_id and (quiz is None or str(quiz.id) != str(quiz_id)):
            return Response(
                {"quiz": "This quiz is not currently available."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if quiz is None:
            return Response(
                {"quiz": "No quiz is currently available."},
                status=status.HTTP_404_NOT_FOUND,
            )
        attempt, created = QuizAttempt.objects.get_or_create(
            quiz=quiz, user=request.user
        )
        if attempt.status == QuizAttempt.Status.COMPLETED:
            return Response(
                {"attempt": "This quiz has already been completed."},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(
            AttemptSerializer(attempt).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class AttemptAnswersView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        attempt = get_object_or_404(QuizAttempt, pk=pk, user=request.user)
        serializer = SaveAnswersSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        attempt = save_attempt_answers(attempt, serializer.validated_data["answers"])
        attempt = QuizAttempt.objects.prefetch_related(
            "answers__selected_choices"
        ).get(pk=attempt.pk)
        return Response(AttemptSerializer(attempt).data)


class SubmitAttemptView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        attempt = get_object_or_404(QuizAttempt, pk=pk, user=request.user)
        if "answers" in request.data:
            serializer = SaveAnswersSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            attempt = save_attempt_answers(
                attempt, serializer.validated_data["answers"]
            )
        attempt = submit_attempt(attempt)
        return Response(AttemptResultSerializer(attempt).data)


class AttemptResultView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        attempt = get_object_or_404(QuizAttempt, pk=pk, user=request.user)
        if attempt.status != QuizAttempt.Status.COMPLETED:
            return Response(
                {"attempt": "Results are available only after submission."},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(AttemptResultSerializer(attempt).data)


class QuizAIHealthView(APIView):
    permission_classes = [IsAuthenticated, IsQuizAdministrator]

    def get(self, request):
        return Response(get_quiz_ai_generator().health_check())


class QuizAIGenerateView(APIView):
    permission_classes = [IsAuthenticated, IsQuizAdministrator]

    def post(self, request):
        serializer = QuizAIGenerationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            questions = get_quiz_ai_generator().generate_questions(
                **serializer.validated_data
            )
        except QuizAIError as error:
            response_status = {
                "invalid_response": status.HTTP_502_BAD_GATEWAY,
                "invalid_question_count": status.HTTP_502_BAD_GATEWAY,
                "invalid_question_type": status.HTTP_502_BAD_GATEWAY,
                "duplicate_questions": status.HTTP_502_BAD_GATEWAY,
                "invalid_json": status.HTTP_502_BAD_GATEWAY,
                "empty_response": status.HTTP_502_BAD_GATEWAY,
                "timeout": status.HTTP_504_GATEWAY_TIMEOUT,
                "model_unavailable": status.HTTP_503_SERVICE_UNAVAILABLE,
                "service_unavailable": status.HTTP_503_SERVICE_UNAVAILABLE,
            }.get(error.code, status.HTTP_502_BAD_GATEWAY)
            return Response(
                {"code": error.code, "detail": error.message},
                status=response_status,
            )
        return Response(
            {
                **questions,
                "generation": {
                    "topic": serializer.validated_data["topic"],
                    "difficulty": serializer.validated_data["difficulty"],
                    "question_type": serializer.validated_data["question_type"],
                },
            }
        )


class AdminQuizViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, IsQuizAdministrator]
    serializer_class = AdminQuizSerializer
    queryset = quiz_with_content(Quiz.objects.all()).order_by("-created_at")
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["title", "description", "version"]
    ordering_fields = ["title", "version", "status", "created_at", "updated_at"]

    def destroy(self, request, *args, **kwargs):
        quiz = self.get_object()
        if not quiz.is_structurally_editable:
            return Response(
                {"quiz": "Only unused draft quizzes can be deleted."},
                status=status.HTTP_409_CONFLICT,
            )
        return super().destroy(request, *args, **kwargs)

    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        quiz = publish_quiz(self.get_object())
        return Response(AdminQuizSerializer(quiz).data)

    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        quiz = self.get_object()
        if quiz.status != Quiz.Status.PUBLISHED:
            return Response(
                {"quiz": "Only a published quiz can be archived."},
                status=status.HTTP_409_CONFLICT,
            )
        quiz.status = Quiz.Status.ARCHIVED
        quiz.is_published = False
        quiz.save(update_fields=["status", "is_published", "updated_at"])
        return Response(AdminQuizSerializer(quiz).data)

    @action(detail=True, methods=["post"])
    def clone(self, request, pk=None):
        clone = clone_quiz(self.get_object())
        return Response(AdminQuizSerializer(clone).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="reorder-questions")
    def reorder_questions(self, request, pk=None):
        quiz = self.get_object()
        if not quiz.is_structurally_editable:
            return Response(
                {"quiz": "Published or attempted quizzes cannot be modified."},
                status=status.HTTP_409_CONFLICT,
            )
        question_ids = request.data.get("question_ids", [])
        questions = list(quiz.questions.filter(id__in=question_ids))
        if len(questions) != len(question_ids) or len(questions) != quiz.questions.count():
            return Response(
                {"question_ids": "Provide every question exactly once."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        question_map = {str(question.id): question for question in questions}
        with transaction.atomic():
            quiz.questions.update(order=1000000 + F("order"))
            for order, question_id in enumerate(question_ids):
                QuizQuestion.objects.filter(pk=question_map[str(question_id)].pk).update(
                    order=order
                )
        return Response(
            AdminQuizSerializer(
                quiz_with_content(Quiz.objects.filter(pk=quiz.pk)).get()
            ).data
        )

    @action(detail=True, methods=["post"], url_path="save-draft-question")
    def save_draft_question(self, request, pk=None):
        quiz = self.get_object()
        if not quiz.is_structurally_editable:
            return Response(
                {"quiz": "Published or attempted quizzes cannot be modified."},
                status=status.HTTP_409_CONFLICT,
            )
        serializer = QuizAIDraftQuestionSaveSerializer(
            data=request.data, context={"quiz": quiz}
        )
        serializer.is_valid(raise_exception=True)
        question = serializer.save()
        return Response(
            AdminQuestionSerializer(question).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["delete"], url_path="clear-questions")
    def clear_questions(self, request, pk=None):
        quiz = self.get_object()
        if not quiz.is_structurally_editable:
            return Response(
                {"quiz": "Published or attempted quizzes cannot be modified."},
                status=status.HTTP_409_CONFLICT,
            )
        with transaction.atomic():
            quiz.questions.all().delete()
        return Response(
            AdminQuizSerializer(
                quiz_with_content(Quiz.objects.filter(pk=quiz.pk)).get()
            ).data
        )

    def _participant_rows(self, request, quiz):
        users = User.objects.filter(is_active=True).order_by("email")
        search = request.query_params.get("participant_search", "").strip()
        if search:
            users = users.filter(
                Q(email__icontains=search)
                | Q(first_name__icontains=search)
                | Q(last_name__icontains=search)
            )

        attempts = {
            attempt.user_id: attempt
            for attempt in QuizAttempt.objects.filter(quiz=quiz).select_related("user")
        }
        rows = []
        for user in users:
            attempt = attempts.get(user.id)
            row = {
                "user": {
                    "id": str(user.id),
                    "email": user.email,
                    "first_name": user.first_name,
                    "last_name": user.last_name,
                    "is_third_party": user.is_third_party,
                    "roles": [role for role in user.get_roles() if role],
                },
                "status": attempt.status if attempt else "not_started",
                "attempt_id": str(attempt.id) if attempt else None,
                "started_at": attempt.started_at if attempt else None,
                "last_saved_at": attempt.last_saved_at if attempt else None,
                "submitted_at": attempt.submitted_at if attempt else None,
                "score": attempt.score if attempt else None,
                "max_score": attempt.max_score if attempt else None,
                "percentage": attempt.percentage if attempt else None,
                "passed": attempt.passed if attempt else None,
            }
            rows.append(row)

        status_filter = request.query_params.get("status")
        if status_filter:
            rows = [row for row in rows if row["status"] == status_filter]
        passed_filter = request.query_params.get("passed")
        if passed_filter in {"true", "false"}:
            expected = passed_filter == "true"
            rows = [row for row in rows if row["passed"] is expected]

        try:
            minimum_score = request.query_params.get("score_min")
            maximum_score = request.query_params.get("score_max")
            if minimum_score not in (None, ""):
                minimum_score = float(minimum_score)
                rows = [
                    row
                    for row in rows
                    if row["percentage"] is not None
                    and float(row["percentage"]) >= minimum_score
                ]
            if maximum_score not in (None, ""):
                maximum_score = float(maximum_score)
                rows = [
                    row
                    for row in rows
                    if row["percentage"] is not None
                    and float(row["percentage"]) <= maximum_score
                ]
        except ValueError:
            return None

        ordering = request.query_params.get("ordering", "email")
        reverse = ordering.startswith("-")
        key = ordering.lstrip("-")
        key_functions = {
            "email": lambda row: row["user"]["email"].lower(),
            "status": lambda row: row["status"],
            "percentage": lambda row: float(row["percentage"] or -1),
            "submitted_at": lambda row: (
                row["submitted_at"]
                or row["started_at"]
                or datetime.min.replace(tzinfo=UTC)
            ),
        }
        rows.sort(key=key_functions.get(key, key_functions["email"]), reverse=reverse)
        return rows

    @action(detail=True, methods=["get"])
    def participants(self, request, pk=None):
        rows = self._participant_rows(request, self.get_object())
        if rows is None:
            return Response(
                {"score": "score_min and score_max must be numbers."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            limit = min(max(int(request.query_params.get("limit", 10)), 1), 100)
            offset = max(int(request.query_params.get("offset", 0)), 0)
        except ValueError:
            return Response(
                {"pagination": "limit and offset must be integers."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            {
                "count": len(rows),
                "results": rows[offset : offset + limit],
                "limit": limit,
                "offset": offset,
            }
        )

    @action(detail=True, methods=["get"], url_path="export-results")
    def export_results(self, request, pk=None):
        quiz = self.get_object()
        rows = self._participant_rows(request, quiz)
        if rows is None:
            return Response(
                {"score": "score_min and score_max must be numbers."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Quiz results"
        headers = [
            "Email",
            "First name",
            "Last name",
            "Third party",
            "Status",
            "Started at",
            "Last activity",
            "Submitted at",
            "Score",
            "Maximum score",
            "Percentage",
            "Passed",
        ]
        sheet.append(headers)
        header_fill = PatternFill("solid", fgColor="1D4ED8")
        for cell in sheet[1]:
            cell.fill = header_fill
            cell.font = Font(color="FFFFFF", bold=True)
            cell.alignment = Alignment(horizontal="center", vertical="center")

        def excel_datetime(value):
            if value is None:
                return None
            if timezone.is_aware(value):
                value = timezone.localtime(value)
            return value.replace(tzinfo=None, microsecond=0)

        for row in rows:
            user = row["user"]
            sheet.append(
                [
                    user["email"],
                    user["first_name"],
                    user["last_name"],
                    "Yes" if user["is_third_party"] else "No",
                    row["status"],
                    excel_datetime(row["started_at"]),
                    excel_datetime(row["last_saved_at"]),
                    excel_datetime(row["submitted_at"]),
                    row["score"],
                    row["max_score"],
                    row["percentage"],
                    "Yes" if row["passed"] is True else "No" if row["passed"] is False else "",
                ]
            )
        for header in ("Started at", "Last activity", "Submitted at"):
            column = headers.index(header) + 1
            for row_number in range(2, sheet.max_row + 1):
                sheet.cell(row_number, column).number_format = "dd/mm/yyyy hh:mm:ss"
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for index, header in enumerate(headers, 1):
            values = [str(header)] + [str(sheet.cell(row, index).value or "") for row in range(2, sheet.max_row + 1)]
            sheet.column_dimensions[get_column_letter(index)].width = min(
                max(len(value) for value in values) + 2, 42
            )

        output = BytesIO()
        workbook.save(output)
        output.seek(0)
        response = HttpResponse(
            output.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = (
            f'attachment; filename="quiz-results-{quiz.version}.xlsx"'
        )
        return response


class AdminQuestionViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, IsQuizAdministrator]
    serializer_class = AdminQuestionSerializer
    queryset = QuizQuestion.objects.select_related("quiz").prefetch_related("choices")

    def get_queryset(self):
        queryset = super().get_queryset()
        quiz_id = self.request.query_params.get("quiz")
        return queryset.filter(quiz_id=quiz_id) if quiz_id else queryset

    def destroy(self, request, *args, **kwargs):
        question = self.get_object()
        if not question.quiz.is_structurally_editable:
            return Response(
                {"question": "Published or attempted quizzes cannot be modified."},
                status=status.HTTP_409_CONFLICT,
            )
        return super().destroy(request, *args, **kwargs)

    @action(detail=True, methods=["post"], url_path="reorder-choices")
    def reorder_choices(self, request, pk=None):
        question = self.get_object()
        if not question.quiz.is_structurally_editable:
            return Response(
                {"question": "Published or attempted quizzes cannot be modified."},
                status=status.HTTP_409_CONFLICT,
            )
        choice_ids = request.data.get("choice_ids", [])
        choices = list(question.choices.filter(id__in=choice_ids))
        if len(choices) != len(choice_ids) or len(choices) != question.choices.count():
            return Response(
                {"choice_ids": "Provide every choice exactly once."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        choice_map = {str(choice.id): choice for choice in choices}
        with transaction.atomic():
            question.choices.update(order=1000000 + F("order"))
            for order, choice_id in enumerate(choice_ids):
                QuizChoice.objects.filter(pk=choice_map[str(choice_id)].pk).update(
                    order=order
                )
        return Response(AdminQuestionSerializer(question).data)


class AdminChoiceViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, IsQuizAdministrator]
    serializer_class = AdminChoiceSerializer
    queryset = QuizChoice.objects.select_related("question__quiz")

    def get_queryset(self):
        queryset = super().get_queryset()
        question_id = self.request.query_params.get("question")
        return queryset.filter(question_id=question_id) if question_id else queryset

    def destroy(self, request, *args, **kwargs):
        choice = self.get_object()
        if not choice.question.quiz.is_structurally_editable:
            return Response(
                {"choice": "Published or attempted quizzes cannot be modified."},
                status=status.HTTP_409_CONFLICT,
            )
        return super().destroy(request, *args, **kwargs)


class AdminAttemptViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAuthenticated, IsQuizAdministrator]
    serializer_class = AdminAttemptSerializer
    queryset = QuizAttempt.objects.select_related("quiz", "user").prefetch_related(
        "answers__selected_choices", "quiz__questions__choices"
    )
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["user__email", "user__first_name", "user__last_name"]
    ordering_fields = ["started_at", "submitted_at", "percentage", "status"]

    def get_queryset(self):
        queryset = super().get_queryset()
        quiz_id = self.request.query_params.get("quiz")
        return queryset.filter(quiz_id=quiz_id) if quiz_id else queryset
