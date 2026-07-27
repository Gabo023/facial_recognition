from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.http import (
    Http404,
    JsonResponse,
)
from django.shortcuts import (
    get_object_or_404,
    redirect,
    render,
)
from django.views.decorators.http import require_POST

from facial_recognition.forms import (
    FaceImageUploadForm,
    PersonForm,
)
from facial_recognition.models import Person
from facial_recognition.services.face_image_service import (
    FaceImageNotFoundError,
    FaceImageService,
)
from facial_recognition.services.person_service import (
    PersonService,
)


person_service = PersonService()
face_image_service = FaceImageService()


@login_required
def person_list(request):
    search_term = request.GET.get(
        "search",
        "",
    ).strip()

    people_queryset = person_service.list_people(
        search_term=search_term,
    )

    paginator = Paginator(
        people_queryset,
        10,
    )

    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    context = {
        "page_obj": page_obj,
        "search_term": search_term,
        "total_people": people_queryset.count(),
    }

    return render(
        request,
        "facial_recognition/persons/person_list.html",
        context,
    )


@login_required
def person_create(request):
    if request.method == "POST":
        form = PersonForm(
            request.POST,
        )

        if form.is_valid():
            try:
                person_service.create_person(
                    identification=form.cleaned_data[
                        "identification"
                    ],
                    first_name=form.cleaned_data[
                        "first_name"
                    ],
                    last_name=form.cleaned_data[
                        "last_name"
                    ],
                    email=form.cleaned_data.get(
                        "email",
                        "",
                    ),
                    is_active=form.cleaned_data.get(
                        "is_active",
                        True,
                    ),
                )

                messages.success(
                    request,
                    "La persona fue registrada correctamente.",
                )

                return redirect(
                    "facial_recognition:person_list",
                )

            except ValidationError as error:
                _add_validation_errors(
                    form,
                    error,
                )
    else:
        form = PersonForm(
            initial={
                "is_active": True,
            },
        )

    return render(
        request,
        "facial_recognition/persons/person_form.html",
        {
            "form": form,
            "title": "Registrar persona",
            "submit_label": "Guardar persona",
        },
    )


@login_required
def person_update(
    request,
    person_id: int,
):
    person = get_object_or_404(
        Person,
        pk=person_id,
    )

    if request.method == "POST":
        form = PersonForm(
            request.POST,
            instance=person,
        )

        if form.is_valid():
            try:
                person_service.update_person(
                    person=person,
                    identification=form.cleaned_data[
                        "identification"
                    ],
                    first_name=form.cleaned_data[
                        "first_name"
                    ],
                    last_name=form.cleaned_data[
                        "last_name"
                    ],
                    email=form.cleaned_data.get(
                        "email",
                        "",
                    ),
                    is_active=form.cleaned_data.get(
                        "is_active",
                        False,
                    ),
                )

                messages.success(
                    request,
                    "La información fue actualizada correctamente.",
                )

                return redirect(
                    "facial_recognition:person_list",
                )

            except ValidationError as error:
                _add_validation_errors(
                    form,
                    error,
                )
    else:
        form = PersonForm(
            instance=person,
        )

    return render(
        request,
        "facial_recognition/persons/person_form.html",
        {
            "form": form,
            "person": person,
            "title": "Editar persona",
            "submit_label": "Guardar cambios",
        },
    )


@login_required
@require_POST
def person_toggle_status(
    request,
    person_id: int,
):
    person = get_object_or_404(
        Person,
        pk=person_id,
    )

    person_service.toggle_status(
        person,
    )

    status_label = (
        "activada"
        if person.is_active
        else "desactivada"
    )

    messages.success(
        request,
        f"La persona fue {status_label} correctamente.",
    )

    return redirect(
        "facial_recognition:person_list",
    )


@login_required
def person_delete(
    request,
    person_id: int,
):
    person = get_object_or_404(
        Person,
        pk=person_id,
    )

    if request.method == "POST":
        person_name = person.full_name

        person_service.delete_person(
            person,
        )

        messages.success(
            request,
            f"{person_name} fue eliminado correctamente.",
        )

        return redirect(
            "facial_recognition:person_list",
        )

    return render(
        request,
        "facial_recognition/persons/person_confirm_delete.html",
        {
            "person": person,
        },
    )


@login_required
def person_detail(
    request,
    person_id: int,
):
    person = get_object_or_404(
        Person,
        pk=person_id,
    )

    face_images = (
        face_image_service
        .list_person_images(
            person,
        )
    )

    upload_form = FaceImageUploadForm()

    context = {
        "person": person,
        "face_images": face_images,
        "upload_form": upload_form,
    }

    return render(
        request,
        "facial_recognition/persons/person_detail.html",
        context,
    )


@login_required
@require_POST
def person_image_upload(
    request,
    person_id: int,
):
    person = get_object_or_404(
        Person,
        pk=person_id,
    )

    form = FaceImageUploadForm(
        request.POST,
        request.FILES,
    )

    if form.is_valid():
        face_image_service.upload_image(
            person=person,
            image=form.cleaned_data["image"],
        )

        messages.success(
            request,
            "La imagen facial fue cargada correctamente.",
        )

        return redirect(
            "facial_recognition:person_detail",
            person_id=person.pk,
        )

    face_images = (
        face_image_service
        .list_person_images(
            person,
        )
    )

    return render(
        request,
        "facial_recognition/persons/person_detail.html",
        {
            "person": person,
            "face_images": face_images,
            "upload_form": form,
        },
    )


@login_required
@require_POST
def person_image_delete(
    request,
    person_id: int,
    face_image_id: int,
):
    person = get_object_or_404(
        Person,
        pk=person_id,
    )

    try:
        face_image = face_image_service.get_person_image(
            person=person,
            face_image_id=face_image_id,
        )
    except FaceImageNotFoundError as error:
        raise Http404(
            str(error),
        ) from error

    deleted_sequence = face_image.sequence_number

    face_image_service.delete_image(
        face_image=face_image,
    )

    messages.success(
        request,
        (
            f"La imagen #{deleted_sequence} "
            "fue eliminada correctamente."
        ),
    )

    return redirect(
        "facial_recognition:person_detail",
        person_id=person.pk,
    )


def _add_validation_errors(
    form: PersonForm,
    error: ValidationError,
) -> None:
    if hasattr(
        error,
        "message_dict",
    ):
        for field, messages_list in error.message_dict.items():
            for message in messages_list:
                form.add_error(
                    field,
                    message,
                )
    else:
        form.add_error(
            None,
            error,
        )


@login_required
@require_POST
def person_image_capture(
    request,
    person_id: int,
):
    person = get_object_or_404(
        Person,
        pk=person_id,
    )

    form = FaceImageUploadForm(
        request.POST,
        request.FILES,
    )

    if not form.is_valid():
        errors = {
            field: [
                str(message)
                for message in messages_list
            ]
            for field, messages_list in form.errors.items()
        }

        return JsonResponse(
            {
                "success": False,
                "message": "La fotografía no pudo ser procesada.",
                "errors": errors,
            },
            status=400,
        )

    face_image = face_image_service.upload_image(
        person=person,
        image=form.cleaned_data["image"],
    )

    return JsonResponse(
        {
            "success": True,
            "message": "La fotografía fue guardada correctamente.",
            "image": {
                "id": face_image.pk,
                "sequence_number": face_image.sequence_number,
                "url": face_image.image.url,
            },
        },
        status=201,
    )
