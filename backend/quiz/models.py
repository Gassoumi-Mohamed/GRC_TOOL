from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from core.base_models import AbstractBaseModel


class Quiz(AbstractBaseModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        ARCHIVED = "archived", "Archived"

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    version = models.CharField(max_length=32, default="1.0")
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.DRAFT
    )
    available_from = models.DateTimeField(null=True, blank=True)
    available_until = models.DateTimeField(null=True, blank=True)
    passing_score = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True
    )
    success_message = models.TextField(blank=True)
    failure_message = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["status"],
                condition=Q(status="published"),
                name="quiz_single_published_version",
            )
        ]

    def __str__(self):
        return f"{self.title} ({self.version})"

    @property
    def is_available(self):
        now = timezone.now()
        return (
            self.status == self.Status.PUBLISHED
            and (self.available_from is None or self.available_from <= now)
            and (self.available_until is None or self.available_until >= now)
        )

    @property
    def is_structurally_editable(self):
        return self.status == self.Status.DRAFT and not self.attempts.exists()

    def clean(self):
        super().clean()
        errors = {}
        if (
            self.available_from
            and self.available_until
            and self.available_until <= self.available_from
        ):
            errors["available_until"] = "The end date must be after the start date."
        if self.passing_score is not None and not Decimal("0") <= self.passing_score <= Decimal("100"):
            errors["passing_score"] = "The passing score must be between 0 and 100."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.is_published = self.status == self.Status.PUBLISHED
        super().save(*args, **kwargs)


class QuizQuestion(AbstractBaseModel):
    class QuestionType(models.TextChoices):
        SINGLE = "single", "Single choice"
        MULTIPLE = "multiple", "Multiple choice"

    quiz = models.ForeignKey(Quiz, related_name="questions", on_delete=models.CASCADE)
    text = models.TextField()
    question_type = models.CharField(
        max_length=16, choices=QuestionType.choices, default=QuestionType.SINGLE
    )
    order = models.PositiveIntegerField(default=0)
    points = models.DecimalField(max_digits=7, decimal_places=2, default=1)
    explanation = models.TextField(blank=True)

    class Meta:
        ordering = ["order", "created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["quiz", "order"], name="quiz_question_unique_order"
            )
        ]

    def __str__(self):
        return self.text[:80]

    def clean(self):
        super().clean()
        if self.points < 0:
            raise ValidationError({"points": "Points cannot be negative."})
        if self.quiz_id and not self.quiz.is_structurally_editable:
            raise ValidationError("Published or attempted quizzes cannot be modified.")


class QuizChoice(AbstractBaseModel):
    question = models.ForeignKey(
        QuizQuestion, related_name="choices", on_delete=models.CASCADE
    )
    text = models.TextField()
    order = models.PositiveIntegerField(default=0)
    is_correct = models.BooleanField(default=False)

    class Meta:
        ordering = ["order", "created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["question", "order"], name="quiz_choice_unique_order"
            )
        ]

    def __str__(self):
        return self.text[:80]

    def clean(self):
        super().clean()
        if self.question_id and not self.question.quiz.is_structurally_editable:
            raise ValidationError("Published or attempted quizzes cannot be modified.")


class QuizAttempt(AbstractBaseModel):
    class Status(models.TextChoices):
        IN_PROGRESS = "in_progress", "In progress"
        COMPLETED = "completed", "Completed"

    quiz = models.ForeignKey(Quiz, related_name="attempts", on_delete=models.PROTECT)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="quiz_attempts", on_delete=models.PROTECT
    )
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.IN_PROGRESS
    )
    started_at = models.DateTimeField(default=timezone.now)
    last_saved_at = models.DateTimeField(default=timezone.now)
    submitted_at = models.DateTimeField(null=True, blank=True)
    score = models.DecimalField(max_digits=9, decimal_places=2, null=True, blank=True)
    max_score = models.DecimalField(
        max_digits=9, decimal_places=2, null=True, blank=True
    )
    percentage = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True
    )
    passed = models.BooleanField(null=True, blank=True)
    result_snapshot = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-started_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["quiz", "user"], name="quiz_attempt_unique_user_version"
            )
        ]

    def __str__(self):
        return f"{self.user.email} - {self.quiz}"


class QuizAnswer(AbstractBaseModel):
    attempt = models.ForeignKey(
        QuizAttempt, related_name="answers", on_delete=models.CASCADE
    )
    question = models.ForeignKey(
        QuizQuestion, related_name="answers", on_delete=models.PROTECT
    )
    selected_choices = models.ManyToManyField(QuizChoice, related_name="answers")

    class Meta:
        ordering = ["question__order"]
        constraints = [
            models.UniqueConstraint(
                fields=["attempt", "question"], name="quiz_answer_unique_question"
            )
        ]

    def clean(self):
        super().clean()
        if self.attempt_id and self.question_id:
            if self.attempt.quiz_id != self.question.quiz_id:
                raise ValidationError("The question does not belong to this quiz.")
            if self.attempt.status == QuizAttempt.Status.COMPLETED:
                raise ValidationError("Completed attempts cannot be modified.")

