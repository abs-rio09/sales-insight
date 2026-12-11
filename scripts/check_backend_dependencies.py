"""Fail closed if the installed direct dependencies do not match candidate pins.

Run after hash-locked installation. This is not a vulnerability scanner.
"""
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
expected: dict[str, str] = {}
for path in ('requirements.in', 'requirements-dev.in'):
    for line in (ROOT / 'backend' / path).read_text().splitlines():
        if not line.strip() or line.startswith(('#', '-r ', '-c ')):
            continue
        match = re.fullmatch(r'([\w.-]+)==([\w.-]+)', line)
        if match is None:
            raise SystemExit(f'Unexpected direct dependency declaration in {path}')
        name, wanted = match.groups()
        expected[name] = wanted
failures = []
for name, wanted in expected.items():
    try:
        actual = version(name)
    except PackageNotFoundError:
        actual = 'NOT INSTALLED'
    if actual != wanted:
        failures.append(f'{name}: expected {wanted}, found {actual}')
if failures:
    raise SystemExit('Backend direct dependency verification failed:\n' + '\n'.join(failures))
print(f'PASS {len(expected)} backend direct dependency pins match installed versions')
