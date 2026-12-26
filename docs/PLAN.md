# Planwright: plan and decisions

Started 2026-12-25. The name is a working title.

## Goal

Turn uploaded project documents and a change request into a prompt a coding agent can carry out: what is affected, what to build, how the interface should look, and how to check it.

**Success test:** on the same few real changes, the agent does better work with a Planwright prompt than with the prompt you would normally write.

## Phases

| Phase | Result | Status |
|---|---|---|
| 1. Documents and chat | Projects, upload (Markdown, text, PDF), hybrid search, cited chat | Built |
| 2. Project map | What each section defines, grouped by kind | Built |
| 3. Change planner | Full coverage scan, impact, conflicts, questions, tasks, revisions | Built |
| 4. Design and prompt | Screens, states, sandboxed preview, copy and download | Built |
| 5. Code folder | Documents compared with the code, missing parts, checked file paths | Built |
| 6. Home page | Public page at `/`; the app starts at `#/projects` | Built |
| 7. Proof | 3 to 5 real changes to an existing project built with and without Planwright | Not started |

**After phase 7, if it succeeds:** compare finished code with the plan, suggest document updates, accept screenshots and meeting notes, and let the agent fetch plans over MCP.

## Decisions

| Area | Choice | Why |
|---|---|---|
| LLM framework | LangChain | Requested |
| Default models | qwen2.5:3b and nomic-embed-text on Ollama | Requested: the same as StudyChat |
| Hosted models | OpenRouter, by setting | Better plans when a key is added |
| Chat interface | assistant-ui with React, Vite and Tailwind | Requested |
| Storage | One SQLite file, with FTS5 and stored embeddings | No extra services |
| Vector database | Qdrant, by setting; the hosted copy uses it | Requested. SQLite is enough on one computer |
| Search models | Reranker and hosted-setup embeddings run in the app (fastembed) | The free hosted embedding model failed on every call when measured |
| PDF text | pypdf | Permissive licence, unlike PyMuPDF (AGPL) |
| Users | One, on this computer | No login needed; the server listens on 127.0.0.1. A hosted copy has one shared password (`api/access.py`) |

**Every section is read, not only search matches.** Search returns the closest sections and can miss an affected one. Search is used for chat, and as a second opinion after the scan.

**Search changes are measured.** `scripts/score_search.py` and `score_answers.py` run the questions in `backend/evals`; results are in the README. Reranking raised Hit@6 from 91% to 100%. Marking texts as question or document, and weighting meaning above words, gained nothing and were left out. A longer answer instruction lowered the score and made the model obey a planted order, so it was dropped. Only Ask reranks: a change request is not a question, and the planner was not measured with it.

**Qdrant holds vectors and ids, never text.** A point's id comes from the section's text, so an old vector cannot match new text, and lost data is rebuilt on the next search. If Qdrant is down, search falls back to words.

**Every section needs a verdict.** When the model could list only the affected sections, a skipped section looked the same as an unaffected one. Now a section without a verdict is tried again alone, then shown as "Not checked".

**Local models judge one section per call, starting from "not affected".** Measured with qwen2.5:3b on a real 123-section spec: the first version flagged 110 sections and left 12 unchecked; this one flagged 49 and checked all of them. Search then adds its 10 closest matches and decides what the planner reads first.

**Known limit of the default model.** qwen2.5:3b finds affected areas but plans poorly. On that spec it returned one task for a change that needs several, and on the sample it never found the planted conflict. Phase 7 should use a stronger planner.

**Model fallback is done here, not by OpenRouter.** OpenRouter only switches models on an error, and a stalled free model kept its connection open for minutes. Each model gets a time limit, then the next one is asked. Hidden reasoning is off for the free models: Nemotron 3.5 Super VL then starts answering in 1 second instead of 41.

**Decision models are optional.** LingDT Decision Fast found 8 of the sample's 11 affected sections with 3 false alarms, even with search helping; Nemotron Super alone found 9 with none. Nemotron 3.5 Decision 8B was unavailable on 2026-12-25 and has not been measured.

**Code decides what is built, not a model.** An affected section counts as not built when the code lacks at least two thirds of the names it uses. The model may add parts, but only with names that appear in the documents. Asking qwen2.5:3b alone missed one such part; comparing names finds it.

**Only names go to the planner, not code.** It gets file paths and what they define. Paths in the plan are corrected when only one real file can be meant, then by one short model call; the rest are listed as "to confirm".

**The prompt is assembled by code, not by a model,** so tasks, decisions and sources are not reworded or lost.

## Structure

```
backend/src/planwright/
  core/          settings, errors
  domain.py      data shapes, including the schemas models must fill
  db/            connection, numbered migrations
  ingestion/     file to text, text to sections, code folder to names
  repositories/  SQL only
  retrieval/     keyword and embedding search, vector stores, reranker
  llm/           providers.py is the only file that names a provider
  services/      planner, code check, mapping, answering, handoff, prompts
  sample/        the finished example, also used by the tests
  api/           HTTP routes, schemas, streaming
frontend/src/
  api/           generated types and the client
  app/           routing, sidebar, welcome
  landing/       the home page; Stage.tsx tells the story, Board.tsx and geometry.ts place its 21 pages
  chat/          assistant-ui runtime adapters and thread
  changes/       coverage strip, questions, plan panels
  documents/     files and project map
  ui/            shared controls and the source viewer
```

One source of truth each: settings in `core/config.py`, tables in `db/migrations/`, API types generated from the backend, colours in `frontend/src/index.css`.

## Safety

- Document text is data. Prompts tell the model never to follow instructions found inside it.
- Section ids returned by a model are checked, and unknown ones are dropped.
- The code folder is never written to. Links that lead out of it, ignored files and likely secrets are skipped.
- The design preview is model-written HTML, so it runs in a fully sandboxed frame without scripts or network access.
- Requests for any other host name are refused, because there is no login.
