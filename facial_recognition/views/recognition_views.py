import base64
import binascii
import json

from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from facial_recognition.services.face_detection_service import (
    FaceDetectionError,
)
from facial_recognition.services.recognition_service import (
    RecognitionService,
    RecognitionServiceError,
)


@require_http_methods(["GET", "POST"])
def facial_recognition_capture(request):
    if request.method == "GET":
        return render(
            request,
            "facial_recognition/recognition/capture.html",
        )

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse(
            {
                "success": False,
                "message": "La solicitud no contiene JSON válido.",
            },
            status=400,
        )

    image_data = str(payload.get("image", "")).strip()

    if not image_data:
        return JsonResponse(
            {
                "success": False,
                "message": "No se recibió ninguna imagen.",
            },
            status=400,
        )

    try:
        image_bytes = _decode_base64_image(image_data)

        service = RecognitionService(
            maximum_distance=80.0,
        )

        result = service.recognize_from_bytes(
            image_bytes,
            filename="webcam_recognition.jpg",
            save_evidence=True,
        )

        person_data = None

        if result.person is not None:
            person_data = {
                "id": result.person.pk,
                "name": result.person.full_name,
            }

        return JsonResponse(
            {
                "success": True,
                "recognized": result.is_recognized,
                "person": person_data,
                "predicted_label": result.predicted_label,
                "distance": (
                    round(result.distance, 3)
                    if result.distance is not None
                    else None
                ),
                "confidence": result.confidence_percentage,
                "event_id": result.event.pk,
                "message": (
                    f"Persona reconocida: {result.person_name}"
                    if result.is_recognized
                    else "No se pudo reconocer a la persona."
                ),
            }
        )

    except FaceDetectionError as error:
        return JsonResponse(
            {
                "success": False,
                "message": str(error),
            },
            status=422,
        )

    except RecognitionServiceError as error:
        return JsonResponse(
            {
                "success": False,
                "message": str(error),
            },
            status=422,
        )

    except Exception as error:
        return JsonResponse(
            {
                "success": False,
                "message": f"Error inesperado: {error}",
            },
            status=500,
        )


def _decode_base64_image(image_data):
    if "," in image_data:
        header, encoded_data = image_data.split(",", 1)

        if not header.startswith("data:image/"):
            raise RecognitionServiceError(
                "El formato de la imagen no es válido."
            )
    else:
        encoded_data = image_data

    try:
        image_bytes = base64.b64decode(
            encoded_data,
            validate=True,
        )
    except (ValueError, binascii.Error) as error:
        raise RecognitionServiceError(
            "No se pudo decodificar la imagen recibida."
        ) from error

    if not image_bytes:
        raise RecognitionServiceError(
            "La imagen recibida está vacía."
        )

    return image_bytes