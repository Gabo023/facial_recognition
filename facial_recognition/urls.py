from django.urls import path

from facial_recognition.views import (
    person_create,
    person_delete,
    person_detail,
    person_image_capture,
    person_image_delete,
    person_image_upload,
    person_list,
    person_toggle_status,
    person_update,
)
from facial_recognition.views.recognition_views import (
    facial_recognition_capture,
)

app_name = "facial_recognition"


urlpatterns = [
    path(
        "personas/",
        person_list,
        name="person_list",
    ),
    path(
        "personas/nueva/",
        person_create,
        name="person_create",
    ),
    path(
        "personas/<int:person_id>/",
        person_detail,
        name="person_detail",
    ),
    path(
        "personas/<int:person_id>/imagenes/subir/",
        person_image_upload,
        name="person_image_upload",
    ),
    path(
        "personas/<int:person_id>/imagenes/<int:face_image_id>/eliminar/",
        person_image_delete,
        name="person_image_delete",
    ),
    path(
        "personas/<int:person_id>/imagenes/capturar/",
        person_image_capture,
        name="person_image_capture",
    ),
    path(
        "personas/<int:person_id>/editar/",
        person_update,
        name="person_update",
    ),
    path(
        "personas/<int:person_id>/estado/",
        person_toggle_status,
        name="person_toggle_status",
    ),
    path(
        "personas/<int:person_id>/eliminar/",
        person_delete,
        name="person_delete",
    ),
    path(
        "recognition/",
        facial_recognition_capture,
        name="recognition_capture",
    ),
]