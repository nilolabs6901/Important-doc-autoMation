// DocScanner — Upload handling with camera capture and drag-and-drop

document.addEventListener('DOMContentLoaded', function() {
    const fileInput = document.getElementById('fileInput');
    const dropZone = document.getElementById('dropZone');
    const preview = document.getElementById('filePreview');
    const previewImage = document.getElementById('previewImage');
    const previewName = document.getElementById('previewName');
    const submitBtn = document.getElementById('submitBtn');
    const uploadForm = document.getElementById('uploadForm');
    const progressBar = document.getElementById('uploadProgress');
    const progressFill = document.getElementById('progressFill');
    const progressText = document.getElementById('progressText');

    if (!fileInput) return;

    // File selection handler
    fileInput.addEventListener('change', function() {
        if (this.files && this.files[0]) {
            showPreview(this.files[0]);
        }
    });

    // Drag and drop
    if (dropZone) {
        dropZone.addEventListener('dragover', function(e) {
            e.preventDefault();
            this.classList.add('dragover');
        });

        dropZone.addEventListener('dragleave', function() {
            this.classList.remove('dragover');
        });

        dropZone.addEventListener('drop', function(e) {
            e.preventDefault();
            this.classList.remove('dragover');
            if (e.dataTransfer.files && e.dataTransfer.files[0]) {
                fileInput.files = e.dataTransfer.files;
                showPreview(e.dataTransfer.files[0]);
            }
        });
    }

    // Show file preview
    function showPreview(file) {
        if (preview) {
            previewName.textContent = file.name + ' (' + formatSize(file.size) + ')';

            if (file.type.startsWith('image/')) {
                const reader = new FileReader();
                reader.onload = function(e) {
                    previewImage.src = e.target.result;
                    previewImage.style.display = 'block';
                };
                reader.readAsDataURL(file);
            } else {
                previewImage.style.display = 'none';
            }

            dropZone.classList.add('hidden');
            preview.classList.remove('hidden');
        }

        if (submitBtn) {
            submitBtn.disabled = false;
        }
    }

    // Clear file selection
    window.clearFile = function() {
        fileInput.value = '';
        if (preview) {
            preview.classList.add('hidden');
            dropZone.classList.remove('hidden');
        }
        if (submitBtn) {
            submitBtn.disabled = true;
        }
    };

    // Upload form submission with progress
    if (uploadForm) {
        uploadForm.addEventListener('submit', function() {
            if (submitBtn) {
                submitBtn.disabled = true;
                submitBtn.textContent = 'Scanning...';
            }
            if (progressBar) {
                progressBar.classList.remove('hidden');
                // Simulate progress since we can't track actual upload progress with form submit
                let progress = 0;
                const interval = setInterval(function() {
                    progress += Math.random() * 15;
                    if (progress > 90) progress = 90;
                    progressFill.style.width = progress + '%';
                    progressText.textContent = 'Scanning & uploading... ' + Math.round(progress) + '%';
                }, 500);

                // Clean up on page unload
                window.addEventListener('beforeunload', function() {
                    clearInterval(interval);
                });
            }
        });
    }

    // Format file size
    function formatSize(bytes) {
        if (bytes < 1024) return bytes + ' B';
        if (bytes < 1048576) return (bytes / 1024).toFixed(1) + ' KB';
        return (bytes / 1048576).toFixed(1) + ' MB';
    }

    // Auto-dismiss flash messages after 5 seconds
    document.querySelectorAll('.flash').forEach(function(flash) {
        setTimeout(function() {
            flash.style.opacity = '0';
            flash.style.transition = 'opacity 0.3s';
            setTimeout(function() { flash.remove(); }, 300);
        }, 5000);
    });
});
