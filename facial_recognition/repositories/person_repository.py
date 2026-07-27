from django.db.models import Count, Max, Q, QuerySet

from facial_recognition.models import Person


class PersonRepository:
    @staticmethod
    def get_all() -> QuerySet[Person]:
        return Person.objects.all()

    @staticmethod
    def search(search_term: str = "") -> QuerySet[Person]:
        queryset = Person.objects.all()

        if search_term:
            queryset = queryset.filter(
                Q(identification__icontains=search_term)
                | Q(first_name__icontains=search_term)
                | Q(last_name__icontains=search_term)
                | Q(email__icontains=search_term)
            )

        return queryset.order_by(
            "last_name",
            "first_name",
        )

    @staticmethod
    def get_by_id(person_id: int) -> Person:
        return Person.objects.get(pk=person_id)

    @staticmethod
    def identification_exists(
        identification: str,
        exclude_id: int | None = None,
    ) -> bool:
        queryset = Person.objects.filter(
            identification__iexact=identification,
        )

        if exclude_id is not None:
            queryset = queryset.exclude(pk=exclude_id)

        return queryset.exists()

    @staticmethod
    def create(**data) -> Person:
        return Person.objects.create(**data)

    @staticmethod
    def update(
        person: Person,
        **data,
    ) -> Person:
        for field, value in data.items():
            setattr(person, field, value)

        person.save()

        return person

    @staticmethod
    def delete(person: Person) -> None:
        person.delete()
    
    @staticmethod
    def get_detail_by_id(
        person_id: int,
    ) -> Person:
        return (
            Person.objects
            .prefetch_related("face_images")
            .get(pk=person_id)
        )

    @staticmethod
    def get_next_image_sequence(
        person: Person,
    ) -> int:
        result = person.face_images.aggregate(
            maximum=Max("sequence_number"),
        )

        maximum = result.get("maximum") or 0

        return maximum + 1

    @staticmethod
    def update_images_count(
        person: Person,
    ) -> Person:
        images_count = person.face_images.count()

        person.images_count = images_count
        person.save(
            update_fields=[
                "images_count",
                "updated_at",
            ],
        )

        return person