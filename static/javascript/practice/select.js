(() => {
    const form = document.getElementById('practice-form');
    const filters = document.getElementById('custom-filters');
    const number = form.elements.question_num;
    const submit = document.getElementById('submit');

    function updateForm() {
        const random = form.elements.practice_mode.value === 'random';
        filters.hidden = random;
        filters.disabled = random;
        if (random && !number.value) number.value = '10';

        const hasType = filters.querySelector('input[name="question_type"]:checked');
        submit.disabled = !number.value || (!random && (!hasType || !form.elements.question_level.value));
    }

    form.addEventListener('change', updateForm);
    form.addEventListener('reset', () => requestAnimationFrame(updateForm));
    window.addEventListener('pageshow', updateForm);
    updateForm();
})();
