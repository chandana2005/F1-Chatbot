# 🏎️ F1 Chatbot – AI-Powered Formula 1 Assistant

An intelligent Formula 1 chatbot that combines Generative AI, real-world F1 data APIs, and web search to answer questions about Formula 1 races, drivers, constructors, championships, and the latest racing updates.

Built using Python, FastAPI, Google Gemini, and multiple Formula 1 data sources.

---

## 🚀 Overview

F1 Chatbot is an AI-powered assistant designed to make Formula 1 information more accessible through natural language conversations.

Instead of manually searching through multiple websites, users can ask questions in everyday language and receive contextual answers using AI and structured Formula 1 data.

The system integrates multiple data sources with a Generative AI model to provide informative and relevant responses.

## ✨ Features

- **AI-Powered Conversations:** Uses Google Gemini to understand and respond to natural language questions.
- **Historical F1 Data:** Retrieves race results, driver information, constructor standings, and championship data.
- **Race Information:** Accesses Formula 1 schedules, race details, and historical statistics.
- **Recent F1 Updates:** Uses web search to retrieve relevant Formula 1 news and current information.
- **Session Data:** Integrates OpenF1 data to retrieve recorded session information and position records.
- **FastAPI Backend:** Provides REST API endpoints for chatbot interactions.
- **Interactive Interface:** Custom-built frontend with a Formula 1-inspired dark theme.

## 🛠️ Tech Stack

| Category | Technologies |
|---|---|
| Programming Language | Python |
| Backend | FastAPI |
| Frontend | HTML, CSS, JavaScript |
| Generative AI | Google Gemini |
| F1 Historical Data | Jolpica API |
| Live/Session Data | OpenF1 API |
| Web Search | Tavily |
| Server | Uvicorn |
| Testing | Pytest |
| Version Control | Git & GitHub |

## 🏗️ System Architecture

```text
             USER
               |
               v
       FRONTEND INTERFACE
        HTML / CSS / JS
               |
               v
          FASTAPI BACKEND
               |
               v
        CHAT PROCESSING
               |
       +-------+--------+
       |                |
       v                v
   DATA SERVICES    GEMINI AI
       |                |
   +---+------+         |
   |   |      |         |
   v   v      v         |
Jolpica OpenF1 Tavily   |
   |   |      |         |
   +---+------+---------+
               |
               v
        GENERATED RESPONSE
               |
               v
          USER INTERFACE
```

## 📂 Project Structure

```text
F1-Chatbot/
│
├── backend/
│   ├── app/
│   │   ├── models/
│   │   ├── services/
│   │   │   ├── gemini_service.py
│   │   │   ├── jolpica_service.py
│   │   │   ├── openf1_service.py
│   │   │   └── tavily_service.py
│   │   ├── tools/
│   │   │   └── f1_data.py
│   │   ├── config.py
│   │   └── main.py
│   │
│   ├── tests/
│   ├── test_gemini.py
│   └── test_google_search.py
│
├── frontend/
│   ├── css/
│   │   └── style.css
│   ├── js/
│   │   └── script.js
│   └── index.html
│
├── .env.example
├── .gitignore
├── requirements.txt
├── check_2026_results.py
└── check_next_race.py
```

## 🖥️ Application Screenshots

### AI Conversation
![Chatbot Response](screenshots/Screenshot%202026-12-16%20154456.png)

### API Documentation
![FastAPI Documentation](screenshots/Screenshot%202026-12-16%20153925.png)

## ⚙️ Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/chandana2005/F1-Chatbot.git
```

### 2. Navigate to the project directory

```bash
cd F1-Chatbot
```

### 3. Create a virtual environment

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.venv\Scripts\activate
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure environment variables

Create your `.env` file using the example:

```powershell
Copy-Item .env.example .env
```

Add your API credentials to `.env` according to the variables defined in `.env.example`.

Required service credentials include:

- Google Gemini API key
- Tavily API key

Never commit your actual `.env` file or expose API credentials publicly.

### 6. Start the backend server

```bash
python -m uvicorn backend.app.main:app --reload
```

The backend will be available at:

`http://127.0.0.1:8000`

### 7. Access API documentation

Open:

`http://127.0.0.1:8000/docs`

FastAPI provides interactive API documentation for testing available endpoints.

### 8. Launch the frontend

Open `frontend/index.html` in your browser while the backend is running.

## 🔌 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Checks backend health |
| POST | `/api/chat` | Processes chatbot messages |

## 🌐 Data Sources

| Source | Purpose |
|---|---|
| Jolpica API | Historical Formula 1 data, race results, and standings |
| OpenF1 API | Session information, telemetry-related data, and recorded positions |
| Tavily | Relevant web search results and current F1 information |
| Google Gemini | Natural language understanding and AI-generated responses |

**Note:** Session records retrieved from OpenF1 should be understood according to their recorded timestamps; they are not necessarily live race data.

## 🧪 Testing

Run the project tests using:

```bash
python -m pytest backend/tests -v
```

## 🔒 Security

- API credentials are stored in environment variables.
- `.env` is excluded from version control.
- `.env.example` provides a template for configuration.
- Virtual environments and unnecessary generated files are excluded using `.gitignore`.

## 🎯 Project Objectives

- Build a domain-specific AI chatbot using Generative AI.
- Integrate multiple external APIs into a unified application.
- Combine structured data retrieval with natural language processing.
- Develop an interactive full-stack AI application.
- Explore practical applications of LLMs and API-based data integration.
