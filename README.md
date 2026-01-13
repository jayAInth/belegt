# Multi-Agent Workflow Automator

**Professional Marketing Research & Content Generation for German B2B Companies**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![React](https://img.shields.io/badge/frontend-React-61DAFB)](https://react.dev/)
[![Docker](https://img.shields.io/badge/deployment-Docker-2496ED)](https://www.docker.com/)

This system automates the end-to-end process of market research and content creation, specifically tailored for the German B2B market. It orchestrates a team of specialized AI agents to produce high-quality, 15-20 page PDF reports on complex topics (e.g., "Competitive Analysis of German EV Charging Providers").

---

## 🚀 Key Features

- **Multi-Agent Orchestration**: Utilizes CrewAI and LangGraph to coordinate specialized agents (Researcher, Analyst, Writer, Editor).
- **GDPR Compliance**: Designed for on-premise deployment. Supports local LLMs (Ollama) and local data processing (PostgreSQL, Redis).
- **German Market Specialization**: Built-in support for German NLP (spaCy, LanguageTool) to ensure native-level language quality.
- **Master-Clone Architecture**: A Coordinator agent manages the workflow, delegating tasks and enforcing quality gates.
- **Iterative Refinement**: Automated feedback loops ensure high accuracy and depth (2-4 refinement cycles).
- **Modern Tech Stack**: Fast async backend (FastAPI) paired with a responsive modern UI (React + Vite).

## 🏗️ Architecture

The system follows a hierarchical agent workflow:

1.  **Coordinator Agent**: Receives the user request, breaks it down into tasks, and assigns them.
2.  **Researcher Agent**: Gathers data using Google Custom Search and DuckDuckGo, verifying sources.
3.  **Analyst Agent**: Synthesizes data, identifies trends, and performs statistical analysis.
4.  **Writer Agent**: Drafts the content in professional German business tone, managing citations.
5.  **Editor Agent**: Reviews for grammar, style, and fact-checking.

## 🛠️ Tech Stack

### Backend
- **Framework**: FastAPI (Python 3.11+)
- **Orchestration**: CrewAI, LangGraph
- **Database**: PostgreSQL (Data), Redis (Cache & Queue)
- **Task Queue**: Celery
- **LLM Integration**: Support for Groq, DeepSeek, Google Gemini, OpenAI, and Local (Ollama)
- **NLP**: spaCy (`de_core_news_lg`), LanguageTool
- **PDF Generation**: ReportLab, WeasyPrint

### Frontend
- **Framework**: React 18
- **Build Tool**: Vite
- **Language**: TypeScript
- **Styling**: Tailwind CSS
- **State Management**: Zustand, React Query

### DevOps
- **Containerization**: Docker & Docker Compose
- **Orchestration**: Kubernetes manifests included (`deployment/kubernetes`)

## 📋 Prerequisites

- **Docker** & **Docker Compose** (Recommended)
- **Node.js 18+** (for local frontend dev)
- **Python 3.11+** (for local backend dev)
- **PostgreSQL** & **Redis** (for local backend dev)

## ⚡ Quick Start (Docker)

The easiest way to run the application is using Docker Compose.

1.  **Clone the repository**
    ```bash
    git clone <repository-url>
    cd multi-agent-workflow-automator
    ```

2.  **Configure Environment**
    Copy the example environment file:
    ```bash
    cp .env.example .env
    ```
    Edit `.env` and add your API keys (e.g., `GROQ_API_KEY`, `DEEPSEEK_API_KEY`).

3.  **Run with Docker Compose**
    ```bash
    docker-compose up -d --build
    ```

    - Backend API: `http://localhost:8000`
    - Frontend UI: `http://localhost:5173` (or port defined in docker-compose)
    - API Documentation: `http://localhost:8000/api/docs`

## 💻 Local Development Setup

### Backend

1.  Navigate to the backend directory:
    ```bash
    cd backend
    ```

2.  Create and activate a virtual environment:
    ```bash
    python -m venv venv
    # Windows
    .\venv\Scripts\activate
    # Linux/Mac
    source venv/bin/activate
    ```

3.  Install dependencies:
    ```bash
    pip install -r requirements.txt
    ```

4.  Run the API server:
    ```bash
    uvicorn api.main:app --reload
    ```

### Frontend

1.  Navigate to the frontend directory:
    ```bash
    cd frontend
    ```

2.  Install dependencies:
    ```bash
    npm install
    ```

3.  Start the development server:
    ```bash
    npm run dev
    ```

## ⚙️ Configuration

The application is configured via the `.env` file. See `.env.example` for all available options.

**Key Variables:**

| Variable | Description | Default |
| :--- | :--- | :--- |
| `LLM_PROVIDER` | AI Provider (`groq`, `deepseek`, `gemini`, `openai`, `local`) | `groq` |
| `DATABASE_URL` | PostgreSQL connection string | `postgresql+asyncpg://...` |
| `REDIS_URL` | Redis connection info | `redis://localhost:6379/0` |
| `GDPR_MODE` | Enable strict local processing | `true` |
| `LANGUAGETOOL_URL` | URL for grammar checking service | `http://localhost:8081` |

## 🧪 Testing

Run backend tests using pytest:

```bash
cd backend
pytest tests/ -v
```

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
