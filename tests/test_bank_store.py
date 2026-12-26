import base64

import pytest

from utils import bank_store


class Response:
    def __init__(self, status=200, body=None, content=b""):
        self.status_code, self._body, self.content = status, body, content

    def json(self):
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


def test_local_write_then_read(tmp_path, monkeypatch):
    monkeypatch.setattr(bank_store, "ROOT", tmp_path)
    assert bank_store.read_bank("bank/人身/a.xlsx") is None
    bank_store.write_bank("bank/人身/a.xlsx", b"data", "")
    assert bank_store.read_bank("bank/人身/a.xlsx") == b"data"
    assert bank_store.list_banks("人身") == ["bank/人身/a.xlsx"]


@pytest.fixture
def github(monkeypatch):
    for key, value in {"BANK_STORAGE": "github", "GH_OWNER": "o", "GH_REPO": "r", "GH_TOKEN": "t"}.items():
        monkeypatch.setenv(key, value)
    calls, replies = [], []

    def request(method, url, **kwargs):
        calls.append((method, url, kwargs))
        return replies.pop(0)

    monkeypatch.setattr(bank_store.requests, "request", request)
    return calls, replies


def test_github_update_sends_current_sha(github):
    calls, replies = github
    replies += [Response(body={"sha": "abc"}), Response()]
    bank_store.write_bank("bank/a.xlsx", b"new", "msg")
    payload = calls[1][2]["json"]
    assert (calls[1][0], payload["sha"], base64.b64decode(payload["content"])) == ("PUT", "abc", b"new")


def test_github_errors_are_not_hidden(github):
    github[1].append(Response(status=401))
    with pytest.raises(RuntimeError):
        bank_store.read_bank("bank/a.xlsx")


def test_github_requires_settings(github, monkeypatch):
    monkeypatch.delenv("GH_TOKEN")
    with pytest.raises(RuntimeError, match="GH_TOKEN"):
        bank_store.read_bank("bank/a.xlsx")
