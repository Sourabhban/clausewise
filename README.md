# ClauseWise

ClauseWise is a RAG app for health insurance policies. You upload a policy PDF, ask a question, and get an answer along
with the clause it was taken from and the page number. The quoted words are highlighted in the clause. If the policy
does not cover the question, the app tells you that instead of guessing.

LLMs sometimes make up details, which is a problem when the question is about an insurance claim. To handle this,
Gemini has to return the exact words it used from the policy, and the backend searches for those words in the clause.
If none of the quotes are found, the answer is not shown.

![Answer to a question about cataract surgery with the quoted words highlighted in two clauses](docs/answer.png)

*Note: the answer text in these screenshots is scripted, it did not come from a live Gemini call. The clauses, the
search and the quote check are the real output of the app.*

## Tech stack

- Backend: Python, FastAPI, LangChain, ChromaDB, SQLite
- LLM: Gemini API
- Frontend: React, TypeScript, Vite
- Docker, GitHub Actions for tests

## How it works

```mermaid
flowchart TD
    UI["React app"] <--> API["FastAPI backend"]
    API -->|upload| Split["Split PDF into clauses"]
    Split --> Chroma[("ChromaDB")]
    API -->|question| Search["Vector search, top 5"]
    Search <--> Chroma
    Search --> Write["Generate answer with quotes"]
    Write <--> Gemini["Gemini API"]
    Write --> Check{"Quotes found in the clauses?"}
    Check -->|yes| Show["Show answer and clauses"]
    Check -->|no| Hide["Show clauses only"]
    API --> SQLite[("SQLite")]
```

1. `backend/app/ingest.py` reads the PDF, removes the repeated headers and footers, and splits the text on clause
   numbers like 4.2. One clause is one chunk, so a rule and its exceptions stay together.
2. `backend/app/search.py` creates embeddings and gets the 5 closest clauses from ChromaDB. When a clause continues on
   the next page, both parts are returned.
3. `backend/app/answer.py` sends those clauses to Gemini and asks for JSON with the answer and the quotes. The model can
   also say that the clauses do not answer the question.
4. The same file then checks each quote. Quotes that are not in the clause are removed, and if no quote is left the
   answer is hidden.

SQLite stores the list of uploaded files and the response times. If there is no Gemini key, or the API call fails, the
app still shows the matching clauses without a written answer.

![Response when the policy does not cover treatment in Singapore](docs/not-in-policy.png)

## Search evaluation

There are 45 questions on the sample policy in `backend/evals/questions.json`, with the correct clause for each one
marked by hand. Results for the three search methods:

| Method | Correct clause at rank 1 | Correct clause in top 5 |
| --- | --- | --- |
| Vector search (used in the app) | 35/45 | 44/45 |
| Keyword search (BM25) | 25/45 | 33/45 |
| Hybrid (reciprocal rank fusion) | 32/45 | 43/45 |

Hybrid search is usually recommended for RAG, but here it scored slightly lower than vector search. Users write "eye
operation" where the policy says "cataract surgery", so keyword matching misses it, and common words like "hospital"
match many unrelated clauses.

This was tested on one sample policy only. Real policies are longer, so the numbers may be different for them.

## Setup

Requires Python 3.13 and Node 22.

Backend:

```bash
cp .env.example .env          # add GEMINI_API_KEY here, or leave it empty for search only

cd backend
python -m venv .venv
source .venv/bin/activate     # on Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app.main:create_app --factory --reload
```

The embedding model (around 80 MB) is downloaded on the first run.

Frontend, in another terminal:

```bash
cd frontend
npm install
npm run dev
```

Then open http://localhost:5173.

With Docker:

```bash
docker build -t clausewise .
docker run -p 8000:8000 --env-file .env clausewise
```

## Tests

Run these from the `backend` folder:

```bash
pytest
python -m evals.run             # prints the search results shown above
python -m evals.run --answers   # also tests the Gemini answers, needs a key
```

The last command includes 10 questions that the policy does not answer, to check that the app refuses them.

## Known limitations

- The written answers have only been tested with a fake model in the unit tests. They have not been evaluated with a
  real Gemini key yet.
- Scanned PDFs do not work because there is no OCR.
- Tables are read as plain text, so the columns can get mixed up.
- The quote check confirms that the words are in the policy. It cannot confirm that the answer explains them correctly,
  so the clause is always shown below the answer.
- There is no login. Every upload gets a random id, and uploads older than 24 hours are deleted the next time someone
  uses the app.

The sample policy is not a real one, it was written for testing. This is a learning project and not insurance advice.
