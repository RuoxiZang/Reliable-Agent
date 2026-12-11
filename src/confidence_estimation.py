from __future__ import annotations
import argparse
import hashlib
import html.parser
import json
import os
import re
import time
from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from openai import AzureOpenAI, OpenAI
from src.paths import read_prompt
LLM_JUDGE_SYSTEM_PROMPT = read_prompt('non_table_system.txt')

@dataclass(frozen=True)
class AzureOpenAISettings:
    api_key: str
    endpoint: str
    api_version: str
    deployment: str
    temperature: float = 1.0
    max_tokens: int = 300
    max_retries: int = 3
    api_style: str = 'azure'
    base_url: str = ''

    @classmethod
    def from_env(cls) -> 'AzureOpenAISettings':
        return cls(api_key=os.getenv('AZURE_OPENAI_API_KEY', ''), endpoint=os.getenv('AZURE_OPENAI_ENDPOINT', ''), api_version=os.getenv('AZURE_OPENAI_API_VERSION', ''), deployment=os.getenv('AZURE_OPENAI_DEPLOYMENT', ''), temperature=float(os.getenv('AZURE_OPENAI_TEMPERATURE', '1')), max_tokens=int(os.getenv('AZURE_OPENAI_MAX_TOKENS', '300')), max_retries=int(os.getenv('AZURE_OPENAI_MAX_RETRIES', '3')), api_style=os.getenv('AZURE_OPENAI_API_STYLE', 'azure').strip().lower(), base_url=os.getenv('AZURE_OPENAI_BASE_URL', '').strip())

class GenerationCache:

    def __init__(self, path: Path) -> None:
        self.path = path
        if path.is_file():
            self.data = json.loads(path.read_text(encoding='utf-8'))
        else:
            self.data = {}

    def get(self, key: dict[str, Any]) -> str | None:
        return self.data.get(self._hash_key(key))

    def set(self, key: dict[str, Any], value: str) -> None:
        self.data[self._hash_key(key)] = value
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding='utf-8')

    @staticmethod
    def _hash_key(key: dict[str, Any]) -> str:
        encoded = json.dumps(key, sort_keys=True, ensure_ascii=False).encode('utf-8')
        return hashlib.sha256(encoded).hexdigest()

class AzureOpenAIClient:

    def __init__(self, settings: AzureOpenAISettings, cache: GenerationCache | None=None) -> None:
        self.settings = settings
        self.cache = cache
        self._validate_settings()
        headers = {'Ocp-Apim-Subscription-Key': settings.api_key}
        if settings.api_style == 'openai_compatible':
            headers['api-key'] = settings.api_key
            self.client = OpenAI(api_key=settings.api_key, base_url=settings.base_url, default_headers=headers)
        else:
            self.client = AzureOpenAI(api_key=settings.api_key, azure_endpoint=settings.endpoint, api_version=settings.api_version, default_headers=headers)

    def generate(self, prompt: str, system_prompt: str | None=None, temperature: float | None=None, max_tokens: int | None=None) -> str:
        cache_key = {'deployment': self.settings.deployment, 'system_prompt': system_prompt or '', 'prompt': prompt, 'temperature': temperature if temperature is not None else self.settings.temperature, 'max_tokens': max_tokens if max_tokens is not None else self.settings.max_tokens}
        if self.settings.api_style == 'openai_compatible':
            cache_key.update(api_style=self.settings.api_style, base_url=self.settings.base_url)
        if self.cache is not None:
            cached = self.cache.get(cache_key)
            if cached is not None:
                return cached
        retries = self.settings.max_retries
        last_error = None
        for attempt in range(1, retries + 1):
            try:
                response = self.client.chat.completions.create(model=self.settings.deployment, temperature=temperature if temperature is not None else self.settings.temperature, max_tokens=max_tokens if max_tokens is not None else self.settings.max_tokens, messages=[{'role': 'system', 'content': system_prompt or LLM_JUDGE_SYSTEM_PROMPT}, {'role': 'user', 'content': prompt}])
                text = (response.choices[0].message.content or '').strip()
                if self.cache is not None:
                    self.cache.set(cache_key, text)
                return text
            except Exception as exc:
                last_error = exc
                if attempt == retries:
                    break
                time.sleep(min(2 ** attempt, 8))
        raise RuntimeError(f'Azure OpenAI generation failed after {retries} attempts: {last_error}') from last_error

    def _validate_settings(self) -> None:
        missing = []
        if self.settings.api_style not in {'azure', 'openai_compatible'}:
            raise ValueError('AZURE_OPENAI_API_STYLE must be azure or openai_compatible')
        if not self.settings.api_key:
            missing.append('AZURE_OPENAI_API_KEY')
        if self.settings.api_style == 'azure':
            if not self.settings.endpoint:
                missing.append('AZURE_OPENAI_ENDPOINT')
            if not self.settings.api_version:
                missing.append('AZURE_OPENAI_API_VERSION')
        elif not self.settings.base_url:
            missing.append('AZURE_OPENAI_BASE_URL')
        elif self.settings.base_url.rstrip('/').endswith('/chat/completions'):
            raise ValueError('AZURE_OPENAI_BASE_URL must be the API root, without /chat/completions')
        if not self.settings.deployment:
            missing.append('AZURE_OPENAI_DEPLOYMENT')
        if missing:
            joined = ', '.join(missing)
            raise ValueError(f'Missing Azure OpenAI configuration: {joined}')
BASE_CONFIDENCE_BY_TYPE = {'text': 0.9, 'paragraph_title': 0.88, 'index': 0.82, 'page_footnote': 0.82, 'table': 0.74, 'header': 0.55, 'footer': 0.45, 'page_number': 0.35}
NOISE_TYPES = {'page_header', 'page_footer', 'header', 'footer', 'page_number'}
KNOWN_RISK_FLAGS = {'p003_b0034': [('known_audit_duplicate_heading', "Heading text is duplicated: '4 Exclusive HSBC Jade Centres ...'.", 0.12)], 'p003_b0042': [('known_audit_split_table_row_label', "Table row label likely split: 'Foreign Currency' / 'Exchange Services'.", 0.18)], 'p009_b0003': [('known_audit_table_header_garble', 'Table header reconstruction is garbled around currency/account columns.', 0.24)], 'p020_b0003': [('known_audit_ocr_garble', 'Known OCR/table reconstruction artifacts in HSBC Premier table.', 0.22)], 'p021_b0003': [('known_audit_wrong_footnote_association', 'Footnotes 12-15 are associated with the left table but visually belong after the right-side notes.', 0.32)]}
KNOWN_HIGH_RISK_PAGES = {3: 'complex layout; known duplicated heading and split table row label', 9: 'known table header/OCR reconstruction issue', 16: 'very large multi-column credit-card table', 20: 'known HSBC Premier table OCR/subscript garble', 21: 'two printed pages on one physical page; known footnote/table association issue'}
OCR_GARBLE_PATTERNS = [(re.compile('<sub>[A-Za-z]+</sub>'), 'subscript_tag_inside_text', 'Subscript tags appear inside text; often indicates OCR/table reconstruction corruption.', 0.1), (re.compile('PasG|anSnBuCm|prévailing|intérest|remium|overdrat|liit|willtreat|willbe|willalso|tha an|forein|aount|suffient|omplete|dolars|Philipines', re.IGNORECASE), 'known_ocr_anomaly_token', 'Content contains tokens previously observed as OCR artifacts.', 0.12), (re.compile('[\\ufffd\\x00-\\x08\\x0b\\x0c\\x0e-\\x1f\\x7f-\\x9f]'), 'bad_unicode_or_control_character', 'Replacement/control characters found.', 0.2)]

class TableHTMLParser(html.parser.HTMLParser):

    def __init__(self) -> None:
        super().__init__()
        self.rows: list[list[dict[str, Any]]] = []
        self._row: list[dict[str, Any]] | None = None
        self._cell: dict[str, Any] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == 'tr':
            self._row = []
        elif tag in {'td', 'th'}:
            attr_dict = {key: value for key, value in attrs if value is not None}
            self._cell = {'text': '', 'attrs': attr_dict}

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell['text'] += data

    def handle_endtag(self, tag: str) -> None:
        if tag in {'td', 'th'} and self._cell is not None:
            self._cell['text'] = normalize_space(self._cell['text'])
            if self._row is not None:
                self._row.append(self._cell)
            self._cell = None
        elif tag == 'tr' and self._row is not None:
            self.rows.append(self._row)
            self._row = None

def normalize_space(value: str) -> str:
    return re.sub('\\s+', ' ', value).strip()

def clamp(value: float, lower: float=0.05, upper: float=0.99) -> float:
    return max(lower, min(upper, value))

def bbox_side(bbox: list[float] | None) -> str | None:
    if not bbox or len(bbox) < 4:
        return None
    center_x = (bbox[0] + bbox[2]) / 2
    return 'left' if center_x < 0.5 else 'right'

def is_wide_bbox(bbox: list[float] | None) -> bool:
    if not bbox or len(bbox) < 4:
        return False
    return bbox[0] < 0.25 and bbox[2] > 0.75

def safe_image_reference(image_source: Any) -> str | None:
    if not isinstance(image_source, str):
        return image_source
    if image_source.startswith('data:image'):
        return '[base64_image_omitted]'
    return image_source

def parse_table(content: str) -> tuple[list[list[dict[str, Any]]], dict[str, int]]:
    parser = TableHTMLParser()
    parser.feed(content)
    row_count = len(parser.rows)
    col_counts = [len(row) for row in parser.rows if row]
    max_cols = max(col_counts, default=0)
    rowspan_count = content.count('rowspan=')
    colspan_count = content.count('colspan=')
    return (parser.rows, {'row_count': row_count, 'max_col_count': max_cols, 'rowspan_count': rowspan_count, 'colspan_count': colspan_count})

def page_features_from_units(units: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    by_page: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for unit in units:
        page = unit.get('page')
        if isinstance(page, int):
            by_page[page].append(unit)
    features: dict[int, dict[str, Any]] = {}
    for page, page_units in by_page.items():
        page_number_count = sum((1 for unit in page_units if unit.get('type') == 'page_number'))
        table_count = sum((1 for unit in page_units if unit.get('type') == 'table'))
        footnote_count = sum((len(unit.get('footnotes') or []) for unit in page_units if unit.get('type') == 'table'))
        features[page] = {'page_number_count': page_number_count, 'table_count': table_count, 'table_footnote_count': footnote_count, 'has_multiple_printed_pages': page_number_count >= 2, 'known_high_risk_reason': KNOWN_HIGH_RISK_PAGES.get(page)}
    return features

def detect_numbered_note_order_risk(units: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    by_page: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for unit in units:
        page = unit.get('page')
        if isinstance(page, int):
            by_page[page].append(unit)
    risks: dict[int, dict[str, Any]] = {}
    for page, page_units in by_page.items():
        sequence: list[dict[str, Any]] = []
        for unit in sorted(page_units, key=lambda item: item.get('block_index', 0)):
            if unit.get('type') == 'table':
                for footnote_index, footnote in enumerate(unit.get('footnotes') or []):
                    content = normalize_space(str(footnote.get('content', '')))
                    match = re.match('^(\\d{1,2})(?:\\.|\\s)', content)
                    if match:
                        sequence.append({'number': int(match.group(1)), 'unit_id': unit.get('unit_id'), 'source': f'footnotes[{footnote_index}]', 'bbox': footnote.get('bbox'), 'content_preview': content[:120]})
            content = normalize_space(str(unit.get('content', '')))
            match = re.match('^(\\d{1,2})(?:\\.|\\s)', content)
            if match:
                sequence.append({'number': int(match.group(1)), 'unit_id': unit.get('unit_id'), 'source': 'content', 'bbox': unit.get('bbox'), 'content_preview': content[:120]})
        numbers = [item['number'] for item in sequence]
        for index in range(len(numbers) - 1):
            if numbers[index] >= 10 and numbers[index + 1] <= 3:
                risks[page] = {'sequence': numbers, 'first_break_index': index, 'items': sequence}
                break
    return risks

def add_issue(issues: list[dict[str, Any]], code: str, severity: str, penalty: float, message: str, evidence: Any=None) -> None:
    issues.append({'code': code, 'severity': severity, 'penalty': penalty, 'message': message, 'evidence': evidence})

def judge_table_footnote_association(unit: dict[str, Any], issues: list[dict[str, Any]]) -> None:
    table_bbox = unit.get('bbox')
    table_side = bbox_side(table_bbox)
    if is_wide_bbox(table_bbox):
        return
    for index, footnote in enumerate(unit.get('footnotes') or []):
        footnote_bbox = footnote.get('bbox')
        footnote_side = bbox_side(footnote_bbox)
        if table_side and footnote_side and (table_side != footnote_side):
            add_issue(issues, 'footnote_table_side_mismatch', 'critical', 0.3, 'Footnote bbox is in a different reading zone from the table bbox.', {'footnote_index': index, 'table_bbox': table_bbox, 'footnote_bbox': footnote_bbox, 'table_side': table_side, 'footnote_side': footnote_side, 'footnote_preview': normalize_space(str(footnote.get('content', '')))[:160]})

def judge_table_structure(unit: dict[str, Any], issues: list[dict[str, Any]]) -> dict[str, Any] | None:
    if unit.get('type') != 'table':
        return None
    content = str(unit.get('content', ''))
    rows, table_features = parse_table(content)
    if table_features['rowspan_count']:
        add_issue(issues, 'table_has_rowspan', 'medium', 0.04, 'Table HTML contains rowspan.', {'rowspan_count': table_features['rowspan_count']})
    if table_features['colspan_count']:
        add_issue(issues, 'table_has_colspan', 'medium', 0.04, 'Table HTML contains colspan.', {'colspan_count': table_features['colspan_count']})
    if table_features['max_col_count'] >= 10:
        add_issue(issues, 'many_table_columns', 'high', 0.1, 'Table has many columns and is structurally fragile.', {'max_col_count': table_features['max_col_count']})
    elif table_features['max_col_count'] >= 6:
        add_issue(issues, 'moderate_table_columns', 'medium', 0.05, 'Table has several columns.', {'max_col_count': table_features['max_col_count']})
    if len(content) > 6000:
        add_issue(issues, 'very_long_table_content', 'high', 0.12, 'Very long table content should not be trusted without source verification.', {'char_count': len(content)})
    elif len(content) > 3000:
        add_issue(issues, 'long_table_content', 'medium', 0.07, 'Long table content has elevated extraction risk.', {'char_count': len(content)})
    row_lengths = [len(row) for row in rows if row]
    if row_lengths:
        counts = Counter(row_lengths)
        common_count = counts.most_common(1)[0][1]
        inconsistent_count = len(row_lengths) - common_count
        if inconsistent_count >= max(3, len(row_lengths) // 3):
            add_issue(issues, 'inconsistent_table_row_shape', 'medium', 0.07, 'Many rows have different cell counts; row/column mapping may be unstable.', {'row_cell_count_distribution': dict(counts)})
    for first_row, second_row in zip(rows, rows[1:]):
        if len(first_row) < 2 or len(second_row) < 2:
            continue
        first_label = first_row[0]['text']
        second_label = second_row[0]['text']
        second_values = [cell['text'] for cell in second_row[1:]]
        if first_label and second_label and all((not value for value in second_values)) and (len(first_label.split()) <= 4) and (len(second_label.split()) <= 4):
            add_issue(issues, 'possible_split_row_label', 'high', 0.12, 'Adjacent table rows may be one semantic row split into two labels.', {'first_label': first_label, 'second_label': second_label})
            break
    judge_table_footnote_association(unit, issues)
    return table_features

def judge_text_quality(unit: dict[str, Any], issues: list[dict[str, Any]]) -> None:
    content = str(unit.get('content', ''))
    if not content.strip():
        add_issue(issues, 'empty_content', 'critical', 0.4, 'Unit content is empty.')
    for pattern, code, message, penalty in OCR_GARBLE_PATTERNS:
        if pattern.search(content):
            add_issue(issues, code, 'medium', penalty, message, {'content_preview': normalize_space(content)[:180]})
    compact = normalize_space(content)
    words = compact.split()
    if len(words) >= 4 and len(words) % 2 == 0:
        half = len(words) // 2
        if words[:half] == words[half:]:
            add_issue(issues, 'exact_internal_text_duplication', 'medium', 0.12, 'Unit content appears duplicated within itself.', {'content_preview': compact[:180]})

def evidence_payload(unit: dict[str, Any]) -> dict[str, Any]:
    """Fields safe to pass to LLM/retriever without base64 payloads."""
    return {'unit_id': unit.get('unit_id'), 'page': unit.get('page'), 'page_idx': unit.get('page_idx'), 'block_index': unit.get('block_index'), 'type': unit.get('type'), 'content': unit.get('content'), 'bbox': unit.get('bbox'), 'captions': unit.get('captions', []), 'footnotes': unit.get('footnotes', []), 'image_source': safe_image_reference(unit.get('image_source'))}

def truncate_text(value: Any, max_chars: int) -> str:
    text = str(value)
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + '...[truncated]'

def build_llm_judge_prompt(unit: dict[str, Any]) -> str:
    confidence = unit.get('confidence', {})
    payload = {'task': 'Judge whether this extracted PDF unit is reliable evidence for downstream QA.', 'unit': {'unit_id': unit.get('unit_id'), 'page': unit.get('page'), 'page_idx': unit.get('page_idx'), 'block_index': unit.get('block_index'), 'type': unit.get('type'), 'bbox': unit.get('bbox'), 'content': truncate_text(unit.get('content', ''), 4000), 'captions': unit.get('captions', []), 'footnotes': unit.get('footnotes', []), 'image_source': safe_image_reference(unit.get('image_source'))}, 'rule_based_confidence': {'score': confidence.get('score'), 'label': confidence.get('label'), 'issues': [{'code': issue.get('code'), 'severity': issue.get('severity'), 'message': issue.get('message'), 'evidence': issue.get('evidence')} for issue in confidence.get('issues', []) if issue.get('penalty', 0) > 0]}, 'judge_guidance': ['Low confidence if table row/column/header associations look unreliable.', 'Low confidence if footnotes appear associated with the wrong table or reading zone.', 'Low confidence if OCR artifacts make values, headers, or references hard to trust.', 'High confidence only for clean text/title units with stable provenance.']}
    return json.dumps(payload, ensure_ascii=False, indent=2)

def parse_llm_judge_response(text: str) -> dict[str, Any]:
    stripped = text.strip()
    if stripped.startswith('```'):
        stripped = re.sub('^```(?:json)?\\s*|\\s*```$', '', stripped, flags=re.IGNORECASE | re.DOTALL).strip()
    parsed = json.loads(stripped)
    score = clamp(float(parsed.get('score', 0.5)), 0.0, 1.0)
    label = parsed.get('label')
    if label not in {'high', 'medium', 'low', 'very_low'}:
        if score >= 0.82:
            label = 'high'
        elif score >= 0.62:
            label = 'medium'
        elif score >= 0.45:
            label = 'low'
        else:
            label = 'very_low'
    risks = parsed.get('detected_risks', [])
    if not isinstance(risks, list):
        risks = [str(risks)]
    return {'score': round(score, 3), 'label': label, 'rationale': str(parsed.get('rationale', '')), 'detected_risks': [str(item) for item in risks], 'raw_response': text}

def should_run_llm_judge(unit: dict[str, Any], max_rule_score: float) -> bool:
    confidence = unit.get('confidence', {})
    score = confidence.get('score')
    if isinstance(score, (int, float)) and score <= max_rule_score:
        return True
    return any((issue.get('severity') in {'critical', 'high'} and issue.get('penalty', 0) > 0 for issue in confidence.get('issues', [])))

def run_llm_semantic_judge(unit: dict[str, Any], client: AzureOpenAIClient, max_tokens: int=300) -> dict[str, Any]:
    prompt = build_llm_judge_prompt(unit)
    raw_text = client.generate(prompt=prompt, system_prompt=LLM_JUDGE_SYSTEM_PROMPT, temperature=1.0, max_tokens=max_tokens)
    parsed = parse_llm_judge_response(raw_text)
    return {'enabled': True, 'provider': 'azure_openai', 'score': parsed['score'], 'label': parsed['label'], 'rationale': parsed['rationale'], 'detected_risks': parsed['detected_risks'], 'raw_response': parsed['raw_response']}

def merge_rule_and_llm_confidence(confidence: dict[str, Any], llm_judge: dict[str, Any]) -> None:
    if not llm_judge.get('enabled') or llm_judge.get('score') is None:
        return
    rule_score = float(confidence['score'])
    llm_score = float(llm_judge['score'])
    final_score = min(rule_score, rule_score * 0.65 + llm_score * 0.35)
    final_score = round(clamp(final_score), 3)
    if final_score >= 0.82:
        final_label = 'high'
    elif final_score >= 0.62:
        final_label = 'medium'
    elif final_score >= 0.45:
        final_label = 'low'
    else:
        final_label = 'very_low'
    confidence['rule_score'] = rule_score
    confidence['llm_score'] = llm_score
    confidence['score'] = final_score
    confidence['label'] = final_label
    confidence['method'] = 'rule_based_v0+azure_llm_judge_v0'

def default_llm_judge_stub(note: str | None=None) -> dict[str, Any]:
    return {'enabled': False, 'score': None, 'label': None, 'rationale': None, 'detected_risks': [], 'note': note or 'Optional semantic judge hook. Not run because --enable-llm-judge was not provided.'}

def score_unit(unit: dict[str, Any], page_features: dict[int, dict[str, Any]], numbered_order_risks: dict[int, dict[str, Any]]) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    block_type = unit.get('type', 'unknown')
    page = unit.get('page')
    base_score = BASE_CONFIDENCE_BY_TYPE.get(block_type, 0.7)
    table_features = judge_table_structure(unit, issues)
    judge_text_quality(unit, issues)
    if unit.get('is_noise_candidate') or block_type in NOISE_TYPES:
        add_issue(issues, 'noise_candidate', 'low', 0.18, 'Header/footer/page number unit is usually not reliable QA evidence.')
    if isinstance(page, int):
        features = page_features.get(page, {})
        if features.get('has_multiple_printed_pages'):
            add_issue(issues, 'multiple_page_number_blocks', 'low', 0.04, 'Page has multiple printed page numbers; reading order may be fragile.', {'page_number_count': features.get('page_number_count')})
        if features.get('known_high_risk_reason'):
            add_issue(issues, 'known_high_risk_page', 'low', 0.04, features['known_high_risk_reason'])
        if page in numbered_order_risks and block_type == 'table':
            add_issue(issues, 'numbered_note_order_anomaly_on_page', 'high', 0.16, 'Numbered notes on this page appear out of reading order.', {'number_sequence': numbered_order_risks[page]['sequence'], 'first_break_index': numbered_order_risks[page]['first_break_index']})
    for code, message, penalty in KNOWN_RISK_FLAGS.get(str(unit.get('unit_id')), []):
        add_issue(issues, code, 'high', penalty, message)
    image_source = unit.get('image_source')
    if isinstance(image_source, str) and image_source.startswith('data:image'):
        add_issue(issues, 'base64_image_source_omitted_from_evidence', 'low', 0.0, 'image_source is base64 and is omitted from llm_evidence.', {'base64_length': len(image_source)})
    total_penalty = sum((issue['penalty'] for issue in issues))
    rule_score = clamp(base_score - total_penalty)
    severity_rank = {'critical': 4, 'high': 3, 'medium': 2, 'low': 1}
    max_severity = max((severity_rank.get(issue['severity'], 0) for issue in issues), default=0)
    if rule_score >= 0.82 and max_severity <= 1:
        label = 'high'
    elif rule_score >= 0.62 and max_severity <= 2:
        label = 'medium'
    elif rule_score >= 0.45 and max_severity <= 3:
        label = 'low'
    else:
        label = 'very_low'
    confidence = {'score': round(rule_score, 3), 'label': label, 'method': 'rule_based_v0', 'base_score': base_score, 'total_penalty': round(total_penalty, 3), 'issues': issues, 'features': {'content_char_count': len(str(unit.get('content', ''))), 'footnote_count': len(unit.get('footnotes') or []), 'caption_count': len(unit.get('captions') or []), 'bbox_side': bbox_side(unit.get('bbox')), 'is_table': block_type == 'table', 'table': table_features, 'page': page_features.get(page, {}) if isinstance(page, int) else {}}}
    return confidence
