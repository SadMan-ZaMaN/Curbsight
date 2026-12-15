"""Tests for ml/get_models.py: the model files are downloaded once, checked, and refused if wrong.

The "release" here is a temporary folder reached through a file:// address, so no network is needed.
"""
import hashlib

import pytest

from ml.get_models import fetch


def release(tmp_path, content: bytes):
    """A fake release folder holding one model file; returns its address and the file's checksum."""
    folder = tmp_path / "release"
    folder.mkdir()
    (folder / "model.onnx").write_bytes(content)
    return folder.as_uri() + "/", hashlib.sha256(content).hexdigest()


def test_a_missing_model_is_downloaded_and_checked(tmp_path):
    url, sha = release(tmp_path, b"model bytes")
    models = tmp_path / "models"
    assert fetch("model.onnx", sha, base_url=url, folder=models) is True
    assert (models / "model.onnx").read_bytes() == b"model bytes"


def test_a_model_already_there_is_not_downloaded_again(tmp_path):
    url, sha = release(tmp_path, b"model bytes")
    models = tmp_path / "models"
    fetch("model.onnx", sha, base_url=url, folder=models)
    (tmp_path / "release" / "model.onnx").unlink()          # a second download would now fail
    assert fetch("model.onnx", sha, base_url=url, folder=models) is False


def test_a_download_with_the_wrong_checksum_is_refused_and_deleted(tmp_path):
    url, _ = release(tmp_path, b"someone else's model")
    models = tmp_path / "models"
    with pytest.raises(ValueError, match="checksum"):
        fetch("model.onnx", hashlib.sha256(b"model bytes").hexdigest(), base_url=url, folder=models)
    assert list(models.iterdir()) == []                      # neither the file nor a .part is left


def test_a_damaged_local_copy_is_replaced(tmp_path):
    url, sha = release(tmp_path, b"model bytes")
    models = tmp_path / "models"
    models.mkdir()
    (models / "model.onnx").write_bytes(b"half a mod")      # e.g. an earlier copy that was cut off
    assert fetch("model.onnx", sha, base_url=url, folder=models) is True
    assert (models / "model.onnx").read_bytes() == b"model bytes"
