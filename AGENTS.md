# AGENTS.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**penguin-mate** (小Q) is a QQ-style AI chatbot demo simulating a competition group chat assistant. The full technical spec lives in `memory-bank/design.md` (Chinese). This codebase has not been implemented yet — all architecture below comes from that design doc.

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Vue3 + Vite + Tailwind CSS |
| Backend | Python + FastAPI |
| Vector DB | ChromaDB (local persistent) |
| Runtime state | Python in-memory dict (cleared on restart) |
| LLM | Zhipu GLM-4.7 (`zhipuai` SDK) |
| Embeddings | Alibaba text-embedding-v4 (`dashscope` SDK) |
| Doc parsing | pandas + openpyxl |

---

## Project Structure (target)

```
xiaoq-demo/
├── frontend/src/
│   ├── components/         # UserSwitcher, SessionList, ChatWindow, MessageBubble, InputBar
│   ├── stores/chat.js      # Pinia state
│   └── api/index.js        # API request wrapper
├── backend/
│   ├── main.py             # Entry point + startup init
│   ├── routers/            # chat.py, pending.py
│   ├── services/           # pipeline.py, intent.py, rag_engine.py, embedding.py, llm.py, document_parser.py, notifier.py
│   ├── state/memory.py     # Runtime in-memory state
│   └── data/
│       ├── chroma/         # ChromaDB persistent storage
│       └── preset/contest_info.csv
```

---

## Development Commands

### Backend
```bash
cd backend
pip install -r requirements.txt
cp .env.example .env  # fill in API keys
uvicorn main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev        # starts on :5173
npm run build
```

---

## Environment Variables (`backend/.env`)

```
ZHIPU_API_KEY=...
ZHIPU_MODEL=glm-4.7
DASHSCOPE_API_KEY=...
EMBEDDING_MODEL=text-embedding-v4
BACKEND_PORT=8000
CORS_ORIGINS=http://localhost:5173
```

Frontend: set `VITE_API_BASE_URL` in `.env.local` to point at the backend.

---

## Core API Endpoints

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/init` | Load preset messages and empty state |
| POST | `/api/chat/group` | User sends group message → pipeline runs |
| POST | `/api/chat/private/admin` | Admin DMs XiaoQ (supplement or answer pending) |
| GET | `/api/pending` | List unanswered questions |

See `memory-bank/design.md` §3 for full request/response shapes.

---

## Message Processing Pipeline

Group messages go through a two-stage filter before generating a reply:

1. **RAG pre-filter** — vectorize message, query ChromaDB, check top similarity score
   - Score < 0.4 → ignore (no reply)
   - Score ≥ 0.4 → proceed to intent classification
2. **GLM-4.7 intent classification** → A / B / C
   - **A** (directly relevant) → RAG answer generation
     - Confidence ≥ 0.75 → reply directly
     - Confidence 0.5–0.75 → reply with disclaimer
     - Confidence < 0.5 → treat as B
   - **B** (uncertain) → add to `pending_questions`, reply "notified organizer", DM admin
   - **C** (irrelevant) → ignore

Admin DMs are classified by GLM into:
- **SUPPLEMENT** — parse text/CSV/XLSX, vectorize, write to ChromaDB (source=`supplement`)
- **ANSWER** — link to pending question, update ChromaDB, notify user in group

---

## ChromaDB Knowledge Base

- Collection: `knowledge_base`
- CSV/XLSX rows are chunked as: `"col1: val1 | col2: val2 | ..."`
- Plain-text supplements are stored as a single chunk
- `metadata.source`: `preset` | `supplement`

On startup: if ChromaDB is empty, load and ingest `data/preset/contest_info.csv`.

---

## Frontend Layout

- **Overall container**: 390×800px (portrait mobile-style), centered on screen
- **Navigation**: two-screen flow — Session List → Chat View (single panel at a time)

### Screen 1: Session List
- Displays two conversation entries (in order):
  - 🏆 腾讯PCG AI大赛交流群
  - 🐧 小Q (private message)
- Each entry shows avatar, name, and latest message preview
- Tapping an entry navigates to the Chat View for that conversation
- Bottom bar: user switcher — two buttons [ 👤 参赛者 ] [ 👑 主办方 ]
  - Switching identity does NOT clear message history
  - Only changes the send identity and available permissions

### Screen 2: Chat View
- Top bar:
  - Back arrow (top-left) → returns to Session List
  - Conversation name (group name or "小Q")
  - Admin only, in group chat view: 📎 supplement info button (top-right)
- Message area: scrollable bubble list
- Bottom: text input bar + send button
  - Admin in 小Q DM view: additional file upload button (CSV/XLSX) beside input

### Permission Differences by Identity
| Feature | 参赛者 | 主办方 |
|---|---|---|
| Send messages in group | ✅ | ✅ |
| 📎 Supplement info button | ❌ | ✅ |
| 小Q DM — text input | ❌ | ✅ |
| 小Q DM — file upload | ❌ | ✅ |
| 小Q DM — receive messages | ✅ (read-only) | ✅ |
```


# 重要提示：
# 写任何代码前必须完整阅读 memory-bank/plan.md（包含完整数据库结构）
# 写任何代码前必须完整阅读 memory-bank/update.md
# 开始阶段之前，阅读memory-bank/progress.md了解当前进度
# 每完成一个重大功能或里程碑后，必须更新 memory-bank/progress.md
