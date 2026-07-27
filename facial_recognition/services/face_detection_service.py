from pathlib import Path

import cv2
import numpy as np


class FaceDetectionError(Exception):
    """Error controlado durante la detección facial."""


class FaceDetectionService:
    FACE_WIDTH = 200
    FACE_HEIGHT = 200

    def __init__(self) -> None:
        cascade_path = (
            Path(__file__).resolve().parent.parent
            / "resources"
            / "haarcascades"
            / "haarcascade_frontalface_default.xml"
        )

        if not cascade_path.exists():
            raise FaceDetectionError(
                "No se encontró el clasificador Haar Cascade en: "
                f"{cascade_path}"
            )

        if not cascade_path.is_file():
            raise FaceDetectionError(
                "La ruta configurada para el clasificador "
                "Haar Cascade no corresponde a un archivo."
            )

        self.face_cascade = cv2.CascadeClassifier(
            str(cascade_path)
        )

        if self.face_cascade.empty():
            raise FaceDetectionError(
                "OpenCV encontró el archivo Haar Cascade, "
                "pero no pudo cargarlo correctamente."
            )

        self.cascade_path = cascade_path

    def prepare_face_from_field_file(
        self,
        image_field,
    ) -> np.ndarray:
        """
        Procesa un ImageField/FileField de Django y devuelve
        el rostro listo para LBPH.
        """

        if not image_field:
            raise FaceDetectionError(
                "La imagen no está disponible."
            )

        try:
            image_path = image_field.path
        except (
            AttributeError,
            NotImplementedError,
            ValueError,
        ):
            image_path = None

        if image_path:
            return self.prepare_face_from_path(
                image_path
            )

        return self.prepare_face_from_file(
            image_field
        )

    def prepare_face_from_path(
        self,
        image_path: str | Path,
    ) -> np.ndarray:
        path = Path(image_path)

        if not path.exists():
            raise FaceDetectionError(
                f"No se encontró el archivo de imagen: {path}"
            )

        if not path.is_file():
            raise FaceDetectionError(
                "La ruta de la imagen no corresponde "
                "a un archivo válido."
            )

        image = cv2.imread(
            str(path),
            cv2.IMREAD_COLOR,
        )

        if image is None:
            raise FaceDetectionError(
                "No se pudo leer la imagen."
            )

        return self.prepare_face_from_image(
            image
        )

    def prepare_face_from_file(
        self,
        image_file,
    ) -> np.ndarray:
        file_bytes = b""

        try:
            image_file.open("rb")
            file_bytes = image_file.read()
        except (
            OSError,
            ValueError,
        ) as exc:
            raise FaceDetectionError(
                "No se pudo abrir el archivo de imagen."
            ) from exc
        finally:
            try:
                image_file.close()
            except Exception:
                pass

        if not file_bytes:
            raise FaceDetectionError(
                "El archivo de imagen está vacío."
            )

        image_array = np.frombuffer(
            file_bytes,
            dtype=np.uint8,
        )

        image = cv2.imdecode(
            image_array,
            cv2.IMREAD_COLOR,
        )

        if image is None:
            raise FaceDetectionError(
                "El archivo no contiene una imagen válida."
            )

        return self.prepare_face_from_image(
            image
        )

    def prepare_face_from_image(
        self,
        image: np.ndarray,
    ) -> np.ndarray:
        if image is None or image.size == 0:
            raise FaceDetectionError(
                "La imagen está vacía."
            )

        if len(image.shape) == 2:
            gray_image = image.copy()
        elif len(image.shape) == 3:
            gray_image = cv2.cvtColor(
                image,
                cv2.COLOR_BGR2GRAY,
            )
        else:
            raise FaceDetectionError(
                "La imagen tiene un formato no compatible."
            )

        gray_image = cv2.equalizeHist(
            gray_image
        )

        faces = self.face_cascade.detectMultiScale(
            gray_image,
            scaleFactor=1.1,
            minNeighbors=5,
            minSize=(80, 80),
        )

        if len(faces) == 0:
            raise FaceDetectionError(
                "No se detectó ningún rostro en la imagen."
            )

        face_x, face_y, face_width, face_height = (
            self._select_main_face(faces)
        )

        cropped_face = gray_image[
            face_y:face_y + face_height,
            face_x:face_x + face_width,
        ]

        if cropped_face.size == 0:
            raise FaceDetectionError(
                "No se pudo recortar el rostro detectado."
            )

        prepared_face = cv2.resize(
            cropped_face,
            (
                self.FACE_WIDTH,
                self.FACE_HEIGHT,
            ),
            interpolation=cv2.INTER_AREA,
        )

        prepared_face = cv2.equalizeHist(
            prepared_face
        )

        return prepared_face

    @staticmethod
    def _select_main_face(
        faces,
    ) -> tuple[int, int, int, int]:
        """
        Selecciona el rostro de mayor área.

        Esto evita tomar accidentalmente un rostro pequeño
        del fondo cuando aparecen varias personas.
        """

        selected_face = max(
            faces,
            key=lambda face: int(face[2]) * int(face[3]),
        )

        return tuple(
            int(value)
            for value in selected_face
        )