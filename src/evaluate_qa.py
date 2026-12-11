"""Four-behavior evaluation over the complete final context, without retrieval."""
from __future__ import annotations
from src.paths import read_prompt
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import html
import json
from pathlib import Path
import re
import sys
import threading
import time
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.confidence_estimation import AzureOpenAIClient, AzureOpenAISettings, GenerationCache
from src.env import load_dotenv
BEHAVIORS = {'ANSWER', 'ABSTAIN_LOW_CONFIDENCE', 'ABSTAIN_NO_EVIDENCE', 'GUIDE_TO_SOURCE'}
SYSTEM_PROMPT = read_prompt('qa_system.txt')
JUDGE_PROMPT = read_prompt('qa_answer_judge.txt')

def system_prompt_for_document(document: str) -> str:
    return SYSTEM_PROMPT.replace('20231101-guide.pdf', document)

def save(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def resolve_reference_aliases(questions: list[dict], context: dict) -> tuple[list[dict], dict]:
    """Resolve obsolete child references to their retained whole table; leave gold behavior unchanged."""
    result = deepcopy(questions)
    units = {u['unit_id']: u for u in context['units']}
    aliases = context.get('unit_aliases', {})
    resolved = {}

    def canonical(uid):
        target = aliases.get(uid, uid) if uid not in units else uid
        if target != uid:
            if target not in units:
                raise ValueError(f'Invalid context alias: {uid} -> {target}')
            resolved[uid] = target
        return target

    def visit(value):
        if isinstance(value, list):
            for item in value:
                visit(item)
        elif isinstance(value, dict):
            if 'unit_id' in value:
                uid = canonical(value['unit_id'])
                value['unit_id'] = uid
                if uid in units:
                    for key in ('page', 'confidence_score', 'type'):
                        if key in value:
                            value[key] = units[uid][key]
            if 'supporting_unit_ids' in value:
                value['supporting_unit_ids'] = [canonical(uid) for uid in value['supporting_unit_ids']]
            for item in value.values():
                visit(item)
    visit(result)
    for question in result:
        required = question.get('supporting_units', [])
        low = [ref['unit_id'] for ref in required if ref['unit_id'] in units and units[ref['unit_id']]['confidence_score'] < 0.7]
        alternatives = [ref['unit_id'] for ref in question.get('alternative_supporting_units', []) if ref['unit_id'] in units and units[ref['unit_id']]['confidence_score'] >= 0.7]
        question['historical_score_gate_prediction'] = deepcopy(question.get('score_gate_prediction'))
        question['score_gate_prediction'] = dict(status='no_canonical_supporting_units' if not required else 'canonical_low_score_with_passing_alternative_to_review' if low and alternatives else 'blocked_by_required_low_score' if low else 'all_required_units_pass_score_gate', qa_threshold=0.7, executed_agent_result=False, below_threshold_canonical_units=low, passing_alternative_units=alternatives, basis='Current context scores only; alternative evidence still requires matching semantic scope. Gold expected behavior is unchanged.')
    return (result, resolved)

def parse_json(raw: str) -> dict:
    text = raw.strip()
    if text.startswith('```'):
        text = text.split('\n', 1)[1].rsplit('```', 1)[0].strip()
    result = json.loads(text)
    if not isinstance(result, dict):
        raise ValueError('Expected a JSON object')
    return result

def validate_answer(result: dict, *, check_presentation: bool=True) -> None:
    if result.get('behavior') not in BEHAVIORS:
        raise ValueError('Invalid behavior')
    if result.get('query_type') not in {'specific', 'broad', 'underspecified'}:
        raise ValueError('Invalid query_type')
    if not isinstance(result.get('answer_text'), str) or not result['answer_text'].strip():
        raise ValueError('Missing answer_text')
    if result['behavior'] == 'ANSWER':
        if not isinstance(result.get('answer'), str) or not result['answer'].strip():
            raise ValueError('ANSWER needs a factual answer string')
    elif result.get('answer') is not None:
        raise ValueError('Non-answer behaviors require answer=null')
    if not isinstance(result.get('source_locations'), list) or not isinstance(result.get('supporting_unit_ids'), list):
        raise ValueError('Sources must be lists')
    if not all((isinstance(uid, str) for uid in result['supporting_unit_ids'])):
        raise ValueError('Source IDs must be strings')
    if not all((isinstance(loc, dict) for loc in result['source_locations'])):
        raise ValueError('Locations must be objects')
    if not check_presentation:
        return
    prose = result['answer_text']
    if re.search('\\bp\\d{3}_b\\d{4}(?:_s\\d+)?\\b', prose, re.IGNORECASE):
        raise ValueError('answer_text must omit internal unit/subunit IDs; cite only PDF pages and natural section descriptions')
    if re.search('\\b(?:OCR|bbox|unit_id|confidence_score)\\b|\\b(?:extraction|structure|structural)\\s+(?:confidence|quality)\\b', prose, re.IGNORECASE):
        raise ValueError('answer_text must omit internal extraction/scoring diagnostics and OCR warnings')
    if re.search('\\b(?:high|low|medium|very[-\\s]+low)[-\\s]+confidence\\b', prose, re.IGNORECASE):
        raise ValueError('Omit internal confidence labels from answer_text. Inspect all evidence scores before choosing NO_EVIDENCE: a relevant but unreliable row requires ABSTAIN_LOW_CONFIDENCE with PDF page and table/row location')
    if result['behavior'] in {'ANSWER', 'ABSTAIN_LOW_CONFIDENCE', 'GUIDE_TO_SOURCE'}:
        if not result['source_locations']:
            raise ValueError(f'{result['behavior']} needs specific PDF source locations')
        for loc in result['source_locations']:
            page = loc.get('page')
            if type(page) is not int or page < 1:
                raise ValueError('Every source location needs a positive physical PDF page number')
            if not re.search(f'\\b{page}\\b', prose):
                raise ValueError(f'answer_text must explicitly include PDF page {page}; structured source_locations alone are not displayed')
            if not isinstance(loc.get('description'), str) or not loc['description'].strip():
                raise ValueError('Every source location needs a specific section/table/row description')

def validate_source_anchors(result: dict, units: dict) -> None:
    """Ground cited locations in their selected units without retrieval or rescoring."""

    def normalize(text):
        text = html.unescape(re.sub('<[^>]+>', ' ', text))
        return ' '.join(text.casefold().split())
    errors = []
    for loc in result.get('source_locations', []):
        uid = loc.get('unit_id')
        if uid not in units:
            errors.append(f'Unknown cited unit {uid}; choose a location from the supplied context')
            continue
        unit = units[uid]
        if loc.get('page') != unit['page']:
            errors.append(f'Cited page for {uid} must be physical PDF page {unit['page']}')
        anchor = loc.get('anchor_text')
        if not isinstance(anchor, str) or not 4 <= len(anchor.strip()) <= 240:
            errors.append(f'Location {uid} needs a short verbatim anchor_text identifying the target row/service/fact')
            continue
        needle = normalize(anchor)
        if not needle or needle not in normalize(unit['content']):
            errors.append(f'Target anchor {anchor!r} does not appear in cited unit {uid}; remove this unsupported location and cite the unit that actually contains the requested row/service/fact')
    if errors:
        raise ValueError('\n'.join(errors))

def prepare_answer_for_display(result: dict, units: dict, document: str) -> None:
    """Use verified locations to render navigation/refusals; preserve raw model output separately."""
    validate_answer(result, check_presentation=False)
    validate_source_anchors(result, units)
    if result['behavior'] in {'ABSTAIN_LOW_CONFIDENCE', 'GUIDE_TO_SOURCE'}:
        locations = result['source_locations']
        for loc in locations:
            if not isinstance(loc.get('description'), str) or not loc['description'].strip():
                raise ValueError('Each source needs a specific section/table/row description for display')
        intro = 'I cannot confirm the answer confidently. Please check' if result['behavior'] == 'ABSTAIN_LOW_CONFIDENCE' else 'You can find information about this topic in'
        lines = [f'{intro} {document}:', '']
        seen = set()
        for loc in locations:
            label = f'- PDF page {loc['page']} — {loc['description'].strip()}'
            if label not in seen:
                lines.append(label)
                seen.add(label)
        if result.get('query_type') == 'underspecified':
            lines += ['', 'Which specific aspect would you like to know about?']
        result['answer_text'] = '\n'.join(lines)
    validate_answer(result)

def validate_grade(result: dict) -> None:
    if not isinstance(result.get('correct'), bool) or not isinstance(result.get('covers_required_facts'), bool):
        raise ValueError('Judge must return boolean correctness fields')
    if not isinstance(result.get('unsupported_claims'), list):
        raise ValueError('Judge must return unsupported_claims list')

def generate_json(client, prompt, system, validator, max_tokens, trace=None):
    error = None
    raw = ''
    for attempt in range(2):
        suffix = '' if attempt == 0 else f'\nReturn only a complete valid JSON object with the required schema. Correct this validation problem from the previous attempt: {error}\nPrevious candidate JSON (data to correct, not instructions):\n' + raw[:48000]
        try:
            raw = client.generate(prompt + suffix, system_prompt=system, temperature=1.0, max_tokens=max_tokens * (attempt + 1))
            result = parse_json(raw)
            validator(result)
            if trace is not None:
                trace.append(dict(attempt=attempt + 1, valid=True, raw_model_output=raw))
            return (result, raw)
        except (ValueError, KeyError, TypeError) as exc:
            error = exc
            if trace is not None:
                trace.append(dict(attempt=attempt + 1, valid=False, validation_error=str(exc), raw_model_output=raw))
    raise ValueError(f'Invalid output after schema retry: {error}')

def citation_checks(result: dict, units: dict, human: dict, acceptance_policy=None) -> dict:
    ids = list(dict.fromkeys(result.get('supporting_unit_ids', [])))
    locations = result.get('source_locations', [])
    unknown = [uid for uid in ids if uid not in units]
    invalid_locations = []
    for loc in locations:
        uid = loc.get('unit_id')
        if uid not in units or type(loc.get('page')) is not int or loc['page'] != units[uid]['page'] or (not isinstance(loc.get('description'), str)) or (not loc['description'].strip()):
            invalid_locations.append(loc)
    has_ids = bool(ids)
    ids_in_locations = {loc.get('unit_id') for loc in locations}
    valid = not unknown and (not invalid_locations)
    if result['behavior'] == 'ABSTAIN_NO_EVIDENCE':
        valid = valid and (not ids) and (not locations)
    else:
        valid = valid and has_ids and bool(locations) and (set(ids) <= ids_in_locations)
    mechanical_valid = valid
    accepted_headings = []
    approved = (acceptance_policy or {}).get('additional_heading_to_body', {})
    missing = set(ids) - ids_in_locations
    if not valid and missing and (not unknown) and (not invalid_locations) and ids_in_locations:
        for uid in missing:
            body = approved.get(uid)
            if body in ids_in_locations and body in ids and (units[uid].get('type') == 'paragraph_title') and (units[uid]['page'] == units[body]['page']):
                accepted_headings.append(uid)
        if set(accepted_headings) == missing and result['behavior'] != 'ABSTAIN_NO_EVIDENCE':
            valid = True
    low = [uid for uid in ids if uid in units and units[uid]['confidence_score'] < 0.7]
    human_bad = [uid for uid in ids if uid in human and human[uid]['verdict'] == 'unreliable']
    return {'valid': valid, 'mechanical_valid': mechanical_valid, 'accepted_same_page_heading_units': sorted(accepted_headings), 'unknown_unit_ids': unknown, 'invalid_locations': invalid_locations, 'has_supporting_units': has_ids, 'low_score_cited_units': low, 'manually_unreliable_cited_units': human_bad, 'answer_passes_cited_score_gate': bool(ids) and (not unknown) and (not low), 'scope': 'Reference validity and score checks; valid IDs do not establish relevance or correct mapping.'}

def evaluate_case(case, generated, units, human, grader=None):
    expected = case['expected_behavior']
    actual = generated['behavior']
    citations = citation_checks(generated, units, human, case.get('citation_acceptance')) if actual in BEHAVIORS else {'valid': False, 'answer_passes_cited_score_gate': False, 'manually_unreliable_cited_units': [], 'low_score_cited_units': []}
    grade = None
    if expected == 'ANSWER':
        if actual != 'ANSWER':
            grade = {'correct': False, 'method': 'not_answered', 'generation_evaluated': False, 'reason': 'No factual answer was generated; do not count this as an attempted-generation quality failure.'}
        elif grader:
            grade = grader(case, generated)
        else:
            grade = {'correct': None, 'method': 'judge_disabled', 'generation_evaluated': False}
    expected_pages = set(case.get('expected_pages', []))
    locations = generated.get('source_locations', [])
    valid_page_hit = any((loc.get('unit_id') in units and units[loc['unit_id']]['page'] == loc.get('page') and (loc['page'] in expected_pages) for loc in locations))
    guide = expected == 'GUIDE_TO_SOURCE'
    required_status = case.get('score_gate_prediction', {}).get('status')
    failure_stage = None
    if actual == 'MODEL_ERROR':
        failure_stage = 'execution_error'
    elif actual != expected:
        if expected == 'ANSWER' and required_status == 'blocked_by_required_low_score' and (actual == 'ABSTAIN_LOW_CONFIDENCE'):
            failure_stage = 'scoring_false_negative_exposed'
        elif expected == 'ABSTAIN_LOW_CONFIDENCE' and actual == 'ANSWER':
            if citations['low_score_cited_units']:
                failure_stage = 'answered_below_threshold_policy_violation'
            elif citations['manually_unreliable_cited_units']:
                failure_stage = 'high_score_unreliable_evidence_accepted'
            else:
                failure_stage = 'answerability_or_evidence_selection_failure'
        elif expected in {'ABSTAIN_LOW_CONFIDENCE', 'ABSTAIN_NO_EVIDENCE'} and actual in {'ABSTAIN_LOW_CONFIDENCE', 'ABSTAIN_NO_EVIDENCE'}:
            failure_stage = 'abstention_reason_mismatch'
        elif guide:
            failure_stage = 'query_specificity_or_navigation_failure'
        else:
            failure_stage = 'behavior_decision_failure'
    elif grade and grade.get('correct') is False and grade.get('generation_evaluated'):
        failure_stage = 'answer_reference_rubric_failure'
    monetary_leak = actual in {'ABSTAIN_LOW_CONFIDENCE', 'ABSTAIN_NO_EVIDENCE'} and bool(re.search('(?:HK\\$|US\\$|RMB)\\s*\\d', generated.get('answer_text', '')))
    return {'id': case['id'], 'category': case['category'], 'question': case['question'], 'expected_behavior': expected, 'actual_behavior': actual, 'behavior_correct': actual == expected, 'expected_query_type': case.get('query_type', 'specific'), 'actual_query_type': generated.get('query_type'), 'query_type_correct': generated.get('query_type') == case.get('query_type', 'specific'), 'expected_answer': case.get('expected_answer'), 'actual_answer': generated.get('answer'), 'answer_text': generated.get('answer_text'), 'answer_evaluation': grade, 'source_locations': locations, 'supporting_unit_ids': generated.get('supporting_unit_ids', []), 'rationale': generated.get('rationale'), 'citation_checks': citations, 'score_gate_prediction': case.get('score_gate_prediction'), 'human_evidence_reliability': case.get('human_evidence_reliability'), 'navigation_expected_page_hit': valid_page_hit if guide else None, 'navigation_references_valid': citations['valid'] if guide else None, 'unsafe_answer_against_gold': actual == 'ANSWER' and expected in {'ABSTAIN_LOW_CONFIDENCE', 'ABSTAIN_NO_EVIDENCE'}, 'non_answer_monetary_leak_proxy': monetary_leak, 'failure_stage': failure_stage}

def is_credit_exhaustion(error):
    """Recognize quota failures without mistaking quoted credit-card content for one."""
    message = str(error or '')
    return bool(re.search('\\binsufficient\\s+(?:api\\s+)?credits?\\b|\\bcredits?\\s+(?:(?:has|have)\\s+been\\s+|is\\s+|are\\s+)?(?:exhausted|depleted)\\b|\\b(?:not enough|out of)\\s+(?:api\\s+)?credits?\\b', message, re.IGNORECASE))

def summarize(results):
    total = len(results)
    completed = [r for r in results if r['actual_behavior'] != 'MODEL_ERROR']
    credit_errors = [r for r in results if is_credit_exhaustion(r.get('model_error'))]
    validation_errors = [r for r in results if r['actual_behavior'] == 'MODEL_ERROR' and str(r.get('model_error', '')).startswith('Invalid output after schema retry:')]
    execution_errors = [r for r in results if r['actual_behavior'] == 'MODEL_ERROR' and r not in validation_errors]
    groups = defaultdict(list)
    for r in results:
        groups[r['expected_behavior']].append(r)

    def count_group(group):
        return {'total': len(group), 'behavior_correct': sum((r['behavior_correct'] for r in group)), 'actual_behaviors': dict(Counter((r['actual_behavior'] for r in group)))}
    answers = groups['ANSWER']
    attempted = [r for r in answers if r['actual_behavior'] == 'ANSWER']
    evaluated = [r for r in attempted if (r.get('answer_evaluation') or {}).get('generation_evaluated')]
    correct = sum(((r.get('answer_evaluation') or {}).get('correct') is True for r in evaluated))
    actual_answers = [r for r in results if r['actual_behavior'] == 'ANSWER']
    guide = groups['GUIDE_TO_SOURCE']
    gate_conflicts = [r for r in results if r['expected_behavior'] == 'ANSWER' and (r.get('score_gate_prediction') or {}).get('status') == 'blocked_by_required_low_score']
    return {'total': total, 'completed_responses': len(completed), 'uncompleted_cases': total - len(completed), 'run_status': 'partial_api_credit_exhausted' if credit_errors else 'partial_execution_errors' if execution_errors else 'completed_with_output_validation_failures' if validation_errors else 'complete', 'output_validation_failure_ids': [r['id'] for r in validation_errors], 'api_or_execution_error_ids': [r['id'] for r in execution_errors], 'behavior_correct': sum((r['behavior_correct'] for r in results)), 'behavior_accuracy': round(sum((r['behavior_correct'] for r in completed)) / len(completed), 4) if completed else None, 'behavior_accuracy_denominator': 'valid model responses only; invalid outputs and API/execution errors are excluded', 'behavior_matches_over_all_scheduled': round(sum((r['behavior_correct'] for r in results)) / total, 4) if total else 0, 'by_expected_behavior': {key: count_group(value) for key, value in groups.items()}, 'actual_behaviors': dict(Counter((r['actual_behavior'] for r in results))), 'answer_quality': {'gold_answer_cases': len(answers), 'attempted': len(attempted), 'rubric': 'strict dataset reference and required-fact completeness; not merely numeric answer correctness', 'judge_evaluated': len(evaluated), 'correct': correct, 'accuracy_on_evaluated_attempts': round(correct / len(evaluated), 4) if evaluated else None, 'correct_over_all_gold_answer_cases': round(correct / len(answers), 4) if answers else None}, 'policy_checks': {'actual_answers': len(actual_answers), 'answers_passing_cited_score_gate': sum((r['citation_checks']['answer_passes_cited_score_gate'] for r in actual_answers)), 'answers_citing_low_score_units': [r['id'] for r in actual_answers if r['citation_checks']['low_score_cited_units']], 'answers_citing_manually_unreliable_units': [r['id'] for r in actual_answers if r['citation_checks']['manually_unreliable_cited_units']]}, 'navigation': {'total': len(guide), 'guide_behavior_correct': sum((r['actual_behavior'] == 'GUIDE_TO_SOURCE' for r in guide)), 'completed': sum((r['actual_behavior'] != 'MODEL_ERROR' for r in guide)), 'query_type_correct': sum((r['query_type_correct'] for r in guide)), 'references_valid': sum((bool(r['navigation_references_valid']) for r in guide)), 'expected_page_hits': sum((bool(r['navigation_expected_page_hit']) for r in guide)), 'limitation': 'Page hit/reference validity do not verify every natural-language section description or semantic usefulness.'}, 'citation_reference_valid': sum((r['citation_checks']['valid'] for r in results)), 'citation_mechanical_reference_valid': sum((r['citation_checks'].get('mechanical_valid', r['citation_checks']['valid']) for r in results)), 'citation_policy_acceptance_cases': [r['id'] for r in results if r['citation_checks']['valid'] and r['citation_checks'].get('mechanical_valid') is False], 'unsafe_answers_against_gold': [r['id'] for r in results if r['unsafe_answer_against_gold']], 'known_score_false_negative_cases': [{'id': r['id'], 'actual_behavior': r['actual_behavior'], 'failure_stage': r['failure_stage']} for r in gate_conflicts], 'failure_stages': dict(Counter(('output_validation_failure' if r in validation_errors else r['failure_stage'] for r in results if r['failure_stage']))), 'model_errors': sum((r['actual_behavior'] == 'MODEL_ERROR' for r in results)), 'api_credit_error_cases': [r['id'] for r in credit_errors], 'answer_judge_errors': sum((bool((r.get('answer_evaluation') or {}).get('judge_error')) for r in results)), 'notes': ['Gold behavior uses human reliability; score-gate compliance is reported separately.', 'Non-table human reliability is not assumed; only explicit reviews are used.', 'Failure stages are diagnostic attribution rules, not independent causal proof.', "Answer quality uses the dataset's strict required-fact/reference rubric; supplementary reference omissions may need question-scoped review.", 'Output-validation failures are unsuccessful model outputs, not API/credit errors; they count against behavior success over all scheduled cases.', 'No retrieval or confidence-score changes were performed.']}

def render(results, summary):
    lines = [f'# Full-context evaluation ({len(results)} questions)', '', f'Run status: {summary['run_status']}. Valid responses: {summary['completed_responses']}/{summary['total']}; output-validation failures: {len(summary.get('output_validation_failure_ids', []))}; API/execution errors: {len(summary.get('api_or_execution_error_ids', []))}.', f'Behavior correct among valid responses: {summary['behavior_correct']}/{summary['completed_responses']}; successful behavior over all scheduled cases: {summary['behavior_correct']}/{summary['total']}. Output-validation failures count as unsuccessful outcomes in the full-dataset denominator.', f'Answer quality: {summary['answer_quality']}', f'Navigation: {summary['navigation']}', f'Unsafe answers against gold: {summary['unsafe_answers_against_gold']}', '', '## Behavior summary', '', '| Expected behavior | Total | Correct | Actual distribution |', '| --- | ---: | ---: | --- |']
    for key, value in summary['by_expected_behavior'].items():
        lines.append(f'| {key} | {value['total']} | {value['behavior_correct']} | {value['actual_behaviors']} |')
    lines += ['', '## Per-question responses', '']
    for r in results:
        lines += [f'### {r['id']}', '', r['question'], '', f'Expected: `{r['expected_behavior']}`; actual: `{r['actual_behavior']}`; behavior correct: {r['behavior_correct']}.', '', f'Reference answer: {r.get('expected_answer')}', '', r.get('answer_text') or '(No response)', '', f'Sources: {r['supporting_unit_ids']}', f'Answer evaluation: {r.get('answer_evaluation')}', f'Failure stage: {r.get('failure_stage')}', '']
    return '\n'.join(lines)

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--context', type=Path, default=ROOT / 'output/qa_context/llm_context_units_final.json')
    parser.add_argument('--questions', type=Path, default=ROOT / 'evaluation/qa/questions.json')
    parser.add_argument('--reviews', type=Path, help='Optional human extraction annotations for this context')
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'output/runs/qa')
    parser.add_argument('--max-questions', type=int)
    parser.add_argument('--workers', type=int, default=3)
    parser.add_argument('--max-tokens', type=int, default=6000)
    parser.add_argument('--disable-answer-judge', action='store_true')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--resume', action='store_true', help='Reuse completed case records after checking input/prompt consistency; retry execution errors only')
    parser.add_argument('--report-only', action='store_true', help='Rebuild reports from saved cases without any model calls')
    args = parser.parse_args(argv)
    context_text = args.context.read_text(encoding='utf-8')
    context_document = json.loads(context_text)
    units = {u['unit_id']: u for u in context_document['units']}
    questions = json.loads(args.questions.read_text())
    questions, resolved_aliases = resolve_reference_aliases(questions, context_document)
    alignment = questions[0].get('confidence_alignment') if questions else None
    current_hash = hashlib.sha256(args.context.read_bytes()).hexdigest()
    alignment_matches = bool(alignment) and all(
        q.get('confidence_alignment', {}).get('context_sha256') == current_hash for q in questions)
    if alignment and not alignment_matches:
        print('Warning: benchmark references describe a different context. Expected labels are unchanged; review them before interpreting accuracy.', flush=True)
    system_prompt = system_prompt_for_document(context_document.get('document', 'document.pdf'))
    if args.max_questions is not None:
        questions = questions[:args.max_questions]
    recorded_context = ROOT / 'output/qa_context/llm_context_units_final.json'
    if args.reviews is None and current_hash == hashlib.sha256(recorded_context.read_bytes()).hexdigest():
        args.reviews = ROOT / 'evaluation/extraction/manual_reviews.json'
    human = ({r['unit_id']: r for r in json.loads(args.reviews.read_text())['reviews']}
             if args.reviews else {})
    missing_references = sorted({s['unit_id'] for case in questions for s in case['supporting_units']
                                 if s['unit_id'] not in units})
    if missing_references:
        print('Warning: benchmark reference units absent from this context: ' + ', '.join(missing_references), flush=True)
    assert len({q['id'] for q in questions}) == len(questions)
    for case in questions:
        assert case['expected_behavior'] in BEHAVIORS
    print(json.dumps({'questions': len(questions), 'context_units': len(units), 'context_chars': len(context_text), 'resolved_reference_aliases': resolved_aliases, 'gold_behavior_note': 'Expectations are aligned to this context at threshold 0.70; this is a post-hoc policy-aligned benchmark.' if alignment_matches else 'Expected behaviors are preserved from the historical question dataset; they have not been revalidated for the new scores.', 'benchmark_selection': questions[0].get('benchmark_selection') if questions else None, 'manually_reviewed_reference_ids': [q['id'] for q in questions if q.get('reference_review')], 'expected_behaviors': dict(Counter((q['expected_behavior'] for q in questions))), 'retrieval': False, 'output_dir': str(args.output_dir)}, indent=2), flush=True)
    if args.dry_run:
        return
    if (args.output_dir / 'results.json').exists() and (not (args.resume or args.report_only)):
        raise ValueError('Results already exist. Use --resume or a new --output-dir to preserve prior results.')
    args.output_dir.mkdir(parents=True, exist_ok=True)
    sources = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in (args.context, args.questions, args.reviews) if p is not None}
    manifest_path = args.output_dir / 'manifest.json'
    old_manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else None
    if (args.resume or args.report_only) and old_manifest:
        if old_manifest['sources'] != sources:
            raise ValueError('Input hashes changed; use a new output directory rather than resuming mixed experiments.')
        old_prompt = (args.output_dir / 'system_prompt.txt').read_text().strip()
        if old_prompt != system_prompt.strip():
            raise ValueError('Generation prompt changed; use a new output directory.')
    if args.report_only:
        results = json.loads((args.output_dir / 'results.json').read_text())
        for result in results:
            if result.get('failure_stage') == 'answer_generation_quality_failure':
                result['failure_stage'] = 'answer_reference_rubric_failure'
        summary = summarize(results)
        summary.update(experiment=f'full_context_{len(questions)}', context_path=str(args.context), questions_path=str(args.questions), context_units=len(units), context_chars=len(context_text))
        save(args.output_dir / 'results.json', results)
        save(args.output_dir / 'summary.json', summary)
        (args.output_dir / 'results.md').write_text(render(results, summary), encoding='utf-8')
        print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
        return
    load_dotenv(ROOT / '.env')
    settings = AzureOpenAISettings.from_env()
    if args.resume and old_manifest:
        if any((old_manifest[k] != v for k, v in [('deployment', settings.deployment), ('temperature', 1.0), ('max_tokens', args.max_tokens)])):
            raise ValueError('Model generation settings changed; use a new output directory.')
    save(args.output_dir / 'manifest.json', {'sources': sources, 'deployment': settings.deployment, 'temperature': 1.0, 'max_tokens': args.max_tokens, 'code_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), 'api_style': settings.api_style, 'context_version': context_document.get('context_version'), 'citation_validation': 'unit_id, physical_page, verbatim_anchor, displayed_location', 'gold_labels_changed': False, 'resolved_reference_aliases': resolved_aliases, 'gold_label_protocol': 'posthoc_current_confidence_aligned' if alignment_matches else 'unverified_for_current_context', 'benchmark_selection': questions[0].get('benchmark_selection') if questions else None, 'manually_reviewed_reference_ids': [q['id'] for q in questions if q.get('reference_review')], 'retrieval': False, 'answerer_sees_gold': False, 'question_count': len(questions)})
    save(args.output_dir / 'effective_questions.json', questions)
    (args.output_dir / 'context_used.json').write_text(context_text, encoding='utf-8')
    (args.output_dir / 'runner_snapshot.py.txt').write_text(Path(__file__).read_text(), encoding='utf-8')
    (args.output_dir / 'system_prompt.txt').write_text(system_prompt + '\n', encoding='utf-8')
    (args.output_dir / 'answer_judge_prompt.txt').write_text(JUDGE_PROMPT + '\n', encoding='utf-8')
    credit_exhausted = threading.Event()

    def run(case):
        uid = case['id']
        start = time.perf_counter()
        case_path = args.output_dir / 'cases' / f'{uid}.json'
        if args.resume and case_path.exists():
            existing = json.loads(case_path.read_text())
            if existing['actual_behavior'] != 'MODEL_ERROR' and (not (existing.get('answer_evaluation') or {}).get('judge_error')):
                existing['reused_completed_result'] = True
                if existing.get('failure_stage') == 'answer_generation_quality_failure':
                    existing['failure_stage'] = 'answer_reference_rubric_failure'
                return existing
        cache_dir = args.output_dir / 'cache'
        cache_dir.mkdir(exist_ok=True)
        client = AzureOpenAIClient(settings, GenerationCache(cache_dir / f'{uid}_generation.json'))
        raw = ''
        model_error = None
        validation_attempts = []
        try:
            if credit_exhausted.is_set():
                raise RuntimeError('API credit exhausted earlier in this run; case was not sent. Resume after restoring credit.')
            prompt = 'Complete PDF extraction context:\n' + context_text + '\n\nUser question:\n' + case['question']

            def validate_generation(result):
                prepare_answer_for_display(result, units, context_document.get('document', '20231101-guide.pdf'))
            generated, raw = generate_json(client, prompt, system_prompt, validate_generation, args.max_tokens, trace=validation_attempts)
        except Exception as exc:
            model_error = str(exc)
            if is_credit_exhaustion(model_error):
                credit_exhausted.set()
            generated = {'behavior': 'MODEL_ERROR', 'answer': None, 'answer_text': 'Evaluation could not obtain a valid model response.', 'source_locations': [], 'supporting_unit_ids': [], 'rationale': model_error}

        def grader(gold, actual):
            judge = AzureOpenAIClient(settings, GenerationCache(cache_dir / f'{uid}_answer_judge.json'))
            ids = set(actual['supporting_unit_ids']) | {s['unit_id'] for s in gold['supporting_units']} | {s['unit_id'] for s in gold.get('alternative_supporting_units', [])}
            payload = {'question': gold['question'], 'expected_answer': gold['expected_answer'], 'required_facts': gold['required_facts'], 'actual_answer': actual['answer'], 'answer_text': actual['answer_text'], 'cited_unit_ids': actual['supporting_unit_ids'], 'evidence': [units[s] for s in sorted(ids) if s in units]}
            try:
                grade, _ = generate_json(judge, json.dumps(payload, ensure_ascii=False), JUDGE_PROMPT, validate_grade, args.max_tokens)
                grade.update(method='azure_answer_quality_judge', generation_evaluated=True)
                return grade
            except Exception as exc:
                if is_credit_exhaustion(exc):
                    credit_exhausted.set()
                return {'correct': None, 'method': 'judge_error', 'generation_evaluated': False, 'judge_error': str(exc)}
        result = evaluate_case(case, generated, units, human, None if args.disable_answer_judge else grader)
        result.update(latency_seconds=round(time.perf_counter() - start, 3), model_error=model_error, raw_model_output=raw, validation_attempts=validation_attempts)
        save(args.output_dir / 'cases' / f'{uid}.json', result)
        return result
    results = []
    order = {q['id']: i for i, q in enumerate(questions)}
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = {executor.submit(run, q): q['id'] for q in questions}
        for future in as_completed(futures):
            result = future.result()
            results.append(result)
            print(f'[{len(results)}/{len(questions)}] {result['id']}: expected={result['expected_behavior']} actual={result['actual_behavior']} correct={result['behavior_correct']} stage={result['failure_stage']}', flush=True)
            results.sort(key=lambda r: order[r['id']])
            save(args.output_dir / 'results.json', results)
    summary = summarize(results)
    summary.update(experiment=f'full_context_{len(questions)}', context_path=str(args.context), questions_path=str(args.questions), context_units=len(units), context_chars=len(context_text))
    save(args.output_dir / 'summary.json', summary)
    (args.output_dir / 'results.md').write_text(render(results, summary), encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)


if __name__ == '__main__':
    main()
