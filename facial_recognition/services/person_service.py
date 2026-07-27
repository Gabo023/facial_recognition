from django.core.exceptions import ValidationError
from django.db import transaction

from facial_recognition.models import Person
from facial_recognition.repositories.person_repository import (
    PersonRepository,
)


class PersonService:
    def __init__(
        self,
        repository: PersonRepository | None = None,
    ):
        self.repository = repository or PersonRepository()

    def list_people(
        self,
        search_term: str = "",
    ):
        return self.repository.search(
            search_term=search_term.strip(),
        )

    def get_person(
        self,
        person_id: int,
    ) -> Person:
        return self.repository.get_by_id(person_id)

    @transaction.atomic
    def create_person(
        self,
        *,
        identification: str,
        first_name: str,
        last_name: str,
        email: str = "",
        is_active: bool = True,
    ) -> Person:
        identification = identification.strip()
        first_name = first_name.strip()
        last_name = last_name.strip()
        email = email.strip().lower()

        if self.repository.identification_exists(
            identification=identification,
        ):
            raise ValidationError(
                {
                    "identification": (
                        "Ya existe una persona con esta identificación."
                    ),
                },
            )

        return self.repository.create(
            identification=identification,
            first_name=first_name,
            last_name=last_name,
            email=email,
            is_active=is_active,
        )

    @transaction.atomic
    def update_person(
        self,
        *,
        person: Person,
        identification: str,
        first_name: str,
        last_name: str,
        email: str = "",
        is_active: bool = True,
    ) -> Person:
        identification = identification.strip()
        first_name = first_name.strip()
        last_name = last_name.strip()
        email = email.strip().lower()

        if self.repository.identification_exists(
            identification=identification,
            exclude_id=person.pk,
        ):
            raise ValidationError(
                {
                    "identification": (
                        "Ya existe otra persona con esta identificación."
                    ),
                },
            )

        return self.repository.update(
            person,
            identification=identification,
            first_name=first_name,
            last_name=last_name,
            email=email,
            is_active=is_active,
        )

    @transaction.atomic
    def toggle_status(
        self,
        person: Person,
    ) -> Person:
        person.is_active = not person.is_active
        person.save(
            update_fields=[
                "is_active",
                "updated_at",
            ],
        )

        return person

    @transaction.atomic
    def delete_person(
        self,
        person: Person,
    ) -> None:
        self.repository.delete(person)