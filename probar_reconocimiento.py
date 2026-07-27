from pathlib import Path

from django.core.files import File

from facial_recognition.services.face_detection_service import (
    FaceDetectionError,
)
from facial_recognition.services.recognition_service import (
    RecognitionService,
    RecognitionServiceError,
)


image_path = Path(
    r"C:\Users\Gabriel\OneDrive\Desktop\reconocimiento_facial\reconocimiento_facial_web\foto_nueva.jpg"
)

print("=" * 80)
print("PRUEBA CON IMAGEN EXTERNA")
print("=" * 80)

if not image_path.exists():
    print("ERROR: La imagen no existe:")
    print(image_path)

else:
    try:
        service = RecognitionService(
            maximum_distance=80.0,
        )

        with image_path.open("rb") as raw_file:
            django_file = File(
                raw_file,
                name=image_path.name,
            )

            result = service.recognize_from_field_file(
                django_file,
                save_evidence=True,
            )

        print("Evento:", result.event.pk)
        print("Reconocido:", result.is_recognized)
        print("Persona:", result.person_name)
        print("Etiqueta:", result.predicted_label)
        print("Distancia:", result.distance)
        print(
            "Confianza referencial:",
            result.confidence_percentage,
        )
        print(
            "Evidencia:",
            result.event.evidence.name,
        )

    except FaceDetectionError as error:
        print("ERROR DE DETECCIÓN:")
        print(error)

    except RecognitionServiceError as error:
        print("ERROR CONTROLADO:")
        print(error)

    except Exception as error:
        print("ERROR INESPERADO:")
        print(type(error).__name__)
        print(error)

print("=" * 80)