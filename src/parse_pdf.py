"""MinerU Standard PDF parsing and original block-level unit construction."""
import argparse
import json
from time import perf_counter
from pathlib import Path

from src.paths import ROOT, PDF
from src.env import load_dotenv
from src.parse_units import build_units, validate_units


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pdf', type=Path, default=PDF)
    parser.add_argument('--output-dir', type=Path, default=ROOT/'output/runs/parsing')
    parser.add_argument('--page-range', default='all')
    args = parser.parse_args(argv)
    if not args.pdf.is_file():
        parser.error(f'PDF not found: {args.pdf}')
    args.output_dir.mkdir(parents=True, exist_ok=False)
    load_dotenv(ROOT/'.env')
    from mineru.parser import parse
    from mineru.parser.writer import FileBasedDataWriter
    start = perf_counter()
    result = parse(args.pdf, tier='standard', ocr_mode='auto', page_range=args.page_range)
    result.save(FileBasedDataWriter(str(args.output_dir)))
    structured = result.structured_content()
    units = build_units(structured)
    (args.output_dir/'units.json').write_text(json.dumps(units, ensure_ascii=False, indent=2)+'\n')
    manifest = dict(pdf_name=args.pdf.name, tier='standard', ocr_mode='auto',
                    page_range=args.page_range, parsed_pages=len(result.pages), unit_count=len(units),
                    parse_time_seconds=round(perf_counter()-start, 2),
                    mineru_metadata=structured.get('metadata', {}))
    (args.output_dir/'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n')
    validate_units(units)


if __name__ == '__main__':
    main()
