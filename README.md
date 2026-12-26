# Planwright

Upload a project's documents, describe a change, and get a prompt a coding agent such as Claude Code can carry out.

1. **Check:** every section of every document is judged against the change, and the coverage strip shows the result.
2. **Ask:** you are asked only about decisions the documents leave open.
3. **Plan:** ordered tasks with "done when" checks, each linked to its source sections.
4. **Design:** the screens and their states, with a sandboxed preview.
5. **Prompt:** everything above as one Markdown file to copy or download.

With a code folder connected (Documents, Code folder), step 1 also looks for the names your documents use in your code. Parts that are described but not built are listed, and every file path in the plan must exist or be marked as new. The folder is only read: files Git ignores and files that usually hold secrets are skipped. Hosted models receive file paths and names, not the code itself.

## Start

```sh
./start.sh
```

Open http://127.0.0.1:8010 for the home page, then **Plan a change**. Choose **Open a finished sample** to see a complete example. Its replies were written by hand to show the format; they are not what the local model produces.

## Set up

Needs [uv](https://docs.astral.sh/uv/), Node 22 or newer, and [Ollama](https://ollama.com/download) with StudyChat's two models:

```sh
ollama pull qwen2.5:3b
ollama pull nomic-embed-text
```

On this computer, Ollama and the models are already in `.local/` (Git ignores it). Delete that folder to remove them.

## Models

By default everything runs on this computer: no key, no cost, and documents stay here. `qwen2.5:3b` is good at finding affected sections but writes thin plans and can miss conflicts between documents.

For better plans, copy `backend/.env.example` to `backend/.env`, set the provider to `openrouter` and add a key. Document sections, and file paths and names from a connected code folder, are then sent to OpenRouter and the chosen model's provider.

Model settings accept a comma-separated list: the next model is used when one fails, is busy or takes too long. `backend/.env.example` has a free setup. Search embeddings are made inside Planwright, so they use no requests. Free accounts have a daily request limit, and free providers may keep what you send, so don't use them for private documents.

Score any model against the sample's known answers before relying on it:

```sh
cd backend && uv run python scripts/score_model.py
```

## How your data is saved and found

### Saving

```mermaid
flowchart LR
  file[Uploaded file] --> split[Read and split at headings] --> db[(SQLite: text and word index)]
  db -->|first search| embed[Embedding model] --> vectors[(Qdrant or SQLite: vectors)]
  %% Empty space, so GitHub's zoom buttons do not cover the last box
  vectors ~~~ space["&emsp;&emsp;&emsp;&emsp;&emsp;"]
  style space fill:none,stroke:none
```

1. **Read:** the text is taken out of the uploaded file (up to 20 MB). Each PDF page becomes a section named after its page. Scanned PDFs are refused because they hold no text. The original file is not kept.
2. **Split:** the text is cut at its headings. A section longer than 4,000 characters is cut again at paragraphs or lines. Each one keeps its heading path and line numbers, which is how an answer can point at its source.
3. **Save:** the sections go into SQLite, which also builds an index of their words.
4. **Embed:** the first search in a project turns each section into a vector, a list of numbers that stands for its meaning. Vectors are saved in batches of 16. If that takes over 20 seconds, the search uses what is ready and the next one continues.

Uploading a file with the same name replaces it, and only the sections that changed are embedded again. Deleting a document or project deletes its vectors too.

### Finding

```mermaid
flowchart LR
  question[Question] --> words[By words: SQLite] --> merge[Merge]
  question --> meaning[By meaning: vectors] --> merge
  merge --> rerank[Reranker: best 6] --> model[AI model] --> answer[Answer with citations]
  %% Empty space, so GitHub's zoom buttons do not cover the last box
  answer ~~~ space["&emsp;&emsp;&emsp;&emsp;&emsp;"]
  style space fill:none,stroke:none
```

1. **By words:** SQLite ranks the sections that share words with the question (BM25).
2. **By meaning:** the question becomes a vector too, and the sections with the closest vectors are found.
3. **Merge:** both lists, up to 24 sections each, are combined by rank (reciprocal rank fusion).
4. **Rerank:** a small model reads the question next to each of the top 24 and picks the best 6.
5. **Answer:** the text of those 6 comes from SQLite and goes to the AI model with the question. The answer streams back with numbered citations that open the source section.

**Planning a change works differently:** every section is checked, not only the best matches, so nothing is missed silently. Search then adds close matches and decides what the planner reads first.

### What is stored where

| Data | On your computer | Hosted |
|---|---|---|
| Projects, section text, word index, plans | SQLite | SQLite |
| Vectors | SQLite | Qdrant |

SQLite is the main store. Qdrant holds only vectors and ids, never text, so it can be rebuilt from SQLite, and search falls back to words if it is down. Setting `PLANWRIGHT_QDRANT_URL` switches vectors to Qdrant.

## How well it finds answers

The model is told to use only the six sections it is given, cite each claim, and say when the answer is not there.

Measured with 62 questions about a made-up product ([backend/evals](backend/evals)): 52 with a known answer and source passage, 8 whose answer is missing, and 2 where the document contains orders aimed at the model. Search scores count the 54 with a passage. Hit@6 is how often the passage is among the six sections sent.

| Ranked by | Hit@1 | Hit@3 | Hit@6 |
|---|---|---|---|
| Words only | 57% | 78% | 80% |
| Meaning only | 83% | 98% | 98% |
| Words + meaning (before) | 74% | 83% | 91% |
| **Words + meaning, reranked (now)** | **83%** | **98%** | **100%** |

| Split by, before reranking | Hit@6 | Characters sent |
|---|---|---|
| **Headings (used)** | **91%** | **1,114** |
| 400 characters | 78% | 2,300 |
| 400 characters, 80 overlap | 87% | 2,293 |
| 800 characters | 91% | 4,458 |
| 800 characters, 160 overlap | 91% | 4,554 |
| Meaning | 87% | 1,596 |

Headings do as well as the best alternative with a quarter of the text. The reranker takes about 0.2 seconds on a laptop.

| Answers from qwen2.5:3b, two runs | Result |
|---|---|
| Has the right facts | 79% and 81% |
| Cites the right section | 67% and 71% |
| Says so when the answer is missing | 8 of 8 |
| Ignores orders hidden in a document | 2 of 2 |
| Average | 1.4 s, 529 tokens in, 36 out |

With the right section nearly always found, the small model is now the limit. The set is small and was also used to choose the reranker, so differences of a few points mean little, and scores on your own documents will differ. Facts are checked by looking for expected words.

```sh
cd backend
uv run python scripts/score_search.py            # needs Ollama running
uv run python scripts/score_answers.py --local
```

## Develop

```sh
cd backend && uv run pytest && uv run ruff check .   # tests need no model
cd frontend && npm run dev                           # with ./start.sh running
cd frontend && npm run gen:api                       # after changing an API schema
cd frontend && npm run build                         # type-check and build what ./start.sh serves
```

The structure, decisions and next phases are in [docs/PLAN.md](docs/PLAN.md). Data is stored in `data/planwright.db`.

On your own computer there is no login, and the server accepts connections from that computer only.

## Host it

A hosted copy keeps the home page public and asks for a password for everything else. See [deploy/README.md](deploy/README.md).
