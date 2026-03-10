# AI Analytics Copilot with RAG

An end-to-end **AI-powered analytics assistant** that allows users to ask questions in natural language, retrieve relevant schema/business context using **RAG**, generate safe SQL using an **LLM**, execute it on **PostgreSQL**, and return **tables, insights, and charts** through a **Streamlit frontend**.

This project demonstrates how to combine:

- FastAPI backend
- Streamlit frontend
- PostgreSQL database
- RAG (Retrieval Augmented Generation)
- Local LLM using Ollama
- ChromaDB vector database
- Sentence-transformers embeddings

---

# Features

- Natural Language → SQL query generation
- RAG-based schema retrieval
- Safe SQL execution
- PostgreSQL analytics queries
- Auto chart visualization
- Query explanation
- Streamlit dashboard UI
- Fully local AI stack

---

# Architecture

```
User Question
     │
     ▼
Streamlit Frontend
     │
     ▼
FastAPI Backend
     │
     ├── RAG Retriever (ChromaDB + sentence-transformers)
     │
     ├── LLM (Ollama)
     │
     └── PostgreSQL Database
           │
           ▼
        Query Results
```

---

# Project Structure

```
AI-Analytics-Copilot
│
├── api/
│   ├── rag/
│   │   ├── build_index.py
│   │   ├── retriever.py
│   │   └── docs/
│   │
│   ├── main.py
│   ├── db.py
│   ├── llm_ollama.py
│   ├── seed.py
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/
│   ├── app.py
│   └── requirements.txt
│
├── render.yaml
└── README.md
```

---

# Tech Stack

## Backend
- FastAPI
- Uvicorn
- SQLAlchemy
- psycopg2
- pandas
- python-dotenv

## Frontend
- Streamlit
- requests
- pandas

## RAG
- ChromaDB
- sentence-transformers

## LLM
- Ollama

Example models:

- qwen2.5:1.5b
- llama3.2
- phi3

## Database
- PostgreSQL

---

# Prerequisites

Install the following before running the project:

- Python **3.11 recommended**
- PostgreSQL
- Ollama
- Git

Python 3.11 is recommended because some ML libraries may fail on very new versions like Python 3.14.

---

# Local Setup

## Step 1 — Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/AI-Analytics-Copilot.git
cd AI-Analytics-Copilot
```

---

# Backend Setup

## Step 2 — Navigate to backend

```bash
cd api
```

---

## Step 3 — Create virtual environment

### Windows

```bash
py -3.11 -m venv venv
venv\Scripts\Activate
```

### Mac / Linux

```bash
python3.11 -m venv venv
source venv/bin/activate
```

---

## Step 4 — Upgrade pip tools

```bash
python -m pip install --upgrade pip setuptools wheel
```

---

## Step 5 — Install backend dependencies

```bash
pip install -r requirements.txt
```

---

# Environment Configuration

## Step 6 — Create `.env`

Copy `.env.example` to `.env`

### Windows

```bash
copy .env.example .env
```

### Mac/Linux

```bash
cp .env.example .env
```

Example `.env`

```
DATABASE_URL=postgresql://postgres:yourpassword@localhost:5432/copilot_db
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen2.5:1.5b
CHROMA_DIR=./chroma_db
ENV=development
```

Replace `yourpassword` with your PostgreSQL password.

---

# PostgreSQL Setup

## Step 7 — Create database

Create a database named:

```
copilot_db
```

Example using psql:

```sql
CREATE DATABASE copilot_db;
```

You can also create it using **pgAdmin**.

---

## Step 8 — Seed sample data

Run:

```bash
python seed.py
```

This will create tables and insert demo data.

---

# Ollama Setup

## Step 9 — Install Ollama

Download:

https://ollama.com/download

---

## Step 10 — Pull a model

Example:

```bash
ollama pull qwen2.5:1.5b
```

If your laptop is low on RAM use:

```bash
ollama pull llama3.2
```

or

```bash
ollama pull phi3
```

---

## Step 11 — Start Ollama

```bash
ollama serve
```

Keep this terminal running.

---

# Build RAG Index

## Step 12 — Create vector index

Run:

```bash
python rag/build_index.py
```

This will create the ChromaDB vector index using documents stored in:

```
api/rag/docs
```

---

# Run Backend

## Step 13 — Start FastAPI server

```bash
uvicorn main:app --reload
```

Backend runs at:

```
http://127.0.0.1:8000
```

Swagger docs:

```
http://127.0.0.1:8000/docs
```

---

# Frontend Setup

Open a **new terminal**

---

## Step 14 — Navigate to frontend

```bash
cd frontend
```

---

## Step 15 — Create frontend environment

### Windows

```bash
py -3.11 -m venv venv
venv\Scripts\Activate
```

### Mac/Linux

```bash
python3.11 -m venv venv
source venv/bin/activate
```

---

## Step 16 — Install frontend dependencies

```bash
pip install -r requirements.txt
```

If missing:

```bash
pip install streamlit pandas requests
```

---

# Configure Frontend API

Open:

```
frontend/app.py
```

Ensure backend URL is:

```python
API_URL = "http://127.0.0.1:8000/ask"
```

---

# Run Frontend

## Step 17 — Start Streamlit

```bash
streamlit run app.py
```

Open browser:

```
http://localhost:8501
```

---

# Full Local Run Order

Always run in this order:

### Terminal 1 — Ollama

```
ollama serve
```

### Terminal 2 — Backend

```
cd api
venv\Scripts\Activate
uvicorn main:app --reload
```

### Terminal 3 — Frontend

```
cd frontend
venv\Scripts\Activate
streamlit run app.py
```

---

# Example Questions

Try asking:

- Show total sales by month
- Top 5 products by revenue
- Customers with highest spending
- Revenue trend for last 6 months
- Order count by status

---

# API Endpoint

### Ask Question

```
POST /ask
```

Example request:

```json
{
  "question": "Show total sales by month"
}
```

Example response:

```json
{
  "question": "Show total sales by month",
  "sql": "SELECT ...",
  "rows": [],
  "explanation": "This query groups revenue by month."
}
```

---

# RAG Overview

RAG retrieves context from stored documents before SQL generation.

Examples of stored context:

- table descriptions
- column definitions
- business metrics
- example SQL
- relationships between tables

This improves accuracy and reduces hallucination.

---

# Query Safety

The system restricts SQL to safe operations.

Recommended rules:

- Allow only SELECT
- Reject DROP
- Reject DELETE
- Reject UPDATE
- Reject ALTER

This prevents database damage.

---

# Troubleshooting

## pandas install error

Run:

```bash
python -m pip install --upgrade pip setuptools wheel
pip install pandas
pip install -r requirements.txt
```

---

## Python version issue

Use Python **3.11**

Check versions:

```
py -0p
```

Create environment:

```
py -3.11 -m venv venv
```

---

## Ollama model not found

Run:

```
ollama list
ollama pull qwen2.5:1.5b
```

Or update `.env`

```
OLLAMA_MODEL=llama3.2
```

---

## Backend 500 error

Common causes:

- Ollama not running
- Model not installed
- Database not connected
- RAG index not built

---

# Deployment Overview

Recommended deployment stack:

Frontend → Streamlit Community Cloud  
Backend → Render  
Database → Neon Postgres

Note: Running Ollama in free cloud is difficult. For public deployment replace Ollama with hosted LLM API.

---

# Deploy Backend on Render

Create a Render Web Service.

Settings:

Root directory

```
api
```

Build command

```
pip install -r requirements.txt
```

Start command

```
uvicorn main:app --host 0.0.0.0 --port $PORT
```

Add environment variables:

```
DATABASE_URL=your_neon_database_url
ENV=production
CHROMA_DIR=/opt/render/project/src/chroma_db
```

---

# Deploy Database on Neon

1. Create Neon account
2. Create Postgres project
3. Copy connection string
4. Set as DATABASE_URL
5. Run seed script using Neon URL

---

# Deploy Frontend on Streamlit Cloud

1. Push project to GitHub
2. Go to Streamlit Community Cloud
3. Create new app
4. Select repo and file

```
frontend/app.py
```



