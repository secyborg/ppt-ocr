# PPT OCR Skill for Claude Code

从 PPT 幻灯片图片中提取文字，去除原图文字区域并用背景色填充，在原位置添加可编辑文本框。

## 功能特性

- **OCR 识别** - 使用 PaddleOCR 进行中英文混合识别
- **背景填充** - 智能采样背景色，支持渐变背景检测
- **文本框定位** - 精确还原文字位置和大小
- **颜色提取** - 自动提取原文字颜色应用到文本框

## 安装

无需手动安装依赖。使用 `uv run` 时会自动创建虚拟环境并安装依赖。

## 使用方法

### 命令行

```bash
# 处理 PPT 文件
uv run ~/.claude/skills/ppt-ocr/scripts/process_ppt.py input.pptx -o output.pptx

# 处理英文 PPT
uv run ~/.claude/skills/ppt-ocr/scripts/process_ppt.py slides.pptx --lang en

# 调整置信度阈值
uv run ~/.claude/skills/ppt-ocr/scripts/process_ppt.py input.pptx --confidence 0.5
```

### Claude Code 中使用

将此项目放置在 `~/.claude/skills/ppt-ocr/` 目录下，Claude Code 会自动发现并使用。

在对话中提及以下关键词即可触发：
- "从 PPT 图片中提取文字"
- "将图片文字转为可编辑文本框"
- "OCR 识别 PPT 内容"

## 参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `input` | 输入 PPT 文件 | 必填 |
| `-o, --output` | 输出文件路径 | output/result.pptx |
| `--lang` | OCR 语言 (ch/en) | ch |
| `--confidence` | 置信度阈值 (0.0-1.0) | 0.7 |
| `--check-deps` | 检查依赖和环境状态 | - |

## 首次运行

首次运行会自动：
1. 通过 `uv` 创建虚拟环境并安装依赖（约 200MB）
2. 下载 PaddleOCR 模型（约 100MB）到 `~/.paddleocr/`

后续运行将复用已安装的依赖和缓存的模型。

## 依赖

使用 PEP 723 内联脚本元数据，`uv run` 自动管理：

- paddlepaddle==2.6.2
- paddleocr==2.7.3
- python-pptx>=0.6.21
- opencv-python-headless>=4.8.0
- numpy>=1.24.0,<2.0.0
- Pillow>=10.0.0

## 注意事项

- **Apple Silicon**: PaddlePaddle 通过 Rosetta 运行，首次可能较慢
- **模型下载**: 首次运行需要网络下载模型
- **大文件处理**: 大型 PPT 可能需要较长处理时间

## License

MIT License
