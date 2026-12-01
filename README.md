
# Study Buddy

An offline AI-powered study assistant that answers questions from your own study materials using RAG (Retrieval-Augmented Generation), with page references.

## Features

- Upload and process study notes and PDFs
- AI-powered chat with source citations
- Practice tests and quizzes
- Exam planner
- Learning progress tracking
- A* learning path

## Tech Stack

- Python
- Streamlit
- Ollama
- ChromaDB
- Sentence Transformers
- BM25

## Installation and Setup

1. Install Python 3.12 and Ollama.
2. Pull the required model:

   `ollama pull llama3.2:3b`

3. Create and activate a virtual environment:

   `python -m venv venv`

   `venv\Scripts\activate`

4. Install dependencies:

   `pip install -r requirements.txt`

5. Run the application:

   `streamlit run Home.py`

## Team

- Lokesh Joshi
- Dhananjay Singh
- Anuruddha Chauhan
