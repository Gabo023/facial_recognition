from django.contrib import admin

from facial_recognition.models import (
    FaceImage,
    FaceModelLabel,
    Person,
    RecognitionEvent,
    TrainingRun,
)


@admin.register(Person)
class PersonAdmin(admin.ModelAdmin):
    list_display = (
        "identification",
        "first_name",
        "last_name",
        "email",
        "images_count",
        "is_trained",
        "is_active",
    )

    search_fields = (
        "identification",
        "first_name",
        "last_name",
        "email",
    )

    list_filter = (
        "is_active",
        "is_trained",
    )


@admin.register(FaceImage)
class FaceImageAdmin(admin.ModelAdmin):
    list_display = (
        "person",
        "sequence_number",
        "is_valid",
        "created_at",
    )

    search_fields = (
        "person__identification",
        "person__first_name",
        "person__last_name",
    )

    list_filter = (
        "is_valid",
        "created_at",
    )


@admin.register(FaceModelLabel)
class FaceModelLabelAdmin(admin.ModelAdmin):
    list_display = (
        "label",
        "person",
        "created_at",
    )

    search_fields = (
        "person__identification",
        "person__first_name",
        "person__last_name",
    )


@admin.register(TrainingRun)
class TrainingRunAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "status",
        "people_count",
        "images_count",
        "created_at",
    )

    list_filter = (
        "status",
        "created_at",
    )


@admin.register(RecognitionEvent)
class RecognitionEventAdmin(admin.ModelAdmin):
    list_display = (
        "person",
        "predicted_label",
        "confidence",
        "is_recognized",
        "created_at",
    )

    search_fields = (
        "person__identification",
        "person__first_name",
        "person__last_name",
    )

    list_filter = (
        "is_recognized",
        "created_at",
    )