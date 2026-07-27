from __future__ import annotations

from django.db.models import QuerySet

from facial_recognition.models import (
    FaceModelLabel,
    Person,
    RecognitionEvent,
    TrainingRun,
)


class RecognitionRepository:
    """
    Repositorio encargado del acceso a datos necesario
    para el reconocimiento facial.
    """

    def get_latest_completed_training(self) -> TrainingRun | None:
        """
        Obtiene el último entrenamiento completado que tenga
        un archivo de modelo asociado.
        """

        return (
            TrainingRun.objects
            .filter(
                status=TrainingRun.Status.COMPLETED,
            )
            .exclude(
                model_file="",
            )
            .order_by(
                "-completed_at",
                "-created_at",
                "-id",
            )
            .first()
        )

    def get_person_by_label(
        self,
        label: int,
    ) -> Person | None:
        """
        Obtiene la persona asociada a una etiqueta LBPH.
        """

        model_label = (
            FaceModelLabel.objects
            .select_related("person")
            .filter(
                label=label,
                person__is_active=True,
                person__is_trained=True,
            )
            .first()
        )

        if model_label is None:
            return None

        return model_label.person

    def get_model_label(
        self,
        label: int,
    ) -> FaceModelLabel | None:
        """
        Obtiene el registro completo de etiqueta facial.
        """

        return (
            FaceModelLabel.objects
            .select_related("person")
            .filter(
                label=label,
            )
            .first()
        )

    def get_all_model_labels(
        self,
    ) -> QuerySet[FaceModelLabel]:
        """
        Devuelve todas las etiquetas actuales del modelo.
        """

        return (
            FaceModelLabel.objects
            .select_related("person")
            .filter(
                person__is_active=True,
                person__is_trained=True,
            )
            .order_by(
                "label",
            )
        )

    def create_recognition_event(
        self,
        *,
        person: Person | None,
        predicted_label: int | None,
        confidence: float | None,
        is_recognized: bool,
    ) -> RecognitionEvent:
        """
        Registra un evento de reconocimiento.

        La evidencia se guardará posteriormente desde el servicio,
        porque requiere un archivo de imagen.
        """

        return RecognitionEvent.objects.create(
            person=person,
            predicted_label=predicted_label,
            confidence=confidence,
            is_recognized=is_recognized,
        )

    def update_recognition_event_evidence(
        self,
        event: RecognitionEvent,
    ) -> RecognitionEvent:
        """
        Guarda nuevamente el evento después de asignar
        el archivo de evidencia.
        """

        event.save(
            update_fields=[
                "evidence",
            ]
        )

        return event