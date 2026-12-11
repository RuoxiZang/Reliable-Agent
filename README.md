# Reliable AI Agent

A confidence-aware, full-context PDF QA system. It answers using reliable evidence, declines unsupported answers, and points users to PDF locations for further inspection. No retrieval is used.

## Setup

Use Python 3.12. Run all commands from `submission/`:

```bash
pip install -r requirements.txt
cp .env.example .env
```

Fill in `.env` with credentials matching your API endpoint and deployment. MinerU may download parsing models on first use. Scoring and QA require API access.

## 1. PDF to confidence-scored context

```bash
python -m src.preprocess --pdf data/20231101-guide.pdf --output-dir output/my_document
```

This runs MinerU Standard parsing, non-table confidence estimation, whole-table visual assessment, subdivision and independent assessment of low-score tables, and context assembly. The result is `output/my_document/context.json`. Intermediate artifacts are saved under `output/my_document/artifacts/` for traceability. Use a fresh output directory for each run.

## 2. Ask questions or run a batch

Interactive QA:

```bash
python -m src.qa_agent --context output/my_document/context.json
```

Enter `/quit` to exit. For a single question, add `--question "Your question"`.

Batch QA and evaluation:

```bash
python -m src.qa_agent --context output/my_document/context.json --batch evaluation/qa/questions.json --output-dir output/my_document/qa_results
```

The batch writes answers and evaluation reports to the specified directory. The bundled benchmark targets `20231101-guide.pdf`; use document-specific questions and references for other PDFs. Generation sees only the context and question. Citation validation checks evidence identifiers, pages and quoted anchors. The QA confidence threshold is 0.70.

To use the included scored document immediately, skip step 1 and run:

```bash
python -m src.qa_agent
python -m src.qa_agent --batch evaluation/qa/questions.json --output-dir output/new_qa_run
```

## Included code and results

`src/` contains the implementation; `prompts/` contains scoring and QA prompts. The original PDF is in `data/`, recorded parsing and scores in `output/`, and final human reviews and QA results in `evaluation/`.

The supplied context contains **152 evidence units**, including **104 with confidence ≥0.70**. Recorded results for the final 33-question benchmark are:

| Metric | Reviewed result |
| --- | ---: |
| ANSWER / LOW_CONFIDENCE / NO_EVIDENCE / GUIDE_TO_SOURCE | 12 / 9 / 7 / 5 |
| Behavior agreement | 33/33 |
| Answer acceptance | 12/12 |
| Citation acceptance | 33/33 |
| Evidence-threshold compliance | 12/12 |
| Navigation page hits | 5/5 |

Benchmark selection, the eight excluded cases, original mechanical citation consistency of 32/33, and manual adjudications are documented in [evaluation/qa/README.md](evaluation/qa/README.md). Extraction reviews are in `evaluation/extraction/`. These are recorded, reviewed results; fresh API runs may differ. Existing recorded results are preserved.
