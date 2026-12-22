from dataclasses import FrozenInstanceError

import pytest

from search_engine.domain.models import Collection, Document, TextSpan


def test_identity_is_type_and_id_not_mutable_content():
    document = Document(1, "A", "first", 1)
    other = Document(1, "B", "second", 1)
    assert document == other
    assert hash(document) == hash(other)
    assert document != Document(2, "A", "first", 1)
    assert document != Collection(1, "A", "mixed")
    span = TextSpan(1, 2)
    with pytest.raises(FrozenInstanceError):
        span.start = 3


def test_entity_id_cannot_change():
    document = Document(1, "A", "text", 1)
    with pytest.raises(AttributeError, match="identity"):
        document.id = 2
    with pytest.raises(AttributeError, match="identity"):
        del document.id
    document.title = "Changed"
    assert document.id == 1 and document.title == "Changed"
