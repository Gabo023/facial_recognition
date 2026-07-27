from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any, BinaryIO

import cv2
import numpy as np
from django.core.files.base import ContentFile, File

from facial_recognition.models import (
    Person,
    RecognitionEvent,
    TrainingRun,
)
from facial_recognition.repositories.recognition_repository import (
    RecognitionRepository,
)
from facial_recognition.services.face_detection_service import (
    FaceDetectionError,
    FaceDetectionService,
)


class RecognitionServiceError(Exception):
    """
    Error controlado durante el proceso de reconocimiento facial.
    """


@dataclass
class RecognitionResult:
    """
    Resultado de una operación de reconocimiento facial.
    """

    event: RecognitionEvent
    person: Person | None
    predicted_label: int | None
    distance: float | None
    confidence_percentage: float
    is_recognized: bool
    training_run: TrainingRun

    @property
    def person_name(self) -> str:
        if self.person is None:
            return "Desconocido"

        return self.person.full_name


class RecognitionService:
    """
    Servicio encargado de reconocer una persona mediante el modelo LBPH.
    """

    DEFAULT_MAX_DISTANCE = 80.0

    def __init__(
        self,
        repository: RecognitionRepository | None = None,
        face_detection_service: FaceDetectionService | None = None,
        maximum_distance: float = DEFAULT_MAX_DISTANCE,
    ) -> None:
        if maximum_distance <= 0:
            raise ValueError(
                "La distancia máxima de reconocimiento debe ser mayor que cero."
            )

        self.repository = repository or RecognitionRepository()

        self.face_detection_service = (
            face_detection_service or FaceDetectionService()
        )

        self.maximum_distance = float(maximum_distance)

    def recognize_from_field_file(
        self,
        image_file: Any,
        *,
        save_evidence: bool = True,
    ) -> RecognitionResult:
        """
        Reconoce un rostro desde un archivo compatible con Django.

        Puede recibir:

        - ImageFieldFile
        - UploadedFile
        - File
        - archivo binario con read()
        """

        training_run = self._get_available_training()

        prepared_face = (
            self.face_detection_service.prepare_face_from_field_file(
                image_file
            )
        )

        self._validate_prepared_face(prepared_face)

        recognizer = self._load_recognizer(training_run)

        predicted_label, distance = self._predict(
            recognizer=recognizer,
            prepared_face=prepared_face,
        )

        person = self.repository.get_person_by_label(
            predicted_label
        )

        is_recognized = (
            person is not None
            and distance <= self.maximum_distance
        )

        if not is_recognized:
            person = None

        confidence_percentage = self._distance_to_percentage(
            distance
        )

        event = self.repository.create_recognition_event(
            person=person,
            predicted_label=predicted_label,
            confidence=self._to_decimal(
                confidence_percentage
            ),
            is_recognized=is_recognized,
        )

        if save_evidence:
            self._save_evidence(
                event=event,
                image_file=image_file,
            )

        return RecognitionResult(
            event=event,
            person=person,
            predicted_label=predicted_label,
            distance=distance,
            confidence_percentage=confidence_percentage,
            is_recognized=is_recognized,
            training_run=training_run,
        )

    def recognize_from_bytes(
        self,
        image_bytes: bytes,
        *,
        filename: str = "recognition.jpg",
        save_evidence: bool = True,
    ) -> RecognitionResult:
        """
        Reconoce un rostro recibido como bytes.
        """

        if not image_bytes:
            raise RecognitionServiceError(
                "La imagen recibida está vacía."
            )

        image_file = ContentFile(
            image_bytes,
            name=filename,
        )

        return self.recognize_from_field_file(
            image_file,
            save_evidence=save_evidence,
        )

    def _get_available_training(self) -> TrainingRun:
        """
        Obtiene y valida el último modelo entrenado.
        """

        training_run = (
            self.repository.get_latest_completed_training()
        )

        if training_run is None:
            raise RecognitionServiceError(
                "No existe un entrenamiento facial completado."
            )

        if not training_run.model_file:
            raise RecognitionServiceError(
                "El entrenamiento no tiene un archivo de modelo."
            )

        if not training_run.model_file.name:
            raise RecognitionServiceError(
                "La ruta del archivo del modelo está vacía."
            )

        return training_run

    def _load_recognizer(
        self,
        training_run: TrainingRun,
    ) -> Any:
        """
        Crea el reconocedor LBPH y carga el archivo entrenado.
        """

        recognizer = self._create_lbph_recognizer()

        temporary_path: str | None = None

        try:
            model_path = self._get_direct_model_path(
                training_run
            )

            if model_path is None:
                temporary_path = self._copy_model_to_temporary_file(
                    training_run
                )

                model_path = Path(temporary_path)

            if not model_path.exists():
                raise RecognitionServiceError(
                    f"No existe el archivo del modelo: {model_path}"
                )

            if model_path.stat().st_size <= 0:
                raise RecognitionServiceError(
                    "El archivo del modelo facial está vacío."
                )

            recognizer.read(str(model_path))

            return recognizer

        except RecognitionServiceError:
            raise

        except cv2.error as error:
            raise RecognitionServiceError(
                f"OpenCV no pudo cargar el modelo LBPH: {error}"
            ) from error

        except Exception as error:
            raise RecognitionServiceError(
                f"No fue posible cargar el modelo facial: {error}"
            ) from error

        finally:
            if temporary_path and os.path.exists(temporary_path):
                try:
                    os.remove(temporary_path)
                except OSError:
                    pass

    def _create_lbph_recognizer(self) -> Any:
        """
        Crea una instancia vacía del reconocedor LBPH.
        """

        face_module = getattr(cv2, "face", None)

        if face_module is None:
            raise RecognitionServiceError(
                "La instalación de OpenCV no contiene el módulo "
                "'cv2.face'. Verifica opencv-contrib-python."
            )

        create_recognizer = getattr(
            face_module,
            "LBPHFaceRecognizer_create",
            None,
        )

        if create_recognizer is None:
            raise RecognitionServiceError(
                "OpenCV no tiene disponible "
                "'LBPHFaceRecognizer_create'."
            )

        try:
            return create_recognizer()

        except Exception as error:
            raise RecognitionServiceError(
                f"No se pudo crear el reconocedor LBPH: {error}"
            ) from error

    def _predict(
        self,
        recognizer: Any,
        prepared_face: np.ndarray,
    ) -> tuple[int, float]:
        """
        Ejecuta la predicción LBPH.

        LBPH devuelve:

        - label: etiqueta numérica predicha.
        - distance: distancia respecto al rostro entrenado.

        En LBPH una distancia menor representa una mejor coincidencia.
        """

        try:
            predicted_label, distance = recognizer.predict(
                prepared_face
            )

        except cv2.error as error:
            raise RecognitionServiceError(
                f"OpenCV no pudo realizar la predicción: {error}"
            ) from error

        except Exception as error:
            raise RecognitionServiceError(
                f"No se pudo ejecutar el reconocimiento: {error}"
            ) from error

        predicted_label = int(predicted_label)
        distance = float(distance)

        if predicted_label < 0:
            raise RecognitionServiceError(
                "El modelo devolvió una etiqueta inválida."
            )

        if not np.isfinite(distance):
            raise RecognitionServiceError(
                "El modelo devolvió una distancia no válida."
            )

        return predicted_label, distance

    def _distance_to_percentage(
        self,
        distance: float,
    ) -> float:
        """
        Convierte la distancia LBPH en un porcentaje orientativo.

        No representa una probabilidad estadística. Se utiliza como
        indicador comprensible para la interfaz.
        """

        percentage = (
            1.0 - (distance / self.maximum_distance)
        ) * 100.0

        return round(
            max(
                0.0,
                min(100.0, percentage),
            ),
            3,
        )

    def _to_decimal(
        self,
        value: float,
    ) -> Decimal:
        """
        Convierte el porcentaje a Decimal para RecognitionEvent.
        """

        return Decimal(
            str(round(value, 3))
        )

    def _validate_prepared_face(
        self,
        prepared_face: np.ndarray,
    ) -> None:
        """
        Valida el rostro preparado antes de enviarlo al modelo.
        """

        if not isinstance(prepared_face, np.ndarray):
            raise RecognitionServiceError(
                "El rostro preparado no es una matriz NumPy."
            )

        if prepared_face.size == 0:
            raise RecognitionServiceError(
                "El rostro preparado está vacío."
            )

        if prepared_face.ndim != 2:
            raise RecognitionServiceError(
                "El rostro debe estar en escala de grises."
            )

        if prepared_face.dtype != np.uint8:
            raise RecognitionServiceError(
                "El rostro debe tener tipo de datos uint8."
            )

    def _get_direct_model_path(
        self,
        training_run: TrainingRun,
    ) -> Path | None:
        """
        Obtiene la ruta física del modelo cuando el almacenamiento
        utilizado por Django proporciona la propiedad path.
        """

        try:
            model_path = training_run.model_file.path
        except (
            AttributeError,
            NotImplementedError,
            ValueError,
        ):
            return None

        if not model_path:
            return None

        return Path(model_path)

    def _copy_model_to_temporary_file(
        self,
        training_run: TrainingRun,
    ) -> str:
        """
        Copia el modelo a un archivo temporal cuando el almacenamiento
        no tiene una ruta física local.
        """

        temporary_path: str | None = None

        try:
            with tempfile.NamedTemporaryFile(
                suffix=".yml",
                delete=False,
            ) as temporary_file:
                temporary_path = temporary_file.name

                training_run.model_file.open("rb")

                try:
                    for chunk in training_run.model_file.chunks():
                        temporary_file.write(chunk)
                finally:
                    training_run.model_file.close()

            return temporary_path

        except Exception as error:
            if temporary_path and os.path.exists(temporary_path):
                try:
                    os.remove(temporary_path)
                except OSError:
                    pass

            raise RecognitionServiceError(
                f"No se pudo leer el archivo del modelo: {error}"
            ) from error

    def _save_evidence(
        self,
        event: RecognitionEvent,
        image_file: Any,
    ) -> None:
        """
        Guarda una copia de la imagen utilizada como evidencia.
        """

        try:
            image_bytes = self._read_file_bytes(image_file)

            if not image_bytes:
                return

            original_name = getattr(
                image_file,
                "name",
                "",
            )

            extension = Path(
                original_name or "recognition.jpg"
            ).suffix.lower()

            if extension not in {
                ".jpg",
                ".jpeg",
                ".png",
                ".webp",
            }:
                extension = ".jpg"

            filename = (
                f"recognition_event_{event.pk}{extension}"
            )

            event.evidence.save(
                filename,
                ContentFile(image_bytes),
                save=False,
            )

            self.repository.update_recognition_event_evidence(
                event
            )

        except Exception as error:
            raise RecognitionServiceError(
                "El reconocimiento se realizó, pero no fue posible "
                f"guardar la evidencia: {error}"
            ) from error

    def _read_file_bytes(
        self,
        image_file: Any,
    ) -> bytes:
        """
        Lee el archivo preservando su posición cuando sea posible.
        """

        if isinstance(image_file, bytes):
            return image_file

        if not hasattr(image_file, "read"):
            raise RecognitionServiceError(
                "El archivo de imagen no se puede leer."
            )

        original_position: int | None = None

        try:
            if hasattr(image_file, "tell"):
                original_position = image_file.tell()
        except Exception:
            original_position = None

        try:
            if hasattr(image_file, "seek"):
                image_file.seek(0)

            content = image_file.read()

            if isinstance(content, str):
                content = content.encode()

            return bytes(content)

        finally:
            if (
                original_position is not None
                and hasattr(image_file, "seek")
            ):
                try:
                    image_file.seek(original_position)
                except Exception:
                    pass