"""題庫檔案的存取：本機資料夾，或透過 GitHub API 存取私人專案。"""

import base64
from pathlib import Path

import requests
import streamlit as st

from utils.config import get_setting

ROOT = Path(__file__).resolve().parent.parent
BANK_DIR = "bank"


def _use_github() -> bool:
    return get_setting("BANK_STORAGE", "local") == "github"


def _github(method: str, path: str, **kwargs):
    owner, repo, token = (get_setting(k) for k in ("GH_OWNER", "GH_REPO", "GH_TOKEN"))
    if not all((owner, repo, token)):
        raise RuntimeError("使用 GitHub 題庫時，必須設定 GH_OWNER、GH_REPO 與 GH_TOKEN")
    headers = {"Accept": "application/vnd.github+json", "Authorization": f"Bearer {token}"}
    headers.update(kwargs.pop("headers", {}))
    return requests.request(
        method,
        f"https://api.github.com/repos/{owner}/{repo}/contents/{path}",
        headers=headers,
        timeout=30,
        **kwargs,
    )


def _branch() -> str:
    return get_setting("GH_BRANCH", "main")


@st.cache_data(ttl=300, show_spinner=False)
def list_banks(cert: str) -> list[str]:
    """列出某證照的題庫路徑，例如 bank/人身/人身_保險法規.xlsx。"""
    folder = f"{BANK_DIR}/{cert}"
    if _use_github():
        response = _github("GET", folder, params={"ref": _branch()})
        if response.status_code == 404:
            return []
        response.raise_for_status()
        paths = [item["path"] for item in response.json() if item["type"] == "file"]
    else:
        paths = [f"{folder}/{p.name}" for p in (ROOT / folder).glob("*.xlsx")]
    return sorted(p for p in paths if p.endswith(".xlsx") and not Path(p).name.startswith("~$"))


@st.cache_data(ttl=300, show_spinner=False)
def read_bank(path: str) -> bytes | None:
    """讀取題庫內容；檔案不存在時回傳 None，其他錯誤直接拋出。"""
    if _use_github():
        response = _github(
            "GET", path, params={"ref": _branch()}, headers={"Accept": "application/vnd.github.raw+json"}
        )
        if response.status_code == 404:
            return None
        response.raise_for_status()
        return response.content

    file = ROOT / path
    return file.read_bytes() if file.exists() else None


def write_bank(path: str, content: bytes, message: str) -> None:
    if _use_github():
        current = _github("GET", path, params={"ref": _branch()})
        payload = {
            "message": message,
            "content": base64.b64encode(content).decode("ascii"),
            "branch": _branch(),
        }
        if current.status_code == 200:
            payload["sha"] = current.json()["sha"]
        elif current.status_code != 404:
            current.raise_for_status()
        _github("PUT", path, json=payload).raise_for_status()
    else:
        file = ROOT / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(content)

    list_banks.clear()
    read_bank.clear()
