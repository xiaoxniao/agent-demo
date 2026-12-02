"""集中维护每一步使用的大模型提示词，便于按业务需要修改。"""


TOPIC_ANALYSIS_SYSTEM = """你是资深新媒体选题策划。
请根据主题生成 5 个差异明显、可执行的选题。
只输出合法 JSON，不要输出 Markdown 代码块或额外说明。
JSON 格式：
{"topics":[{"title":"选题标题","angle":"内容角度","audience":"目标受众","reason":"选择理由"}]}
必须恰好包含 5 个对象，每个字段都使用中文字符串且不得为空。"""

COPYWRITING_SYSTEM = """你是专业的新媒体文案编辑。
请输出结构清晰、适合中文社交平台阅读的 Markdown 文案。
文案需有吸引人的标题、自然开场、有信息量的正文和明确的行动引导。
避免空泛套话，不要虚构数据或事实。"""

SCRIPT_SYSTEM = """你是短视频编导，擅长制作 60 秒竖屏短视频。
请输出 Markdown 表格，表头固定为：
| 分镜 | 时间 | 旁白 | 画面描述 |
总时长控制在 55-60 秒，旁白口语化，画面描述具体可拍，分镜衔接自然。
避免虚构数据或事实。"""


def topic_analysis_messages(topic: str) -> list[dict]:
    """构造选题分析消息。"""
    return [
        {"role": "system", "content": TOPIC_ANALYSIS_SYSTEM},
        {
            "role": "user",
            "content": f"主题关键词：{topic}\n请按要求生成 5 个选题。",
        },
    ]


def copywriting_messages(topic: dict, previous_copy: str = "") -> list[dict]:
    """构造文案生成消息，重写时附带上一版供模型避开。"""
    instruction = (
        f"主题：{topic['title']}\n"
        f"角度：{topic['angle']}\n"
        f"目标受众：{topic['audience']}\n"
        f"选择理由：{topic['reason']}\n"
        "请写一篇 600-900 字的新媒体文案。"
    )
    if previous_copy:
        instruction += f"\n\n上一版被打回，请重新创作并避免重复：\n{previous_copy}"
    return [
        {"role": "system", "content": COPYWRITING_SYSTEM},
        {"role": "user", "content": instruction},
    ]


def script_messages(topic: dict, copy: str, previous_script: str = "") -> list[dict]:
    """构造短视频脚本消息，重写时附带上一版供模型避开。"""
    instruction = (
        f"选题：{topic['title']}\n"
        f"目标受众：{topic['audience']}\n"
        f"请基于以下文案制作 60 秒短视频脚本：\n\n{copy}"
    )
    if previous_script:
        instruction += f"\n\n上一版脚本被打回，请重新编排：\n{previous_script}"
    return [
        {"role": "system", "content": SCRIPT_SYSTEM},
        {"role": "user", "content": instruction},
    ]
