"""Score non-table units with current rules and optional semantic assessment."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

from src.paths import ROOT, PARSING
from src.env import load_dotenv
from src.context_core import build_non_tables
from src.confidence_estimation import (AzureOpenAIClient, AzureOpenAISettings, GenerationCache,
    run_llm_semantic_judge, merge_rule_and_llm_confidence)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--units', type=Path, default=PARSING/'units.json')
    parser.add_argument('--output', type=Path, default=ROOT/'output/runs/non_table_units.json')
    parser.add_argument('--enable-llm-judge', action='store_true')
    parser.add_argument('--llm-max-rule-score', type=float, default=.80)
    parser.add_argument('--workers', type=int, default=3)
    args = parser.parse_args(argv)
    original = json.loads(args.units.read_text())
    refreshed, pending = build_non_tables(original, args.llm_max_rule_score)
    if args.output.exists():
        parser.error('Choose a fresh output path; recorded scores are not overwritten.')
    if args.enable_llm_judge:
        load_dotenv(ROOT/'.env')
        settings = AzureOpenAISettings.from_env()
        cache = args.output.parent/'non_table_cache'
        def judge(uid):
            unit = refreshed[uid]
            client = AzureOpenAIClient(settings, GenerationCache(cache/f'{uid}.json'))
            assessed = run_llm_semantic_judge(unit, client, max_tokens=6000)
            unit['llm_semantic_judge'] = assessed
            merge_rule_and_llm_confidence(unit['confidence'], assessed)
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            list(pool.map(judge, pending))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(list(refreshed.values()), ensure_ascii=False, indent=2)+'\n')
    print(json.dumps(dict(non_table_units=len(refreshed), selected_for_llm=len(pending),
                          llm_enabled=args.enable_llm_judge)))


if __name__ == '__main__':
    main()
