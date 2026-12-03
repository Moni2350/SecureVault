// Starts the webcam and wires up the "Capture" button to grab a frame,
// store it as base64 in the hidden input, then submit the form.

async function initWebcam(videoId, canvasId, hiddenInputId, captureButtonId, formId) {
    const video = document.getElementById(videoId);
    const canvas = document.getElementById(canvasId);
    const hiddenInput = document.getElementById(hiddenInputId);
    const captureButton = document.getElementById(captureButtonId);
    const form = document.getElementById(formId);

    const stream = await navigator.mediaDevices.getUserMedia({ video: true });
    video.srcObject = stream;

    captureButton.addEventListener("click", (e) => {
        e.preventDefault();

        const context = canvas.getContext("2d");
        canvas.width = 320;
        canvas.height = 240;
        context.drawImage(video, 0, 0, canvas.width, canvas.height);

        const dataUrl = canvas.toDataURL("image/jpeg", 0.6);  
        hiddenInput.value = dataUrl;

        form.submit();
    });
}