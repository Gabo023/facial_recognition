from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone

from facial_recognition.models import (
    Person,
    TrainingRun,
)
from facial_recognition.repositories.training_repository import (
    TrainingRepository,
)
from facial_recognition.services.face_detection_service import (
    FaceDetectionError,
    FaceDetectionService,
)


class TrainingServiceError(Exception):
    """
    Error controlado durante el entrenamiento facial.
    """


@dataclass
class SkippedImage:
    """
    Representa una imagen que no pudo utilizarse durante el entrenamiento.
    """

    person_id: int
    person_name: str
    image_id: int
    image_name: str
    reason: str


@dataclass
class TrainingResult:
    """
    Resultado final de una ejecución de entrenamiento.
    """

    training_run: TrainingRun
    people_count: int
    images_count: int
    skipped_images: list[SkippedImage] = field(default_factory=list)

    @property
    def skipped_images_count(self) -> int:
        return len(self.skipped_images)


class TrainingService:
    """
    Servicio de aplicación encargado de entrenar el modelo facial LBPH.
    """

    DEFAULT_MINIMUM_IMAGES_PER_PERSON = 3

    def __init__(
        self,
        repository: TrainingRepository | None = None,
        face_detection_service: FaceDetectionService | None = None,
        minimum_images_per_person: int = DEFAULT_MINIMUM_IMAGES_PER_PERSON,
    ) -> None:
        if minimum_images_per_person <= 0:
            raise ValueError(
                "La cantidad mínima de imágenes por persona debe ser mayor que cero."
            )

        self.repository = repository or TrainingRepository()
        self.face_detection_service = (
            face_detection_service or FaceDetectionService()
        )
        self.minimum_images_per_person = minimum_images_per_person

    def train(self) -> TrainingResult:
        """
        Ejecuta el entrenamiento completo.

        Flujo:

        1. Crea el registro TrainingRun.
        2. Obtiene personas activas con imágenes válidas.
        3. Detecta y prepara cada rostro.
        4. Excluye personas sin suficientes imágenes procesables.
        5. Entrena LBPH.
        6. Guarda el archivo del modelo.
        7. Regenera las etiquetas FaceModelLabel.
        8. Marca las personas incluidas como entrenadas.
        9. Finaliza el TrainingRun.
        """

        training_run = self.repository.create_training_run()

        try:
            self._mark_as_processing(training_run)

            recognizer = self._create_lbph_recognizer()

            (
                training_faces,
                training_labels,
                person_labels,
                skipped_images,
            ) = self._prepare_training_dataset()

            self._validate_dataset(
                training_faces=training_faces,
                training_labels=training_labels,
                person_labels=person_labels,
            )

            recognizer.train(
                training_faces,
                training_labels,
            )

            model_content = self._serialize_model(recognizer)

            with transaction.atomic():
                self.repository.delete_model_labels()
                self.repository.mark_all_people_as_not_trained()

                for person, label in person_labels:
                    self.repository.create_model_label(
                        person=person,
                        label=label,
                    )

                    self.repository.mark_person_as_trained(person)

                self._save_completed_training(
                    training_run=training_run,
                    model_content=model_content,
                    people_count=len(person_labels),
                    images_count=len(training_faces),
                )

            return TrainingResult(
                training_run=training_run,
                people_count=len(person_labels),
                images_count=len(training_faces),
                skipped_images=skipped_images,
            )

        except Exception as error:
            self._mark_as_failed(
                training_run=training_run,
                error=error,
            )

            if isinstance(error, TrainingServiceError):
                raise

            raise TrainingServiceError(
                f"No se pudo completar el entrenamiento facial: {error}"
            ) from error

    def _prepare_training_dataset(
        self,
    ) -> tuple[
        list[np.ndarray],
        np.ndarray,
        list[tuple[Person, int]],
        list[SkippedImage],
    ]:
        """
        Construye las imágenes y etiquetas que utilizará LBPH.
        """

        people = self.repository.get_active_people_with_valid_images()

        training_faces: list[np.ndarray] = []
        training_label_values: list[int] = []
        person_labels: list[tuple[Person, int]] = []
        skipped_images: list[SkippedImage] = []

        next_label = 0

        for person in people:
            valid_faces: list[np.ndarray] = []

            face_images = self.repository.get_valid_images_by_person(
                person
            )

            for face_image in face_images:
                try:
                    prepared_face = (
                        self.face_detection_service
                        .prepare_face_from_field_file(
                            face_image.image
                        )
                    )

                    self._validate_prepared_face(prepared_face)

                    valid_faces.append(prepared_face)

                except FaceDetectionError as error:
                    skipped_images.append(
                        SkippedImage(
                            person_id=person.pk,
                            person_name=person.full_name,
                            image_id=face_image.pk,
                            image_name=face_image.image.name,
                            reason=str(error),
                        )
                    )

                except Exception as error:
                    skipped_images.append(
                        SkippedImage(
                            person_id=person.pk,
                            person_name=person.full_name,
                            image_id=face_image.pk,
                            image_name=face_image.image.name,
                            reason=(
                                f"Error inesperado al procesar la imagen: "
                                f"{error}"
                            ),
                        )
                    )

            if len(valid_faces) < self.minimum_images_per_person:
                continue

            person_labels.append(
                (
                    person,
                    next_label,
                )
            )

            for prepared_face in valid_faces:
                training_faces.append(prepared_face)
                training_label_values.append(next_label)

            next_label += 1

        labels_array = np.asarray(
            training_label_values,
            dtype=np.int32,
        )

        return (
            training_faces,
            labels_array,
            person_labels,
            skipped_images,
        )

    def _create_lbph_recognizer(self) -> Any:
        """
        Crea el reconocedor LBPH y valida que OpenCV incluya cv2.face.
        """

        face_module = getattr(cv2, "face", None)

        if face_module is None:
            raise TrainingServiceError(
                "La instalación actual de OpenCV no contiene el módulo "
                "'cv2.face'. Instala el paquete opencv-contrib-python."
            )

        create_recognizer = getattr(
            face_module,
            "LBPHFaceRecognizer_create",
            None,
        )

        if create_recognizer is None:
            raise TrainingServiceError(
                "OpenCV no tiene disponible "
                "'LBPHFaceRecognizer_create'. Verifica la instalación de "
                "opencv-contrib-python."
            )

        try:
            return create_recognizer(
                radius=1,
                neighbors=8,
                grid_x=8,
                grid_y=8,
                threshold=80.0,
            )
        except TypeError:
            # Compatibilidad con versiones que no admiten argumentos nombrados.
            return create_recognizer(
                1,
                8,
                8,
                8,
                80.0,
            )
        except Exception as error:
            raise TrainingServiceError(
                f"No fue posible crear el reconocedor LBPH: {error}"
            ) from error

    def _validate_prepared_face(
        self,
        prepared_face: np.ndarray,
    ) -> None:
        """
        Valida la matriz facial preparada antes de enviarla a LBPH.
        """

        if not isinstance(prepared_face, np.ndarray):
            raise FaceDetectionError(
                "El rostro preparado no es una matriz NumPy."
            )

        if prepared_face.size == 0:
            raise FaceDetectionError(
                "El rostro preparado está vacío."
            )

        if prepared_face.ndim != 2:
            raise FaceDetectionError(
                "El rostro preparado debe estar en escala de grises."
            )

        if prepared_face.dtype != np.uint8:
            raise FaceDetectionError(
                "El rostro preparado debe tener tipo de datos uint8."
            )

    def _validate_dataset(
        self,
        training_faces: list[np.ndarray],
        training_labels: np.ndarray,
        person_labels: list[tuple[Person, int]],
    ) -> None:
        """
        Verifica que exista información suficiente para entrenar.
        """

        if not person_labels:
            raise TrainingServiceError(
                "No existen personas con suficientes imágenes faciales "
                "válidas para realizar el entrenamiento."
            )

        if not training_faces:
            raise TrainingServiceError(
                "No se obtuvo ningún rostro válido para entrenar."
            )

        if training_labels.size == 0:
            raise TrainingServiceError(
                "No se generaron etiquetas para el entrenamiento."
            )

        if len(training_faces) != training_labels.size:
            raise TrainingServiceError(
                "La cantidad de rostros no coincide con la cantidad "
                "de etiquetas."
            )

        image_shapes = {
            face.shape
            for face in training_faces
        }

        if len(image_shapes) != 1:
            raise TrainingServiceError(
                "Todas las imágenes faciales deben tener las mismas "
                "dimensiones."
            )

    def _serialize_model(
        self,
        recognizer: Any,
    ) -> bytes:
        """
        Guarda temporalmente el modelo LBPH y devuelve sus bytes.
        """

        temporary_path: str | None = None

        try:
            with tempfile.NamedTemporaryFile(
                suffix=".yml",
                delete=False,
            ) as temporary_file:
                temporary_path = temporary_file.name

            recognizer.write(temporary_path)

            model_path = Path(temporary_path)

            if not model_path.exists():
                raise TrainingServiceError(
                    "OpenCV no generó el archivo del modelo."
                )

            if model_path.stat().st_size <= 0:
                raise TrainingServiceError(
                    "El archivo generado para el modelo está vacío."
                )

            return model_path.read_bytes()

        except TrainingServiceError:
            raise

        except Exception as error:
            raise TrainingServiceError(
                f"No se pudo serializar el modelo LBPH: {error}"
            ) from error

        finally:
            if temporary_path and os.path.exists(temporary_path):
                try:
                    os.remove(temporary_path)
                except OSError:
                    pass

    def _mark_as_processing(
        self,
        training_run: TrainingRun,
    ) -> None:
        training_run.status = TrainingRun.Status.PROCESSING
        training_run.started_at = timezone.now()
        training_run.completed_at = None
        training_run.error_message = ""

        training_run.save(
            update_fields=[
                "status",
                "started_at",
                "completed_at",
                "error_message",
            ]
        )

    def _save_completed_training(
        self,
        training_run: TrainingRun,
        model_content: bytes,
        people_count: int,
        images_count: int,
    ) -> None:
        filename = (
            f"lbph_model_training_{training_run.pk}.yml"
        )

        training_run.model_file.save(
            filename,
            ContentFile(model_content),
            save=False,
        )

        training_run.status = TrainingRun.Status.COMPLETED
        training_run.people_count = people_count
        training_run.images_count = images_count
        training_run.error_message = ""
        training_run.completed_at = timezone.now()

        training_run.save(
            update_fields=[
                "status",
                "people_count",
                "images_count",
                "model_file",
                "error_message",
                "completed_at",
            ]
        )

    def _mark_as_failed(
        self,
        training_run: TrainingRun,
        error: Exception,
    ) -> None:
        try:
            training_run.status = TrainingRun.Status.FAILED
            training_run.error_message = str(error)
            training_run.completed_at = timezone.now()

            training_run.save(
                update_fields=[
                    "status",
                    "error_message",
                    "completed_at",
                ]
            )

        except Exception:
            # No sustituimos el error original por un fallo al actualizar
            # el registro del entrenamiento.
            pass