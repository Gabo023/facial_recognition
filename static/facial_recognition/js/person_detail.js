"use strict";

document.addEventListener("DOMContentLoaded", () => {
    const cameraModalElement = document.getElementById("cameraModal");

    if (!cameraModalElement) {
        return;
    }

    if (typeof bootstrap === "undefined") {
        console.error(
            "Bootstrap JavaScript no está disponible."
        );

        return;
    }

    const cameraVideo = document.getElementById("cameraVideo");
    const cameraCanvas = document.getElementById("cameraCanvas");
    const photoPreview = document.getElementById("photoPreview");

    const cameraLoading = document.getElementById("cameraLoading");
    const cameraContainer = document.getElementById("cameraContainer");

    const photoPreviewContainer = document.getElementById(
        "photoPreviewContainer"
    );

    const cameraAlert = document.getElementById("cameraAlert");

    const captureProgressSection = document.getElementById(
        "captureProgressSection"
    );

    const captureProgressBar = document.getElementById(
        "captureProgressBar"
    );

    const captureCounter = document.getElementById(
        "captureCounter"
    );

    const captureInstruction = document.getElementById(
        "captureInstruction"
    );

    const captureInstructionIcon = document.getElementById(
        "captureInstructionIcon"
    );

    const captureInstructionText = document.getElementById(
        "captureInstructionText"
    );

    const captureCompleted = document.getElementById(
        "captureCompleted"
    );

    const cameraRecommendations = document.getElementById(
        "cameraRecommendations"
    );

    const capturePhotoButton = document.getElementById(
        "capturePhotoButton"
    );

    const retryPhotoButton = document.getElementById(
        "retryPhotoButton"
    );

    const savePhotoButton = document.getElementById(
        "savePhotoButton"
    );

    const finishCaptureButton = document.getElementById(
        "finishCaptureButton"
    );

    const savePhotoSpinner = document.getElementById(
        "savePhotoSpinner"
    );

    const savePhotoIcon = document.getElementById(
        "savePhotoIcon"
    );

    const savePhotoText = document.getElementById(
        "savePhotoText"
    );

    const captureUrl = cameraModalElement.dataset.captureUrl;
    const personId = cameraModalElement.dataset.personId;

    const totalCaptures = Number.parseInt(
        cameraModalElement.dataset.totalCaptures || "10",
        10
    );

    if (!captureUrl || !personId) {
        console.error(
            "No se encontró la URL de captura o el ID de la persona."
        );

        return;
    }

    const cameraModal = bootstrap.Modal.getOrCreateInstance(
        cameraModalElement
    );

    /*
     * Cada posición corresponde a una fotografía.
     * La sesión utiliza las primeras totalCaptures instrucciones.
     */
    const captureSteps = [
        {
            text: "Mire directamente a la cámara.",
            icon: "bi-person",
        },
        {
            text: "Gire ligeramente el rostro hacia su izquierda.",
            icon: "bi-arrow-left-circle",
        },
        {
            text: "Gire ligeramente el rostro hacia su derecha.",
            icon: "bi-arrow-right-circle",
        },
        {
            text: "Levante ligeramente el rostro.",
            icon: "bi-arrow-up-circle",
        },
        {
            text: "Baje ligeramente el rostro.",
            icon: "bi-arrow-down-circle",
        },
        {
            text: "Mire al frente con una expresión neutral.",
            icon: "bi-emoji-neutral",
        },
        {
            text: "Mire al frente y realice una sonrisa leve.",
            icon: "bi-emoji-smile",
        },
        {
            text: "Acérquese ligeramente a la cámara.",
            icon: "bi-zoom-in",
        },
        {
            text: "Aléjese ligeramente de la cámara.",
            icon: "bi-zoom-out",
        },
        {
            text: "Mire nuevamente al frente para la fotografía final.",
            icon: "bi-person-check",
        },
    ];

    let mediaStream = null;
    let capturedBlob = null;
    let previewUrl = null;

    /*
     * Representa cuántas fotografías ya fueron guardadas.
     * Comienza en cero.
     */
    let savedCaptures = 0;


    function getCookie(name) {
        const cookies = document.cookie
            ? document.cookie.split(";")
            : [];

        for (const cookieItem of cookies) {
            const cookie = cookieItem.trim();

            if (cookie.startsWith(`${name}=`)) {
                return decodeURIComponent(
                    cookie.substring(name.length + 1)
                );
            }
        }

        return null;
    }


    function showAlert(message, type = "danger") {
        cameraAlert.className = `alert alert-${type}`;
        cameraAlert.textContent = message;
        cameraAlert.classList.remove("d-none");
    }


    function hideAlert() {
        cameraAlert.classList.add("d-none");
        cameraAlert.textContent = "";
    }


    function setSaveLoading(isLoading) {
        savePhotoButton.disabled = isLoading;
        retryPhotoButton.disabled = isLoading;

        savePhotoSpinner.classList.toggle(
            "d-none",
            !isLoading
        );

        savePhotoIcon.classList.toggle(
            "d-none",
            isLoading
        );

        savePhotoText.textContent = isLoading
            ? "Guardando..."
            : "Guardar y continuar";
    }


    function releasePreviewUrl() {
        if (!previewUrl) {
            return;
        }

        URL.revokeObjectURL(previewUrl);
        previewUrl = null;
    }


    function stopCamera() {
        if (mediaStream) {
            mediaStream.getTracks().forEach((track) => {
                track.stop();
            });
        }

        mediaStream = null;
        cameraVideo.srcObject = null;
    }


    function getCurrentStep() {
        return (
            captureSteps[savedCaptures]
            || captureSteps[captureSteps.length - 1]
        );
    }


    function updateProgress() {
        const completedPercentage = Math.round(
            (savedCaptures / totalCaptures) * 100
        );

        /*
         * La fotografía que está por tomarse.
         */
        const currentPhotoNumber = Math.min(
            savedCaptures + 1,
            totalCaptures
        );

        captureCounter.textContent = (
            `Foto ${currentPhotoNumber} de ${totalCaptures}`
        );

        captureProgressBar.style.width = (
            `${completedPercentage}%`
        );

        captureProgressBar.textContent = (
            `${completedPercentage}%`
        );

        captureProgressBar.setAttribute(
            "aria-valuenow",
            String(completedPercentage)
        );

        const currentStep = getCurrentStep();

        captureInstructionText.textContent = currentStep.text;

        captureInstructionIcon.className = (
            `bi ${currentStep.icon}`
        );
    }


    function resetVisualState() {
        cameraLoading.classList.remove("d-none");
        cameraContainer.classList.add("d-none");
        photoPreviewContainer.classList.add("d-none");
        captureCompleted.classList.add("d-none");

        captureProgressSection.classList.remove("d-none");
        captureInstruction.classList.remove("d-none");
        cameraRecommendations.classList.remove("d-none");

        capturePhotoButton.classList.add("d-none");
        retryPhotoButton.classList.add("d-none");
        savePhotoButton.classList.add("d-none");
        finishCaptureButton.classList.add("d-none");

        photoPreview.removeAttribute("src");

        hideAlert();
        setSaveLoading(false);
    }


    function getCameraErrorMessage(error) {
        if (
            error.name === "NotAllowedError"
            || error.name === "PermissionDeniedError"
        ) {
            return (
                "El acceso a la cámara fue rechazado. "
                + "Permita el acceso desde la configuración "
                + "del navegador."
            );
        }

        if (
            error.name === "NotFoundError"
            || error.name === "DevicesNotFoundError"
        ) {
            return "No se encontró una cámara disponible.";
        }

        if (
            error.name === "NotReadableError"
            || error.name === "TrackStartError"
        ) {
            return (
                "La cámara está siendo utilizada por otra aplicación "
                + "o no se encuentra disponible."
            );
        }

        if (
            error.name === "OverconstrainedError"
            || error.name === "ConstraintNotSatisfiedError"
        ) {
            return (
                "La cámara no admite la configuración solicitada."
            );
        }

        if (error.name === "SecurityError") {
            return (
                "El navegador bloqueó el acceso a la cámara por seguridad."
            );
        }

        return "No se pudo acceder a la cámara.";
    }


    async function startCamera() {
        hideAlert();
        stopCamera();

        capturedBlob = null;
        releasePreviewUrl();

        cameraLoading.classList.remove("d-none");
        cameraContainer.classList.add("d-none");
        photoPreviewContainer.classList.add("d-none");

        capturePhotoButton.classList.add("d-none");
        retryPhotoButton.classList.add("d-none");
        savePhotoButton.classList.add("d-none");

        updateProgress();

        if (
            !navigator.mediaDevices
            || !navigator.mediaDevices.getUserMedia
        ) {
            cameraLoading.classList.add("d-none");

            showAlert(
                "Este navegador no permite acceder a la cámara."
            );

            return;
        }

        try {
            mediaStream = await navigator.mediaDevices.getUserMedia({
                video: {
                    facingMode: "user",
                    width: {
                        ideal: 1280,
                    },
                    height: {
                        ideal: 720,
                    },
                },
                audio: false,
            });

            cameraVideo.srcObject = mediaStream;

            await cameraVideo.play();

            cameraLoading.classList.add("d-none");
            cameraContainer.classList.remove("d-none");
            capturePhotoButton.classList.remove("d-none");
        } catch (error) {
            console.error(
                "No se pudo activar la cámara:",
                error
            );

            cameraLoading.classList.add("d-none");

            showAlert(
                getCameraErrorMessage(error)
            );
        }
    }


    function capturePhoto() {
        hideAlert();

        const videoWidth = cameraVideo.videoWidth;
        const videoHeight = cameraVideo.videoHeight;

        if (!videoWidth || !videoHeight) {
            showAlert(
                "La cámara todavía no está lista."
            );

            return;
        }

        cameraCanvas.width = videoWidth;
        cameraCanvas.height = videoHeight;

        const context = cameraCanvas.getContext("2d");

        if (!context) {
            showAlert(
                "El navegador no pudo preparar la captura."
            );

            return;
        }

        /*
         * Guardamos la orientación real de la cámara.
         * El efecto espejo solo se aplica visualmente mediante CSS.
         */
        context.drawImage(
            cameraVideo,
            0,
            0,
            videoWidth,
            videoHeight
        );

        cameraCanvas.toBlob(
            (blob) => {
                if (!blob) {
                    showAlert(
                        "No se pudo capturar la fotografía."
                    );

                    return;
                }

                capturedBlob = blob;

                releasePreviewUrl();

                previewUrl = URL.createObjectURL(
                    capturedBlob
                );

                photoPreview.src = previewUrl;

                cameraContainer.classList.add("d-none");
                photoPreviewContainer.classList.remove("d-none");

                capturePhotoButton.classList.add("d-none");
                retryPhotoButton.classList.remove("d-none");
                savePhotoButton.classList.remove("d-none");

                stopCamera();
            },
            "image/jpeg",
            0.92
        );
    }


    async function saveCurrentPhoto() {
        hideAlert();

        if (!capturedBlob) {
            showAlert(
                "Primero debe capturar una fotografía."
            );

            return;
        }

        const csrfToken = getCookie("csrftoken");

        if (!csrfToken) {
            showAlert(
                "No se encontró el token CSRF. "
                + "Recargue la página e intente nuevamente."
            );

            return;
        }

        setSaveLoading(true);

        const currentCaptureNumber = savedCaptures + 1;

        const filename = (
            `persona_${personId}_captura_`
            + `${currentCaptureNumber}_${Date.now()}.jpg`
        );

        const formData = new FormData();

        formData.append(
            "image",
            capturedBlob,
            filename
        );

        try {
            const response = await fetch(
                captureUrl,
                {
                    method: "POST",
                    headers: {
                        "X-CSRFToken": csrfToken,
                        "X-Requested-With": "XMLHttpRequest",
                    },
                    body: formData,
                }
            );

            let data;

            try {
                data = await response.json();
            } catch (parseError) {
                throw new Error(
                    "El servidor devolvió una respuesta no válida."
                );
            }

            if (!response.ok || !data.success) {
                let errorMessage = (
                    data.message
                    || "No se pudo guardar la fotografía."
                );

                if (
                    data.errors
                    && Array.isArray(data.errors.image)
                ) {
                    errorMessage = data.errors.image.join(" ");
                }

                throw new Error(errorMessage);
            }

            savedCaptures += 1;

            capturedBlob = null;
            releasePreviewUrl();

            if (savedCaptures >= totalCaptures) {
                completeCaptureSession();

                return;
            }

            updateProgress();

            showAlert(
                `Fotografía ${savedCaptures} guardada correctamente.`,
                "success"
            );

            /*
             * Pequeña pausa para mostrar la confirmación y luego
             * continuar con la siguiente fotografía.
             */
            window.setTimeout(() => {
                startCamera();
            }, 600);
        } catch (error) {
            console.error(
                "Error guardando la fotografía:",
                error
            );

            showAlert(
                error.message
                || "Ocurrió un error al guardar la fotografía."
            );
        } finally {
            setSaveLoading(false);
        }
    }


    function completeCaptureSession() {
        stopCamera();

        capturedBlob = null;
        releasePreviewUrl();

        cameraLoading.classList.add("d-none");
        cameraContainer.classList.add("d-none");
        photoPreviewContainer.classList.add("d-none");

        captureProgressSection.classList.add("d-none");
        captureInstruction.classList.add("d-none");
        cameraRecommendations.classList.add("d-none");

        capturePhotoButton.classList.add("d-none");
        retryPhotoButton.classList.add("d-none");
        savePhotoButton.classList.add("d-none");

        captureCompleted.classList.remove("d-none");
        finishCaptureButton.classList.remove("d-none");

        /*
         * Dejamos la barra en 100 % antes de ocultarla.
         */
        captureProgressBar.style.width = "100%";
        captureProgressBar.textContent = "100%";
    }


    function initializeSession() {
        stopCamera();
        releasePreviewUrl();

        savedCaptures = 0;
        capturedBlob = null;

        resetVisualState();
        updateProgress();

        startCamera();
    }


    cameraModalElement.addEventListener(
        "shown.bs.modal",
        initializeSession
    );


    cameraModalElement.addEventListener(
        "hidden.bs.modal",
        () => {
            stopCamera();

            capturedBlob = null;
            savedCaptures = 0;

            releasePreviewUrl();
            resetVisualState();
        }
    );


    capturePhotoButton.addEventListener(
        "click",
        capturePhoto
    );


    retryPhotoButton.addEventListener(
        "click",
        startCamera
    );


    savePhotoButton.addEventListener(
        "click",
        saveCurrentPhoto
    );


    finishCaptureButton.addEventListener(
        "click",
        () => {
            cameraModal.hide();
            window.location.reload();
        }
    );


    window.addEventListener(
        "beforeunload",
        () => {
            stopCamera();
            releasePreviewUrl();
        }
    );
});