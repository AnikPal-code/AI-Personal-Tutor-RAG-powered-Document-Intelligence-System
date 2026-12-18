# AI Personal Tutor

Upload PDF, DOCX, and TXT files to discuss your notes, get a short summary, or practice with a quiz. The local tutor builds replies from relevant passages and suggests follow-up questions you can click. Local replies work without Ollama, API keys, or model downloads.

## Start the tutor

Open `frontend/demo.html` in a browser for a preview with sample notes.

For the full tutor, use Python 3.10 or newer with SQLite FTS5 support. The standard Windows Python installer includes FTS5. Run these commands from the project folder in PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Double-click `start_all.bat`, keep the two server windows open, and [open the tutor](http://127.0.0.1:3000/).

### macOS or Linux

Install the dependencies and start the backend in one terminal.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cd backend
../.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

From the project folder in a second terminal, start the frontend.

```sh
cd frontend
../.venv/bin/python -m http.server 3000 --bind 127.0.0.1
```

Then [open the tutor](http://127.0.0.1:3000/).

## Check an upload

1. Choose **Upload document** and select a PDF, DOCX, or TXT file up to 50 MB. PDFs need selectable text.
2. Wait for the named confirmation and the **Ready** status on the active document card. Check the text preview to confirm you uploaded the intended version.
3. Select a different document from the sidebar to ask questions about it. Uploading a changed file with the same name replaces its indexed version. Uploading the same content again leaves the existing version ready.

Chat history stays in the browser. The server keeps the document library in a local SQLite database and reads in prior uploads and compatible Chroma records on first use. Original uploads remain in the uploads directory.

## Conversation and AI replies

Follow-up questions build on recent turns about the active version of the document. Changing documents or uploading a new version starts a fresh context for the next question.

When an OpenAI API key is configured, the workspace offers **Use OpenAI replies** for generative explanations and guidance. It starts off. Turning it on sends the current question, relevant excerpts, and recent turns about that document to OpenAI. If the API is unavailable, the tutor uses local replies.

To configure the optional mode, set `OPENAI_API_KEY` in the project's `.env` and restart the backend. You can also set `OPENAI_MODEL`. The default is `gpt-6-luna`.

## Local settings

Set these paths in the project's `.env` if you need custom locations. The Windows and manual launch commands resolve the defaults inside `backend`.

```dotenv
UPLOAD_DIR=uploads
LIBRARY_DB_PATH=library.sqlite3
CHROMA_DB_PATH=chroma_db
```

The frontend uses the API URL in `frontend/config.js`. The API reference is available at [127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) while the backend is running.
