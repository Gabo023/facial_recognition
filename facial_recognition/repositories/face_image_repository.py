from typing import Any

from django.db.models import QuerySet

from facial_recognition.models import FaceImage, Person


class FaceImageRepository:
    @staticmethod
    def get_by_person(
        person: Person,
    ) -> QuerySet[FaceImage]:
        return (
            FaceImage.objects
            .filter(person=person)
            .order_by(
                "sequence_number",
                "created_at",
            )
        )

    @staticmethod
    def get_by_id(
        face_image_id: int,
    ) -> FaceImage:
        return (
            FaceImage.objects
            .select_related("person")
            .get(pk=face_image_id)
        )

    @staticmethod
    def get_by_id_and_person(
        *,
        face_image_id: int,
        person: Person,
    ) -> FaceImage:
        return (
            FaceImage.objects
            .select_related("person")
            .get(
                pk=face_image_id,
                person=person,
            )
        )

    @staticmethod
    def create(
        *,
        person: Person,
        image: Any,
        sequence_number: int,
        is_valid: bool = True,
    ) -> FaceImage:
        return FaceImage.objects.create(
            person=person,
            image=image,
            sequence_number=sequence_number,
            is_valid=is_valid,
        )

    @staticmethod
    def delete(
        face_image: FaceImage,
    ) -> None:
        face_image.delete()

    @staticmethod
    def update_sequence_number(
        face_image: FaceImage,
        sequence_number: int,
    ) -> FaceImage:
        face_image.sequence_number = sequence_number

        face_image.save(
            update_fields=[
                "sequence_number",
            ],
        )

        return face_image