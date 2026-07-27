from typing import Any

from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from django.db.models import QuerySet

from facial_recognition.models import FaceImage, Person
from facial_recognition.repositories.face_image_repository import (
    FaceImageRepository,
)
from facial_recognition.repositories.person_repository import (
    PersonRepository,
)


class FaceImageNotFoundError(Exception):
    """Se lanza cuando una imagen facial no existe o no pertenece a la persona."""


class FaceImageService:
    def __init__(
        self,
        image_repository: FaceImageRepository | None = None,
        person_repository: PersonRepository | None = None,
    ) -> None:
        self.image_repository = (
            image_repository
            or FaceImageRepository()
        )

        self.person_repository = (
            person_repository
            or PersonRepository()
        )

    def list_person_images(
        self,
        person: Person,
    ) -> QuerySet[FaceImage]:
        return self.image_repository.get_by_person(
            person,
        )

    def get_image(
        self,
        face_image_id: int,
    ) -> FaceImage:
        try:
            return self.image_repository.get_by_id(
                face_image_id,
            )
        except ObjectDoesNotExist as error:
            raise FaceImageNotFoundError(
                "La imagen facial no existe.",
            ) from error

    def get_person_image(
        self,
        *,
        person: Person,
        face_image_id: int,
    ) -> FaceImage:
        try:
            return self.image_repository.get_by_id_and_person(
                face_image_id=face_image_id,
                person=person,
            )
        except ObjectDoesNotExist as error:
            raise FaceImageNotFoundError(
                "La imagen facial no existe para esta persona.",
            ) from error

    @transaction.atomic
    def upload_image(
        self,
        *,
        person: Person,
        image: Any,
    ) -> FaceImage:
        sequence_number = (
            self.person_repository
            .get_next_image_sequence(person)
        )

        face_image = self.image_repository.create(
            person=person,
            image=image,
            sequence_number=sequence_number,
            is_valid=True,
        )

        self.person_repository.update_images_count(
            person,
        )

        self._mark_person_as_not_trained(
            person,
        )

        return face_image

    @transaction.atomic
    def delete_image(
        self,
        *,
        face_image: FaceImage,
    ) -> None:
        person = face_image.person

        image_storage = face_image.image.storage
        image_name = face_image.image.name

        self.image_repository.delete(
            face_image,
        )

        self._reorder_images(
            person,
        )

        self.person_repository.update_images_count(
            person,
        )

        self._mark_person_as_not_trained(
            person,
        )

        if image_name:
            transaction.on_commit(
                lambda: image_storage.delete(
                    image_name,
                ),
            )

    def _reorder_images(
        self,
        person: Person,
    ) -> None:
        face_images = self.image_repository.get_by_person(
            person,
        )

        for sequence_number, face_image in enumerate(
            face_images,
            start=1,
        ):
            if (
                face_image.sequence_number
                == sequence_number
            ):
                continue

            self.image_repository.update_sequence_number(
                face_image,
                sequence_number,
            )

    @staticmethod
    def _mark_person_as_not_trained(
        person: Person,
    ) -> None:
        if not person.is_trained:
            return

        person.is_trained = False

        person.save(
            update_fields=[
                "is_trained",
                "updated_at",
            ],
        )