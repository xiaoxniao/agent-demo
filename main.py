"""新媒体内容生产自动化工作流命令行入口。"""

import argparse
import json
import logging
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

import stats
import steps


BASE_DIR = Path(__file__).resolve().parent
LOGGER = logging.getLogger("workflow")
MAX_REWRITES = 2


def parse_args() -> argparse.Namespace:
    """解析命令行参数。"""
    parser = argparse.ArgumentParser(description="新媒体内容生产自动化工作流")
    parser.add_argument("topic", nargs="?", help="内容主题关键词；不填则交互输入")
    parser.add_argument("--auto", action="store_true", help="跳过人工审核并自动通过")
    return parser.parse_args()


def setup_logging() -> None:
    """把日志同时写入终端和 logs/run.log。"""
    log_dir = BASE_DIR / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    if root.handlers:
        return
    for handler in (logging.StreamHandler(), logging.FileHandler(
        log_dir / "run.log", encoding="utf-8"
    )):
        handler.setFormatter(formatter)
        root.addHandler(handler)


def make_state(keyword: str, model: str) -> dict[str, Any]:
    """初始化单次运行状态和统计值。"""
    started = time.perf_counter()
    return {
        "keyword": keyword,
        "model": model,
        "started_at": datetime.now().isoformat(timespec="seconds"),
        "started": started,
        "elapsed": lambda: time.perf_counter() - started,
        "api_calls": 0,
        "topic_count": 0,
        "copy": "",
        "script": "",
        "passed": False,
        "error": "",
        "timings": {"选题分析": 0.0, "文案生成": 0.0, "脚本制作": 0.0},
    }


def display_topics(topics: list[dict]) -> None:
    """在终端展示可选择的选题。"""
    print("\n" + "=" * 70)
    for index, topic in enumerate(topics, 1):
        print(f"\n[{index}] {topic['title']}")
        print(f"    角度：{topic['angle']}")
        print(f"    受众：{topic['audience']}")
        print(f"    理由：{topic['reason']}")
    print("\n输入 1-5 选择选题，或输入 r 重新生成。")


def ask_choice() -> str:
    """读取并校验选题编号或重新生成指令。"""
    while True:
        try:
            choice = input("你的选择：").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            raise
        if choice in {"r", "1", "2", "3", "4", "5"}:
            return choice
        print("输入无效，请输入 1-5 或 r。")


def save_topics(path: Path, keyword: str, topics: list[dict]) -> None:
    """保存当前主题及其选题。"""
    payload = {"keyword": keyword, "topics": topics}
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def choose_topic(
    client: Any,
    keyword: str,
    state: dict,
    output_dir: Path,
    auto: bool,
) -> dict:
    """生成选题并完成人工审核点 1。"""
    while True:
        LOGGER.info("开始进行选题分析")
        started = time.perf_counter()
        try:
            topics = steps.generate_topics(client, keyword, state)
        finally:
            state["timings"]["选题分析"] += time.perf_counter() - started
        state["topic_count"] = len(topics)
        save_topics(output_dir / "topics.json", keyword, topics)
        display_topics(topics)
        # 【人工审核位置】展示选题并等待用户选择编号或输入 r 重新生成。
        choice = "1" if auto else ask_choice()
        if choice == "r":
            LOGGER.info("用户要求重新生成选题")
            continue
        selected = topics[int(choice) - 1]
        LOGGER.info("已选择选题：%s", selected["title"])
        return selected


def write_output(output_dir: Path, copy: str, script: str) -> None:
    """保存最新版文案和脚本。"""
    (output_dir / "copy.md").write_text(copy + "\n", encoding="utf-8")
    (output_dir / "script.md").write_text(script + "\n", encoding="utf-8")


def review_content(copy: str, script: str, auto: bool) -> bool:
    """人工审核点 2：展示文案和脚本并读取是否通过。"""
    if auto:
        LOGGER.info("--auto 已启用，自动通过人工审核点 2")
        return True
    print("\n" + "=" * 70)
    print("【文案】\n" + copy)
    print("\n【60 秒短视频脚本】\n" + script)
    while True:
        try:
            answer = input("\n审核是否通过？输入 y 通过 / n 打回重写：").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            raise
        if answer in {"y", "n"}:
            return answer == "y"
        print("输入无效，请输入 y 或 n。")


def produce_content(
    client: Any,
    topic: dict,
    state: dict,
    output_dir: Path,
    auto: bool,
) -> bool:
    """生成文案和脚本，支持最多两次打回重写。"""
    previous_copy = ""
    previous_script = ""
    for revision in range(MAX_REWRITES + 1):
        LOGGER.info("开始生成文案（第 %s 版）", revision + 1)
        started = time.perf_counter()
        try:
            copy = steps.generate_copy(client, topic, state, previous_copy)
        finally:
            state["timings"]["文案生成"] += time.perf_counter() - started
        LOGGER.info("开始制作短视频脚本（第 %s 版）", revision + 1)
        started = time.perf_counter()
        try:
            script = steps.generate_script(client, topic, copy, state, previous_script)
        finally:
            state["timings"]["脚本制作"] += time.perf_counter() - started
        state["copy"], state["script"] = copy, script
        write_output(output_dir, copy, script)
        # 【人工审核位置】展示文案和脚本，用户输入 y 通过或 n 打回重写。
        if review_content(copy, script, auto):
            return True
        previous_copy, previous_script = copy, script
        if revision < MAX_REWRITES:
            LOGGER.info("审核未通过，重新生成（剩余重试 %s 次）", MAX_REWRITES - revision)
    LOGGER.warning("审核未通过，且已达到最大重写次数")
    return False


def run_workflow(
    client: Any,
    keyword: str,
    state: dict,
    output_dir: Path,
    auto: bool,
) -> bool:
    """依次执行选题、选择、文案、脚本和审核。"""
    topic = choose_topic(client, keyword, state, output_dir, auto)
    passed = produce_content(client, topic, state, output_dir, auto)
    LOGGER.info("工作流结束，审核结果：%s", "通过" if passed else "未通过")
    return passed


def prepare_client() -> Any:
    """读取配置并创建 API 客户端。"""
    api_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    if not api_key:
        raise ValueError("未配置 DEEPSEEK_API_KEY，请复制 .env.example 为 .env")
    base_url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").strip()
    timeout = float(os.getenv("DEEPSEEK_TIMEOUT", "60"))
    return steps.create_client(api_key, base_url, timeout)


def main() -> int:
    """命令行主入口，保证统计信息在正常和异常退出时都写入。"""
    args = parse_args()
    setup_logging()
    load_dotenv(BASE_DIR / ".env")
    keyword = args.topic
    if not keyword:
        keyword = input("请输入内容主题关键词：").strip()
    if not keyword:
        print("主题不能为空。", file=sys.stderr)
        return 2
    model = os.getenv("DEEPSEEK_MODEL", "deepseek-chat").strip() or "deepseek-chat"
    state = make_state(keyword, model)
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    output_dir = BASE_DIR / "outputs" / run_id
    output_dir.mkdir(parents=True, exist_ok=True)
    exit_code = 1
    try:
        client = prepare_client()
        state["passed"] = run_workflow(client, keyword, state, output_dir, args.auto)
        exit_code = 0 if state["passed"] else 1
    except KeyboardInterrupt:
        state["error"] = "用户中断运行"
        LOGGER.warning(state["error"])
        exit_code = 130
    except Exception as exc:
        state["error"] = f"{type(exc).__name__}: {exc}"
        LOGGER.exception("工作流执行失败")
    finally:
        stats.write_stats(BASE_DIR / "stats.csv", stats.build_stats_row(state))
        LOGGER.info("结果目录：%s", output_dir)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
