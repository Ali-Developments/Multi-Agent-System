"""Real-browser integration evidence. No mock routes or scripted agent responses.

Run with --phase onboarding|chat|text|pdf|screens|voice. Authentication state
stays in ignored artifacts, never in the report or screenshots.
"""
import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path('artifacts/frontend')
ROOT.mkdir(parents=True, exist_ok=True)
STATE = ROOT / 'browser-state.json'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--phase', required=True)
    args = parser.parse_args()
    with sync_playwright() as p:
        browser = p.chromium.launch(channel='chrome', headless=True)
        context = browser.new_context(viewport={'width': 1440, 'height': 900},
                                      storage_state=str(STATE) if STATE.exists() else None)
        page = context.new_page()
        errors = []
        failed = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('response', lambda r: failed.append({'status': r.status, 'path': r.url.split('?')[0]})
                if r.status >= 400 and '/api/' in r.url else None)
        page.goto('http://127.0.0.1:5173/')
        page.wait_for_timeout(1500)
        if args.phase == 'onboarding':
            for w, h in [(1920, 1080), (1440, 900), (768, 1024), (390, 844)]:
                page.set_viewport_size({'width': w, 'height': h})
                page.screenshot(path=str(ROOT / f'onboarding-{w}.png'), full_page=True)
            page.set_viewport_size({'width': 1440, 'height': 900})
            page.get_by_label('Developer Display Name').fill('Frontend Integration Test 2026-11-29')
            page.get_by_role('button', name='Launch Virtual Workplace').click()
            page.get_by_role('heading', name='Engineering Repositories & Validated Scenarios').wait_for(timeout=30000)
            page.screenshot(path=str(ROOT / 'catalog-1440.png'), full_page=True)
            context.storage_state(path=str(STATE))
            # Scope the launch to the public setdefault scenario card.
            title = page.get_by_role('heading').filter(has_text='non-destructive default').first
            card = title.locator('xpath=ancestor::div[contains(@class,"rounded-xl")][1]')
            card.get_by_role('button', name='Start New Simulation Session').click()
            page.wait_for_url('http://127.0.0.1:5173/', timeout=240000)
            page.get_by_role('heading', name='Your solution').wait_for(timeout=30000)
        elif args.phase == 'resume':
            page.wait_for_function("document.querySelector('#active-session-select')?.value")
            page.goto('http://127.0.0.1:5173/')
            page.get_by_role('button', name='Resume onboarding').click()
            page.get_by_role('heading', name='Your solution').wait_for(timeout=240000)
        elif args.phase == 'chat':
            page.goto('http://127.0.0.1:5173/chat')
            for role, question in [('Project Manager', 'Please summarize my assigned task and the acceptance criteria. This is a labeled integration-test session.'), ('Senior Engineer', 'Inspect tinydb/operations.py and give a progressive hint about preserving existing falsey values in setdefault. Do not solve the whole task.')]:
                if (ROOT / f'chat-{role.replace(chr(32), chr(45))}.png').exists():
                    continue
                page.locator('.role-tabs button').nth(1 if role == 'Project Manager' else 2).click()
                page.locator('#chat-message').fill(question)
                page.get_by_role('button', name='Send message').click()
                page.get_by_role('button', name='Stop', exact=True).wait_for()
                page.get_by_role('button', name='Send message').wait_for(timeout=240000)
                page.screenshot(path=str(ROOT / f'chat-{role.replace(" ", "-")}.png'), full_page=True)
        elif args.phase == 'text':
            page.get_by_label('Solution text', exact=True).fill('INTEGRATION TEST ARTIFACT — incomplete attempt.\n```python\ndef setdefault(field, value):\n    def transform(doc):\n        if not doc.get(field):\n            doc[field] = value\n    return transform\n```\nNo unit tests have been written or executed.')
            page.get_by_role('button', name='Submit for review', exact=True).click()
            page.get_by_role('button', name='Submit revised solution', exact=True).wait_for(timeout=240000)
            page.screenshot(path=str(ROOT / 'text-review.png'), full_page=True)
        elif args.phase == 'pdf':
            if not page.get_by_text('Developer assessment · attempt 2').count():
                from scripts.verify_agents import _build_improved_solution_pdf
                pdf = ROOT / 'integration-test-solution.pdf'
                pdf.write_bytes(_build_improved_solution_pdf('setdefault'))
                page.get_by_role('button', name='Upload PDF', exact=True).click()
                page.get_by_label('Solution PDF', exact=True).set_input_files(str(pdf))
                page.get_by_role('button', name='Submit revised solution', exact=True).click()
            page.get_by_text('Developer assessment · attempt 2').wait_for(timeout=240000)
            page.screenshot(path=str(ROOT / 'pdf-review.png'), full_page=True)
        elif args.phase == 'voice':
            page.goto('http://127.0.0.1:5173/voice')
            page.locator('.voice-controls button').first.click()
            page.wait_for_timeout(12000)
            page.screenshot(path=str(ROOT / 'voice-connected.png'), full_page=True)
            leave = page.get_by_role('button', name='Leave room')
            if leave.count():
                leave.click()
        elif args.phase == 'screens':
            for w, h in [(1920, 1080), (1440, 900), (768, 1024), (390, 844)]:
                page.set_viewport_size({'width': w, 'height': h})
                for route in ['', 'projects', 'chat', 'performance', 'voice']:
                    page.goto('http://127.0.0.1:5173/' + route)
                    page.wait_for_selector('main h1', timeout=15000)
                    page.wait_for_timeout(1500)
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), f'Overflow {route} {w}'
                    page.screenshot(path=str(ROOT / f'{route or "workspace"}-{w}.png'), full_page=True)
        context.storage_state(path=str(STATE))
        report = {'phase': args.phase, 'browser_errors': errors, 'api_errors': failed, 'url': page.url,
                  'visible_alerts': page.get_by_role('alert').all_text_contents()}
        (ROOT / f'{args.phase}-report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
        print(json.dumps(report))
        browser.close()


if __name__ == '__main__':
    main()
