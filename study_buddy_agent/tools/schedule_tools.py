import json
from datetime import datetime, timedelta
from pathlib import Path

SCHEDULE_PATH = Path(__file__).resolve().parent.parent / "data" / "review_schedule.json"


def _load_schedule() -> list[dict]:
    if not SCHEDULE_PATH.exists():
        return []
    return json.loads(SCHEDULE_PATH.read_text(encoding="utf-8"))


def _save_schedule(items: list[dict]) -> None:
    SCHEDULE_PATH.parent.mkdir(parents=True, exist_ok=True)
    SCHEDULE_PATH.write_text(
        json.dumps(items, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def get_due_reviews(as_of_date: str = "2026-11-25") -> dict:
    """查詢截至指定日期（含當日）到期或待複習的讀書會項目。

    Args:
        as_of_date: 查詢基準日期，格式為 YYYY-MM-DD，預設為 2026-11-25。

    Returns:
        包含基準日期與到期複習清單的字典。
    """
    items = _load_schedule()
    due_items = [item for item in items if item.get("due_date", "") <= as_of_date]

    return {
        "as_of_date": as_of_date,
        "due_count": len(due_items),
        "due_items": due_items,
    }


def record_review_result(
    topic: str,
    confidence: str,
    base_date: str = "2026-11-25",
) -> dict:
    """根據複習作答表現更新指定主題的下次複習日期並寫入 review_schedule.json。

    Args:
        topic: 複習主題名稱，可輸入完整或部分關鍵字（例如「Tool Calling」）。
        confidence: 本次掌握程度，請填「熟練」、「尚可」或「不熟」。
        base_date: 計算下次複習日期的基準日，格式為 YYYY-MM-DD，預設為 2026-11-25。

    Returns:
        包含更新後主題、新到期日與目前狀態的字典。
    """
    try:
        start_dt = datetime.strptime(base_date, "%Y-%m-%d").date()
    except ValueError:
        start_dt = datetime.strptime("2026-11-25", "%Y-%m-%d").date()

    normalized_conf = confidence.strip().lower()
    if normalized_conf in ("熟練", "熟悉", "很好", "good", "easy"):
        interval_days = 7
        next_status = "已複習"
        canonical_conf = "熟練"
    elif normalized_conf in ("不熟", "沒掌握", "答錯", "hard", "again", "poor"):
        interval_days = 1
        next_status = "待複習"
        canonical_conf = "不熟"
    else:
        interval_days = 3
        next_status = "排程中"
        canonical_conf = "尚可"

    next_due_date = (start_dt + timedelta(days=interval_days)).isoformat()
    items = _load_schedule()

    query_key = topic.strip().lower()
    matched_item = None
    for item in items:
        item_topic = item.get("topic", "").lower()
        if query_key == item_topic or query_key in item_topic:
            matched_item = item
            break

    if matched_item is not None:
        matched_item["due_date"] = next_due_date
        matched_item["status"] = next_status
        matched_item["last_confidence"] = canonical_conf
        matched_item["last_reviewed"] = start_dt.isoformat()
        matched_item["review_count"] = int(matched_item.get("review_count", 0)) + 1
    else:
        matched_item = {
            "topic": topic.strip(),
            "due_date": next_due_date,
            "status": next_status,
            "last_confidence": canonical_conf,
            "last_reviewed": start_dt.isoformat(),
            "review_count": 1,
        }
        items.append(matched_item)

    _save_schedule(items)

    return {
        "updated": True,
        "interval_days": interval_days,
        "next_due_date": next_due_date,
        "item": matched_item,
    }