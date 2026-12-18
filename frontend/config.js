const CONFIG = {
    API_BASE_URL: 'http://127.0.0.1:8000',
    MAX_FILE_SIZE: 50 * 1024 * 1024,
    ALLOWED_EXTENSIONS: ['.pdf', '.docx', '.txt'],
    MAX_MESSAGE_LENGTH: 2000,
    AUTO_SCROLL_THRESHOLD: 100,
    TOAST_DURATION: 5000,
    CHAT_TIMEOUT: 195000,
    UPLOAD_TIMEOUT: 300000
};

if (typeof module !== 'undefined' && module.exports) {
    module.exports = CONFIG;
}
