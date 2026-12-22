"""Shared English messages keyed by stable codes; contextual detail stays with callers."""

ENGLISH_MESSAGES = {
    "invalid_title": "Enter a document title",
    "invalid_name": "Enter a collection name",
    "empty_query": "Enter at least one searchable word",
    "invalid_scope": "Source must be all, local or web",
    "index_busy": "Index rebuild is in progress",
    "queue_full": "Maintenance queue is full",
    "operation_finished": "Operation has already finished",
}


def message_for(code: str) -> str:
    """Resolve a message without formatting user content or secrets into logs."""
    return ENGLISH_MESSAGES.get(code, code.replace("_", " ").capitalize())
