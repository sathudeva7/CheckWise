import os
import time
from pathlib import Path

import pytest

from app.ref_no import make_ref_no
from app.storage import LocalMediaStore


def test_ref_no_format() -> None:
    assert make_ref_no(2026, 42) == "SP-2026-000042"
    with pytest.raises(ValueError):
        make_ref_no(2026, 0)


def test_media_store_roundtrip_and_purge(tmp_path: Path) -> None:
    store = LocalMediaStore(tmp_path)
    key = store.save(b"img", ".jpg")
    assert store.load(key) == b"img"
    old = time.time() - 31 * 86_400
    os.utime(tmp_path / key, (old, old))
    assert store.purge_older_than(30) == 1


def test_media_store_rejects_path_tricks(tmp_path: Path) -> None:
    store = LocalMediaStore(tmp_path)
    with pytest.raises(ValueError):
        store.load("../../etc/passwd")
    with pytest.raises(ValueError):
        store.save(b"x", "/../x")
