from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from typing import Any

from strands import Agent, tool
from strands.models.bedrock import BedrockModel

BASE_DIR = Path(__file__).resolve().parent
TARGET_DIR = (BASE_DIR / "messy_demo").resolve()
PLAN_PATH = (BASE_DIR / "organize_plan.json").resolve()
MAX_PREVIEW_CHARS = 300

DEFAULT_BEDROCK_MODEL_ID = "us.anthropic.claude-sonnet-4-6"


def _load_dotenv_if_present() -> None:
    """Load simple KEY=VALUE entries from .env without overwriting existing env vars."""
    env_path = BASE_DIR / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("'\"")
        if key and key not in os.environ:
            os.environ[key] = value


def _safe_resolve(base_root: Path, candidate: str) -> Path:
    """Resolve a path and ensure it stays strictly inside base_root."""
    raw_path = Path(candidate)
    resolved = (
        raw_path.resolve()
        if raw_path.is_absolute()
        else (base_root / raw_path).resolve()
    )
    if resolved != base_root and base_root not in resolved.parents:
        raise ValueError(f"Path escapes allowed directory '{base_root}': {candidate}")
    return resolved


def _build_bedrock_model(model_id: str | None = None) -> BedrockModel:
    """Create a BedrockModel instance using standard AWS credentials/environment."""
    _load_dotenv_if_present()
    resolved_model_id = (
        model_id
        or os.environ.get("BEDROCK_MODEL_ID", "").strip()
        or DEFAULT_BEDROCK_MODEL_ID
    )
    region_name = (
        os.environ.get("AWS_REGION")
        or os.environ.get("AWS_DEFAULT_REGION")
        or "us-west-2"
    ).strip()

    return BedrockModel(
        model_id=resolved_model_id,
        region_name=region_name,
    )


@tool
def inspect_folder(folder_path: str = ".") -> dict[str, Any]:
    """Inspect top-level files inside the target folder and return short previews."""
    root = _safe_resolve(TARGET_DIR, folder_path)
    if not root.exists() or not root.is_dir():
        return {"error": f"Folder does not exist: {root}", "files": []}

    entries: list[dict[str, Any]] = []
    for item in sorted(root.iterdir(), key=lambda p: p.name.lower()):
        if not item.is_file():
            continue
        try:
            text = item.read_text(encoding="utf-8", errors="replace")
            preview = text[:MAX_PREVIEW_CHARS].strip()
        except OSError as exc:
            preview = f"<unreadable: {exc}>"

        entries.append(
            {
                "name": item.name,
                "extension": item.suffix.lower() or "<none>",
                "size_bytes": item.stat().st_size,
                "is_empty": item.stat().st_size == 0,
                "preview": preview,
            }
        )

    return {
        "folder": str(root),
        "file_count": len(entries),
        "files": entries,
    }


@tool
def write_move_plan(moves: list[dict[str, str]]) -> dict[str, Any]:
    """Write a validated move plan with status='pending' to organize_plan.json."""
    normalized_moves: list[dict[str, str]] = []
    seen_sources: set[str] = set()

    for move in moves:
        src_name = move.get("source", "").strip()
        dst_rel = move.get("destination", "").strip()
        reason = move.get("reason", "").strip() or "Topic-based organization"

        if not src_name or not dst_rel:
            continue

        src_path = _safe_resolve(TARGET_DIR, src_name)
        dst_path = _safe_resolve(TARGET_DIR, dst_rel)

        if src_path.parent != TARGET_DIR:
            raise ValueError(f"Source must be a top-level file in {TARGET_DIR}: {src_name}")
        if dst_path == TARGET_DIR or dst_path.parent == TARGET_DIR:
            raise ValueError(f"Destination must be inside a subfolder of {TARGET_DIR}: {dst_rel}")

        rel_src = src_path.relative_to(TARGET_DIR).as_posix()
        rel_dst = dst_path.relative_to(TARGET_DIR).as_posix()

        if rel_src in seen_sources:
            continue
        seen_sources.add(rel_src)

        normalized_moves.append(
            {
                "source": rel_src,
                "destination": rel_dst,
                "reason": reason,
                "status": "pending",
            }
        )

    plan_payload = {
        "target_folder": str(TARGET_DIR),
        "moves": normalized_moves,
    }
    PLAN_PATH.write_text(json.dumps(plan_payload, indent=2), encoding="utf-8")
    return {
        "plan_path": str(PLAN_PATH),
        "planned_count": len(normalized_moves),
        "moves": normalized_moves,
    }


@tool
def apply_approved_plan() -> dict[str, Any]:
    """Execute pending moves from organize_plan.json safely and idempotently."""
    if not PLAN_PATH.exists():
        return {"error": f"Plan file not found: {PLAN_PATH}", "moved": 0, "skipped": 0}

    plan_data = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
    moves = plan_data.get("moves", [])

    moved_count = 0
    skipped_count = 0
    results: list[dict[str, str]] = []

    for entry in moves:
        status = entry.get("status", "pending")
        src_rel = entry.get("source", "")
        dst_rel = entry.get("destination", "")

        if status == "applied":
            skipped_count += 1
            results.append({"source": src_rel, "destination": dst_rel, "result": "skipped_already_applied"})
            continue

        src_path = _safe_resolve(TARGET_DIR, src_rel)
        dst_path = _safe_resolve(TARGET_DIR, dst_rel)

        if src_path.parent != TARGET_DIR or dst_path == TARGET_DIR:
            skipped_count += 1
            results.append({"source": src_rel, "destination": dst_rel, "result": "skipped_invalid_path"})
            continue

        if not src_path.exists():
            if dst_path.exists():
                entry["status"] = "applied"
                skipped_count += 1
                results.append({"source": src_rel, "destination": dst_rel, "result": "skipped_already_moved"})
            else:
                skipped_count += 1
                results.append({"source": src_rel, "destination": dst_rel, "result": "skipped_missing_source"})
            continue

        if dst_path.exists():
            skipped_count += 1
            results.append({"source": src_rel, "destination": dst_rel, "result": "skipped_destination_exists"})
            continue

        dst_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src_path), str(dst_path))
        entry["status"] = "applied"
        moved_count += 1
        results.append({"source": src_rel, "destination": dst_rel, "result": "moved"})

    PLAN_PATH.write_text(json.dumps(plan_data, indent=2), encoding="utf-8")
    return {
        "moved": moved_count,
        "skipped": skipped_count,
        "results": results,
    }


def _print_plan_summary() -> None:
    """Print proposed folder counts and individual moves before asking for approval."""
    if not PLAN_PATH.exists():
        print("No plan file written.", flush=True)
        return

    plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
    moves = plan.get("moves", [])
    folder_counts: dict[str, int] = {}

    print(f"\nProposed plan ({len(moves)} moves) in '{PLAN_PATH.name}':", flush=True)
    for m in moves:
        dst = m.get("destination", "")
        top_folder = Path(dst).parts[0] if Path(dst).parts else "misc"
        folder_counts[top_folder] = folder_counts.get(top_folder, 0) + 1
        print(f"  - {m.get('source')} -> {dst} ({m.get('reason', '')})", flush=True)

    print("\nFolder summary:", flush=True)
    for folder_name, count in sorted(folder_counts.items()):
        print(f"  {folder_name}/: {count}", flush=True)
    print(flush=True)


PLANNER_PROMPT = """You are planner_agent.
1. Call inspect_folder on '.'.
2. Group files topic-first (for example: finance/, notes/, logs/, code/), using file type only when topic is broad, and send ambiguous/vague files to misc/. Never create an empty/ folder.
3. Every destination must be a subfolder path inside the target folder (for example: 'finance/invoice_jan_2026.txt'), never a top-level filename.
4. Call write_move_plan with a list of {'source': ..., 'destination': ..., 'reason': ...} items.
Do not attempt to move files yourself.
"""

EXECUTOR_PROMPT = """You are executor_agent.
Call apply_approved_plan once to apply pending moves from organize_plan.json.
Do not modify plan entries manually outside apply_approved_plan.
"""


def main() -> None:
    print(f"Target folder: {TARGET_DIR}", flush=True)
    model = _build_bedrock_model()
    print(
        f"Using Bedrock model '{model.config.get('model_id')}' in region "
        f"'{os.environ.get('AWS_REGION', os.environ.get('AWS_DEFAULT_REGION', 'us-west-2'))}'...",
        flush=True,
    )

    planner_agent = Agent(
        model=model,
        tools=[inspect_folder, write_move_plan],
        system_prompt=PLANNER_PROMPT,
    )
    planner_agent("Inspect the target folder ('.') and write organize_plan.json.")

    _print_plan_summary()

    if input("Approve and execute this plan? [y/N]: ").strip().lower() != "y":
        print("Aborted. Zero files moved.", flush=True)
        return

    executor_agent = Agent(
        model=model,
        tools=[apply_approved_plan],
        system_prompt=EXECUTOR_PROMPT,
    )
    result = executor_agent("Apply the approved plan now.")
    print(result, flush=True)


if __name__ == "__main__":
    main()
