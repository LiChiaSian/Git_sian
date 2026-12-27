import os
import threading
import tkinter as tk
from tkinter import scrolledtext
from dotenv import find_dotenv, load_dotenv
from google import genai
from google.genai.errors import APIError

from agents import StudyCoachAgent

load_dotenv(find_dotenv())

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise RuntimeError("找不到 GEMINI_API_KEY，請先在 .env 設定。")

client = genai.Client(api_key=api_key)
MODEL_ID = "gemini-3.6-flash"
TODAY_STR = "2026-11-25"


class StudyBuddyWindow:
    """整合出題、批改反思與複習排程更新的獨立視窗版讀書會助教。"""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("個人讀書會 AI 助教（含批改反思）")
        self.root.geometry("800x580")
        self.root.minsize(600, 440)

        self.coach = StudyCoachAgent(
            client=client,
            model_id=MODEL_ID,
            today_str=TODAY_STR,
        )
        self.is_busy = False

        self._build_ui()
        self._append_system(
            f"已連線（模型：{MODEL_ID}，基準日：{TODAY_STR}）。"
            "一般問答或出題可直接使用；作答檢討時可勾選「批改反思」讓助教先做內部盲點檢核。"
        )

    def _build_ui(self) -> None:
        # 上方對話顯示區
        self.chat_area = scrolledtext.ScrolledText(
            self.root,
            wrap=tk.WORD,
            font=("Microsoft JhengHei UI", 10),
            state=tk.DISABLED,
            padx=12,
            pady=10,
        )
        self.chat_area.pack(fill=tk.BOTH, expand=True, padx=10, pady=(10, 6))

        # 標籤樣式設定
        self.chat_area.tag_config(
            "user_tag",
            foreground="#1565C0",
            font=("Microsoft JhengHei UI", 10, "bold"),
        )
        self.chat_area.tag_config(
            "ai_tag",
            foreground="#2E7D32",
            font=("Microsoft JhengHei UI", 10, "bold"),
        )
        self.chat_area.tag_config(
            "sys_tag",
            foreground="#616161",
            font=("Microsoft JhengHei UI", 9),
        )

        # 狀態列
        self.status_var = tk.StringVar(value="就緒")
        status_label = tk.Label(
            self.root,
            textvariable=self.status_var,
            anchor="w",
            fg="#555555",
            font=("Microsoft JhengHei UI", 9),
        )
        status_label.pack(fill=tk.X, padx=12, pady=(0, 4))

        # 底部輸入與操作列
        bottom_frame = tk.Frame(self.root)
        bottom_frame.pack(fill=tk.X, padx=10, pady=(0, 10))

        self.input_entry = tk.Entry(
            bottom_frame,
            font=("Microsoft JhengHei UI", 10),
        )
        self.input_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))
        self.input_entry.bind("<Return>", self._on_send_event)
        self.input_entry.focus_set()

        self.reflect_var = tk.BooleanVar(value=False)
        self.reflect_chk = tk.Checkbutton(
            bottom_frame,
            text="批改反思",
            variable=self.reflect_var,
            font=("Microsoft JhengHei UI", 9),
        )
        self.reflect_chk.pack(side=tk.LEFT, padx=(0, 6))

        self.send_btn = tk.Button(
            bottom_frame,
            text="送出",
            width=8,
            font=("Microsoft JhengHei UI", 10),
            command=self._on_send_event,
        )
        self.send_btn.pack(side=tk.LEFT, padx=(0, 6))

        self.clear_btn = tk.Button(
            bottom_frame,
            text="重設記憶",
            width=10,
            font=("Microsoft JhengHei UI", 10),
            command=self._on_clear_chat,
        )
        self.clear_btn.pack(side=tk.LEFT)

    def _append_line(self, speaker: str, text: str, tag: str) -> None:
        self.chat_area.configure(state=tk.NORMAL)
        self.chat_area.insert(tk.END, f"{speaker}\n", tag)
        self.chat_area.insert(tk.END, f"{text}\n\n")
        self.chat_area.configure(state=tk.DISABLED)
        self.chat_area.see(tk.END)

    def _append_system(self, msg: str) -> None:
        self._append_line("[系統]", msg, "sys_tag")

    def _set_busy(self, busy: bool, status_text: str | None = None) -> None:
        self.is_busy = busy
        state = tk.DISABLED if busy else tk.NORMAL
        self.input_entry.configure(state=state)
        self.reflect_chk.configure(state=state)
        self.send_btn.configure(state=state)
        self.clear_btn.configure(state=state)
        if status_text is not None:
            self.status_var.set(status_text)
        else:
            self.status_var.set("助教正在思考與查詢工具中..." if busy else "就緒")

    def _on_send_event(self, event=None) -> None:
        if self.is_busy:
            return
        user_text = self.input_entry.get().strip()
        if not user_text:
            return

        use_reflection = self.reflect_var.get()
        self.input_entry.delete(0, tk.END)
        self._append_line("你：", user_text, "user_tag")
        self._set_busy(
            True,
            "助教正在進行盲點比對與自我檢核..." if use_reflection else "助教正在思考與查詢工具中...",
        )

        worker = threading.Thread(
            target=self._worker_send,
            args=(user_text, use_reflection),
            daemon=True,
        )
        worker.start()

    def _worker_send(self, user_text: str, use_reflection: bool) -> None:
        try:
            reply_text, reflection_notes = self.coach.send_message(
                user_text,
                reflection_mode=use_reflection,
            )
            self.root.after(0, self._on_reply_success, reply_text, reflection_notes)
        except APIError as e:
            err_msg = f"API 錯誤（{e.code}）：{e.message}"
            self.root.after(0, self._on_reply_error, err_msg)
        except Exception as e:
            self.root.after(0, self._on_reply_error, f"發生非預期錯誤：{e}")

    def _on_reply_success(self, reply_text: str, reflection_notes: str) -> None:
        if reflection_notes:
            self._append_system(f"【教練內部自我檢核】\n{reflection_notes}")
        self._append_line("讀書會助教：", reply_text, "ai_tag")
        self._set_busy(False)
        self.input_entry.focus_set()

    def _on_reply_error(self, err_msg: str) -> None:
        self._append_system(err_msg)
        self._set_busy(False)
        self.input_entry.focus_set()

    def _on_clear_chat(self) -> None:
        if self.is_busy:
            return
        self.coach.reset()
        self.chat_area.configure(state=tk.NORMAL)
        self.chat_area.delete("1.0", tk.END)
        self.chat_area.configure(state=tk.DISABLED)
        self._append_system("已清除對話記憶，開始全新一輪讀書會。")
        self.input_entry.focus_set()


def main() -> None:
    root = tk.Tk()
    StudyBuddyWindow(root)
    root.mainloop()


if __name__ == "__main__":
    main()