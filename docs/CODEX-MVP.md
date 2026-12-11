# Codex handoff: metadata and heavy MVP tasks

Only `abs-rio09/sales-insight`. Use the existing ChatGPT account login; do not
configure an API key, purchase capacity, or use paid APIs/services. No main push,
force push, rebase of shared branches or self-merge. Preserve local uncommitted
work; prefer a separate clean checkout/worktree for implementation.

Read AGENTS.md, PRD.md, docs/architecture.md, docs/FOUNDATION-GATES.md and the exact
issue before edits. Current owner instructions override older scope/authorization
entries. Claude owns CI and repo hygiene. Protected: backend-ci.yml, .gitattributes,
.gitignore, backend/requirements*.txt, existing data/*.csv. If new packages or a
workflow change is necessary, document the blocker for Claude; do not work around it.

## A. Complete real milestone metadata (no code or settings changes)

The 22 issues and their labels already exist. The connector could create issues
but not milestones. The following idempotent metadata operation is prepared,
not represented as executed. Codex can run it through the owner's authenticated
GitHub CLI, without a pasted token or new secret. Abort on unexpected IDs or
closed/conflicting milestones instead of overwriting another contributor's work.

```bash
python3 - <<'PY'
import json
import re
import subprocess
from typing import Any

REPO = "abs-rio09/sales-insight"
BETA = {15, 16, 17, 19, 22}

def gh(*args: str) -> Any:
    # CLI response shape varies between list and object endpoints.
    return json.loads(subprocess.check_output(["gh", *args], text=True))

issues = gh("issue", "list", "--repo", REPO, "--state", "all",
            "--limit", "1000", "--json", "number,title,milestone")
by_id = {}
for issue in issues:
    match = re.match(r"^SI-(\d{2}):", issue["title"])
    if match:
        number = int(match[1])
        if number in by_id:
            raise SystemExit("Duplicate SI issue ID; review before assigning")
        by_id[number] = issue
for number in range(1, 23):
    if number not in by_id or by_id[number]["number"] != number + 15:
        raise SystemExit("Issue mapping changed; review before any mutation")

milestones = gh("api", f"repos/{REPO}/milestones?state=all&per_page=100")
if len(milestones) == 100:
    raise SystemExit("Milestone list requires pagination; no mutations made")
for title in ("MVP", "Beta"):
    matches = [m for m in milestones if m["title"] == title]
    if len(matches) > 1 or (matches and matches[0]["state"] != "open"):
        raise SystemExit("Conflicting or closed milestone requires review")

for title in ("MVP", "Beta"):
    matches = [m for m in milestones if m["title"] == title]
    milestone = matches[0] if matches else gh(
        "api", "--method", "POST", f"repos/{REPO}/milestones",
        "-f", f"title={title}", "-f", "description=PRD mapping in docs/FOUNDATION-GATES.md; zero-budget delivery")
    for number, issue in by_id.items():
        if number not in range(1, 23):
            continue
        target = "Beta" if number in BETA else "MVP"
        if target != title:
            continue
        current = issue.get("milestone")
        if current and current.get("title") != title:
            raise SystemExit("Existing different milestone: coordinate before reassigning")
        if not current:
            gh("api", "--method", "PATCH", f"repos/{REPO}/issues/{issue['number']}",
               "-F", f"milestone={milestone['number']}")
        verified = gh("api", f"repos/{REPO}/issues/{issue['number']}")
        if not verified.get("milestone") or verified["milestone"]["title"] != title:
            raise SystemExit("Milestone assignment verification failed")
        print(f"Verified SI-{number:02d} #{issue['number']} -> {title}")
PY
```

The script is syntax-checked, but remote execution/permissions remain unverified.
Do not mark the milestone gate done until actual API reads confirm assignment.

## B. Local database foundation (SI-04 / issue #19)

This task is independent of the three pure-function PRs. Inspect current remote
branches first to avoid duplicating Claude's work. Create one small branch/PR for
an initial migration slice; do not attempt all authentication in one PR.

```bash
codex --cd "$HOME/Projects/sales-insight-b03.ogyOkx" \
  --sandbox workspace-write --ask-for-approval on-request \
  'Work only on abs-rio09/sales-insight SI-04 issue #19. Read current AGENTS.md, PRD.md, docs/architecture.md and PR #3 docs/CODEX-MVP.md via gh if not local. Verify remote identity and preserve local changes. Inspect existing PRs, create a clean isolated worktree and a small feature branch from current main. Implement one bounded local database schema/isolation slice with real local migration and negative tenant tests. Use only existing free local tooling; no hosted provisioning, paid services or API key. Do not edit backend-ci.yml, .gitattributes, .gitignore, backend/requirements*.txt or data/*.csv; Claude owns CI and repo hygiene. If a protected dependency change is needed, record the blocker and stop that part. Record exact tests and open a small PR with How verified. Never push main or merge.'
```

## C. Upload integration (SI-06 / issue #21), after prerequisites merge

```bash
codex --cd "$HOME/Projects/sales-insight-b03.ogyOkx" \
  --sandbox workspace-write --ask-for-approval on-request \
  'Work only on abs-rio09/sales-insight SI-06 issue #21. Read the issue, PRD and AGENTS, plus PR #3 handoff. First verify SI-01, SI-02, SI-04 and SI-05 are actually merged and their required CI passed. If not, do not implement or bypass dependencies; record the exact blocker. Otherwise inspect existing branches, preserve local changes and use a clean worktree with one small feature branch. Implement one bounded CSV-upload/validation slice with synthetic positive, malformed, resource-limit and cross-tenant tests. No paid API/key, no auth bypass, no raw data in logs. Never edit backend-ci.yml, .gitattributes, .gitignore, backend/requirements*.txt or data/*.csv. Coordinate package/CI needs with Claude. Run actual pytest, npm lint/typecheck/build, inspect CI and open a small PR with evidence. Never push main, force-push or merge.'
```

Codex CLI flags are documented in the official command reference:
https://developers.openai.com/codex/cli/reference/
Network approval, if required, is a scoped CLI permission request, not an excuse
to disable TLS/sandboxing or paste credentials. If local tooling cannot run a gate,
record it as blocked; do not invent a successful test or demand terminal-output loops.
