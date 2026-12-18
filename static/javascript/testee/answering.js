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
    const deadlineValue = page.dataset.deadline || '';
    const durationSeconds = Number.parseInt(page.dataset.durationSeconds || '', 10);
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
    questionLinks.forEach(link => link.classList.toggle('is-marked', skippedAnswerIds.has(link.dataset.answerId)));
    const parsedDeadline = deadlineValue ? Date.parse(deadlineValue) : Number.NaN;
    let remainingSeconds = Number.isFinite(parsedDeadline)
        ? Math.max(0, Math.floor((parsedDeadline - Date.now()) / 1000))
        : (Number.isFinite(durationSeconds) && durationSeconds > 0 ? durationSeconds : null);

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

    function submitStoredAnswers() {
        if (submitUrl && !submitting) {
            submitting = true;
            const submit = document.getElementById('post-action');
            submit.action = submitUrl;
            submit.submit();
        }
    }

    function startClock() {
        clearInterval(timerHandle);
        renderClock();
        if (remainingSeconds === null) return;
        timerHandle = window.setInterval(() => {
            remainingSeconds = Number.isFinite(parsedDeadline)
                ? Math.ceil((parsedDeadline - Date.now()) / 1000)
                : remainingSeconds - 1;
            renderClock();
            if (remainingSeconds <= 0) {
                clearInterval(timerHandle);
                submitStoredAnswers();
            }
        }, 1000);
    }

    function setSelectedOption(value) {
        selectedInput.value = value;
        document.querySelectorAll('.answer-option').forEach((option) => {
            const selected = option.dataset.answerValue === value;
            option.classList.toggle('is-selected', selected);
            option.setAttribute('aria-checked', String(selected));
        });
    }

    function submitSelection(nextLink, finishAfter) {
        if (!form || submitting) return;
        submitting = true;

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
        else window.location.href = nextLink.href;
    }

    function navigatePrevious() {
        const previousLink = getPreviousLink();
        if (!previousLink) return;
        if (selectedInput.value) submitSelection(previousLink, false);
        else window.location.href = previousLink.href;
    }

    function markLater() {
        const currentLink = questionLinks[getCurrentIndex()];
        if (!currentLink) return;
        if (currentLink.classList.toggle('is-marked')) skippedAnswerIds.add(currentAnswerId);
        else skippedAnswerIds.delete(currentAnswerId);
        persistMarks();
        const nextLink = getNextLink();
        if (nextLink) navigateNext();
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
            if (!selectedInput.value) return;
            event.preventDefault();
            submitSelection(link, false);
        });
    });
    document.getElementById('next-answer').addEventListener('click', navigateNext);
    document.getElementById('previous-answer').addEventListener('click', navigatePrevious);
    document.getElementById('later-answer').addEventListener('click', markLater);
    document.getElementById('pause-answering').addEventListener('click', openPauseModal);
    document.getElementById('resume-answering').addEventListener('click', resumeAnswering);
    document.getElementById('pause-submit').addEventListener('click', openSubmitModal);
    document.getElementById('submit-answer').addEventListener('click', openSubmitModal);
    document.getElementById('cancel-submit').addEventListener('click', cancelSubmit);
    document.getElementById('confirm-submit').addEventListener('click', confirmSubmit);
    document.getElementById('cancel-unanswered-submit').addEventListener('click', cancelUnansweredSubmit);
    document.getElementById('confirm-unanswered-submit').addEventListener('click', confirmSubmit);
    document.getElementById('answering-sidebar-toggle').addEventListener('click', () => {
        const sidebar = document.getElementById('answering-question-sidebar');
        const toggle = document.getElementById('answering-sidebar-toggle');
        const mobile = window.matchMedia('(max-width: 800px)').matches;
        if (mobile) {
            const isOpen = !sidebar.classList.contains('is-open');
            sidebar.classList.toggle('is-open', isOpen);
            toggle.classList.toggle('is-open', isOpen);
            toggle.setAttribute('aria-expanded', String(isOpen));
        } else {
            const isCollapsed = !sidebar.classList.contains('is-collapsed');
            sidebar.classList.toggle('is-collapsed', isCollapsed);
            toggle.classList.toggle('is-collapsed', isCollapsed);
            toggle.setAttribute('aria-expanded', String(!isCollapsed));
        }
    });

    if (window.matchMedia('(max-width: 800px)').matches) {
        const sidebar = document.getElementById('answering-question-sidebar');
        const toggle = document.getElementById('answering-sidebar-toggle');
        sidebar.classList.remove('is-open');
        toggle.setAttribute('aria-expanded', 'false');
    }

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
