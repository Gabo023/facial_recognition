from django.db.models import Count, QuerySet

from facial_recognition.models import (
    FaceImage,
    FaceModelLabel,
    Person,
    TrainingRun,
)


class TrainingRepository:
    def get_active_people_with_valid_images(
        self,
    ) -> QuerySet[Person]:
        return (
            Person.objects
            .filter(
                is_active=True,
                face_images__is_valid=True,
            )
            .annotate(
                valid_images_count=Count(
                    "face_images",
                    distinct=True,
                )
            )
            .filter(
                valid_images_count__gt=0,
            )
            .distinct()
            .order_by(
                "last_name",
                "first_name",
                "id",
            )
        )

    def get_valid_images_by_person(
        self,
        person: Person,
    ) -> QuerySet[FaceImage]:
        return (
            FaceImage.objects
            .filter(
                person=person,
                is_valid=True,
            )
            .order_by(
                "sequence_number",
                "id",
            )
        )

    def create_training_run(
        self,
    ) -> TrainingRun:
        return TrainingRun.objects.create(
            status=TrainingRun.Status.PENDING,
        )

    def create_model_label(
        self,
        person: Person,
        label: int,
    ) -> FaceModelLabel:
        return FaceModelLabel.objects.create(
            person=person,
            label=label,
        )

    def delete_model_labels(self) -> int:
        deleted_count, _ = FaceModelLabel.objects.all().delete()
        return deleted_count

    def mark_person_as_trained(
        self,
        person: Person,
    ) -> None:
        Person.objects.filter(
            pk=person.pk,
        ).update(
            is_trained=True,
        )

    def mark_all_people_as_not_trained(
        self,
    ) -> int:
        return Person.objects.filter(
            is_trained=True,
        ).update(
            is_trained=False,
        )