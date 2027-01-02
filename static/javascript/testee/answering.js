(function () {
    'use strict';

    const page = document.querySelector('.answering-page');
    if (!page) return;

    const form = document.getElementById('answer-form');
    const selectedInput = document.getElementById('selected-answer');
    const nextAnswerInput = document.getElementById('next-answer-id');
    const finishAfterInput = document.getElementById('finish-after');
    const questionLinks = Array.from(document.querySelectorAll('.answering-question-number'));
    const currentAnswerId = String(page.dataset.answerId || '');
    const submitUrl = page.dataset.submitUrl || '';
    const skippedStorageKey = `alcpt-skipped-${page.dataset.examId || 'exam'}-${page.dataset.answerSheetId || 'sheet'}`;
    const headerClock = document.getElementById('answering-header-clock');
    const pauseModal = document.getElementById('pause-modal');
    const submitModal = document.getElementById('submit-modal');
    const unansweredSubmitModal = document.getElementById('unanswered-submit-modal');


    let timerHandle = null;
    let submitting = false;
    let skippedAnswerIds = new Set();
    try {
        skippedAnswerIds = new Set(JSON.parse(window.sessionStorage.getItem(skippedStorageKey) || '[]').map(String));
    } catch (error) {
        skippedAnswerIds = new Set();
    }
    function persistMarks() {
        try {
            window.sessionStorage.setItem(skippedStorageKey, JSON.stringify([...skippedAnswerIds]));
        } catch {
            // Storage can be disabled. Keep navigation available.
        }
    }
    // A submitted answer is authoritative. Remove any stale client-side
    // "later" marker when the answer has already been saved.
    questionLinks.forEach(link => {
        const answered = isAnsweredLink(link);
        if (answered) skippedAnswerIds.delete(link.dataset.answerId);
        link.classList.toggle('is-marked', !answered && skippedAnswerIds.has(link.dataset.answerId));
    });
    persistMarks();
    const status = document.getElementById('save-status');
    const timed = Boolean(page.dataset.deadline);
    let deadline = timed ? performance.now() + Number(page.dataset.remainingMs) : null;
    let remainingSeconds = timed ? Math.ceil(Number(page.dataset.remainingMs) / 1000) : null;
    let lastSync = -1;
    let stored = selectedInput.value || '-1';
    let saving = null;
    let conflict = false;

    // Use elapsed time only. Late responses must not replace a newer clock sample.
    function syncTime(ms, started) {
        if (!timed || !Number.isFinite(ms) || started < lastSync) return;
        lastSync = started;
        deadline = performance.now() + ms;
    }

    async function refreshClock() {
        if (!timed || submitting) return;
        const started = performance.now();
        try {
            const response = await fetch(form.action + '?clock=1', {cache: 'no-store'});
            if (response.ok && !response.redirected) syncTime((await response.json()).remaining, started);
        } catch {
            // Keep counting from the last server sample while offline.
        }
    }

    async function saveChanges() {
        while (selectedInput.value !== stored) {
            const value = selectedInput.value;
            const body = new FormData(form);
            body.set('autosave', '1');
            body.set('expected', stored);
            status.textContent = '儲存中…';
            const started = performance.now();
            const controller = new AbortController();
            const timeout = setTimeout(() => controller.abort(), 8000);
            try {
                const response = await fetch(form.action, {
                    method: 'POST', body, signal: controller.signal, keepalive: true,
                });
                if (response.status === 409) {
                    conflict = true;
                    status.textContent = '答案已在其他頁變更，請重新整理';
                    return;
                }
                if (!response.ok || response.redirected) throw new Error();
                const data = await response.json();
                if (String(data.saved) !== value) throw new Error();
                stored = value;
                syncTime(data.remaining, started);
                const link = questionLinks[getCurrentIndex()];
                if (link) {
                    link.dataset.selected = value;
                    link.classList.add('is-answered');
                }
                status.textContent = '已儲存';
            } catch {
                status.textContent = '未確認儲存，請重選或換題重試';
                return;
            } finally {
                clearTimeout(timeout);
            }
        }
    }

    function saveSelection() {
        if (submitting || conflict || saving || !selectedInput.value) return;
        if (stored === selectedInput.value) {
            status.textContent = '已儲存';
            return;
        }
        saving = saveChanges().finally(() => { saving = null; });
    }
    window.addEventListener('online', saveSelection);
    document.addEventListener('visibilitychange', () => {
        if (!document.hidden) refreshClock();
    });

    function getCurrentIndex() {
        return questionLinks.findIndex((link) => link.dataset.answerId === currentAnswerId);
    }

    function getNextLink() {
        const index = getCurrentIndex();
        return index >= 0 ? questionLinks[index + 1] : null;
    }

    function getPreviousLink() {
        const index = getCurrentIndex();
        return index > 0 ? questionLinks[index - 1] : null;
    }

    function syncNavigationButtons() {
        const nextButton = document.getElementById('next-answer');
        const submitButton = document.getElementById('submit-answer');
        const previousButton = document.getElementById('previous-answer');
        const hasNext = Boolean(getNextLink());
        nextButton.hidden = !hasNext;
        submitButton.hidden = hasNext;
        previousButton.disabled = !getPreviousLink();
    }

    function formatClock(totalSeconds) {
        const safeSeconds = Math.max(0, totalSeconds);
        const hours = Math.floor(safeSeconds / 3600);
        const minutes = Math.floor((safeSeconds % 3600) / 60);
        const seconds = safeSeconds % 60;
        return [hours, minutes, seconds].map((value) => String(value).padStart(2, '0'));
    }

    function renderClock() {
        if (remainingSeconds === null) {
            if (headerClock) headerClock.classList.add('is-unlimited');
            return;
        }

        const [hours, minutes, seconds] = formatClock(remainingSeconds);
        const hoursNode = document.getElementById('answering-hours');
        const minutesNode = document.getElementById('answering-minutes');
        const secondsNode = document.getElementById('answering-seconds');
        if (hoursNode) hoursNode.textContent = hours;
        if (minutesNode) minutesNode.textContent = minutes;
        if (secondsNode) secondsNode.textContent = seconds;
    }

    async function submitStoredAnswers() {
        if (submitUrl && !submitting) {
            submitting = true;
            await saving;
            const submit = document.getElementById('post-action');
            submit.action = submitUrl;
            submit.submit();
        }
    }

    function startClock() {
        clearInterval(timerHandle);
        renderClock();
        if (remainingSeconds === null) return;
        refreshClock();
        window.setInterval(refreshClock, 30000);
        timerHandle = window.setInterval(() => {
            remainingSeconds = Math.ceil((deadline - performance.now()) / 1000);
            renderClock();
            if (remainingSeconds <= 0) {
                clearInterval(timerHandle);
                submitStoredAnswers();
            }
        }, 1000);
    }

    function setSelectedOption(value) {
        if (submitting || conflict) return;
        selectedInput.value = value;
        saveSelection();
        const currentLink = questionLinks[getCurrentIndex()];
        if (currentLink) {
            currentLink.classList.remove('is-marked');
            skippedAnswerIds.delete(currentAnswerId);
            persistMarks();
        }
        document.querySelectorAll('.answer-option').forEach((option) => {
            const selected = option.dataset.answerValue === value;
            option.classList.toggle('is-selected', selected);
            option.setAttribute('aria-checked', String(selected));
        });
    }

    async function submitSelection(nextLink, finishAfter) {
        if (!form || submitting) return;
        submitting = true;

        await saving;
        if (timed && performance.now() >= deadline) {
            submitting = false;
            return submitStoredAnswers();
        }
        if (conflict) {
            window.location.reload();
            return;
        }
        document.getElementById('expected-answer').value = stored;
        nextAnswerInput.value = nextLink ? nextLink.dataset.answerId : '';
        finishAfterInput.value = finishAfter ? '1' : '';
        form.submit();
    }

    function isAnsweredLink(link) {
        return Boolean(link && (link.classList.contains('is-answered') || (link.dataset.selected && link.dataset.selected !== '-1')));
    }

    function getUnansweredCount() {
        let unanswered = questionLinks.filter(link => !isAnsweredLink(link)).length;
        const currentLink = questionLinks[getCurrentIndex()];
        if (currentLink && !isAnsweredLink(currentLink) && selectedInput.value) unanswered -= 1;
        return Math.max(0, unanswered);
    }

    function navigateNext() {
        const nextLink = getNextLink();
        if (!nextLink) {
            openSubmitModal();
            return;
        }
        if (selectedInput.value) submitSelection(nextLink, false);
        else {
            markCurrentAsSkipped();
            window.location.href = nextLink.href;
        }
    }

    function navigatePrevious() {
        const previousLink = getPreviousLink();
        if (!previousLink) return;
        if (selectedInput.value) submitSelection(previousLink, false);
        else {
            markCurrentAsSkipped();
            window.location.href = previousLink.href;
        }
    }

    function markCurrentAsSkipped() {
        const currentLink = questionLinks[getCurrentIndex()];
        if (!currentLink || selectedInput.value) return;
        currentLink.classList.add('is-marked');
        skippedAnswerIds.add(currentAnswerId);
        persistMarks();
    }

    function markLater() {
        const nextLink = getNextLink();
        // If an option is selected, save it as a completed answer instead of
        // leaving the question marked as unanswered.
        if (selectedInput.value) {
            if (nextLink) submitSelection(nextLink, false);
            else openSubmitModal();
            return;
        }
        markCurrentAsSkipped();
        if (nextLink) window.location.href = nextLink.href;
    }

    function showModal(modal) {
        if (!modal) return;
        document.body.classList.add('answering-paused');
        modal.classList.remove('is-hidden');
        const firstButton = modal.querySelector('button');
        if (firstButton) firstButton.focus();
    }

    function hideModal(modal) {
        if (!modal) return;
        modal.classList.add('is-hidden');
        if (!document.querySelector('.answering-modal:not(.is-hidden)')) {
            document.body.classList.remove('answering-paused');
        }
    }

    function openPauseModal() { showModal(pauseModal); }
    function resumeAnswering() { hideModal(pauseModal); document.getElementById('pause-answering').focus(); }
    async function returnToList() {
        if (submitting || this.disabled) return;
        this.disabled = true;
        saveSelection();
        await saving;
        this.disabled = false;
        if (submitting || pauseModal.classList.contains('is-hidden')) return;
        if (timed && performance.now() >= deadline) return submitStoredAnswers();
        if (conflict || (selectedInput.value && selectedInput.value !== stored)) {
            // Keep the answer visible with the save error instead of losing the edit.
            resumeAnswering();
            return;
        }
        window.location.assign(this.dataset.url);
    }
    function openSubmitModal() {
        if (pauseModal) pauseModal.classList.add('is-hidden');
        if (getUnansweredCount() > 0) showModal(unansweredSubmitModal);
        else showModal(submitModal);
    }
    function cancelSubmit() { hideModal(submitModal); document.getElementById('submit-answer').focus(); }
    function cancelUnansweredSubmit() { hideModal(unansweredSubmitModal); document.getElementById('submit-answer').focus(); }
    function confirmSubmit() {
        if (selectedInput.value) submitSelection(null, true);
        else submitStoredAnswers();
    }

    document.querySelectorAll('.answer-option').forEach((option) => {
        option.addEventListener('click', () => setSelectedOption(option.dataset.answerValue));
    });
    questionLinks.forEach((link) => {
        link.addEventListener('click', (event) => {
            if (!selectedInput.value) {
                if (link.dataset.answerId !== currentAnswerId) markCurrentAsSkipped();
                return;
            }
            event.preventDefault();
            submitSelection(link, false);
        });
    });
    document.getElementById('next-answer').addEventListener('click', navigateNext);
    document.getElementById('previous-answer').addEventListener('click', navigatePrevious);
    document.getElementById('later-answer').addEventListener('click', markLater);
    document.getElementById('pause-answering').addEventListener('click', openPauseModal);
    document.getElementById('resume-answering').addEventListener('click', resumeAnswering);
    document.getElementById('return-to-list').addEventListener('click', returnToList);
    document.getElementById('pause-submit').addEventListener('click', openSubmitModal);
    document.getElementById('submit-answer').addEventListener('click', openSubmitModal);
    document.getElementById('cancel-submit').addEventListener('click', cancelSubmit);
    document.getElementById('confirm-submit').addEventListener('click', confirmSubmit);
    document.getElementById('cancel-unanswered-submit').addEventListener('click', cancelUnansweredSubmit);
    document.getElementById('confirm-unanswered-submit').addEventListener('click', confirmSubmit);
    const sidebar = document.getElementById('answering-question-sidebar');
    const toggle = document.getElementById('answering-sidebar-toggle');
    const narrow = window.matchMedia('(max-width: 800px)');
    function displayQuestions(open) {
        for (const element of [sidebar, toggle]) {
            element.classList.toggle('is-open', narrow.matches && open);
            element.classList.toggle('is-collapsed', !narrow.matches && !open);
        }
        sidebar.inert = !open;
        toggle.setAttribute('aria-expanded', String(open));
        toggle.setAttribute('aria-label', open ? '收合題號側欄' : '展開題號側欄');
    }
    toggle.addEventListener('click', () => displayQuestions(toggle.getAttribute('aria-expanded') !== 'true'));
    narrow.addEventListener('change', () => displayQuestions(!narrow.matches));
    displayQuestions(!narrow.matches);

    document.addEventListener('keydown', (event) => {
        if (event.key === 'Escape' && pauseModal && !pauseModal.classList.contains('is-hidden')) resumeAnswering();
        if (event.key === 'Escape' && submitModal && !submitModal.classList.contains('is-hidden')) cancelSubmit();
        if (event.key === 'Escape' && unansweredSubmitModal && !unansweredSubmitModal.classList.contains('is-hidden')) cancelUnansweredSubmit();
    });

    document.getElementById('question-number').textContent = 'Q: ' + (getCurrentIndex() + 1);
    window.addEventListener('pageshow', event => {
        if (event.persisted) window.location.reload();
    });
    syncNavigationButtons();
    startClock();
}());
