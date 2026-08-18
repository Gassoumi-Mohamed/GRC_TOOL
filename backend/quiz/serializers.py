from decimal import Decimal

from django.db import transaction
from django.db.models import Max
from rest_framework import serializers

from .models import Quiz, QuizAnswer, QuizAttempt, QuizChoice, QuizQuestion


class PublicChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = QuizChoice
        fields = ["id", "text", "order"]


class PublicQuestionSerializer(serializers.ModelSerializer):
    choices = PublicChoiceSerializer(many=True, read_only=True)

    class Meta:
        model = QuizQuestion
        fields = ["id", "text", "question_type", "order", "points", "choices"]


class PublicQuizSerializer(serializers.ModelSerializer):
    questions = PublicQuestionSerializer(many=True, read_only=True)
    question_count = serializers.IntegerField(source="questions.count", read_only=True)

    class Meta:
        model = Quiz
        fields = [
            "id",
            "title",
            "description",
            "version",
            "available_from",
            "available_until",
            "passing_score",
            "question_count",
            "questions",
        ]


class AttemptAnswerSerializer(serializers.ModelSerializer):
    question = serializers.UUIDField(source="question_id", read_only=True)
    selected_choices = serializers.PrimaryKeyRelatedField(many=True, read_only=True)

    class Meta:
        model = QuizAnswer
        fields = ["question", "selected_choices"]


class AttemptSerializer(serializers.ModelSerializer):
    answers = AttemptAnswerSerializer(many=True, read_only=True)

    class Meta:
        model = QuizAttempt
        fields = [
            "id",
            "quiz",
            "status",
            "started_at",
            "last_saved_at",
            "submitted_at",
            "score",
            "max_score",
            "percentage",
            "passed",
            "answers",
        ]


class AttemptResultSerializer(serializers.ModelSerializer):
    result = serializers.JSONField(source="result_snapshot", read_only=True)

    class Meta:
        model = QuizAttempt
        fields = [
            "id",
            "status",
            "started_at",
            "submitted_at",
            "score",
            "max_score",
            "percentage",
            "passed",
            "result",
        ]


class SaveAnswersSerializer(serializers.Serializer):
    answers = serializers.ListField(child=serializers.DictField(), allow_empty=True)


class GeneratedChoiceSerializer(serializers.Serializer):
    text = serializers.CharField(max_length=1000, trim_whitespace=True)
    is_correct = serializers.BooleanField()
    order = serializers.IntegerField(min_value=0, required=False)


class GeneratedQuestionSerializer(serializers.Serializer):
    text = serializers.CharField(max_length=2000, trim_whitespace=True)
    question_type = serializers.ChoiceField(
        choices=QuizQuestion.QuestionType.choices
    )
    points = serializers.DecimalField(
        max_digits=7,
        decimal_places=2,
        min_value=Decimal("0"),
        coerce_to_string=True,
    )
    explanation = serializers.CharField(max_length=4000, trim_whitespace=True)
    order = serializers.IntegerField(min_value=0, required=False)
    choices = GeneratedChoiceSerializer(many=True, min_length=2, max_length=12)

    def validate_choices(self, choices):
        normalized = [" ".join(choice["text"].casefold().split()) for choice in choices]
        if len(normalized) != len(set(normalized)):
            raise serializers.ValidationError("Choices must be unique.")
        return choices

    def validate(self, attrs):
        correct_count = sum(choice["is_correct"] for choice in attrs["choices"])
        if attrs["question_type"] == QuizQuestion.QuestionType.SINGLE:
            if correct_count != 1:
                raise serializers.ValidationError(
                    "Single-choice questions must have exactly one correct choice."
                )
        elif correct_count < 2 or correct_count == len(attrs["choices"]):
            raise serializers.ValidationError(
                "Multiple-choice questions need at least two correct choices and one incorrect choice."
            )
        return attrs


class GeneratedQuizPayloadSerializer(serializers.Serializer):
    questions = GeneratedQuestionSerializer(many=True, min_length=1, max_length=20)


class QuizAIGenerationRequestSerializer(serializers.Serializer):
    topic = serializers.CharField(max_length=300, trim_whitespace=True)
    difficulty = serializers.ChoiceField(choices=["easy", "medium", "hard"])
    number_of_questions = serializers.IntegerField(min_value=1, max_value=20)
    question_type = serializers.ChoiceField(
        choices=["single", "multiple", "mixed"]
    )
    existing_questions = serializers.ListField(
        child=serializers.CharField(max_length=2000, trim_whitespace=True),
        required=False,
        allow_empty=True,
        max_length=500,
    )


class QuizAIDraftQuestionSaveSerializer(GeneratedQuestionSerializer):
    def create(self, validated_data):
        quiz = self.context["quiz"]
        choices = validated_data.pop("choices")
        validated_data.pop("order", None)
        with transaction.atomic():
            locked_quiz = Quiz.objects.select_for_update().get(pk=quiz.pk)
            if not locked_quiz.is_structurally_editable:
                raise serializers.ValidationError(
                    "Published or attempted quizzes cannot be modified."
                )
            highest_order = locked_quiz.questions.aggregate(value=Max("order"))["value"]
            question = QuizQuestion.objects.create(
                quiz=locked_quiz,
                order=(highest_order + 1) if highest_order is not None else 0,
                **validated_data,
            )
            QuizChoice.objects.bulk_create(
                [
                    QuizChoice(
                        question=question,
                        text=choice["text"],
                        order=order,
                        is_correct=choice["is_correct"],
                    )
                    for order, choice in enumerate(choices)
                ]
            )
        return question


class AdminChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = QuizChoice
        fields = ["id", "question", "text", "order", "is_correct"]

    def validate_question(self, question):
        if not question.quiz.is_structurally_editable:
            raise serializers.ValidationError(
                "Published or attempted quizzes cannot be modified."
            )
        return question

    def validate(self, attrs):
        question = attrs.get("question") or getattr(self.instance, "question", None)
        if question and not question.quiz.is_structurally_editable:
            raise serializers.ValidationError(
                "Published or attempted quizzes cannot be modified."
            )
        return attrs


class AdminQuestionSerializer(serializers.ModelSerializer):
    choices = AdminChoiceSerializer(many=True, read_only=True)

    class Meta:
        model = QuizQuestion
        fields = [
            "id",
            "quiz",
            "text",
            "question_type",
            "order",
            "points",
            "explanation",
            "choices",
        ]

    def validate_quiz(self, quiz):
        if not quiz.is_structurally_editable:
            raise serializers.ValidationError(
                "Published or attempted quizzes cannot be modified."
            )
        return quiz

    def validate(self, attrs):
        quiz = attrs.get("quiz") or getattr(self.instance, "quiz", None)
        if quiz and not quiz.is_structurally_editable:
            raise serializers.ValidationError(
                "Published or attempted quizzes cannot be modified."
            )
        return attrs


class AdminQuizSerializer(serializers.ModelSerializer):
    questions = AdminQuestionSerializer(many=True, read_only=True)
    question_count = serializers.IntegerField(source="questions.count", read_only=True)
    attempt_count = serializers.IntegerField(source="attempts.count", read_only=True)
    is_structurally_editable = serializers.BooleanField(read_only=True)

    class Meta:
        model = Quiz
        fields = [
            "id",
            "title",
            "description",
            "version",
            "status",
            "available_from",
            "available_until",
            "passing_score",
            "success_message",
            "failure_message",
            "question_count",
            "attempt_count",
            "is_structurally_editable",
            "created_at",
            "updated_at",
            "questions",
        ]
        read_only_fields = ["status", "created_at", "updated_at"]

    def validate(self, attrs):
        if self.instance and not self.instance.is_structurally_editable:
            raise serializers.ValidationError(
                "Published or attempted quizzes must be cloned before editing."
            )
        return attrs


class AdminAttemptSerializer(serializers.ModelSerializer):
    user = serializers.SerializerMethodField()
    quiz = serializers.SerializerMethodField()
    answers = serializers.SerializerMethodField()
    result = serializers.JSONField(source="result_snapshot", read_only=True)

    class Meta:
        model = QuizAttempt
        fields = [
            "id",
            "user",
            "quiz",
            "status",
            "started_at",
            "last_saved_at",
            "submitted_at",
            "score",
            "max_score",
            "percentage",
            "passed",
            "answers",
            "result",
        ]

    def get_user(self, obj):
        return {
            "id": str(obj.user_id),
            "email": obj.user.email,
            "first_name": obj.user.first_name,
            "last_name": obj.user.last_name,
            "is_third_party": obj.user.is_third_party,
        }

    def get_quiz(self, obj):
        return {
            "id": str(obj.quiz_id),
            "title": obj.quiz.title,
            "version": obj.quiz.version,
        }

    def get_answers(self, obj):
        if obj.status == QuizAttempt.Status.COMPLETED:
            return obj.result_snapshot.get("questions", [])

        selected_by_question = {
            answer.question_id: {str(choice.id) for choice in answer.selected_choices.all()}
            for answer in obj.answers.all()
        }
        questions = []
        for question in obj.quiz.questions.all():
            selected_ids = selected_by_question.get(question.id, set())
            choices = list(question.choices.all())
            correct_ids = {str(choice.id) for choice in choices if choice.is_correct}
            questions.append({
                "id": str(question.id),
                "text": question.text,
                "question_type": question.question_type,
                "order": question.order,
                "points": str(question.points),
                "awarded_points": "0",
                "is_correct": bool(selected_ids) and selected_ids == correct_ids,
                "explanation": question.explanation,
                "selected_choices": list(selected_ids),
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
            })
        return questions
