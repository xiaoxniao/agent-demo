"""把每次运行的核心指标追加写入 stats.csv。"""

import csv
from pathlib import Path


FIELDS = [
    "运行时间",
    "主题",
    "选题数",
    "文案字数",
    "脚本字数",
    "选题分析耗时秒",
    "文案生成耗时秒",
    "脚本制作耗时秒",
    "总耗时秒",
    "API调用次数",
    "是否通过审核",
    "错误信息",
]


def write_stats(path: Path, row: dict) -> None:
    """追加一行统计；文件不存在时自动写表头。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    needs_header = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        if needs_header:
            writer.writeheader()
        writer.writerow({field: row.get(field, "") for field in FIELDS})


def build_stats_row(state: dict) -> dict:
    """从运行状态生成 CSV 行。"""
    timings = state["timings"]
    return {
        "运行时间": state["started_at"],
        "主题": state["keyword"],
        "选题数": state["topic_count"],
        "文案字数": len(state["copy"].strip()),
        "脚本字数": len(state["script"].strip()),
        "选题分析耗时秒": f"{timings['选题分析']:.3f}",
        "文案生成耗时秒": f"{timings['文案生成']:.3f}",
        "脚本制作耗时秒": f"{timings['脚本制作']:.3f}",
        "总耗时秒": f"{state['elapsed']():.3f}",
        "API调用次数": state["api_calls"],
        "是否通过审核": "是" if state["passed"] else "否",
        "错误信息": str(state["error"]).replace("\n", " "),
    }
