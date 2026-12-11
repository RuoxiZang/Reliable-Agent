"""Combine parsed units and their confidence assessments into a QA context."""
import argparse
from copy import deepcopy
import json
from pathlib import Path

from src.paths import ROOT, PARSING, NON_TABLE, WHOLE_RESULTS, SUBUNITS
from src.context_core import select_tables, is_noise, distribution
from src.confidence_estimation import evidence_payload


def assemble(units_path=PARSING/'units.json', non_table_path=NON_TABLE,
             whole_path=WHOLE_RESULTS, subunit_path=SUBUNITS, document_name=None, threshold=.70):
    original = json.loads(units_path.read_text())
    original_by_id = {u['unit_id']:u for u in original}
    non_tables = json.loads(non_table_path.read_text())
    assert {u['unit_id'] for u in non_tables}=={u['unit_id'] for u in original if u['type']!='table'}
    whole = {r['unit_id']:r['judge'] for r in json.loads(whole_path.read_text())}
    selected, selection = select_tables(original, json.loads(subunit_path.read_text()), whole, threshold)
    final = deepcopy(non_tables)+selected
    final.sort(key=lambda u:(u['page'], original_by_id[u.get('parent_unit_id',u['unit_id'])].get('block_index',0),u['unit_id']))
    for unit in final:
        if unit['type'] in {'table','table_subunit'}:
            unit.pop('llm_semantic_judge',None)
            unit['llm_evidence'] = evidence_payload(unit)
            unit['qa_eligible'] = unit['confidence']['score'] is not None
    eligible = [u for u in final if u.get('qa_eligible') is not False and not is_noise(u)]
    if document_name is None:
        manifest = units_path.parent/'manifest.json'
        document_name = json.loads(manifest.read_text()).get('pdf_name') if manifest.is_file() else 'document.pdf'
    context = dict(document=document_name, qa_confidence_threshold=threshold,
                   context_version='reliable_full_context_v1', units=[])
    for unit in eligible:
        item = dict(unit_id=unit['unit_id'], page=unit['page'], type=unit['type'], content=unit['content'],
            confidence_score=unit['confidence']['score'], confidence_label=unit['confidence']['label'],
            footnotes=unit.get('footnotes') or [], captions=unit.get('captions') or [])
        if unit['type']=='table_subunit':
            for key in ('parent_unit_id','body_row_ids','header_row_ids','dependency_row_ids'):
                item[key] = unit[key]
            item['content_row_ids'] = [r['row_id'] for r in unit['source_fragments']]
            item['score_scope'] = 'Target body rows and their necessary shared context'
        context['units'].append(item)
    return final, context, dict(all_units=distribution(final,threshold), eligible_units=distribution(eligible,threshold),table_selection=selection)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--units', type=Path, default=PARSING/'units.json')
    parser.add_argument('--non-table-scores', type=Path, default=NON_TABLE)
    parser.add_argument('--table-results', type=Path, default=WHOLE_RESULTS)
    parser.add_argument('--subunits', type=Path, default=SUBUNITS)
    parser.add_argument('--output-dir', type=Path, default=ROOT/'output/runs/evidence')
    parser.add_argument('--context-output', type=Path)
    parser.add_argument('--document')
    parser.add_argument('--threshold',type=float,default=.70)
    args = parser.parse_args(argv)
    final, context, summary = assemble(args.units,args.non_table_scores,args.table_results,args.subunits,args.document,args.threshold)
    args.output_dir.mkdir(parents=True,exist_ok=False)
    for name,value in [('units_with_confidence_final.json',final),('summary.json',summary)]:
        (args.output_dir/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
    context_path = args.context_output or args.output_dir/'context.json'
    context_path.parent.mkdir(parents=True,exist_ok=True)
    context_path.write_text(json.dumps(context,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__ == '__main__':
    main()
