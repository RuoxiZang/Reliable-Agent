"""All active paths resolve within this submission, independent of the launch cwd."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / 'data/20231101-guide.pdf'
PARSING = ROOT / 'output/parsing'
NON_TABLE = ROOT / 'output/confidence/non_table_units.json'
WHOLE_RESULTS = ROOT / 'output/confidence/whole_tables/recorded_results.json'
SUBUNITS = ROOT / 'output/confidence/table_subunits/units.json'
CONTEXT_DIR = ROOT / 'output/qa_context'
CONTEXT = CONTEXT_DIR / 'llm_context_units_final.json'
FINAL_UNITS = CONTEXT_DIR / 'units_with_confidence_final.json'
QA_DIR = ROOT / 'evaluation/qa'


def read_prompt(name):
    text = (ROOT / 'prompts' / name).read_text(encoding='utf-8')
    # Stored prompts add one serialization newline to the original effective text.
    return text[:-1] if text.endswith('\n') else text
