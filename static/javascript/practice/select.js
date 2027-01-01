(() => {
    const form = document.getElementById('practice-form');
    const filters = document.getElementById('custom-filters');
    const number = form.elements.question_num;
    const level = form.elements.question_level;
    const submit = document.getElementById('submit');
    const info = document.getElementById('pool-info');
    const pools = JSON.parse(info.dataset.pools);
    const sizes = Array.from(number.options).filter(o => o.value);

    function updateForm() {
        const random = form.elements.practice_mode.value === 'random';
        filters.hidden = random;
        filters.disabled = random;
        const types = Array.from(filters.querySelectorAll('input[name="question_type"]:checked'),
            input => input.value).sort();
        // Match _question_counts: the last type receives the remainder.
        function fits(difficulty, count) {
            const pool = pools.levels[Number(difficulty) / 10];
            const each = Math.floor(count / types.length);
            return types.length > 0 && types.every((type, i) =>
                (pool[type] || 0) >= each + (i === types.length - 1 ? count % types.length : 0));
        }
        for (const option of level.options) {
            if (option.value) option.disabled = !sizes.some(o => fits(option.value, Number(o.value)));
        }
        if (level.selectedOptions[0]?.disabled) level.value = '';
        for (const option of sizes) {
            option.disabled = random ? Number(option.value) > pools.total
                : !level.value || !fits(level.value, Number(option.value));
        }
        if (number.selectedOptions[0]?.disabled) number.value = '';
        if (random && !number.value && pools.total >= 10) number.value = '10';
        const available = sizes.filter(o => !o.disabled).map(o => o.value);
        info.textContent = available.length ? '可選題數：' + available.join('、')
            : !random && !types.length ? '請先選擇題型。'
            : !random && Array.from(level.options).some(o => !o.disabled)
                ? '請選擇可用的難度。' : '目前題量不足，請調整題型或模式。';
        submit.disabled = !number.value || (!random && !level.value);
    }

    form.addEventListener('change', updateForm);
    form.addEventListener('reset', () => requestAnimationFrame(updateForm));
    window.addEventListener('pageshow', updateForm);
    updateForm();
})();
