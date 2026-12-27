import os
import time
from dotenv import find_dotenv, load_dotenv
from google import genai
from google.genai import types
from google.genai.errors import APIError

load_dotenv(find_dotenv())

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise RuntimeError("找不到 GEMINI_API_KEY，請先在 .env 設定。")

client = genai.Client(api_key=api_key)
MODEL_ID = "gemini-3.6-flash"


def get_destination_highlights(city: str, season: str = "全年") -> dict:
    """查詢指定旅遊城市的代表景點與建議停留天數。

    Args:
        city: 旅遊城市名稱，例如「京都」、「東京」、「台北」或「福岡」。
        season: 旅遊季節，例如「春季」、「夏季」、「秋季」、「冬季」或「全年」。

    Returns:
        包含城市、季節、推薦景點與建議天數的字典。
    """
    database = {
        "京都": {
            "highlights": ["清水寺", "嵐山竹林", "伏見稻荷大社", "鴨川散步"],
            "recommended_days": 4,
            "tip": "賞櫻與賞楓旺季建議提早預約熱門寺廟與交通票券。",
        },
        "東京": {
            "highlights": ["淺草寺", "明治神宮", "澀谷天空", "築地場外市場"],
            "recommended_days": 5,
            "tip": "善用 JR 與地鐵一日券，並將相鄰商圈排在同一天。",
        },
        "台北": {
            "highlights": ["象山步道", "大稻埕", "北投溫泉", "士林／寧夏夜市"],
            "recommended_days": 3,
            "tip": "捷運與公車覆蓋率高，可搭配半日郊山與老街文化行程。",
        },
    }

    info = database.get(
        city,
        {
            "highlights": [f"{city}市中心老街", f"{city}觀景台", f"{city}在地特色市場"],
            "recommended_days": 3,
            "tip": "建議依交通動線分區安排，保留彈性時間。",
        },
    )

    return {
        "city": city,
        "season": season,
        "highlights": info["highlights"],
        "recommended_days": info["recommended_days"],
        "tip": info["tip"],
    }


def estimate_trip_budget(days: int, style: str = "舒適") -> dict:
    """估算單人旅遊每日與總體參考預算（新台幣）。

    Args:
        days: 旅遊天數（需大於 0）。
        style: 旅遊風格，可選「精省」、「舒適」或「豪華」。

    Returns:
        包含天數、風格、每日估算與總預算的字典。
    """
    safe_days = max(1, int(days))
    daily_map = {
        "精省": 2500,
        "舒適": 4500,
        "豪華": 9000,
    }
    per_day = daily_map.get(style, 4500)
    return {
        "days": safe_days,
        "style": style,
        "daily_ntd": per_day,
        "total_ntd": per_day * safe_days,
    }


def send_with_retry(chat, message: str, max_retries: int = 3):
    """遇到 503 暫時高負載或 429 限流時自動重試。"""
    for attempt in range(1, max_retries + 1):
        try:
            return chat.send_message(message)
        except APIError as e:
            if e.code in (503, 429) and attempt < max_retries:
                wait_seconds = attempt * 2
                print(f"[系統提示] 遇到 {e.code}，{wait_seconds} 秒後重試（第 {attempt}/{max_retries} 次）...")
                time.sleep(wait_seconds)
            else:
                raise


def create_travel_chat():
    """建立帶有工具與系統指令的 Chat 會話。"""
    config = types.GenerateContentConfig(
        system_instruction=(
            "你是一位實用的旅遊規劃 AI 代理，擅長在多輪對話中記住使用者的旅遊偏好。"
            "當需要查詢城市景點、建議天數或估算預算時，請優先呼叫提供的工具，"
            "並以清楚、條理分明的繁體中文回覆。"
        ),
        tools=[get_destination_highlights, estimate_trip_budget],
        temperature=0.3,
    )
    return client.chats.create(model=MODEL_ID, config=config)


def main() -> None:
    chat = create_travel_chat()
    print("=== 旅遊規劃 AI 代理（互動模式）已啟動 ===")
    print("輸入問題開始對話；輸入 'exit'、'quit' 或 'clear'（重設記憶）可控制會話。\n")

    while True:
        try:
            user_input = input("你：").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n已結束對話，祝你旅途愉快！")
            break

        if not user_input:
            continue

        cmd = user_input.lower()
        if cmd in ("exit", "quit"):
            print("已結束對話，祝你旅途愉快！")
            break

        if cmd == "clear":
            chat = create_travel_chat()
            print("[系統提示] 已清除先前的對話記憶，開始全新對話。\n")
            continue

        try:
            response = send_with_retry(chat, user_input)
            print(f"\nAI 代理：\n{response.text or '（模型未回傳文字內容）'}\n")
        except APIError as e:
            print(f"\n[API 錯誤 {e.code}] {e.message}\n")


if __name__ == "__main__":
    main()