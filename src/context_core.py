"""Non-table scoring and confidence-aware whole-table/subunit selection."""
from copy import deepcopy

from src.confidence_estimation import (
    NOISE_TYPES, default_llm_judge_stub, detect_numbered_note_order_risk,
    evidence_payload, page_features_from_units, score_unit, should_run_llm_judge,
)

def distribution(units: list[dict], threshold: float) -> dict:
    groups = {}
    for kind in sorted({u['type'] for u in units}):
        subset = [u for u in units if u['type'] == kind]
        passed = sum((u['confidence']['score'] >= threshold for u in subset))
        groups[kind] = {'total': len(subset), 'pass': passed, 'below': len(subset) - passed, 'pass_percent': round(100 * passed / len(subset), 2)}
    passed = sum((u['confidence']['score'] >= threshold for u in units))
    return {'total': len(units), 'pass': passed, 'below': len(units) - passed, 'pass_percent': round(100 * passed / len(units), 2) if units else 0, 'by_type': groups}

def is_noise(unit: dict) -> bool:
    return bool(unit.get('is_noise_candidate')) or unit['type'] in NOISE_TYPES

def build_non_tables(original: list[dict], llm_threshold: float) -> tuple[dict, list[str]]:
    features = page_features_from_units(original)
    for feature in features.values():
        feature['known_high_risk_reason'] = None
    order_risks = detect_numbered_note_order_risk(original)
    refreshed = {}
    pending = []
    for unit in original:
        if unit['type'] == 'table':
            continue
        result = deepcopy(unit)
        result['confidence'] = score_unit(result, features, order_risks)
        result['llm_evidence'] = evidence_payload(result)
        result['qa_eligible'] = not is_noise(result)
        if is_noise(result):
            note = 'Skipped: header/footer/page number is not QA evidence.'
        elif should_run_llm_judge(result, llm_threshold):
            pending.append(unit['unit_id'])
            note = 'Pending refreshed non-table semantic judgment.'
        else:
            note = 'Skipped: rule score above trigger threshold with no high/critical issue.'
        result['llm_semantic_judge'] = default_llm_judge_stub(note)
        refreshed[unit['unit_id']] = result
    return (refreshed, pending)

def select_tables(original: list[dict], adaptive: list[dict], judgments: dict, threshold: float) -> tuple[list[dict], dict]:
    """Prefer a passing whole table, otherwise scored children, otherwise the low whole."""
    tables = {u['unit_id']: u for u in original if u['type'] == 'table'}
    if judgments.keys() != tables.keys():
        raise ValueError('Whole-table judgments must cover every original table exactly')
    children = {}
    for unit in adaptive:
        if unit['type'] == 'table_subunit':
            if unit['parent_unit_id'] not in tables:
                raise ValueError(f'Unknown subunit parent: {unit['parent_unit_id']}')
            children.setdefault(unit['parent_unit_id'], []).append(unit)
    selected = []
    selection = {'retained_high_whole': [], 'split_parents': [], 'low_whole_without_subunits': [], 'superseded_subunits': []}
    for uid, original_table in tables.items():
        judge = judgments[uid]
        score = judge.get('overall_score')
        if not isinstance(score, (int, float)) or not 0 <= score <= 1:
            raise ValueError(f'Missing/invalid whole-table score: {uid}')
        if score < threshold and uid in children:
            selection['split_parents'].append(uid)
            for old in children[uid]:
                unit = deepcopy(old)
                if unit['confidence']['score'] != unit['visual_judge']['overall_score']:
                    raise ValueError(f'Subunit score/judge mismatch: {unit['unit_id']}')
                selected.append(unit)
            continue
        unit = deepcopy(original_table)
        unit['visual_judge'] = deepcopy(judge)
        unit['confidence'] = dict(score=score, label='high' if score >= 0.82 else 'medium' if score >= 0.62 else 'low' if score >= 0.45 else 'very_low', method='whole_table_visual_judge', issues=deepcopy(judge.get('errors', [])), rationale=judge.get('rationale'))
        selected.append(unit)
        key = 'retained_high_whole' if score >= threshold else 'low_whole_without_subunits'
        selection[key].append(uid)
        selection['superseded_subunits'].extend((u['unit_id'] for u in children.get(uid, [])))
    return (selected, selection)
