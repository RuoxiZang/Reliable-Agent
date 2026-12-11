"""Whole-table visual judgment with mandatory logical-row integrity gating."""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import io
import json
from pathlib import Path

from src.paths import ROOT, PDF, PARSING, read_prompt
from src.env import load_dotenv
from src.confidence_estimation import AzureOpenAISettings
from src.visual_client import VisualClient, parse_result
from src.table_logical_rows import parsed_rows_and_candidates, validate_logical_rows, enforce_logical_row_gate


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--units', type=Path, default=PARSING/'units.json')
    parser.add_argument('--pdf', type=Path, default=PDF)
    parser.add_argument('--output-dir', type=Path, default=ROOT/'output/runs/whole_tables')
    parser.add_argument('--workers', type=int, default=3)
    parser.add_argument('--api-style', choices=['azure', 'openai_compatible'])
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args(argv)
    tables = [u for u in json.loads(args.units.read_text()) if u['type']=='table']
    if args.dry_run:
        print(json.dumps(dict(tables=len(tables), protocol='logical_row_integrity_v1', api_requests=0)))
        return
    if args.output_dir.exists():
        parser.error('Choose a fresh directory; recorded judgments are immutable.')
    args.output_dir.mkdir(parents=True)
    load_dotenv(ROOT/'.env')
    settings = AzureOpenAISettings.from_env()
    if args.api_style:
        settings = replace(settings, api_style=args.api_style)
    client = VisualClient(settings, args.output_dir/'cache', max_tokens=9000)
    import pypdfium2 as pdfium
    pdf = pdfium.PdfDocument(str(args.pdf))
    page_images = {}
    page_paths = {}
    (args.output_dir/'pages').mkdir()
    # PDFium access stays serial; independent API calls are parallelized afterwards.
    for unit in tables:
        if unit['page'] not in page_images:
            page = pdf[unit['page']-1]
            bitmap = page.render(scale=2.5)
            buffer = io.BytesIO()
            bitmap.to_pil().save(buffer, format='PNG')
            data = buffer.getvalue()
            page_images[unit['page']] = 'data:image/png;base64,'+base64.b64encode(data).decode()
            page_path = args.output_dir/'pages'/f"page_{unit['page']:03d}.png"
            page_path.write_bytes(data)
            page_paths[unit['page']] = str(page_path.resolve())
            bitmap.close(); page.close()
    pdf.close()
    prompt = read_prompt('whole_table.txt')
    def judge(unit):
        rows, candidates = parsed_rows_and_candidates(unit['content'])
        payload = dict(unit_id=unit['unit_id'], page=unit['page'], bbox=unit.get('bbox'),
            parsed_table_content=unit['content'], captions=unit.get('captions') or [],
            footnotes=unit.get('footnotes') or [], parsed_rows=rows, continuation_candidates=candidates)
        def validate(value):
            parse_result(json.dumps(value))
            validate_logical_rows(value, len(rows))
        raw = client.call(prompt, payload, [unit['image_source'], page_images[unit['page']]], validate)
        return dict(unit_id=unit['unit_id'], page=unit['page'], page_image=page_paths[unit['page']],
                    judge=enforce_logical_row_gate(raw, candidates))
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        records = list(pool.map(judge, tables))
    (args.output_dir/'results.json').write_text(json.dumps(records, ensure_ascii=False, indent=2)+'\n')
    print(f'Assessed {len(records)} whole tables.')


if __name__ == '__main__':
    main()
