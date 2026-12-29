(() => {
    const dialog = document.getElementById('image-crop-dialog');
    const canvas = document.getElementById('image-crop-preview');
    const context = canvas.getContext('2d');
    // Keep the native upload fields usable when cropping isn't supported.
    if (!context || !dialog.showModal || typeof DataTransfer === 'undefined' || !canvas.toBlob) return;
    const zoom = document.getElementById('image-crop-zoom');
    const x = document.getElementById('image-crop-x');
    const y = document.getElementById('image-crop-y');
    const error = document.getElementById('image-crop-error');
    const confirm = document.getElementById('image-crop-confirm');
    let active, source, sourceUrl;
    const previous = new Map();
    const previews = new Map();
    const save = document.querySelector('.edit-submit-button');

    function restoreInput() {
        if (!active) return;
        const transfer = new DataTransfer();
        const old = previous.get(active);
        if (old) transfer.items.add(old);
        active.files = transfer.files;
    }
    function close() {
        if (sourceUrl) URL.revokeObjectURL(sourceUrl);
        sourceUrl = null;
        source = null;
        active = null;
        confirm.disabled = false;
        save.disabled = false;
        dialog.close();
    }
    function draw() {
        if (!source) return;
        const scale = Math.max(canvas.width / source.naturalWidth, canvas.height / source.naturalHeight) * Number(zoom.value);
        const width = source.naturalWidth * scale;
        const height = source.naturalHeight * scale;
        const left = -(width - canvas.width) * Number(x.value) / 100;
        const top = -(height - canvas.height) * Number(y.value) / 100;
        context.fillStyle = '#fff';
        context.fillRect(0, 0, canvas.width, canvas.height);
        context.drawImage(source, left, top, width, height);
    }
    function choose(input, kind) {
        input.addEventListener('change', () => {
            const file = input.files && input.files[0];
            if (!file) return;
            if (active) { restoreInput(); close(); }
            active = input;
            error.hidden = true;
            if (!file.type.startsWith('image/')) {
                restoreInput();
                active = null;
                alert(dialog.dataset.invalidImage);
                return;
            }
            source = new Image();
            save.disabled = true;
            sourceUrl = URL.createObjectURL(file);
            const image = source;
            source.onload = () => {
                if (image !== source) return;
                canvas.width = kind === 'avatar' ? 512 : 1600;
                const cover = input.closest('.profile-cover');
                canvas.height = kind === 'avatar' ? 512 : Math.max(1, Math.round(canvas.width * cover.clientHeight / cover.clientWidth));
                zoom.value = 1; x.value = 50; y.value = 50;
                document.getElementById('image-crop-title').textContent = kind === 'avatar' ? dialog.dataset.avatarTitle : dialog.dataset.coverTitle;
                draw();
                dialog.showModal();
            };
            source.onerror = () => { if (image !== source) return; restoreInput(); close(); alert(dialog.dataset.loadError); };
            source.src = sourceUrl;
        });
    }
    [zoom, x, y].forEach(control => control.addEventListener('input', draw));
    document.getElementById('image-crop-cancel').addEventListener('click', () => { restoreInput(); close(); });
    dialog.addEventListener('cancel', event => { event.preventDefault(); restoreInput(); close(); });
    confirm.addEventListener('click', () => {
        confirm.disabled = true;
        const imageBeingCropped = source;
        canvas.toBlob(blob => {
            if (source !== imageBeingCropped) return;
            confirm.disabled = false;
            if (!blob) { error.textContent = dialog.dataset.cropError; error.hidden = false; return; }
            const file = new File([blob], 'cropped-profile.jpg', {type: 'image/jpeg'});
            const transfer = new DataTransfer();
            transfer.items.add(file);
            active.files = transfer.files;
            previous.set(active, file);
            const oldUrl = previews.get(active);
            if (oldUrl) URL.revokeObjectURL(oldUrl);
            const previewUrl = URL.createObjectURL(file);
            previews.set(active, previewUrl);
            const image = active.name === 'photo_file' ? document.getElementById('avatar-preview') : active.closest('.profile-cover').querySelector('.profile-cover-image');
            image.src = previewUrl;
            image.hidden = false;
            if (active.name === 'photo_file') document.getElementById('current-avatar').hidden = true;
            close();
        }, 'image/jpeg', 0.9);
    });
    save.form.addEventListener('submit', event => {
        if (active) event.preventDefault();
    });
    choose(document.getElementById('photo_file'), 'avatar');
    document.querySelectorAll('.profile-cover-input').forEach(input => choose(input, 'cover'));
})();
