# 📚 AI Personal Tutor (RAG with Gemini & ChromaDB)

An end-to-end **Retrieval-Augmented Generation (RAG)** application that enables users to upload documents and ask natural language questions. The system retrieves the most relevant document chunks using semantic search and generates context-aware answers using **Google Gemini**.
** LIVE DEMO COMING SOON **
---

## ✨ Features

- 📄 Upload PDF, DOCX, and TXT documents
- 🔍 Automatic text extraction
- ✂️ Recursive document chunking
- 🧠 Semantic embeddings using Gemini Embeddings
- 🗂️ Vector storage with ChromaDB
- 💬 Context-aware question answering using Gemini 2.5 Flash
- ⚡ RESTful API built with FastAPI
- 🏗️ Modular service-based architecture

---

## 🏗️ System Architecture

```text
              Upload Document
                     │
                     ▼
            Document Extraction
                     │
                     ▼
          Recursive Chunking
                     │
                     ▼
         Gemini Embedding Model
                     │
                     ▼
          ChromaDB Vector Store
                     │
─────────────────────────────────────────────
                     │
             User Question
                     │
                     ▼
        Generate Query Embedding
                     │
                     ▼
      Semantic Similarity Search
                     │
                     ▼
         Retrieve Relevant Chunks
                     │
                     ▼
          Gemini 2.5 Flash LLM
                     │
                     ▼
           Context-Aware Answer
```

---

## 🛠️ Tech Stack

| Category | Technologies |
|----------|--------------|
| Backend | FastAPI |
| LLM | Gemini 2.5 Flash |
| Embeddings | Gemini Embeddings |
| Vector Database | ChromaDB |
| Text Processing | LangChain |
| Document Parsing | pypdf, python-docx |
| Language | Python |

---

## 📂 Project Structure

```text
backend/
│
├── app/
│   ├── api/
│   │   ├── upload.py
│   │   └── chat.py
│   │
│   ├── core/
│   │   └── config.py
│   │
│   ├── services/
│   │   ├── document_service.py
│   │   ├── chunking_service.py
│   │   ├── embedding_service.py
│   │   ├── vector_store_service.py
│   │   └── llm_service.py
│   │
│   └── main.py
│
├── uploads/
├── chroma_db/
├── requirements.txt
└── .env
```

---

## 🚀 Installation

Clone the repository

```bash
git clone https://github.com/yourusername/AI-Personal-Tutor.git

cd AI-Personal-Tutor/backend
```

Create a virtual environment

```bash
python -m venv .venv
```

Activate it

Windows

```bash
.venv\Scripts\activate
```

Linux / macOS

```bash
source .venv/bin/activate
```

Install dependencies

```bash
pip install -r requirements.txt
```

---

## 🔑 Environment Variables

Create a `.env` file inside the project directory.

```env
GEMINI_API_KEY=YOUR_GEMINI_API_KEY
```

---

## ▶️ Run the Application

```bash
uvicorn app.main:app --reload
```

Open Swagger UI

```
http://127.0.0.1:8000/docs
```

---

## 📡 API Endpoints

### Upload Document

```
POST /upload
```

Supported file types:

- PDF
- DOCX
- TXT

---

### Ask Questions

```
POST /chat
```

Example request

```json
{
    "question": "What projects are mentioned?"
}
```

Example response

```json
{
    "question": "What projects are mentioned?",
    "answer": "..."
}
```

---

## 📸 Screenshots

### Upload API

*(Add screenshot here)*

---

### Chat API

*(Add screenshot here)*

---

## 🚀 Future Improvements

- Source citation
- Multiple document support
- Conversation memory
- Authentication
- React frontend
- Hybrid Search (Vector + BM25)
- Reranking
- Docker & Kubernetes deployment
- CI/CD Pipeline

---

## 👨‍💻 Author

**Anik Pal**

- LinkedIn: https://linkedin.com/in/anik-pal-185497185
- GitHub: https://github.com/AnikPal-code

---

## ⭐ If you found this project useful, consider giving it a star!
