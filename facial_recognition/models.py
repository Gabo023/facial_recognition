from django.db import models


class Person(models.Model):
    objects: models.Manager["Person"] = models.Manager()
    
    identification = models.CharField(
        max_length=20,
        unique=True,
        verbose_name="Identificación",
    )

    first_name = models.CharField(
        max_length=100,
        verbose_name="Nombres",
    )

    last_name = models.CharField(
        max_length=100,
        verbose_name="Apellidos",
    )

    email = models.EmailField(
        blank=True,
        verbose_name="Correo electrónico",
    )

    images_count = models.PositiveIntegerField(
        default=0,
        verbose_name="Cantidad de imágenes",
    )

    is_trained = models.BooleanField(
        default=False,
        verbose_name="Incluido en el modelo entrenado",
    )

    is_active = models.BooleanField(
        default=True,
        verbose_name="Activo",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Fecha de creación",
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Fecha de actualización",
    )

    class Meta:
        ordering = [
            "last_name",
            "first_name",
        ]
        verbose_name = "Persona"
        verbose_name_plural = "Personas"

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    def __str__(self) -> str:
        return self.full_name


class FaceImage(models.Model):
    objects = models.Manager()
    
    person = models.ForeignKey(
        Person,
        on_delete=models.CASCADE,
        related_name="face_images",
        verbose_name="Persona",
    )

    image = models.ImageField(
        upload_to="facial_images/%Y/%m/",
        verbose_name="Imagen",
    )

    sequence_number = models.PositiveIntegerField(
        verbose_name="Número de secuencia",
    )

    is_valid = models.BooleanField(
        default=True,
        verbose_name="Imagen válida",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Fecha de captura",
    )

    class Meta:
        ordering = [
            "person",
            "sequence_number",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "person",
                    "sequence_number",
                ],
                name="unique_person_face_sequence",
            ),
        ]

        verbose_name = "Imagen facial"
        verbose_name_plural = "Imágenes faciales"

    def __str__(self) -> str:
        return f"{self.person} - Imagen {self.sequence_number}"


class FaceModelLabel(models.Model):
    objects: models.Manager["FaceModelLabel"] = models.Manager()
    
    person = models.OneToOneField(
        Person,
        on_delete=models.CASCADE,
        related_name="model_label",
        verbose_name="Persona",
    )

    label = models.PositiveIntegerField(
        unique=True,
        verbose_name="Etiqueta del modelo",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Fecha de asignación",
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Fecha de actualización",
    )

    class Meta:
        ordering = [
            "label",
        ]
        verbose_name = "Etiqueta del modelo facial"
        verbose_name_plural = "Etiquetas del modelo facial"

    def __str__(self) -> str:
        return f"Etiqueta {self.label} - {self.person}"


class TrainingRun(models.Model):
    objects = models.Manager()
    
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pendiente"
        PROCESSING = "PROCESSING", "Procesando"
        COMPLETED = "COMPLETED", "Completado"
        FAILED = "FAILED", "Fallido"

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        verbose_name="Estado",
    )

    people_count = models.PositiveIntegerField(
        default=0,
        verbose_name="Cantidad de personas",
    )

    images_count = models.PositiveIntegerField(
        default=0,
        verbose_name="Cantidad de imágenes",
    )

    model_file = models.FileField(
        upload_to="models/",
        blank=True,
        verbose_name="Archivo del modelo",
    )

    error_message = models.TextField(
        blank=True,
        verbose_name="Mensaje de error",
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Fecha de inicio",
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Fecha de finalización",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Fecha de creación",
    )

    class Meta:
        ordering = [
            "-created_at",
        ]
        verbose_name = "Entrenamiento"
        verbose_name_plural = "Entrenamientos"

    @property
    def status_label(self) -> str:
        return dict(self.Status.choices).get(
            self.status,
            self.status,
        )

    def __str__(self) -> str:
        identifier = self.pk if self.pk is not None else "nuevo"
        return f"Entrenamiento #{identifier} - {self.status_label}"


class RecognitionEvent(models.Model):
    objects: models.Manager["RecognitionEvent"] = models.Manager()
    
    person = models.ForeignKey(
        Person,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recognition_events",
        verbose_name="Persona",
    )

    predicted_label = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name="Etiqueta predicha",
    )

    confidence = models.DecimalField(
        max_digits=7,
        decimal_places=3,
        null=True,
        blank=True,
        verbose_name="Confianza",
    )

    is_recognized = models.BooleanField(
        default=False,
        verbose_name="Reconocido",
    )

    evidence = models.ImageField(
        upload_to="recognition_evidence/%Y/%m/",
        blank=True,
        verbose_name="Evidencia",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Fecha de reconocimiento",
    )

    class Meta:
        ordering = [
            "-created_at",
        ]
        verbose_name = "Evento de reconocimiento"
        verbose_name_plural = "Eventos de reconocimiento"

    def __str__(self) -> str:
        person_name = (
            str(self.person)
            if self.person is not None
            else "Desconocido"
        )

        if not self.created_at:
            return f"{person_name} - Evento nuevo"

        return (
            f"{person_name} - "
            f"{self.created_at:%d/%m/%Y %H:%M}"
        )