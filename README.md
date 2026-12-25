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

Model settings accept a comma-separated list: the next model is used when one fails, is busy or takes too long. `backend/.env.example` has a free setup. Free accounts have a daily request limit, and free providers may keep what you send, so don't use them for private documents.

Score any model against the sample's known answers before relying on it:

```sh
cd backend && uv run python scripts/score_model.py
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
