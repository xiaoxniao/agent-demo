# 新媒体内容生产自动化工作流

这是一个纯 Python 命令行 demo：输入主题后，依次完成选题分析、人工选题、文案生成、60 秒短视频脚本制作、内容审核和 CSV 数据统计。

## 安装与配置

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# 编辑 .env，填写 DEEPSEEK_API_KEY
```

## 运行

```bash
# 交互式运行
python main.py

# 直接指定主题
python main.py "AI 如何提升办公效率"

# 无人值守测试：自动选择第 1 个选题并自动通过内容审核
python main.py "AI 如何提升办公效率" --auto
```

运行时输入 `1`-`5` 选择选题，输入 `r` 重新生成；内容审核输入 `y` 通过，输入 `n` 打回重写（最多两次）。每次运行的结果保存在 `outputs/{时间戳}/`，统计信息追加到 `stats.csv`，日志同时输出到终端和 `logs/run.log`。

## 流程说明

1. 输入主题并调用 DeepSeek 生成 5 个选题。
2. 人工选择选题或重新生成。
3. 基于选题生成文案和 60 秒分镜脚本。
4. 人工审核内容，未通过时重写。
5. 保存结果、日志和运行统计。
