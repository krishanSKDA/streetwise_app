"""What staff can do to a report, and from which status."""

from streetwise.web import ApiError

# action: (statuses it is allowed from, status it leads to)
TRANSITIONS: dict[str, tuple[frozenset[str], str]] = {
    # Approving a published report keeps it as it is and clears it from the queue
    # ("not a duplicate"). Approving a rejected one restores it.
    "approve": (frozenset({"needs_review", "rejected", "published"}), "published"),
    "reject": (frozenset({"needs_review", "published", "rejected"}), "rejected"),
    "merge": (frozenset({"needs_review", "published", "in_progress", "rejected"}), "merged"),
    "in_progress": (frozenset({"published"}), "in_progress"),
    "fixed": (frozenset({"published", "in_progress"}), "fixed"),
}

ACTION_NAMES = {
    "approve": "approve",
    "reject": "reject",
    "merge": "merge",
    "in_progress": "start work on",
    "fixed": "mark as fixed",
}

EDITABLE_STATUSES = frozenset({"needs_review", "published", "in_progress", "rejected"})
MERGE_TARGET_STATUSES = frozenset({"needs_review", "published", "in_progress"})

# Decisions about what a report is and whether the public sees it. Marking progress is not
# one, so a report sorted by the AI and later fixed by a crew still says "Sorted by AI".
REVIEW_ACTIONS = frozenset({"approve", "reject", "merge", "edit"})


def next_status(action: str, current: str) -> str:
    allowed, target = TRANSITIONS[action]
    if current not in allowed:
        raise ApiError(409, "not_allowed_now",
                       f"Cannot {ACTION_NAMES[action]} a report that is {current.replace('_', ' ')}")
    return target
