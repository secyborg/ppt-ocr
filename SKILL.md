---
name: ppt-ocr
description: PPT图片文字识别与转换。从PPT幻灯片图片中提取文字，去除原图文字区域并用背景色填充，在原位置添加可编辑文本框。支持中英文混合识别、渐变背景检测。Use when: (1) 需要从PPT图片中提取文字, (2) 需要将图片文字转为可编辑文本框, (3) 需要OCR识别PPT内容, (4) PPT本地化或翻译准备。
---

# PPT 图片文字识别与转换

从PPT幻灯片图片中提取文字，去除原图文字区域并用背景色填充，在原位置添加可编辑文本框。

## 使用方法

```bash
uv run {baseDir}/scripts/process_ppt.py <input.pptx> -o <output.pptx>
```

## 参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `input` | 输入PPT文件 | 必填 |
| `-o, --output` | 输出文件路径 | output/result.pptx |
| `--lang` | OCR语言 (ch/en) | ch |
| `--confidence` | 置信度阈值 (0.0-1.0) | 0.7 |
| `--check-deps` | 检查依赖和环境状态 | - |

## 示例

```bash
# 处理PPT文件（中文）
uv run {baseDir}/scripts/process_ppt.py presentation.pptx -o result.pptx

# 处理英文PPT
uv run {baseDir}/scripts/process_ppt.py slides.pptx -o output.pptx --lang en

# 使用更低的置信度阈值（识别更多文字）
uv run {baseDir}/scripts/process_ppt.py input.pptx -o output.pptx --confidence 0.5

# 检查环境和依赖
uv run {baseDir}/scripts/process_ppt.py --check-deps
```

## 首次运行

首次运行会自动：
1. 通过 `uv` 创建虚拟环境并安装依赖（约 200MB）
2. 下载 PaddleOCR 模型（约100MB）到 `~/.paddleocr/`

后续运行将复用已安装的依赖和缓存的模型。

> **注意**: `--check-deps` 检查可能显示部分包缺失，但实际处理功能不受影响。`uv run` 会确保运行时依赖正确安装。

## 功能特性

- **OCR识别**: 使用 PaddleOCR 进行中英文混合识别
- **背景填充**: 智能采样背景色，支持渐变背景检测
- **文本框定位**: 精确还原文字位置和大小
- **颜色提取**: 自动提取原文字颜色应用到文本框

## 注意事项

1. **Apple Silicon**: PaddlePaddle 通过 Rosetta 运行，首次可能较慢
2. **模型下载**: 首次运行需要网络下载模型
3. **大文件处理**: 大型 PPT 可能需要较长处理时间
4. **图片格式**: 支持常见图片格式（PNG、JPEG 等）

## 依赖

使用 PEP 723 内联脚本元数据，`uv run` 会自动安装以下依赖：
- paddlepaddle==2.6.2
- paddleocr==2.7.3
- python-pptx>=0.6.21
- opencv-python-headless>=4.8.0
- numpy>=1.24.0,<2.0.0
- Pillow>=10.0.0
