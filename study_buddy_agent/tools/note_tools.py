from pathlib import Path

NOTES_DIR = Path(__file__).resolve().parent.parent / "data" / "notes"


def list_and_search_notes(keyword: str = "") -> dict:
    """列出讀書會筆記或依關鍵字搜尋相關筆記段落。

    Args:
        keyword: 搜尋關鍵字，例如「工具呼叫」或「503」；留空則回傳所有筆記摘要。

    Returns:
        包含符合筆記清單與內容片段的字典。
    """
    if not NOTES_DIR.exists():
        return {"matches": [], "message": "尚無筆記資料夾。"}

    query = keyword.strip().lower()
    matches = []

    for file_path in sorted(NOTES_DIR.glob("*.md")):
        content = file_path.read_text(encoding="utf-8")
        if not query or query in content.lower() or query in file_path.stem.lower():
            matches.append({
                "file": file_path.name,
                "preview": content[:600],
            })

    return {
        "keyword": keyword,
        "count": len(matches),
        "matches": matches,
    }