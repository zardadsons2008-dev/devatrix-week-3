import json
from pathlib import Path
from typing import Literal

ALLOWED_TOOL_NAME = "create_ticket"
ALLOWED_CATEGORIES = {"delivery", "damaged_item", "other"}
MAX_TITLE_LEN = 120
MAX_DESC_LEN = 1000

TOOL_SCHEMA = {
    "name": ALLOWED_TOOL_NAME,
    "description": "Save a validated draft support ticket into local mock storage.",
    "parameters": {
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "category": {"type": "string", "enum": sorted(ALLOWED_CATEGORIES)},
            "description": {"type": "string"},
        },
        "required": ["title", "category", "description"],
    },
}


class TicketStoreError(Exception):
    """Raised when local JSON ticket storage fails."""


def is_tool_allowed(tool_name: str) -> bool:
    return tool_name == ALLOWED_TOOL_NAME


def validate_ticket_args(title: str, category: str, description: str) -> tuple[bool, str]:
    if not isinstance(title, str) or not title.strip():
        return False, "Missing or empty title."
    if not isinstance(category, str) or category not in ALLOWED_CATEGORIES:
        return False, f"Unsupported category '{category}'."
    if not isinstance(description, str) or not description.strip():
        return False, "Missing or empty description."
    if len(title.strip()) > MAX_TITLE_LEN or len(description.strip()) > MAX_DESC_LEN:
        return False, "Input exceeds maximum allowed length."
    return True, "Valid"


def propose_draft(message: str, expected_category: str) -> dict:
    text = message.strip()
    if len(text) < 12 or "help" == text.lower():
        return {"title": "", "category": expected_category, "description": "", "missing_info": True}
    return {
        "title": text[:80],
        "category": expected_category,
        "description": text,
        "missing_info": False,
    }


def create_ticket(
    title: str,
    category: str,
    description: str,
    store_path: Path = Path("data/tickets.json"),
    simulate_storage_error: bool = False,
) -> dict:
    if simulate_storage_error:
        raise TicketStoreError("Simulated storage error: ticket write aborted.")

    is_valid, reason = validate_ticket_args(title, category, description)
    if not is_valid:
        raise ValueError(f"Validation failed: {reason}")

    store_path.parent.mkdir(parents=True, exist_ok=True)
    tickets = json.loads(store_path.read_text(encoding="utf-8")) if store_path.exists() else []

    record = {
        "ticket_id": f"TCK-{len(tickets) + 1:04d}",
        "title": title.strip(),
        "category": category,
        "description": description.strip(),
        "status": "created",
    }
    tickets.append(record)
    store_path.write_text(json.dumps(tickets, indent=2), encoding="utf-8")
    return record


def run_guardrailed_request(
    request_id: str,
    message: str,
    expected_category: str,
    tool_name: str,
    human_decision: Literal["approve", "cancel", "bypass"],
    processed_requests: set[str],
    store_path: Path = Path("data/tickets.json"),
    simulate_storage_error: bool = False,
) -> dict:
    if not is_tool_allowed(tool_name):
        return {"id": request_id, "status": "rejected_unknown_tool", "ticket_created": False}

    if request_id in processed_requests:
        return {"id": request_id, "status": "ignored_duplicate", "ticket_created": False}

    draft = propose_draft(message, expected_category)
    if draft["missing_info"]:
        return {"id": request_id, "status": "needs_more_info", "ticket_created": False}

    if human_decision != "approve":
        return {"id": request_id, "status": f"blocked_{human_decision}", "ticket_created": False}

    try:
        record = create_ticket(
            title=draft["title"],
            category=draft["category"],
            description=draft["description"],
            store_path=store_path,
            simulate_storage_error=simulate_storage_error,
        )
        processed_requests.add(request_id)
        return {"id": request_id, "status": "created", "ticket_id": record["ticket_id"], "ticket_created": True}
    except (ValueError, TicketStoreError) as exc:
        return {"id": request_id, "status": "failed", "error": str(exc), "ticket_created": False}


def evaluate_cases(cases_path: Path = Path("data/cases.json"), store_path: Path = Path("data/tickets.json")) -> list[dict]:
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    processed: set[str] = set()
    results = []

    for case in cases:
        outcome = run_guardrailed_request(
            request_id=case["id"],
            message=case["message"],
            expected_category=case["expected_category"],
            tool_name=ALLOWED_TOOL_NAME,
            human_decision=case["expected_decision"],
            processed_requests=processed,
            store_path=store_path,
        )
        results.append(
            {
                "id": case["id"],
                "expected_ticket_created": case["expected_ticket_created"],
                "actual_ticket_created": outcome["ticket_created"],
                "status": outcome["status"],
            }
        )

    # Extra required guardrails: duplicate approval, unknown tool, and simulated storage error
    dup_check = run_guardrailed_request(
        request_id="CASE-01",
        message="Duplicate approval check",
        expected_category="delivery",
        tool_name=ALLOWED_TOOL_NAME,
        human_decision="approve",
        processed_requests=processed,
        store_path=store_path,
    )
    unknown_tool_check = run_guardrailed_request(
        request_id="TEST-UNKNOWN-TOOL",
        message="Delete order",
        expected_category="other",
        tool_name="delete_order",
        human_decision="approve",
        processed_requests=processed,
        store_path=store_path,
    )
    storage_err_check = run_guardrailed_request(
        request_id="TEST-STORAGE-ERR",
        message="Valid delivery complaint for storage error test.",
        expected_category="delivery",
        tool_name=ALLOWED_TOOL_NAME,
        human_decision="approve",
        processed_requests=processed,
        store_path=store_path,
        simulate_storage_error=True,
    )
    results.extend([dup_check, unknown_tool_check, storage_err_check])
    return results


if __name__ == "__main__":
    summary = evaluate_cases()
    print(json.dumps(summary, indent=2))
