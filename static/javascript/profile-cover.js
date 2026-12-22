// Show a local preview only until the form is saved or reset.
function bindProfilePreview(input, image, placeholder) {
    if (!input || !image) return;
    const original = image.getAttribute('src');
    const hidden = image.hidden;
    let previewUrl;

    function restore() {
        if (previewUrl) URL.revokeObjectURL(previewUrl);
        previewUrl = null;
        if (original) image.src = original;
        else image.removeAttribute('src');
        image.hidden = hidden;
        if (placeholder) placeholder.hidden = false;
    }

    input.addEventListener('change', () => {
        restore();
        const file = input.files[0];
        if (!file || !file.type.startsWith('image/')) return;
        previewUrl = URL.createObjectURL(file);
        image.src = previewUrl;
        image.hidden = false;
        if (placeholder) placeholder.hidden = true;
    });
    image.addEventListener('error', () => {
        if (previewUrl) restore();
    });
    input.form.addEventListener('reset', restore);
}

document.querySelectorAll('.profile-cover-input').forEach(input => {
    bindProfilePreview(input, input.closest('.profile-cover').querySelector('.profile-cover-image'));
});
bindProfilePreview(
    document.getElementById('photo_file'),
    document.getElementById('avatar-preview'),
    document.getElementById('current-avatar')
);
