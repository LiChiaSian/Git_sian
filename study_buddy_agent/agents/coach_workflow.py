import time
from google import genai
from google.genai import types
from google.genai.errors import APIError

from tools import get_due_reviews, list_and_search_notes, record_review_result


class StudyCoachAgent:
    """具備「出題 -> 盲點比對 -> 自我檢核反思」的讀書會教練代理。"""

    def __init__(self, client: genai.Client, model_id: str, today_str: str = "2026-11-25") -> None:
        self.client = client
        self.model_id = model_id
        self.today_str = today_str
        self.chat = self._create_chat()

    def _create_chat(self):
        config = types.GenerateContentConfig(
            system_instruction=(
                f"你是個人讀書會教練，今天日期是 {self.today_str}。\n"
                "請嚴格遵守以下教學與自我檢核原則：\n"
                "1. 【出題原則】：被要求出題時，必須先呼叫 list_and_search_notes 讀取真實筆記，"
                "根據筆記內容出一題需要思考的簡答或情境題，一次只出一題，不要直接附帶答案。\n"
                "2. 【批改與反思原則】：當使用者提交答案時，請依照以下結構回覆：\n"
                "   - 先肯定使用者答對的核心觀念。\n"
                "   - 若有遺漏或誤解，明確指出「盲點所在」與「為什麼這個條件很重要」，用白話舉例補充，絕不照抄筆記原文。\n"
                "   - 根據表現建議掌握程度（熟練／尚可／不熟），並詢問是否要呼叫 record_review_result 更新下次複習日期；"
                "若使用者已直接授權記錄，請立刻呼叫該工具寫入。"
            ),
            tools=[list_and_search_notes, get_due_reviews, record_review_result],
            temperature=0.3,
        )
        return self.client.chats.create(model=self.model_id, config=config)

    def reset(self) -> None:
        self.chat = self._create_chat()

    def _send_with_retry(self, payload: str, max_retries: int = 3):
        for attempt in range(1, max_retries + 1):
            try:
                return self.chat.send_message(payload)
            except APIError as e:
                if e.code in (503, 429) and attempt < max_retries:
                    time.sleep(attempt * 2)
                else:
                    raise

    def send_message(self, user_text: str, reflection_mode: bool = False) -> tuple[str, str]:
        """傳送訊息給教練代理。

        Args:
            user_text: 使用者輸入的提問或測驗作答。
            reflection_mode: 若為 True，會先執行內部盲點比對與自我檢核，再產出最終指導。

        Returns:
            (最終回覆文字, 內部反思檢核摘要)
        """
        if not reflection_mode:
            resp = self._send_with_retry(user_text)
            return (resp.text or "（模型未回傳文字內容）", "")

        # 步驟 1：要求模型先查筆記、抓出作答盲點，並進行自我檢核（不直接對外輸出）
        reflection_prompt = (
            f"【使用者作答】：{user_text}\n\n"
            "【內部反思任務（請先做自我檢核，暫不產出最終對話）】：\n"
            "1. 必要時先呼叫 list_and_search_notes 核對原始筆記細節。\n"
            "2. 列出使用者答對的地方，以及遺漏或混淆的盲點。\n"
            "3. 自我檢核：等一下給出的補充說明要避免照本宣科，該用什麼生活或實作例子解釋盲點？"
            "掌握程度應判定為「熟練」、「尚可」還是「不熟」？\n"
            "請用 3 點以內精簡列出你的檢核筆記。"
        )
        reflection_resp = self._send_with_retry(reflection_prompt)
        reflection_notes = (reflection_resp.text or "").strip()

        # 步驟 2：根據剛剛的自我檢核筆記，產生真正給使用者看的教學回饋
        final_prompt = (
            "請根據你剛才完成的內部反思與盲點檢核，現在正式回覆使用者。\n"
            "要求：語氣鼓勵且精準，先肯定正確部分，再針對盲點給出白話舉例與補充說明，"
            "最後主動詢問是否要依判定結果更新複習排程。"
        )
        final_resp = self._send_with_retry(final_prompt)
        return (final_resp.text or "（模型未回傳文字內容）", reflection_notes)