# FOI Ombudsman LINE Bot（金融消費評議中心初篩助手）

一個基於 **FastAPI** 與 **LINE Messaging API v3** 建置的獨立 LINE Bot 服務，作為台灣「財團法人金融消費評議中心（FOI）」民眾端網頁的隨身入口，提供互動式不受理資格快篩、評議流程介紹與常見問題解答。

---

## 核心功能

1. **五碼不受理資格快篩（`開始評估`）**
   透過 Quick Reply 互動問答，依序檢核最常見的 5 項不受理規定：
   * **R03**：是否已先向金融服務業（銀行、保險、券商）提出申訴
   * **R04**：業者是否已回覆申訴結果，或申訴處理已逾 30 日
   * **R05**：是否在收到回覆或滿 30 日起算之 60 日法定期限內提出申請
   * **R07**：同一爭議事件是否曾申請評議而不成立
   * **R08**：案件是否已有法院確定判決，或已成立調解、和解、評議、仲裁

2. **評議系統介紹（`評議系統介紹`）**
   以 Flex Message Carousel 呈現 3 張資訊卡：
   * 什麼是金融消費評議中心與核心特色（免費、不須律師、獨立公正、專業審理）
   * 申請評議的 5 步驟完整流程
   * 五碼不受理地雷總覽與一鍵開始評估按鈕

3. **常見問題 FAQ（`查看常見問題` / `常見問題`）**
   以 Flex Message Carousel 提供 R03、R04、R05、R07、R08 五碼實務重點與避雷建議，並附帶 3 則常見補充 Q&A（費用與律師、評議書效力、歷史案例參考原則）。

4. **民眾端網頁導流（選填）**
   若在 `.env` 設定有效的 `PUBLIC_WEB_URL`，Bot 會在快篩結果與 FAQ 卡片中自動附上「前往網頁查詢相似案例／填表與下載申請書」的連結按鈕（支援即時讀取 `.env`，修改網址無需重啟伺服器）。

---

## 技術架構

* **Web 框架**：FastAPI + Uvicorn
* **LINE SDK**：`line-bot-sdk` (`linebot.v3`)
* **環境設定**：`python-dotenv`

---

## 快速開始

### 1. 安裝相依套件

```bash
pip install -r requirements.txt
```

### 2. 設定環境變數

複製 `.env.example` 為 `.env`，並填入你的 LINE Official Account 金鑰：

```bash
cp .env.example .env
```

```env
LINE_CHANNEL_ACCESS_TOKEN=your_line_channel_access_token
LINE_CHANNEL_SECRET=your_line_channel_secret

# 選填：民眾端網頁網址（例如 https://your-web-app.example.com）
PUBLIC_WEB_URL=
```

### 3. 啟動服務

* **Windows 一鍵啟動（含 Ngrok）**：雙擊或執行 `run.bat`（會開啟 port `8001` 並啟動 `ngrok http 8001`）。
* **手動啟動**：
  ```bash
  uvicorn main:app --reload --port 8001
  ```

### 4. 設定 LINE Webhook

將 Ngrok（或正式伺服器）產生的 HTTPS 網址加上 `/callback` 路徑填入 LINE Developers Console 的 Webhook URL，例如：

```text
https://<your-domain>/callback
```

---

## 圖文選單（Rich Menu）建議觸發文字

| 按鈕名稱 | 觸發訊息文字 | 說明 |
|---|---|---|
| 開始評估 | `開始評估` | 進入 R03–R08 五碼資格快篩 |
| 評議系統介紹 | `評議系統介紹` | 查看評議中心與流程介紹 |
| 常見問題 | `查看常見問題` | 查看五碼避雷指南與補充 Q&A |
| 前往網站（選填） | *(URI Action)* | 直接開啟民眾端完整版網頁 |
