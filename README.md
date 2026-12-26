# 保險證照 AI 考照平台

提供人身、投資型與外幣三種保險證照的練習與模擬考。以固定規則計分，並用 Gemini 產生提示、解析與弱點分析。

![模擬考畫面](docs/mock_exam.jpg)

> 原始題庫因授權限制未公開。本專案附上 33 題自編範例題，僅供展示功能，不可作為考試準備或法規依據。

## 功能

| 角色 | 功能 |
|---|---|
| 使用者 | 依章節練習、限時模擬考、錯題檢討、歷史成績 |
| 管理員 | 成績總覽與 CSV 匯出、題庫自動分類 |

沒有設定 Gemini 金鑰時，AI 功能會停用，其他功能照常使用。

## 設計重點

- **計分不交給 AI**：出題、計分與及格判定都是固定規則，AI 只負責提示、解析與弱點分析。
- **關鍵字優先，AI 補判**：先用關鍵字分類題目，分不出來的再批次交給 AI，減少 API 用量。
- **不確定就標示出來**：AI 失敗或回傳不存在的章節時，題目標為「待確認」，由管理員修正後才併入題庫。
- **依章節配分出題**：以最大餘數法分配題數，確保總題數正確；章節題目不足時自動補足。
- **支援不同格式的題庫**：自動對應多種欄位名稱與答案寫法，例如 `1`、`(A)`，或以 `*` 標示的選項。

![題庫分類畫面](docs/classify.jpg)

## 架構

```mermaid
flowchart LR
    PAGES["pages/<br/>Streamlit 畫面"] --> EXAM["exam_service<br/>出題、計分、及格判定"]
    PAGES --> SORT["sorting_service<br/>題庫分類"]
    PAGES --> AI["ai_handler<br/>提示、解析、弱點分析"]
    PAGES --> DB["db_handler"]
    SORT --> AI
    AI --> GEMINI["Gemini API"]
    DB --> MYSQL[("MySQL<br/>帳號、成績、錯題")]
    PAGES --> LOADER["bank_service<br/>載入題庫"]
    LOADER --> STORE["bank_store"]
    SORT --> STORE
    STORE --> BANK[("Excel 題庫<br/>本機或 GitHub")]
```

## 執行方式

需要 Python 3.11 以上與 Docker Desktop。以下為 PowerShell 指令。

1. 安裝套件：

   ```powershell
   python -m venv .venv
   .venv\Scripts\pip install -r requirements.txt
   ```

2. 複製 `.streamlit/secrets.example.toml` 為 `.streamlit/secrets.toml`，填入自訂的 `DB_PASSWORD`；要使用 AI 功能時再填 `GEMINI_API_KEY`。

3. 使用相同的密碼啟動 MySQL：

   ```powershell
   $env:DB_PASSWORD = "與 secrets.toml 相同的密碼"
   docker compose up -d
   ```

4. 建立管理員帳號並啟動網站（一般使用者不加 `--admin`）：

   ```powershell
   .venv\Scripts\python -m scripts.create_user admin 管理員 --admin
   .venv\Scripts\python -m streamlit run app.py
   ```

題庫分類可以用 `docs/待分類範例_人身.xlsx` 試用。

## 測試

```powershell
.venv\Scripts\pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest
```

涵蓋計分、出題、題庫格式、分類、題庫存取與畫面流程，AI 以假回應代替。資料庫測試需要 MySQL，未設定 `TEST_DB_NAME` 時會略過。

## 已知限制

- 模擬考進行中切換到其他頁面，會清除目前這一科的作答。
- 題庫分類尚未量測準確率，併入前需人工確認。
- 沒有登入失敗次數限制與忘記密碼功能。
- 多位管理員同時併入題庫時，後寫入的結果會覆蓋先前的結果。

## 開發分工

三人團隊的接案專案。我負責全部的程式開發，包含介面、出題與計分、題庫分類、AI 串接及資料庫；另外兩位夥伴負責前期討論、構思與客戶報告。開發過程使用 AI 協作。

此版本為公開展示重新整理，移除了客戶資訊與未授權公開的題庫。
