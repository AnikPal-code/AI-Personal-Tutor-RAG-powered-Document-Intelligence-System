const DEMO_MODE = new URLSearchParams(window.location.search).get('demo') === '1';
const API_BASE_URL = CONFIG.API_BASE_URL.replace(/\/+$/, '');
const STORAGE_KEY = 'aiTutorState';
const MOBILE_LAYOUT = matchMedia('(max-width: 760px)');
const HISTORY_TURNS = 4;
const HISTORY_ANSWER_LENGTH = 4000;

const elements = Object.fromEntries([
    'sidebar', 'sidebarBackdrop', 'sidebarToggle', 'mobileMenuToggle', 'uploadButton',
    'fileInput', 'uploadedFiles', 'newChatButton', 'connectionStatus', 'welcomeScreen',
    'chatMessages', 'scrollToBottom', 'clearChatButton', 'questionInput', 'sendButton',
    'attachButton', 'charCount', 'uploadModal', 'modalOverlay',
    'modalClose', 'uploadZone', 'uploadProgress', 'progressText', 'uploadResult', 'toastContainer',
    'documentNotice', 'activeDocument', 'documentName', 'documentMetadata',
    'documentBadge', 'documentPreview', 'documentExcerpt', 'aiReplyOption', 'useAiReplies'
].map(id => [id, document.getElementById(id)]));

const state = {
    uploadedFiles: new Map(),
    activeFilename: null,
    libraryStatus: 'loading',
    libraryError: '',
    libraryRevision: 0,
    chatHistory: [],
    suggestionsByDocument: new Map(),
    activeChat: null,
    uploading: false,
    connected: null
};

const demoFile = {
    filename: 'Photosynthesis notes.txt',
    size: 1024,
    chunks: 3,
    preview: 'Plants use light energy to turn water and carbon dioxide into glucose and oxygen. Chlorophyll captures the light that powers this reaction. Glucose stores energy the plant can use later.'
};
const messageTime = new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit' });
const documentTime = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' });
const chatAnnouncement = makeElement('div', 'sr-only');
const icons = {
    user: 'M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2 M16 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0Z',
    assistant: 'M12 2 14.5 9.5 22 12 14.5 14.5 12 22 9.5 14.5 2 12 9.5 9.5Z',
    copy: 'M8 8h12v12H8z M16 8V4H4v12h4',
    followUp: 'M5 12h14m-6-6 6 6-6 6'
};

let savePending = false;
let modalTrigger;
let resizeFrame;
let scrollFrame;
let scrollToEnd = false;
let followsChat = true;
let visibleSuggestions = null;

initialize();

function initialize() {
    chatAnnouncement.setAttribute('role', 'status');
    elements.chatMessages.after(chatAnnouncement);
    elements.questionInput.maxLength = CONFIG.MAX_MESSAGE_LENGTH;
    elements.useAiReplies.checked = false;
    if (DEMO_MODE) {
        state.uploadedFiles.set(demoFile.filename, demoFile);
        state.activeFilename = demoFile.filename;
        state.libraryStatus = 'ready';
        document.querySelectorAll('[data-demo-only]').forEach(marker => { marker.hidden = false; });
        setConnectionStatus('demo');
        renderLibrary();
        renderActiveDocument();
    } else {
        restoreState();
        window.addEventListener('pagehide', saveState);
    }

    if (state.chatHistory.length) {
        const history = document.createDocumentFragment();
        for (const turn of state.chatHistory) {
            const date = new Date(turn.timestamp);
            const time = Number.isNaN(date.getTime()) ? new Date() : date;
            history.append(
                createMessage('user', turn.question, time, { modifier: 'restored' }),
                createMessage('assistant', turn.answer, time, { modifier: 'restored', turn })
            );
        }
        elements.chatMessages.append(history);
        showWelcome(false);
        scheduleScroll(true);
    } else {
        showWelcome(true);
    }

    updateInput();
    setSidebar(false);
    setupEventListeners();
    if (!DEMO_MODE) loadDocumentLibrary();
}

function restoreState() {
    try {
        const saved = JSON.parse(localStorage.getItem(STORAGE_KEY));
        if (Array.isArray(saved?.chatHistory)) {
            state.chatHistory = saved.chatHistory.filter(entry =>
                typeof entry?.question === 'string' && typeof entry.answer === 'string'
            );
        }
    } catch (error) {
        console.warn('Could not restore the study session.', error);
    }
}

function queueSave() {
    if (DEMO_MODE || savePending) return;
    savePending = true;
    if ('requestIdleCallback' in window) {
        window.requestIdleCallback(saveState, { timeout: 1000 });
    } else {
        setTimeout(saveState, 0);
    }
}

function saveState() {
    if (!savePending) return;
    savePending = false;
    try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify({ chatHistory: state.chatHistory }));
    } catch (error) {
        console.warn('Could not save the study session.', error);
    }
}

function setupEventListeners() {
    elements.mobileMenuToggle.addEventListener('click', () => setSidebar(true));
    elements.sidebarToggle?.addEventListener('click', () => setSidebar(false, true));
    elements.sidebarBackdrop?.addEventListener('click', () => setSidebar(false, true));
    MOBILE_LAYOUT.addEventListener('change', () => setSidebar(false));

    elements.uploadButton.addEventListener('click', openUploadModal);
    elements.attachButton.addEventListener('click', openUploadModal);
    elements.uploadedFiles.addEventListener('click', event => {
        const button = event.target.closest('button');
        if (button?.dataset.filename) selectDocument(button.dataset.filename);
        if (button?.dataset.action === 'retry-library') loadDocumentLibrary();
    });
    elements.newChatButton.addEventListener('click', startNewChat);
    elements.clearChatButton.addEventListener('click', clearChat);
    elements.fileInput.addEventListener('change', () => {
        const [file] = elements.fileInput.files;
        elements.fileInput.value = '';
        if (file) uploadFile(file);
    });

    elements.questionInput.addEventListener('input', updateInput);
    elements.questionInput.addEventListener('keydown', event => {
        if (event.key !== 'Enter' || event.shiftKey || event.isComposing) return;
        event.preventDefault();
        sendMessage();
    });
    elements.sendButton.addEventListener('click', () => sendMessage());
    elements.chatMessages.addEventListener('click', event => {
        const question = event.target.closest('.follow-up-question');
        if (!visibleSuggestions?.contains(question) || question.disabled) return;
        elements.questionInput.focus({ preventScroll: true });
        sendMessage(question.dataset.prompt);
    });
    elements.chatMessages.addEventListener('scroll', () => scheduleScroll(), { passive: true });
    elements.scrollToBottom.addEventListener('click', () => scheduleScroll(true));

    elements.modalClose.addEventListener('click', closeUploadModal);
    elements.modalOverlay.addEventListener('click', closeUploadModal);
    elements.uploadZone.addEventListener('click', () => elements.fileInput.click());
    elements.uploadZone.addEventListener('dragover', event => {
        event.preventDefault();
        elements.uploadZone.classList.add('dragover');
    });
    elements.uploadZone.addEventListener('dragleave', event => {
        if (!elements.uploadZone.contains(event.relatedTarget)) {
            elements.uploadZone.classList.remove('dragover');
        }
    });
    elements.uploadZone.addEventListener('drop', event => {
        event.preventDefault();
        elements.uploadZone.classList.remove('dragover');
        const [file] = event.dataTransfer.files;
        if (file) uploadFile(file);
    });

    elements.welcomeScreen.addEventListener('click', event => {
        const action = event.target.closest('button');
        if (!action) return;
        if (action.dataset.action === 'upload') openUploadModal();
        if (action.matches('.chip')) fillPrompt(action);
    });
    document.addEventListener('keydown', handleOverlayKeys);
}

function setSidebar(open, restoreFocus = false) {
    const drawerOpen = MOBILE_LAYOUT.matches && open;
    elements.sidebar.classList.toggle('active', drawerOpen);
    elements.sidebar.inert = MOBILE_LAYOUT.matches && !drawerOpen;
    elements.mobileMenuToggle.setAttribute('aria-expanded', String(drawerOpen));
    if (elements.sidebarBackdrop) elements.sidebarBackdrop.hidden = !drawerOpen;
    if (drawerOpen) (elements.sidebarToggle || elements.uploadButton).focus();
    if (restoreFocus && MOBILE_LAYOUT.matches) elements.mobileMenuToggle.focus();
}

function handleOverlayKeys(event) {
    if (elements.uploadModal.classList.contains('active')) {
        if (event.key === 'Escape') closeUploadModal();
        if (event.key === 'Tab') {
            const focusable = [...elements.uploadModal.querySelectorAll('button:not(:disabled), a[href]')]
                .filter(control => !control.closest('[hidden]'));
            const first = focusable[0];
            const last = focusable.at(-1);
            const boundary = event.shiftKey ? first : last;
            if (document.activeElement === boundary || !elements.uploadModal.contains(document.activeElement)) {
                event.preventDefault();
                (event.shiftKey ? last : first).focus();
            }
        }
    } else if (event.key === 'Escape' && elements.sidebar.classList.contains('active')) {
        setSidebar(false, true);
    }
}

async function loadDocumentLibrary() {
    const revision = state.libraryRevision;
    state.libraryStatus = 'loading';
    renderLibrary();
    try {
        const data = await request('/documents', {
            cache: 'no-store',
            signal: AbortSignal.timeout(CONFIG.UPLOAD_TIMEOUT)
        });
        if (revision !== state.libraryRevision) return;
        if (!Array.isArray(data.documents) || !data.documents.every(isDocument)) {
            throw new Error('The server returned an invalid document list.');
        }
        const documents = data.documents.sort((a, b) =>
            documentTimestamp(b) - documentTimestamp(a) || a.filename.localeCompare(b.filename)
        );
        state.uploadedFiles = new Map(documents.map(file => [file.filename, file]));
        if (!state.uploadedFiles.has(state.activeFilename)) {
            state.activeFilename = documents[0]?.filename ?? null;
        }
        state.libraryStatus = 'ready';
        renderActiveDocument();
        loadChatCapabilities();
    } catch (error) {
        if (revision !== state.libraryRevision) return;
        state.libraryError = explainRequestError(error);
        if (state.connected === null) setConnectionStatus(false);
        state.libraryStatus = 'error';
    }
    renderLibrary();
}

async function loadChatCapabilities() {
    try {
        const response = await fetch(`${API_BASE_URL}/chat/capabilities`, { signal: AbortSignal.timeout(5000), cache: 'no-store' });
        if (response.ok && (await response.json()).ai_available === true) {
            elements.aiReplyOption.hidden = false;
            return;
        }
    } catch {
        // The local chat remains available if the optional capability check fails.
    }
    elements.aiReplyOption.hidden = true;
    elements.useAiReplies.checked = false;
}

function setConnectionStatus(connected) {
    if (state.connected === connected) return;
    state.connected = connected;
    const indicator = elements.connectionStatus.querySelector('.status-indicator');
    indicator.classList.remove('connecting', 'connected', 'disconnected', 'demo');
    indicator.classList.add(connected === 'demo' ? 'demo' : connected ? 'connected' : 'disconnected');
    elements.connectionStatus.querySelector('.status-text').textContent =
        connected === 'demo' ? 'Preview mode' : connected ? 'Server connected' : 'Server offline';
}

async function request(endpoint, options) {
    const response = await fetch(`${API_BASE_URL}${endpoint}`, options);
    setConnectionStatus(true);
    const contentType = response.headers.get('content-type') || '';
    const data = contentType.includes('application/json') ? await response.json() : null;
    if (!response.ok || !data) {
        const message = typeof data?.detail === 'string' ? data.detail : 'The tutor server could not complete the request.';
        throw new Error(message);
    }
    return data;
}

function openUploadModal() {
    modalTrigger = document.activeElement;
    elements.uploadModal.classList.add('active');
    elements.uploadZone.hidden = state.uploading || DEMO_MODE;
    elements.uploadProgress.hidden = !state.uploading;
    elements.uploadResult.hidden = true;
    if (DEMO_MODE) {
        const fullTutor = new URL(window.location.protocol === 'file:' ? 'http://127.0.0.1:3000/' : window.location.href);
        fullTutor.searchParams.delete('demo');
        const link = makeElement('a', 'preview-link', 'Open the full tutor');
        link.href = fullTutor.href;
        showUploadResult('preview', 'The preview uses sample notes. ');
        elements.uploadResult.append(link, ' to upload your documents.');
    }
    elements.modalClose.focus();
}

function closeUploadModal() {
    elements.uploadModal.classList.remove('active');
    modalTrigger?.focus();
    modalTrigger = null;
}

async function uploadFile(file) {
    if (DEMO_MODE || state.uploading) return;
    const extension = file.name.slice(file.name.lastIndexOf('.')).toLowerCase();
    if (!CONFIG.ALLOWED_EXTENSIONS.includes(extension)) {
        showUploadError(file.name, 'Choose a PDF, DOCX, or TXT file.');
        return;
    }
    if (file.size > CONFIG.MAX_FILE_SIZE) {
        showUploadError(file.name, 'Files must be 50 MB or smaller.');
        return;
    }

    state.uploading = true;
    elements.uploadZone.hidden = true;
    elements.uploadResult.hidden = true;
    elements.uploadProgress.hidden = false;
    elements.progressText.textContent = `Reading and indexing ${file.name}…`;
    showDocumentNotice('processing', elements.progressText.textContent);
    updateInput();
    syncSuggestedQuestions();
    if (elements.uploadModal.classList.contains('active')) elements.modalClose.focus();

    const formData = new FormData();
    formData.append('file', file);

    try {
        const data = await request('/upload/', {
            method: 'POST',
            body: formData,
            signal: AbortSignal.timeout(CONFIG.UPLOAD_TIMEOUT)
        });
        const savedDocument = data.document;
        const notices = {
            indexed: ' was uploaded and is ready to study.',
            updated: ' was updated. The new version is ready to study.',
            unchanged: ' is already up to date and ready to study.'
        };
        if (!isDocument(savedDocument) || !Object.hasOwn(notices, data.status)) {
            loadDocumentLibrary();
            throw new Error('The server could not confirm the indexed document. Check the library and try again.');
        }

        const refreshLibrary = state.libraryStatus !== 'ready';
        state.uploadedFiles.delete(savedDocument.filename);
        state.uploadedFiles = new Map([[savedDocument.filename, savedDocument], ...state.uploadedFiles]);
        state.activeFilename = savedDocument.filename;
        state.libraryStatus = 'ready';
        state.libraryRevision += 1;
        renderLibrary();
        renderActiveDocument();
        showDocumentNotice('success', savedDocument.filename + notices[data.status]);
        if (refreshLibrary) loadDocumentLibrary();

        if (elements.uploadModal.classList.contains('active')) {
            closeUploadModal();
            if (elements.sidebar.classList.contains('active')) setSidebar(false);
            elements.documentName.focus();
        }
    } catch (error) {
        showUploadError(file.name, explainRequestError(error));
    } finally {
        state.uploading = false;
        elements.uploadProgress.hidden = true;
        elements.uploadZone.hidden = false;
        updateInput();
        syncSuggestedQuestions();
    }
}

function showUploadError(filename, explanation) {
    const message = `Upload failed for ${filename}. ${explanation}`;
    showUploadResult('error', message);
    showDocumentNotice('error', message);
}

function showDocumentNotice(type, message) {
    elements.documentNotice.className = `document-notice ${type}`;
    elements.documentNotice.hidden = false;
    elements.documentNotice.textContent = message;
}

function showUploadResult(type, message) {
    elements.uploadResult.className = `upload-result ${type}`;
    elements.uploadResult.textContent = message;
    elements.uploadResult.hidden = false;
}

function renderLibrary() {
    const files = document.createDocumentFragment();
    for (const file of state.uploadedFiles.values()) {
        const extension = file.filename.split('.').pop().toUpperCase();
        const icon = makeElement('span', 'file-icon', extension);
        icon.setAttribute('aria-hidden', 'true');
        const name = makeElement('span', 'file-name', file.filename);
        const metadata = DEMO_MODE ? 'Sample notes' : `Ready · ${formatChunkCount(file.chunks)}`;
        const info = makeElement('span', 'file-info');
        info.append(name, makeElement('span', 'file-meta', metadata));
        const row = makeElement('button', 'file-item');
        row.type = 'button';
        row.dataset.filename = file.filename;
        row.title = file.filename;
        row.setAttribute('aria-current', String(file.filename === state.activeFilename));
        row.append(icon, info);
        files.append(row);
    }
    if (state.libraryStatus === 'error') {
        const panel = makeElement('div', 'library-message');
        const message = makeElement('p', 'empty-state', state.libraryError);
        message.setAttribute('role', 'status');
        const retry = makeElement('button', 'button button-outline', 'Retry library');
        retry.type = 'button';
        retry.dataset.action = 'retry-library';
        panel.append(message, retry);
        files.prepend(panel);
    } else if (!files.childElementCount) {
        const text = state.libraryStatus === 'loading' ? 'Loading the document library…' : 'No documents yet';
        const message = makeElement('p', 'empty-state', text);
        message.setAttribute('role', 'status');
        files.append(message);
    }
    elements.uploadedFiles.replaceChildren(files);
}

function selectDocument(filename) {
    if (!state.uploadedFiles.has(filename)) return;
    state.activeFilename = filename;
    for (const row of elements.uploadedFiles.querySelectorAll('[data-filename]')) {
        row.setAttribute('aria-current', String(row.dataset.filename === filename));
    }
    renderActiveDocument(true);
    if (MOBILE_LAYOUT.matches) {
        setSidebar(false);
        elements.documentName.focus();
    }
}

function renderActiveDocument(expand = !DEMO_MODE) {
    const file = state.uploadedFiles.get(state.activeFilename);
    elements.activeDocument.hidden = !file;
    elements.questionInput.placeholder = file ? 'Ask about this document…' : 'Ask about your documents…';
    elements.questionInput.setAttribute('aria-describedby', file ? 'documentName' : '');
    syncSuggestedQuestions();
    if (!file) return;
    const updated = documentTimestamp(file);
    const metadata = [formatChunkCount(file.chunks)];
    if (file.size != null) metadata.push(formatFileSize(file.size));
    if (updated) metadata.push(`Updated ${documentTime.format(updated)}`);
    elements.documentName.textContent = file.filename;
    elements.documentMetadata.textContent = metadata.join(' · ');
    elements.documentBadge.textContent = DEMO_MODE ? 'Sample' : 'Ready';
    elements.documentExcerpt.textContent = file.preview || 'A text preview is unavailable for this document.';
    elements.documentPreview.open = expand;
}

function isDocument(file) {
    return typeof file?.filename === 'string' && file.filename.length > 0 && Number.isInteger(file.chunks);
}

function documentTimestamp(file) {
    return Date.parse(file.updated_at) || 0;
}

function formatChunkCount(count) {
    return count === 1 ? '1 section' : `${count} sections`;
}

function formatFileSize(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 ** 2) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / 1024 ** 2).toFixed(1)} MB`;
}

function fillPrompt(chip) {
    elements.questionInput.value = chip.dataset.prompt || chip.textContent.trim();
    updateInput();
    elements.questionInput.focus();
}

function updateInput() {
    const value = elements.questionInput.value;
    elements.charCount.textContent = value.length;
    elements.sendButton.disabled = !value.trim() || Boolean(state.activeChat) || state.uploading;
    if (!CSS.supports('field-sizing', 'content') && !resizeFrame) {
        resizeFrame = requestAnimationFrame(() => {
            resizeFrame = null;
            elements.questionInput.style.height = 'auto';
            if (elements.questionInput.value) {
                elements.questionInput.style.height = `${elements.questionInput.scrollHeight}px`;
            }
        });
    }
}

function documentConversationKey(file) {
    return JSON.stringify([file.filename, file.updated_at ?? null]);
}

function recentDocumentHistory(file) {
    if (typeof file.updated_at !== 'string') return [];
    const recent = [];
    for (let index = state.chatHistory.length - 1; index >= 0 && recent.length < HISTORY_TURNS; index--) {
        const turn = state.chatHistory[index];
        if (turn.filename === file.filename && turn.updated_at === file.updated_at) {
            recent.push({
                question: turn.question.slice(0, CONFIG.MAX_MESSAGE_LENGTH),
                answer: turn.answer.slice(0, HISTORY_ANSWER_LENGTH)
            });
        }
    }
    return recent.reverse();
}

function syncSuggestedQuestions() {
    const file = state.uploadedFiles.get(state.activeFilename);
    const next = file ? state.suggestionsByDocument.get(documentConversationKey(file)) : null;
    if (visibleSuggestions && visibleSuggestions !== next) visibleSuggestions.hidden = true;
    visibleSuggestions = next;
    if (!next) return;
    next.hidden = false;
    for (const button of next.querySelectorAll('button')) {
        button.disabled = Boolean(state.activeChat || state.uploading);
    }
}

async function sendMessage(suggestedQuestion) {
    const question = (suggestedQuestion ?? elements.questionInput.value).trim();
    if (!question || state.activeChat) return;
    if (state.uploading) {
        showToast('Indexing your document', 'Wait for the ready confirmation before asking a question.', 'warning');
        return;
    }
    const file = state.uploadedFiles.get(state.activeFilename);
    if (!file) {
        if (state.libraryStatus !== 'ready') {
            const message = state.libraryStatus === 'loading'
                ? 'Wait for the document library to load.'
                : 'Retry loading the document library from the sidebar.';
            showToast('Document library', message, 'warning');
            return;
        }
        showToast('Add your study material', 'Upload a document so the tutor can answer from your notes.', 'warning');
        return;
    }

    const { filename, updated_at = null } = file;
    const controller = new AbortController();
    const status = 'Finding an answer in your notes…';
    const loading = createMessage('loading', status);
    state.activeChat = controller;
    if (!suggestedQuestion) elements.questionInput.value = '';
    showWelcome(false);
    updateInput();
    syncSuggestedQuestions();
    elements.chatMessages.append(createMessage('user', question), loading);
    chatAnnouncement.textContent = status;
    scheduleScroll(true);

    try {
        const data = DEMO_MODE ? demoReply(question) : await request('/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                question,
                filename,
                history: recentDocumentHistory(file),
                use_ai: !elements.aiReplyOption.hidden && elements.useAiReplies.checked
            }),
            signal: AbortSignal.any([controller.signal, AbortSignal.timeout(CONFIG.CHAT_TIMEOUT)])
        });
        if (state.activeChat !== controller) return;
        if (typeof data.answer !== 'string') throw new Error('The tutor server returned an invalid answer.');
        const time = new Date();
        const turn = {
            question,
            answer: data.answer,
            filename,
            updated_at,
            suggestions: validSuggestions(data.suggestions),
            mode: data.mode,
            timestamp: time.toISOString()
        };
        loading.replaceWith(createMessage('assistant', turn.answer, time, { turn }));
        chatAnnouncement.textContent = data.answer;
        state.chatHistory.push(turn);
        if (data.ai_unavailable === true) {
            showToast('OpenAI replies unavailable', 'The local tutor answered from your notes.', 'warning');
        }
        queueSave();
    } catch (error) {
        if (state.activeChat !== controller) return;
        const explanation = explainRequestError(error);
        loading.replaceWith(createMessage('assistant', explanation, new Date(), { modifier: 'error' }));
        chatAnnouncement.textContent = explanation;
        if (!elements.questionInput.value) elements.questionInput.value = question;
    } finally {
        if (state.activeChat === controller) {
            state.activeChat = null;
            updateInput();
            syncSuggestedQuestions();
            scheduleScroll(followsChat);
        }
    }
}

function explainRequestError(error) {
    if (error.name === 'TimeoutError') return 'The tutor server took too long. Please try again.';
    if (error instanceof SyntaxError) return 'The tutor server returned an invalid response.';
    if (error instanceof TypeError) {
        setConnectionStatus(false);
        return 'Could not reach the tutor server. Check that it is running and try again.';
    }
    return error.message;
}

function validSuggestions(value) {
    if (!Array.isArray(value)) return [];
    const questions = value.filter(question => typeof question === 'string')
        .map(question => question.trim())
        .filter(question => question && question.length <= CONFIG.MAX_MESSAGE_LENGTH);
    return [...new Set(questions)].slice(0, 3);
}

function createSuggestedQuestions(value) {
    const questions = validSuggestions(value);
    if (!questions.length) return null;
    const section = makeElement('div', 'follow-up-suggestions');
    section.hidden = true;
    section.setAttribute('role', 'group');
    section.setAttribute('aria-label', 'Suggested follow-up questions');
    const list = makeElement('div', 'follow-up-list');
    for (const question of questions) {
        const button = makeElement('button', 'follow-up-question');
        button.type = 'button';
        button.dataset.prompt = question;
        button.append(makeElement('span', 'follow-up-text', question), makeIcon('followUp'));
        list.append(button);
    }
    section.append(makeElement('div', 'follow-up-title', 'Suggested questions'), list);
    return section;
}

function renderAnswer(body, content) {
    let block;
    let kind;
    for (const line of content.split(/\r?\n/)) {
        if (/^\s*```/.test(line)) {
            if (kind === 'code') {
                kind = null;
            } else {
                block = makeElement('code', 'answer-code');
                const pre = makeElement('pre', 'answer-block');
                pre.append(block);
                body.append(pre);
                kind = 'code';
            }
            continue;
        }
        if (kind === 'code') {
            block.append(line + '\n');
            continue;
        }
        if (!line.trim()) {
            kind = null;
            continue;
        }
        const item = /^\s*(?:[-*•]|(\d{1,3})[.)])\s+(.+)$/.exec(line);
        const heading = /^#{1,6}\s+(.+)$/.exec(line);
        const quote = /^>\s?(.*)$/.exec(line);
        const tag = heading ? 'h3' : item ? (item[1] ? 'ol' : 'ul') : quote ? 'blockquote' : 'p';
        if (kind !== tag || heading) {
            block = makeElement(tag, 'answer-block');
            if (tag === 'ol') block.start = Number(item[1]);
            body.append(block);
            kind = tag;
        }
        if (item) {
            const entry = document.createElement('li');
            appendAnswerText(entry, item[2]);
            block.append(entry);
        } else {
            if (block.childNodes.length) block.append('\n');
            appendAnswerText(block, heading?.[1] ?? quote?.[1] ?? line);
        }
    }
}

function appendAnswerText(container, line) {
    for (const part of line.split(/(\*\*[^*]+\*\*|`[^`]+`)/g)) {
        if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
            container.append(makeElement('strong', 'answer-emphasis', part.slice(2, -2)));
        } else if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
            container.append(makeElement('code', 'answer-inline-code', part.slice(1, -1)));
        } else {
            container.append(part);
        }
    }
}

function createMessage(role, content, time = new Date(), { modifier = '', turn } = {}) {
    const isUser = role === 'user';
    const message = makeElement('div', `message ${role}`);
    if (modifier) message.classList.add(modifier);
    const avatar = makeElement('div', 'message-avatar');
    avatar.append(makeIcon(isUser ? 'user' : 'assistant'));
    const wrapper = makeElement('div', 'message-content-wrapper');
    const header = makeElement('div', 'message-header');
    const label = isUser ? 'You' : role === 'loading' ? 'AI Tutor' : DEMO_MODE ? 'Sample answer' : 'AI Tutor';
    header.append(
        makeElement('span', 'message-author', label),
        makeElement('time', 'message-time', messageTime.format(time))
    );
    if (turn?.mode === 'ai' || turn?.mode === 'local') {
        header.append(makeElement('span', 'message-mode', turn.mode === 'ai' ? 'OpenAI' : 'Local tutor'));
    }
    const body = makeElement('div', 'message-content');
    if (role === 'assistant' && modifier !== 'error') {
        body.classList.add('formatted-answer');
        renderAnswer(body, content);
    } else {
        body.textContent = content;
    }
    if (role === 'loading') {
        const dots = makeElement('span', 'loading-dots');
        dots.setAttribute('aria-hidden', 'true');
        dots.append(document.createElement('span'), document.createElement('span'), document.createElement('span'));
        body.append(dots);
    }
    wrapper.append(header, body);
    if (role === 'assistant' && modifier !== 'error') {
        const actions = makeElement('div', 'message-actions');
        const copy = makeElement('button', 'message-action');
        copy.type = 'button';
        copy.append(makeIcon('copy'), 'Copy');
        copy.addEventListener('click', () => copyMessage(content));
        actions.append(copy);
        wrapper.append(actions);
        if (typeof turn?.filename === 'string') {
            const suggestions = createSuggestedQuestions(turn.suggestions);
            state.suggestionsByDocument.set(documentConversationKey(turn), suggestions);
            if (suggestions) wrapper.append(suggestions);
        }
    }
    message.append(avatar, wrapper);
    return message;
}

async function copyMessage(content) {
    try {
        await navigator.clipboard.writeText(content);
        showToast('Copied', 'Answer copied to your clipboard.');
    } catch {
        showToast('Copy unavailable', 'Select the answer text to copy it manually.', 'warning');
    }
}

function clearChat() {
    resetChat('Clear this conversation?');
}

function startNewChat() {
    if (resetChat('Start a new conversation and clear this one?')) {
        setSidebar(false);
        elements.questionInput.focus();
    }
}

function resetChat(prompt) {
    if (!elements.welcomeScreen.hidden) return true;
    if (!confirm(prompt)) return false;
    state.activeChat?.abort();
    state.activeChat = null;
    state.chatHistory = [];
    state.suggestionsByDocument.clear();
    visibleSuggestions = null;
    chatAnnouncement.textContent = '';
    elements.chatMessages.querySelectorAll('.message').forEach(message => message.remove());
    showWelcome(true);
    updateInput();
    scheduleScroll(true);
    queueSave();
    return true;
}

function showWelcome(show) {
    elements.welcomeScreen.hidden = !show;
    elements.clearChatButton.disabled = show;
}

function scheduleScroll(toEnd = false) {
    scrollToEnd ||= toEnd;
    if (scrollFrame) return;
    scrollFrame = requestAnimationFrame(() => {
        const container = elements.chatMessages;
        const bottom = container.scrollHeight;
        if (scrollToEnd) {
            container.scrollTo({ top: bottom, behavior: 'instant' });
            scrollToEnd = false;
        }
        followsChat = bottom - container.scrollTop - container.clientHeight < CONFIG.AUTO_SCROLL_THRESHOLD;
        elements.scrollToBottom.hidden = followsChat || !elements.welcomeScreen.hidden;
        scrollFrame = null;
    });
}

function showToast(title, message, type = 'success') {
    const toast = makeElement('div', `toast ${type}`);
    const marks = { success: '✓', error: '×', warning: '!' };
    const icon = makeElement('span', 'toast-icon', marks[type]);
    icon.setAttribute('aria-hidden', 'true');
    const content = makeElement('div', 'toast-content');
    content.append(makeElement('div', 'toast-title', title), makeElement('div', 'toast-message', message));
    toast.append(icon, content);
    elements.toastContainer.append(toast);
    setTimeout(() => toast.remove(), CONFIG.TOAST_DURATION);
}

function makeElement(tag, className, text = '') {
    const element = document.createElement(tag);
    element.className = className;
    if (text) element.textContent = text;
    return element;
}

function makeIcon(name) {
    const namespace = 'http://www.w3.org/2000/svg';
    const icon = document.createElementNS(namespace, 'svg');
    icon.setAttribute('viewBox', '0 0 24 24');
    icon.setAttribute('width', '18');
    icon.setAttribute('height', '18');
    icon.setAttribute('fill', 'none');
    icon.setAttribute('stroke', 'currentColor');
    icon.setAttribute('stroke-width', '1.7');
    icon.setAttribute('stroke-linecap', 'round');
    icon.setAttribute('stroke-linejoin', 'round');
    icon.setAttribute('aria-hidden', 'true');
    const path = document.createElementNS(namespace, 'path');
    path.setAttribute('d', icons[name]);
    icon.append(path);
    return icon;
}

function demoReply(question) {
    if (/quiz|test|practice/i.test(question)) {
        return {
            answer: '### A quick check\n\n1. What three inputs does a plant use for photosynthesis?\n2. What role does chlorophyll play?\n3. What two products does photosynthesis produce?\n\n**Check your answers:** light, water, and carbon dioxide; chlorophyll absorbs light; glucose and oxygen.',
            suggestions: [
                'How does chlorophyll help plants use sunlight?',
                'Why does the plant make glucose?',
                'Why do plants release oxygen during photosynthesis?'
            ]
        };
    }
    if (/chlorophyll|captur(?:e|es|ed|ing) light/i.test(question)) {
        return {
            answer: '**Chlorophyll captures light.** The plant uses that energy to turn water and carbon dioxide into glucose. Think of chlorophyll as the part of the leaf that collects the energy needed to run the process.',
            suggestions: [
                'Why does the plant make glucose?',
                'What other product does photosynthesis release?',
                'Can you quiz me on how photosynthesis works?'
            ]
        };
    }
    if (/glucose|oxygen|other product/i.test(question)) {
        return {
            answer: 'Photosynthesis produces **glucose** and **oxygen**. Glucose is the sugar that stores energy for the plant to use later. Oxygen is released during the process.',
            suggestions: [
                'How does chlorophyll help plants use sunlight?',
                'What are the inputs to photosynthesis?',
                'Can you quiz me on the inputs and outputs?'
            ]
        };
    }
    return {
        answer: '**Photosynthesis lets plants store energy from sunlight.** Chlorophyll captures the light that powers the reaction.\n\n- **Inputs:** light, water, and carbon dioxide.\n- **Outputs:** glucose, which stores energy, and oxygen, which is released.\n\n### Study tip\nTry describing the process in one sentence using those five terms.',
        suggestions: [
            'How does chlorophyll help plants use sunlight?',
            'Why does the plant make glucose?',
            'Can you quiz me on the inputs and outputs?'
        ]
    };
}
