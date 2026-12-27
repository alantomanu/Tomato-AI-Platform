"""Client id shape for registered applications."""

import re

from api.api.v1.applications.client_id import build_registered_client_id, slugify_name_for_client_id


def test_slugify_basic_and_spaces() -> None:
    assert slugify_name_for_client_id("test", 36) == "test"
    assert slugify_name_for_client_id("My Test App", 36) == "my_test_app"


def test_build_client_id_pattern_and_length() -> None:
    cid = build_registered_client_id("test")
    assert cid.startswith("fsdp_test_")
    assert len(cid) <= 64
    assert re.match(r"^fsdp_test_[A-Za-z0-9_-]+$", cid)


def test_build_client_id_truncates_long_name() -> None:
    long_name = "a" * 200
    cid = build_registered_client_id(long_name)
    assert cid.startswith("fsdp_")
    assert len(cid) <= 64
