# PDF-to-Cheatsheet Generator

Ingests PDFs from `pdfs/`, respects per-file requirements from `requirements/`, and generates a combined study cheatsheet in three formats: Markdown, HTML, and PDF.

---

## Quick Start

### 1. Install dependencies

```bash
pip install -e ".[dev]"
```

> The PDF export also requires the `markdown-pdf` Python package (included above)  
> **or** the Node.js CLI tool:
> ```bash
> npm install -g markdown-pdf
> ```

### 2. Set your OpenAI API key

Copy `.env` and fill in your key:

```bash
cp .env .env.local   # optional — .env is loaded automatically
```

Edit `.env`:

```
OPENAI_API_KEY=sk-...
```

### 3. Add PDFs

Place your PDF files in `pdfs/`.

### 4. Define processing order

Create `requirements/order.txt` with one PDF filename per line:

```
machine_learning.pdf
linear_algebra.pdf
statistics.pdf
```

Every PDF in `pdfs/` **must** appear in `order.txt` (the app fails fast on mismatches).

### 5. Optionally add per-PDF requirements

For each `pdfs/foo.pdf`, create `requirements/foo.txt`.  
The file may contain `Include:` and/or `Exclude:` sections in natural language:

```
Include: formulas, definitions, and algorithm steps
Exclude: bibliography, historical notes, and author bios
```

If no requirement file exists, all content is included with maximum detail.

### 6. Run

```bash
python -m app.main
```

Or, after installing as a package:

```bash
pdf-cheatsheet
```

---

## Outputs

| File | Description |
|------|-------------|
| `output/cheatsheet.md` | Markdown cheatsheet (canonical) |
| `output/cheatsheet.html` | Styled HTML version |
| `output/cheatsheet.pdf` | PDF generated via `markdown-pdf` |
| `output/verification_report.json` | Per-bullet compliance verdicts from the LLM verifier |

---

## Project Layout

```
project/
├─ app/
│  ├─ main.py               ← entry point
│  ├─ config.py             ← all config & env vars
│  ├─ models.py             ← typed data models
│  ├─ pipeline/
│  │  ├─ discovery.py       ← input validation & ordering
│  │  ├─ requirements_parser.py  ← include/exclude intent parsing
│  │  ├─ page_classifier.py ← text-quality heuristics
│  │  ├─ pdf_extractor.py   ← page text extraction (text / vision / combined)
│  │  ├─ vision_extractor.py ← OpenAI vision fallback & visual supplement
│  │  ├─ chunker.py         ← semantic chunking
│  │  ├─ indexer.py         ← Haystack embedding & indexing
│  │  ├─ retriever.py       ← requirement-aware retrieval
│  │  ├─ synthesizer.py     ← topic synthesis via OpenAI
│  │  ├─ verifier.py        ← LLM bullet-level compliance verifier
│  │  ├─ assembler.py       ← final markdown assembly
│  │  └─ exporters.py       ← MD / HTML / PDF export
│  ├─ prompts/              ← LLM prompt templates
│  └─ utils/                ← fs, logging, hashes, markdown helpers
├─ pdfs/                    ← INPUT: place PDF files here
├─ requirements/
│  ├─ order.txt             ← required: processing order
│  └─ *.txt                 ← optional: per-PDF requirements
├─ output/                  ← OUTPUT: generated cheatsheet files
├─ cache/
│  ├─ rendered_pages/       ← PNG renders of each page
│  ├─ extracted_pages/      ← intermediate extracted text
│  ├─ chunks/               ← per-PDF chunk JSON (viewable after each run)
│  └─ llm/                  ← LLM cache artifacts
├─ tests/
├─ pyproject.toml
└─ .env
```

---

## Configuration

All settings are controlled via `.env`:

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | — | **Required** |
| `OPENAI_CHAT_MODEL` | `gpt-4o` | For requirement parsing and synthesis |
| `OPENAI_VISION_MODEL` | `gpt-4o` | For image-based page extraction |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` | For chunk embedding |
| `MIN_TEXT_THRESHOLD` | `120` | Min chars before vision fallback |
| `MIN_ALPHA_RATIO` | `0.6` | Min alphanumeric ratio before fallback |
| `MAX_GARBAGE_SCORE` | `0.3` | Max control-char ratio before fallback |
| `MAX_RETRIEVAL_K` | `20` | Chunks retrieved per PDF per query |
| `FINAL_BULLET_MAX_PER_TOPIC` | `15` | Max bullets per cheatsheet topic |
| `PAGE_RENDER_SCALE` | `2.0` | PNG render scale (2× = high-res) |

---

## Running Tests

```bash
pytest
```

---

## How It Works

1. **Discovery** — reads `requirements/order.txt` and maps each PDF to an optional requirement file.
2. **Requirement parsing** — uses OpenAI to convert free-form include/exclude notes into structured rules.
3. **Extraction** — processes each PDF page with PyMuPDF. Each page uses one of three modes:
   - **`text`** — sufficient text extracted by PyMuPDF; used as-is.
   - **`vision`** — too little or low-quality text; page is rendered to PNG and fully extracted by the OpenAI vision model.
   - **`combined`** — sufficient text, but the page is also sent to the vision model to extract figures, tables, formulas, and annotated diagrams that text extraction misses. Both are merged.
4. **Chunking** — splits extracted text into heading- and size-aware chunks with metadata. Chunks are saved to `cache/chunks/<pdf_name>.json` for inspection.
5. **Indexing** — embeds chunks with OpenAI embeddings and stores them in a Haystack `InMemoryDocumentStore`.
6. **Retrieval** — generates requirement-aware queries per PDF and retrieves the top-k relevant chunks.
7. **Filtering** — drops chunks dominated by excluded terms.
8. **Synthesis** — sends filtered chunks to OpenAI to produce detailed, information-dense topic sections. Formulas are preserved verbatim in LaTeX notation. Bullets that reference a concept always include its formula.
9. **Verification** — each bullet is checked by an LLM verifier against the include/exclude rules:
   - `PASS` — compliant, kept as-is.
   - `BORDERLINE` — logged as a warning, kept.
   - `CLEAR_VIOLATION` — triggers one retry of synthesis with the failing bullets and reasons injected as feedback. If the retry is no better, the original is kept. All verdicts are written to `output/verification_report.json`.
10. **Assembly** — concatenates sections in `order.txt` order and renders the final Markdown.
11. **Export** — writes Markdown, HTML, and PDF outputs.
