from __future__ import annotations

import shutil
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
TARGET_DIR = (BASE_DIR / "messy_demo").resolve()

SAMPLE_FILES = {
    # Finance (4 files)
    "invoice_jan_2026.txt": "Invoice #104 - Vendor: Cloud Compute Co. - Total: $420.00 - Due: 2026-02-15\n",
    "receipt_aws.txt": "AWS Billing Receipt - EC2 & S3 usage - Amount Paid: $18.40\n",
    "budget_q1_2026.csv": "category,planned,actual\ncompute,500,438.40\nsoftware,200,150.00\n",
    "tax_expense_notes.md": "Deductible items: home office monitor stand, technical books, domain renewals.\n",
    # Notes & Planning (4 files)
    "notes_meeting.md": "Sprint sync notes: Ship dry-run approval gate before adding auto-execute.\n",
    "todo_sprint_12.md": "- Benchmark planner latency\n- Add idempotency check\n- Record 4-min walkthrough\n",
    "roadmap_2026.txt": "Q4 focus: multi-agent evaluation, MCP tool servers, and local model fallbacks.\n",
    "architecture_brainstorm.md": "Idea: keep planner read-only and require explicit human [y/N] confirmation.\n",
    # Logs & Diagnostics (4 files)
    "app_error.log": "2026-11-30T08:12:04Z ERROR worker.py:42 ConnectionError: upstream timeout after 30s\n",
    "auth_service.log": "2026-11-30T08:15:10Z INFO token refreshed for service_account=agent-runner\n",
    "cron_backup.log": "2026-11-30T02:00:00Z WARN skipped snapshot: lockfile /tmp/backup.lock exists\n",
    "api_latency_metrics.csv": "endpoint,p50_ms,p95_ms\n/plan,640,1420\n/execute,85,140\n",
    # Code & Scripts (4 files)
    "script_backup.py": "def archive_old_logs(log_dir: str) -> int:\n    return 0\n",
    "clean_text.py": "def normalize_whitespace(text: str) -> str:\n    return ' '.join(text.split())\n",
    "parse_config.py": "import tomllib\n\ndef load_cfg(path: str) -> dict:\n    with open(path, 'rb') as f:\n        return tomllib.load(f)\n",
    "db_migrate_check.sql": "SELECT name FROM sqlite_master WHERE type='table';\n",
    # Ambiguous / Misc (4 files - intentionally vague to test topic-first + misc fallback)
    "random_1.txt": "",
    "random_2.txt": "Misc scratchpad line before sorting out later.\n",
    "draft_final_v2.txt": "Revisit this snippet after testing both prompts.\n",
    "temp_snippet.md": "Quick paste from clipboard.\n",
}


def main() -> None:
    if TARGET_DIR.exists():
        shutil.rmtree(TARGET_DIR)
    TARGET_DIR.mkdir(parents=True, exist_ok=True)

    for filename, content in SAMPLE_FILES.items():
        (TARGET_DIR / filename).write_text(content, encoding="utf-8")

    print(f"Created {len(SAMPLE_FILES)} files in {TARGET_DIR}")


if __name__ == "__main__":
    main()
