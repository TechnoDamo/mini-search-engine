"""Web resource use cases depend on a repository contract.

WebResourceService delegates hierarchy resolution, membership and staged-data
publication to the store. Selected resources for refresh are deduplicated by
the store's `selected` method.
"""

from search_engine.application.contracts import WebResourceStore


class WebResourceService:
    """Manage explicit resources and memberships via injected persistence."""

    def __init__(self, repository: WebResourceStore):
        self.repository = repository

    def selected(self, collections=None, resource_ids=None):
        return self.repository.selected(collections, resource_ids)

    def add(self, url: str, kind: str = "page"):
        return self.repository.add(url, kind)

    def get(self, resource_id: int):
        return self.repository.get(resource_id)

    def list(self, limit: int = 50, offset: int = 0):
        return self.repository.list(limit, offset)

    def membership(self, collection_id: int, resource_id: int, remove: bool = False):
        self.repository.membership(collection_id, resource_id, remove)

    def delete(self, resource_id: int):
        self.repository.delete(resource_id)

    def publish(self, transaction, resource_id: int, staged: dict):
        return self.repository.publish(transaction, resource_id, staged)

    def set_status(self, resource_id: int, status: str):
        self.repository.set_status(resource_id, status)

    def set_status_in_transaction(self, transaction, resource_id: int, status: str):
        self.repository.set_status_in_transaction(transaction, resource_id, status)
