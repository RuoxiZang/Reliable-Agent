"""Lossless table subdivision and independent eleven-check source-grounded scoring."""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import replace
import json
import io
from pathlib import Path

from src.paths import ROOT, PDF, PARSING, WHOLE_RESULTS, read_prompt
from src.env import load_dotenv
from src.confidence_estimation import AzureOpenAISettings
from src.visual_client import VisualClient, confidence
from src.table_subunits import source_rows, validate_plan, build_subunits
from src.table_column_coverage import literal_layout, coverage_for_child
from src.table_source_guard import parsed_payload_view, validate_source_guard_judgment, enforce_source_guard


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--units', type=Path, default=PARSING/'units.json')
    parser.add_argument('--table-results', type=Path, default=WHOLE_RESULTS)
    parser.add_argument('--pdf', type=Path, default=PDF)
    parser.add_argument('--partition-plans', type=Path, help='Optional existing plans; otherwise propose new plans from this PDF.')
    parser.add_argument('--output-dir', type=Path, default=ROOT/'output/runs/table_subunits')
    parser.add_argument('--threshold', type=float, default=.70)
    parser.add_argument('--workers', type=int, default=3)
    parser.add_argument('--api-style', choices=['azure', 'openai_compatible'])
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--resume', action='store_true', help='Reuse validated API responses in an existing run directory.')
    args = parser.parse_args(argv)
    units = json.loads(args.units.read_text())
    records_by_id = {r['unit_id']:r for r in json.loads(args.table_results.read_text())}
    judgments = {uid:r['judge'] for uid,r in records_by_id.items()}
    plans = ({r['parent_unit_id']:r['split_plan'] for r in json.loads(args.partition_plans.read_text())}
             if args.partition_plans else {})
    parents = [u for u in units if u['type']=='table' and judgments[u['unit_id']]['overall_score'] is not None
               and judgments[u['unit_id']]['overall_score']<args.threshold]
    if args.dry_run:
        count = sum(len(build_subunits(u, plans[u['unit_id']])) for u in parents if u['unit_id'] in plans)
        print(json.dumps(dict(parents=len(parents), recorded_partition_subunits=count, api_requests=0)))
        return
    if args.output_dir.exists() and not args.resume:
        parser.error('Choose a fresh directory; recorded subunit scores are not overwritten.')
    args.output_dir.mkdir(parents=True, exist_ok=args.resume)
    load_dotenv(ROOT/'.env')
    settings = AzureOpenAISettings.from_env()
    if args.api_style:
        settings = replace(settings, api_style=args.api_style)
    client = VisualClient(settings, args.output_dir/'cache', max_tokens=9000)
    page_images = {}
    missing_pages = set()
    for parent in parents:
        image_path = records_by_id[parent['unit_id']].get('page_image')
        path = ROOT/image_path if image_path else None
        if path is not None and path.is_file():
            page_images[parent['page']] = path.read_bytes()
        else:
            missing_pages.add(parent['page'])
    if missing_pages:
        import pypdfium2 as pdfium
        pdf = pdfium.PdfDocument(str(args.pdf))
        for number in sorted(missing_pages):
            page = pdf[number-1]
            bitmap = page.render(scale=2.5)
            buffer = io.BytesIO()
            bitmap.to_pil().save(buffer,format='PNG')
            page_images[number] = buffer.getvalue()
            bitmap.close(); page.close()
        pdf.close()
    def process(parent):
        uid = parent['unit_id']
        page_bytes = page_images[parent['page']]
        images = [parent['image_source'], 'data:image/png;base64,'+base64.b64encode(page_bytes).decode()]
        rows = source_rows(parent['content'])
        plan = deepcopy(plans.get(uid))
        if plan is None:
            plan = client.call(read_prompt('table_split.txt'), dict(unit_id=uid, rows=rows,
                footnotes=parent.get('footnotes') or [], captions=parent.get('captions') or []), images,
                lambda p: validate_plan(p, rows, len(parent.get('footnotes') or [])))
        children = build_subunits(parent, plan)
        layout = literal_layout(parent['content'])
        context = [dict(unit_id=u['unit_id'], type=u['type'], content=u['content'], bbox=u.get('bbox'))
                   for u in units if u['page']==parent['page'] and u['type'] not in {'table','header','footer','page_number'}]
        for child in children:
            payload = parsed_payload_view(dict(target=deepcopy(child), full_parent_content=parent['content'],
                all_parent_footnotes=parent.get('footnotes') or [], same_page_context=context,
                parsed_column_coverage=coverage_for_child(layout, child)))
            raw = client.call(read_prompt('subunit_judge.txt'), payload, images, validate_source_guard_judgment)
            child['visual_judge'] = enforce_source_guard(raw)
            child['confidence'] = confidence(child['visual_judge'], 'independent_visual_subunit_judge')
            child['qa_eligible'] = child['visual_judge']['assessable']
        return dict(parent_unit_id=uid, split_plan=plan, subunits=children)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        records = list(pool.map(process, parents))
    (args.output_dir/'results.json').write_text(json.dumps(records, ensure_ascii=False, indent=2)+'\n')
    (args.output_dir/'units.json').write_text(json.dumps([c for r in records for c in r['subunits']], ensure_ascii=False, indent=2)+'\n')
    print(f'Processed {len(records)} low tables.')


if __name__ == '__main__':
    main()
