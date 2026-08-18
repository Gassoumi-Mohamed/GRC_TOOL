from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    ActiveQuizView,
    AdminAttemptViewSet,
    AdminChoiceViewSet,
    AdminQuestionViewSet,
    AdminQuizViewSet,
    AttemptAnswersView,
    AttemptResultView,
    MyQuizzesView,
    QuizAIGenerateView,
    QuizAIHealthView,
    StartAttemptView,
    SubmitAttemptView,
)

router = DefaultRouter()
router.register("admin/quizzes", AdminQuizViewSet, basename="quiz-admin")
router.register("admin/questions", AdminQuestionViewSet, basename="quiz-question-admin")
router.register("admin/choices", AdminChoiceViewSet, basename="quiz-choice-admin")
router.register("admin/attempts", AdminAttemptViewSet, basename="quiz-attempt-admin")

urlpatterns = [
    path("admin/ai/health/", QuizAIHealthView.as_view(), name="quiz-ai-health"),
    path("admin/ai/generate/", QuizAIGenerateView.as_view(), name="quiz-ai-generate"),
    path("active/", ActiveQuizView.as_view(), name="quiz-active"),
    path("mine/", MyQuizzesView.as_view(), name="quiz-mine"),
    path("attempts/start/", StartAttemptView.as_view(), name="quiz-attempt-start"),
    path(
        "attempts/<uuid:pk>/answers/",
        AttemptAnswersView.as_view(),
        name="quiz-attempt-answers",
    ),
    path(
        "attempts/<uuid:pk>/submit/",
        SubmitAttemptView.as_view(),
        name="quiz-attempt-submit",
    ),
    path(
        "attempts/<uuid:pk>/result/",
        AttemptResultView.as_view(),
        name="quiz-attempt-result",
    ),
    path("", include(router.urls)),
]
