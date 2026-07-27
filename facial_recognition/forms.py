from pathlib import Path
from django import forms

from facial_recognition.models import FaceImage, Person


class PersonForm(forms.ModelForm):
    class Meta:
        model = Person

        fields = [
            "identification",
            "first_name",
            "last_name",
            "email",
            "is_active",
        ]

        labels = {
            "identification": "Identificación",
            "first_name": "Nombres",
            "last_name": "Apellidos",
            "email": "Correo electrónico",
            "is_active": "Persona activa",
        }

        widgets = {
            "identification": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Ej. 1723456789",
                    "autocomplete": "off",
                },
            ),
            "first_name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Ingrese los nombres",
                    "autocomplete": "off",
                },
            ),
            "last_name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Ingrese los apellidos",
                    "autocomplete": "off",
                },
            ),
            "email": forms.EmailInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "correo@ejemplo.com",
                    "autocomplete": "off",
                },
            ),
            "is_active": forms.CheckboxInput(
                attrs={
                    "class": "form-check-input",
                },
            ),
        }

    def clean_identification(self) -> str:
        identification = self.cleaned_data[
            "identification"
        ].strip()

        if len(identification) < 5:
            raise forms.ValidationError(
                "La identificación debe tener al menos 5 caracteres.",
            )

        return identification

    def clean_first_name(self) -> str:
        return self.cleaned_data[
            "first_name"
        ].strip()

    def clean_last_name(self) -> str:
        return self.cleaned_data[
            "last_name"
        ].strip()

    def clean_email(self) -> str:
        email = self.cleaned_data.get(
            "email",
            "",
        )

        return email.strip().lower()


class FaceImageUploadForm(forms.ModelForm):
    allowed_extensions = {
        ".jpg",
        ".jpeg",
        ".png",
        ".webp",
    }

    max_file_size = 5 * 1024 * 1024

    class Meta:
        model = FaceImage

        fields = [
            "image",
        ]

        labels = {
            "image": "Imagen facial",
        }

        widgets = {
            "image": forms.ClearableFileInput(
                attrs={
                    "class": "form-control",
                    "accept": "image/jpeg,image/png,image/webp",
                },
            ),
        }

    def clean_image(self):
        image = self.cleaned_data.get("image")

        if image is None:
            raise forms.ValidationError(
                "Debes seleccionar una imagen.",
            )

        extension = Path(image.name).suffix.lower()

        if extension not in self.allowed_extensions:
            raise forms.ValidationError(
                "Solo se permiten imágenes JPG, JPEG, PNG o WEBP.",
            )

        if image.size > self.max_file_size:
            raise forms.ValidationError(
                "La imagen no puede superar los 5 MB.",
            )

        content_type = getattr(
            image,
            "content_type",
            "",
        )

        allowed_content_types = {
            "image/jpeg",
            "image/png",
            "image/webp",
        }

        if (
            content_type
            and content_type not in allowed_content_types
        ):
            raise forms.ValidationError(
                "El archivo seleccionado no es una imagen válida.",
            )

        return image
