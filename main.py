import os
from pathlib import Path
from dotenv import load_dotenv, dotenv_values
from fastapi import FastAPI, Request, HTTPException
from linebot.v3 import WebhookHandler
from linebot.v3.exceptions import InvalidSignatureError
from linebot.v3.messaging import (
    Configuration,
    ApiClient,
    MessagingApi,
    ReplyMessageRequest,
    TextMessage,
    FlexMessage,
    FlexContainer,
    QuickReply,
    QuickReplyItem,
    MessageAction,
    URIAction,
)
from linebot.v3.webhooks import (
    MessageEvent,
    TextMessageContent
)

ENV_PATH = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=ENV_PATH)

app = FastAPI()

# ==========================================
# ⚠️ 1. LINE Bot 金鑰設定（從 .env / 環境變數讀取）
# ==========================================
CHANNEL_ACCESS_TOKEN = os.getenv("LINE_CHANNEL_ACCESS_TOKEN", "").strip()
CHANNEL_SECRET = os.getenv("LINE_CHANNEL_SECRET", "").strip()

if not CHANNEL_ACCESS_TOKEN or not CHANNEL_SECRET:
    raise RuntimeError(
        "缺少 LINE_CHANNEL_ACCESS_TOKEN 或 LINE_CHANNEL_SECRET，請確認已建立 .env 並設定環境變數。"
    )

# ==========================================
# ⚠️ 2. 民眾端網頁導流設定（選填，可透過 .env 的 PUBLIC_WEB_URL 即時讀取）
# ==========================================
configuration = Configuration(access_token=CHANNEL_ACCESS_TOKEN)
handler = WebhookHandler(CHANNEL_SECRET)


def get_public_web_url() -> str:
    """即時從 .env（或環境變數）讀取最新的民眾端網頁網址，修改 .env 後無需重啟。"""
    if ENV_PATH.is_file():
        values = dotenv_values(ENV_PATH)
        if "PUBLIC_WEB_URL" in values:
            return (values.get("PUBLIC_WEB_URL") or "").strip()
    return os.getenv("PUBLIC_WEB_URL", "").strip()


def _is_valid_web_url(url: str) -> bool:
    return url.startswith(("http://", "https://"))


def build_web_quick_reply(label: str):
    """若已設定有效的民眾端網頁網址，回傳含 URIAction 的 QuickReply；否則回傳 None。"""
    web_url = get_public_web_url()
    if not _is_valid_web_url(web_url):
        return None
    return QuickReply(items=[QuickReplyItem(action=URIAction(label=label, uri=web_url))])


FAIL_MESSAGES = {
    "評估：R03_不通過": "❌ 【觸發不受理地雷：R03_未先向金融服務業申訴】\n依規定必須先向原金融機構提出申訴！建議您先向該機構客服申訴。",
    "評估：R04_不通過": "❌ 【觸發不受理地雷：R04_申訴處理未逾30日】\n向金融機構申訴後，對方有 30 天的處理期。若未滿 30 天且對方尚未回覆就申請評議，將會被不受理喔！",
    "評估：R05_不通過": "❌ 【觸發不受理地雷：R05_申請已逾法定期限】\n若超過法定期限才提出申請，會觸發 R05 逾期不受理規定！",
    "評估：R07_不通過": "❌ 【觸發不受理地雷：R07_曾申請評議而不成立】\n同一爭議事件若曾經申請過評議而不成立，依法不得重複申請！",
    "評估：R08_不通過": "❌ 【觸發不受理地雷：R08_已有確定或成立程序】\n若案件已經經過法院判決確定，或已成立調解、和解、評議、仲裁，中心將依 R08 不予受理！",
}


@app.post("/callback")
async def callback(request: Request):
    signature = request.headers.get("X-Line-Signature", "")
    body = await request.body()
    body_text = body.decode("utf-8")
    try:
        handler.handle(body_text, signature)
    except InvalidSignatureError:
        raise HTTPException(status_code=400, detail="Invalid signature.")
    return "OK"


@handler.add(MessageEvent, message=TextMessageContent)
def handle_message(event: MessageEvent):
    user_text = event.message.text.strip()

    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)

        # ==========================================
        # 功能 1：問答系統 (五碼 R03, R04, R05, R07, R08 連續是非題闖關)
        # ==========================================
        if user_text == "開始評估":
            reply_msg = TextMessage(
                text="📋 【評議受理初篩】\n\n【第 1/5 關 (檢核 R03)】\n請問您是否已經先向該金融服務業（銀行、保險公司、券商）提出過正式申訴？",
                quick_reply=QuickReply(
                    items=[
                        QuickReplyItem(action=MessageAction(label="是，已經向業者申訴", text="評估：R03_通過")),
                        QuickReplyItem(action=MessageAction(label="否，還沒向業者申訴", text="評估：R03_不通過"))
                    ]
                )
            )
        elif user_text in FAIL_MESSAGES:
            web_url = get_public_web_url()
            web_hint = f"\n\n💡 如需查詢過往相似案例，請前往民眾端網頁：{web_url}" if _is_valid_web_url(web_url) else "\n\n💡 如需查詢過往相似案例，可點擊圖文選單右下角「前往網站」進一步查詢。"
            reply_msg = TextMessage(
                text=FAIL_MESSAGES[user_text] + web_hint,
                quick_reply=build_web_quick_reply("前往網頁查詢相似案例"),
            )

        elif user_text == "評估：R03_通過":
            reply_msg = TextMessage(
                text="✅ 第 1 關通過！\n\n📋 【第 2/5 關 (檢核 R04)】\n請問該金融機構是否「已經給您申訴結果回覆」，或者距離您提出申訴「已經超過 30 天」？",
                quick_reply=QuickReply(
                    items=[
                        QuickReplyItem(action=MessageAction(label="是 (已獲回覆或已滿30天)", text="評估：R04_通過")),
                        QuickReplyItem(action=MessageAction(label="否 (對方處理中且未滿30天)", text="評估：R04_不通過"))
                    ]
                )
            )

        elif user_text == "評估：R04_通過":
            reply_msg = TextMessage(
                text="✅ 第 2 關通過！\n\n📋 【第 3/5 關 (檢核 R05)】\n請問您是否在收到申訴結果（或滿 30 天業者未回覆）後的「法定期限（60日）內」提出評議申請？",
                quick_reply=QuickReply(
                    items=[
                        QuickReplyItem(action=MessageAction(label="是，還在法定期限內", text="評估：R05_通過")),
                        QuickReplyItem(action=MessageAction(label="否，已經超過法定期限", text="評估：R05_不通過"))
                    ]
                )
            )

        elif user_text == "評估：R05_通過":
            reply_msg = TextMessage(
                text="✅ 第 3 關通過！\n\n📋 【第 4/5 關 (檢核 R07)】\n請問這件金融消費爭議，您之前是否曾經向評議中心申請過評議，且當時結果為「不成立」？",
                quick_reply=QuickReply(
                    items=[
                        QuickReplyItem(action=MessageAction(label="否，沒有申請過", text="評估：R07_通過")),
                        QuickReplyItem(action=MessageAction(label="是，以前申請過但不成立", text="評估：R07_不通過"))
                    ]
                )
            )

        elif user_text == "評估：R07_通過":
            reply_msg = TextMessage(
                text="✅ 第 4 關通過！進入最後一關：\n\n📋 【第 5/5 關 (檢核 R08)】\n請問您的案件是否已經有法院確定判決，或是已經成立調解、評議、和解、仲裁？",
                quick_reply=QuickReply(
                    items=[
                        QuickReplyItem(action=MessageAction(label="否，皆無上述程序", text="評估：R08_通過")),
                        QuickReplyItem(action=MessageAction(label="是，已有判決或調解成立", text="評估：R08_不通過"))
                    ]
                )
            )

        elif user_text == "評估：R08_通過":
            web_url = get_public_web_url()
            pass_web_hint = (
                f"\n\n🌐 歡迎前往民眾端網頁進行完整日期計算並下載 .docx 評議申請書草稿：\n{web_url}"
                if _is_valid_web_url(web_url)
                else "\n\n🌐 如需進行完整日期計算或下載 .docx 評議申請書草稿，請點擊圖文選單右下角「前往網站」使用民眾端完整功能！"
            )
            reply_msg = TextMessage(
                text=(
                    "🎉 【初篩全部通過！】\n"
                    "太棒了！您的案件目前皆未踩到本系統檢核之五項不受理地雷：\n"
                    "✔️ R03 未先向金融服務業申訴\n"
                    "✔️ R04 申訴處理未逾30日\n"
                    "✔️ R05 申請已逾法定期限\n"
                    "✔️ R07 曾申請評議而不成立\n"
                    "✔️ R08 已有確定或成立程序\n\n"
                    "⚠️ 提醒：通過初篩不代表一定受理，申請前仍請確認文件齊全喔！"
                    + pass_web_hint
                ),
                quick_reply=build_web_quick_reply("前往網頁填表與下載申請書"),
            )

        # ==========================================
        # 功能 2：評議系統介紹
        # ==========================================
        elif user_text == "評議系統介紹":
            intro_bubbles = [
                # --- Bubble 1: 什麼是金融評議中心 ---
                {
                    "type": "bubble", "size": "mega",
                    "header": {
                        "type": "box", "layout": "vertical", "backgroundColor": "#1E3A8A", "paddingAll": "16px",
                        "contents": [
                            {"type": "text", "text": "🏛️ 什麼是金融評議中心？", "color": "#FFFFFF", "weight": "bold", "size": "lg"},
                            {"type": "text", "text": "財團法人金融消費評議中心", "color": "#BFDBFE", "size": "xs", "margin": "sm"}
                        ]
                    },
                    "body": {
                        "type": "box", "layout": "vertical", "spacing": "lg", "paddingAll": "16px",
                        "contents": [
                            {"type": "text", "text": "金融消費評議中心是依《金融消費者保護法》設立的獨立、公正爭議處理機構，專門協助一般消費者處理與銀行、保險、證券等金融業者間的糾紛。", "size": "sm", "color": "#374151", "wrap": True},
                            {"type": "separator", "color": "#E5E7EB"},
                            {"type": "text", "text": "📌 核心特色", "size": "sm", "weight": "bold", "color": "#1E3A8A"},
                            {"type": "box", "layout": "vertical", "spacing": "sm", "contents": [
                                {"type": "text", "text": "✅ 免費申請 — 消費者不需繳納費用", "size": "xs", "color": "#374151", "wrap": True},
                                {"type": "text", "text": "✅ 不須律師 — 可自行提出申請", "size": "xs", "color": "#374151", "wrap": True},
                                {"type": "text", "text": "✅ 獨立公正 — 依法獨立運作", "size": "xs", "color": "#374151", "wrap": True},
                                {"type": "text", "text": "✅ 專業審理 — 由具金融與法律背景的評議委員審查", "size": "xs", "color": "#374151", "wrap": True}
                            ]}
                        ]
                    }
                },
                # --- Bubble 2: 評議流程 ---
                {
                    "type": "bubble", "size": "mega",
                    "header": {
                        "type": "box", "layout": "vertical", "backgroundColor": "#065F46", "paddingAll": "16px",
                        "contents": [
                            {"type": "text", "text": "📋 評議流程怎麼走？", "color": "#FFFFFF", "weight": "bold", "size": "lg"},
                            {"type": "text", "text": "從申訴到評議的完整步驟", "color": "#A7F3D0", "size": "xs", "margin": "sm"}
                        ]
                    },
                    "body": {
                        "type": "box", "layout": "vertical", "spacing": "lg", "paddingAll": "16px",
                        "contents": [
                            {"type": "box", "layout": "horizontal", "spacing": "md", "contents": [
                                {"type": "box", "layout": "vertical", "width": "28px", "contents": [
                                    {"type": "text", "text": "①", "size": "lg", "color": "#065F46", "weight": "bold", "align": "center"}
                                ]},
                                {"type": "box", "layout": "vertical", "flex": 1, "contents": [
                                    {"type": "text", "text": "先向金融業者申訴", "size": "sm", "weight": "bold", "wrap": True},
                                    {"type": "text", "text": "向銀行/保險/券商提出正式申訴，留下書面紀錄", "size": "xs", "color": "#6B7280", "wrap": True}
                                ]}
                            ]},
                            {"type": "box", "layout": "horizontal", "spacing": "md", "contents": [
                                {"type": "box", "layout": "vertical", "width": "28px", "contents": [
                                    {"type": "text", "text": "②", "size": "lg", "color": "#065F46", "weight": "bold", "align": "center"}
                                ]},
                                {"type": "box", "layout": "vertical", "flex": 1, "contents": [
                                    {"type": "text", "text": "等待業者回覆或超過 30 天", "size": "sm", "weight": "bold", "wrap": True},
                                    {"type": "text", "text": "業者有 30 天處理期，收到回覆不滿意或逾期未回覆皆可進入下一步", "size": "xs", "color": "#6B7280", "wrap": True}
                                ]}
                            ]},
                            {"type": "box", "layout": "horizontal", "spacing": "md", "contents": [
                                {"type": "box", "layout": "vertical", "width": "28px", "contents": [
                                    {"type": "text", "text": "③", "size": "lg", "color": "#065F46", "weight": "bold", "align": "center"}
                                ]},
                                {"type": "box", "layout": "vertical", "flex": 1, "contents": [
                                    {"type": "text", "text": "60 日內向評議中心申請", "size": "sm", "weight": "bold", "wrap": True},
                                    {"type": "text", "text": "收到回覆或逾 30 日起算，須在 60 日內提出評議申請", "size": "xs", "color": "#6B7280", "wrap": True}
                                ]}
                            ]},
                            {"type": "box", "layout": "horizontal", "spacing": "md", "contents": [
                                {"type": "box", "layout": "vertical", "width": "28px", "contents": [
                                    {"type": "text", "text": "④", "size": "lg", "color": "#065F46", "weight": "bold", "align": "center"}
                                ]},
                                {"type": "box", "layout": "vertical", "flex": 1, "contents": [
                                    {"type": "text", "text": "評議中心受理與審查", "size": "sm", "weight": "bold", "wrap": True},
                                    {"type": "text", "text": "中心受理後由評議委員依事實與法律專業審理", "size": "xs", "color": "#6B7280", "wrap": True}
                                ]}
                            ]},
                            {"type": "box", "layout": "horizontal", "spacing": "md", "contents": [
                                {"type": "box", "layout": "vertical", "width": "28px", "contents": [
                                    {"type": "text", "text": "⑤", "size": "lg", "color": "#065F46", "weight": "bold", "align": "center"}
                                ]},
                                {"type": "box", "layout": "vertical", "flex": 1, "contents": [
                                    {"type": "text", "text": "作成評議決定", "size": "sm", "weight": "bold", "wrap": True},
                                    {"type": "text", "text": "評議成立後業者應履行；未履行可申請法院核可，具強制執行效力", "size": "xs", "color": "#6B7280", "wrap": True}
                                ]}
                            ]}
                        ]
                    }
                },
                # --- Bubble 3: 本系統五碼檢核說明 ---
                {
                    "type": "bubble", "size": "mega",
                    "header": {
                        "type": "box", "layout": "vertical", "backgroundColor": "#7C2D12", "paddingAll": "16px",
                        "contents": [
                            {"type": "text", "text": "⚠️ 五碼不受理地雷", "color": "#FFFFFF", "weight": "bold", "size": "lg"},
                            {"type": "text", "text": "本系統幫你檢查的 5 個常見踩雷原因", "color": "#FED7AA", "size": "xs", "margin": "sm"}
                        ]
                    },
                    "body": {
                        "type": "box", "layout": "vertical", "spacing": "md", "paddingAll": "16px",
                        "contents": [
                            {"type": "text", "text": "許多評議申請被「不受理」，常見原因可歸納為以下五碼：", "size": "sm", "color": "#374151", "wrap": True},
                            {"type": "separator", "color": "#E5E7EB"},
                            {"type": "text", "text": "🔴 R03 未先向金融業者申訴", "size": "sm", "weight": "bold", "color": "#DC2626", "wrap": True},
                            {"type": "text", "text": "🟡 R04 申訴處理未逾 30 日", "size": "sm", "weight": "bold", "color": "#D97706", "wrap": True},
                            {"type": "text", "text": "🔵 R05 申請已逾法定期限(60日)", "size": "sm", "weight": "bold", "color": "#2563EB", "wrap": True},
                            {"type": "text", "text": "🟢 R07 曾申請評議而不成立", "size": "sm", "weight": "bold", "color": "#059669", "wrap": True},
                            {"type": "text", "text": "🟣 R08 已有確定或成立程序", "size": "sm", "weight": "bold", "color": "#7C3AED", "wrap": True},
                            {"type": "separator", "color": "#E5E7EB"},
                            {"type": "text", "text": "💡 點選圖文選單的「開始評估」，即可用互動問答快速檢查您是否可能踩到這些地雷！", "size": "xs", "color": "#6B7280", "wrap": True}
                        ]
                    },
                    "footer": {
                        "type": "box", "layout": "vertical",
                        "contents": [
                            {"type": "button", "style": "primary", "color": "#7C2D12", "action": {"type": "message", "label": "立即開始五碼評估", "text": "開始評估"}}
                        ]
                    }
                }
            ]
            reply_msg = FlexMessage(
                alt_text="評議系統介紹",
                contents=FlexContainer.from_dict({"type": "carousel", "contents": intro_bubbles})
            )

        # ==========================================
        # 功能 3：常見問題 (五碼詳細 FAQ + 補充 Q&A)
        # ==========================================
        elif user_text in ("查看常見問題", "常見問題"):
            faq_data = [
                {
                    "code": "R03", "color": "#DC2626",
                    "title": "未先向金融服務業申訴",
                    "question": "發生糾紛後，可以直接跳過銀行或保險公司，先向評議中心申請評議嗎？",
                    "point": "不行，依法須先向金融服務業提出申訴。即使透過評議中心提出申訴，中心也會先移交金融業者處理，不會直接跳過申訴階段進入評議。",
                    "tip": "建議留下書面或可查證的申訴紀錄（如官網申訴、電子郵件、掛號或存證信函），寫明時間、商品或經手人員、爭議經過與請求內容，避免只靠口頭抱怨卻沒留下紀錄。"
                },
                {
                    "code": "R04", "color": "#D97706",
                    "title": "申訴處理未逾30日",
                    "question": "已經向金融業者申訴了，但才過幾天、對方還沒回覆，現在就可以申請評議嗎？",
                    "point": "如果金融業者還在處理申訴且尚未超過 30 日，又尚未回覆處理結果，這時就向評議中心申請評議，會因未逾 30 日而不受理。",
                    "tip": "要先給金融業者 30 日的處理空間；等到收到業者回覆但不接受，或超過 30 日仍未獲回覆，才進入下一階段。"
                },
                {
                    "code": "R05", "color": "#2563EB",
                    "title": "申請已逾法定期限",
                    "question": "收到金融業者的申訴回覆（或滿 30 日沒收到回覆）後，什麼時候之前必須申請評議？",
                    "point": "應在收到金融業者申訴處理結果之日，或 30 日申訴期限屆滿之日起 60 日內提出評議申請；逾期會面臨不受理。",
                    "tip": "收到業者回覆後盡快確認起算日與 60 日截止時間，不要拖到過期才送件。"
                },
                {
                    "code": "R07", "color": "#059669",
                    "title": "曾申請評議而不成立",
                    "question": "之前同一件事已經申請過評議，但結果「不成立」，我可以再申請一次評議嗎？",
                    "point": "同一爭議事件若曾依規定申請評議而不成立（例如先前評議決定作成後，當事人於期限內表示拒絕接受而導致評議不成立），原則上不能再就同一事件重複申請評議。",
                    "tip": "若對評議結果不滿意或不成立，後續通常需評估其他救濟途徑（如協商、調解或民事訴訟），而非再次申請同一事件的評議。"
                },
                {
                    "code": "R08", "color": "#7C3AED",
                    "title": "已有確定或成立程序",
                    "question": "案件已經有法院判決確定，或已經簽和解書、調解成立，還能申請評議嗎？",
                    "point": "如果申請評議的事件已經法院判決確定，或已成立調處、評議、和解、調解或仲裁，依法屬於不受理情形。常見實例包含已簽署書面協議達成和解，或經調解委員會調解成立後事後反悔嫌金額太少。",
                    "tip": "簽署任何和解協議或調解筆錄前務必審慎確認內容與範圍；若案件只是「仍在法院審理中、尚未判決確定」，與「已判決確定」情況不同，需留意程序與時效評估。"
                }
            ]
            web_url = get_public_web_url()
            has_web_url = _is_valid_web_url(web_url)
            bubbles = []
            for faq in faq_data:
                bubble = {
                    "type": "bubble", "size": "kilo",
                    "header": {
                        "type": "box", "layout": "vertical", "backgroundColor": faq["color"], "paddingAll": "14px",
                        "contents": [
                            {"type": "text", "text": f"{faq['code']}｜{faq['title']}", "color": "#FFFFFF", "weight": "bold", "size": "md", "wrap": True}
                        ]
                    },
                    "body": {
                        "type": "box", "layout": "vertical", "spacing": "md", "paddingAll": "14px",
                        "contents": [
                            {"type": "text", "text": "❓ 常見問題", "size": "xs", "weight": "bold", "color": faq["color"]},
                            {"type": "text", "text": faq["question"], "size": "xs", "color": "#374151", "wrap": True},
                            {"type": "separator", "color": "#E5E7EB"},
                            {"type": "text", "text": "📌 實務重點", "size": "xs", "weight": "bold", "color": "#1F2937"},
                            {"type": "text", "text": faq["point"], "size": "xs", "color": "#374151", "wrap": True},
                            {"type": "separator", "color": "#E5E7EB"},
                            {"type": "text", "text": "💡 避雷建議", "size": "xs", "weight": "bold", "color": "#065F46"},
                            {"type": "text", "text": faq["tip"], "size": "xs", "color": "#374151", "wrap": True}
                        ]
                    },
                }
                if has_web_url:
                    bubble["footer"] = {
                        "type": "box", "layout": "vertical",
                        "contents": [
                            {"type": "button", "style": "link", "height": "sm", "action": {"type": "uri", "label": "前往網頁查詢相似案例", "uri": web_url}}
                        ]
                    }
                bubbles.append(bubble)

            # 補充 Q&A 卡片 (Q1, Q2, Q3)
            supplement_qas = [
                {
                    "color": "#0369A1", "emoji": "💰",
                    "question": "申請評議要收費嗎？一定要請律師嗎？",
                    "answer": "金融消費者向評議中心申請評議本身免費，也沒有強制一定要委任律師。不過若自行另外委任律師、請醫師開立專業意見或申請病歷等，相關費用則須自行負擔。"
                },
                {
                    "color": "#9333EA", "emoji": "⚖️",
                    "question": "評議書跟法院判決一樣嗎？評議成立但業者不給錢怎麼辦？",
                    "answer": "評議不是法院判決。若評議成立而金融服務業未依內容履行，申請人可在評議成立之日起 90 日內，以書面向評議中心申請將評議書送請管轄地方法院核可；經法院核可後，與民事確定判決具有相同效力，可依法聲請強制執行。"
                },
                {
                    "color": "#B45309", "emoji": "📖",
                    "question": "看歷史評議書時要注意什麼？",
                    "answer": "評議案件會依個案事證、契約條款與時間點認定，歷史案例僅供參考與理解常見爭議，不能直接當作新案件一定受理或一定成立的保證。"
                }
            ]
            for qa in supplement_qas:
                bubbles.append({
                    "type": "bubble", "size": "kilo",
                    "header": {
                        "type": "box", "layout": "vertical", "backgroundColor": qa["color"], "paddingAll": "14px",
                        "contents": [
                            {"type": "text", "text": f"{qa['emoji']} 補充 Q&A", "color": "#FFFFFF", "weight": "bold", "size": "md"}
                        ]
                    },
                    "body": {
                        "type": "box", "layout": "vertical", "spacing": "md", "paddingAll": "14px",
                        "contents": [
                            {"type": "text", "text": qa["question"], "size": "sm", "weight": "bold", "color": "#1F2937", "wrap": True},
                            {"type": "separator", "color": "#E5E7EB"},
                            {"type": "text", "text": qa["answer"], "size": "xs", "color": "#374151", "wrap": True}
                        ]
                    }
                })

            reply_msg = FlexMessage(alt_text="五碼常見問題與避雷指南", contents=FlexContainer.from_dict({"type": "carousel", "contents": bubbles}))

        # ==========================================
        # 預設回覆
        # ==========================================
        else:
            reply_msg = TextMessage(
                text=f"收到您的訊息：「{user_text}」\n請點擊下方圖文選單體驗「開始評估」、「評議系統介紹」或「常見問題」功能！"
            )

        line_bot_api.reply_message(
            ReplyMessageRequest(reply_token=event.reply_token, messages=[reply_msg])
        )