from __future__ import annotations
import argparse
import base64
import hashlib
import json
import sys
import time
import threading
from dataclasses import replace
from concurrent.futures import ThreadPoolExecutor, as_completed
from copy import deepcopy
from pathlib import Path
from src.confidence_estimation import AzureOpenAIClient, AzureOpenAISettings, score_unit, page_features_from_units, detect_numbered_note_order_risk
from src.env import load_dotenv

def save(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

class VisualClient:

    def __init__(self, settings: AzureOpenAISettings, directory: Path, max_tokens: int=6000):
        self.settings = settings
        self.directory = directory
        self.max_tokens = max_tokens
        directory.mkdir(parents=True, exist_ok=True)
        self.fatal_error = None
        self.fatal_event = threading.Event()

    def call(self, prompt: str, payload: dict, images: list[str], validator) -> dict:
        text = json.dumps(payload, ensure_ascii=False)
        key = hashlib.sha256(json.dumps([prompt, text, images, self.settings.deployment, 1.0]).encode()).hexdigest()
        path = self.directory / f'{key}.json'
        if path.exists():
            result = json.loads(path.read_text())
            validator(result)
            return result
        if self.fatal_event.is_set():
            raise RuntimeError(f'API batch halted after authentication/credit failure: {self.fatal_error}')
        client = AzureOpenAIClient(self.settings).client
        feedback = ''
        for attempt in range(3):
            raw = ''
            try:
                response = client.chat.completions.create(model=self.settings.deployment, temperature=1.0, max_tokens=self.max_tokens, messages=[{'role': 'system', 'content': prompt}, {'role': 'user', 'content': [{'type': 'text', 'text': text + feedback}, *[{'type': 'image_url', 'image_url': {'url': im, 'detail': 'high'}} for im in images]]}])
                if response.choices[0].finish_reason != 'stop':
                    raise ValueError(f'Incomplete response: {response.choices[0].finish_reason}')
                raw = (response.choices[0].message.content or '').strip()
                if raw.startswith('```'):
                    raw = raw.split('\n', 1)[1].rsplit('```', 1)[0].strip()
                result = json.loads(raw)
                validator(result)
                save(path, result)
                return result
            except Exception as exc:
                if raw and isinstance(exc, (ValueError, KeyError, TypeError)):
                    invalid_dir = self.directory / 'invalid'
                    invalid_dir.mkdir(exist_ok=True)
                    save(invalid_dir / f'{key}_{attempt}.json', {'error': str(exc), 'raw_response': raw})
                if getattr(exc, 'status_code', None) in {401, 403} or 'insufficient credit' in str(exc).lower():
                    self.fatal_error = str(exc)
                    self.fatal_event.set()
                    raise
                if attempt == 2:
                    raise
                if isinstance(exc, (ValueError, KeyError, TypeError)):
                    feedback = f'\nPrevious attempt failed validation: {exc}. Correct the JSON/index plan.'
                time.sleep(2 ** attempt)

def confidence(judge: dict, method: str) -> dict:
    score = judge.get('overall_score') if judge.get('assessable') else None
    label = 'unassessable' if score is None else 'high' if score >= 0.82 else 'medium' if score >= 0.62 else 'low' if score >= 0.45 else 'very_low'
    return {'score': score, 'label': label, 'method': method, 'issues': judge.get('errors', []), 'rationale': judge.get('rationale')}
import io
from src.confidence_estimation import AzureOpenAIClient, AzureOpenAISettings

def parse_result(raw: str) -> dict:
    raw = raw.strip()
    if raw.startswith('```'):
        raw = raw.split('\n', 1)[1].rsplit('```', 1)[0].strip()
    result = json.loads(raw)
    if not isinstance(result.get('assessable'), bool):
        raise ValueError('Missing boolean assessable')
    for field in ('body_score', 'overall_score'):
        score = result.get(field)
        if result['assessable']:
            if isinstance(score, bool) or not isinstance(score, (float, int)) or (not 0 <= score <= 1):
                raise ValueError(f'Invalid {field}: {score}')
        else:
            result[field] = None
    if not isinstance(result.get('errors'), list):
        raise ValueError('Missing error list')
    return result
