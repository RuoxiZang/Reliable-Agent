"""Interactive QA using the same full-context prompt as the current evaluation."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from src.confidence_estimation import AzureOpenAIClient, AzureOpenAISettings
from src.evaluate_qa import generate_json, prepare_answer_for_display, system_prompt_for_document
from src.env import load_dotenv
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONTEXT = ROOT / 'output/qa_context/llm_context_units_final.json'

class QAAgent:

    def __init__(self, context_path: Path=DEFAULT_CONTEXT):
        self.context_text = context_path.read_text(encoding='utf-8')
        context = json.loads(self.context_text)
        self.context_units = {u['unit_id']: u for u in context['units']}
        self.document = context.get('document', 'document.pdf')
        self.system_prompt = system_prompt_for_document(self.document)
        load_dotenv(ROOT / '.env')
        self.client = AzureOpenAIClient(AzureOpenAISettings.from_env())

    def ask(self, question: str) -> dict:
        if not question.strip():
            raise ValueError('Question must not be empty')
        prompt = 'Complete PDF extraction context:\n' + self.context_text + '\n\nUser question:\n' + question

        def validate(result):
            prepare_answer_for_display(result, self.context_units, self.document)
        result, _ = generate_json(self.client, prompt, self.system_prompt, validate, 6000)
        return result

def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--context', type=Path, default=DEFAULT_CONTEXT)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--question')
    mode.add_argument('--batch', type=Path, help='Benchmark JSON for batch QA and evaluation')
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'output/runs/qa')
    parser.add_argument('--workers', type=int, default=3)
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--dry-run', action='store_true', help='Validate batch inputs without API calls')
    parser.add_argument('--json', action='store_true', help='Show structured output including citations')
    args = parser.parse_args(argv)
    if args.workers < 1:
        parser.error('--workers must be positive')
    if args.batch:
        from src.evaluate_qa import main as evaluate
        batch_args = ['--context', str(args.context), '--questions', str(args.batch),
                      '--output-dir', str(args.output_dir), '--workers', str(args.workers)]
        if args.resume:
            batch_args.append('--resume')
        if args.dry_run:
            batch_args.append('--dry-run')
        evaluate(batch_args)
        return
    if args.dry_run or args.resume:
        parser.error('--dry-run and --resume require --batch')
    agent = QAAgent(args.context)

    def show(question):
        response = agent.ask(question)
        print(json.dumps(response, ensure_ascii=False, indent=2) if args.json else response['answer_text'])
    if args.question:
        show(args.question)
        return
    print('Full-context QA。输入 /quit 退出。')
    while True:
        try:
            question = input('\nQuestion: ').strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if question.lower() in {'/quit', 'quit', 'exit'}:
            break
        if question:
            try:
                show(question)
            except Exception as exc:
                print(f'API request failed: {exc}')
if __name__ == '__main__':
    main()
