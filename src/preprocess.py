"""Generate a confidence-scored QA context directly from a PDF."""
import argparse
from pathlib import Path

from src import adaptive_tables, build_context, parse_pdf, score_non_tables, whole_tables
from src.paths import ROOT


def run_pipeline(pdf: Path, output_dir: Path, workers: int = 3) -> Path:
    pdf = Path(pdf).resolve()
    output_dir = Path(output_dir).resolve()
    if not pdf.is_file():
        raise FileNotFoundError(pdf)
    if workers < 1:
        raise ValueError('workers must be positive')
    output_dir.mkdir(parents=True, exist_ok=False)
    artifacts = output_dir / 'artifacts'
    parsing = artifacts / 'parsing'
    confidence = artifacts / 'confidence'
    non_table = confidence / 'non_table_units.json'
    whole = confidence / 'whole_tables'
    subunits = confidence / 'table_subunits'
    context = output_dir / 'context.json'
    steps = [
        ('Parse PDF', parse_pdf.main, [
            '--pdf', str(pdf), '--output-dir', str(parsing),
        ]),
        ('Score non-table units', score_non_tables.main, [
            '--units', str(parsing / 'units.json'), '--output', str(non_table),
            '--enable-llm-judge', '--workers', str(workers),
        ]),
        ('Assess whole tables', whole_tables.main, [
            '--units', str(parsing / 'units.json'), '--pdf', str(pdf),
            '--output-dir', str(whole), '--workers', str(workers),
        ]),
        ('Subdivide and assess low-score tables', adaptive_tables.main, [
            '--units', str(parsing / 'units.json'), '--pdf', str(pdf),
            '--table-results', str(whole / 'results.json'),
            '--output-dir', str(subunits), '--workers', str(workers),
        ]),
        ('Build QA context', build_context.main, [
            '--units', str(parsing / 'units.json'),
            '--non-table-scores', str(non_table),
            '--table-results', str(whole / 'results.json'),
            '--subunits', str(subunits / 'units.json'),
            '--output-dir', str(artifacts / 'evidence'),
            '--context-output', str(context), '--document', pdf.name,
        ]),
    ]
    for number, (label, entrypoint, args) in enumerate(steps, 1):
        print(f'[{number}/{len(steps)}] {label}', flush=True)
        entrypoint(args)
    print(f'QA context: {context}', flush=True)
    return context


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pdf', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path)
    parser.add_argument('--workers', type=int, default=3)
    args = parser.parse_args(argv)
    if args.workers < 1:
        parser.error('--workers must be positive')
    run_pipeline(
        args.pdf, args.output_dir or ROOT / 'output/generated' / args.pdf.stem,
        args.workers,
    )


if __name__ == '__main__':
    main()
