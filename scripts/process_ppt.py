#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "paddlepaddle==2.6.2",
#     "paddleocr==2.7.3",
#     "python-pptx>=0.6.21",
#     "opencv-python-headless>=4.8.0",
#     "numpy>=1.24.0,<2.0.0",
#     "Pillow>=10.0.0",
#     "setuptools",
# ]
# ///
"""
PPT图片文字识别与转换工具

从PPT幻灯片图片中提取文字，去除原图文字区域并用背景色填充，
在原位置添加可编辑文本框。支持中英文混合识别、渐变背景检测。
"""

import argparse
import os
import sys
import importlib.util

# 获取脚本所在目录，用于相对导入
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


def _add_to_path():
    """将脚本目录添加到 Python 路径以支持相对导入"""
    if SCRIPT_DIR not in sys.path:
        sys.path.insert(0, SCRIPT_DIR)


def check_dependencies():
    """检查依赖是否已安装"""
    dependencies = [
        ('paddlepaddle', 'paddle'),
        ('paddleocr', 'paddleocr'),
        ('python-pptx', 'pptx'),
        ('opencv-python-headless', 'cv2'),
        ('numpy', 'numpy'),
        ('Pillow', 'PIL'),
    ]

    print("检查依赖...")
    print("  (注意: 通过 uv run 运行时，依赖会自动安装)\n")
    all_ok = True
    for package_name, import_name in dependencies:
        try:
            mod = importlib.import_module(import_name)
            version = getattr(mod, '__version__', 'unknown')
            print(f"  [OK] {package_name} ({version})")
        except ImportError as e:
            print(f"  [缺失] {package_name} - {e}")
            all_ok = False

    # 检查模型缓存
    paddleocr_dir = os.path.expanduser("~/.paddleocr")
    if os.path.exists(paddleocr_dir):
        print(f"\n模型缓存目录: {paddleocr_dir}")
        # 列出已下载的模型
        models = []
        for root, dirs, files in os.walk(paddleocr_dir):
            for d in dirs:
                if d.startswith(('det_', 'rec_', 'cls_')):
                    models.append(d)
        if models:
            print("  已缓存模型:")
            for m in models:
                print(f"    - {m}")
        else:
            print("  尚未缓存模型（首次运行时自动下载）")
    else:
        print(f"\n模型缓存目录不存在: {paddleocr_dir}")
        print("  首次运行时将自动创建并下载模型（约100MB）")

    return all_ok


def main():
    parser = argparse.ArgumentParser(
        description="从PPT图片中识别文字，去除图片文字并替换为可编辑文本框"
    )
    parser.add_argument("input", nargs='?', help="输入PPT文件路径")
    parser.add_argument(
        "-o", "--output",
        help="输出PPT文件路径（默认: output/result.pptx）",
        default="output/result.pptx"
    )
    parser.add_argument(
        "--lang",
        help="OCR语言: ch (中英文混合), en (英文)",
        default="ch",
        choices=["ch", "en"]
    )
    parser.add_argument(
        "--confidence",
        help="OCR置信度阈值 (0.0-1.0)",
        type=float,
        default=0.7
    )
    parser.add_argument(
        "--check-deps",
        help="检查依赖和环境状态",
        action="store_true"
    )

    args = parser.parse_args()

    # 依赖检查模式
    if args.check_deps:
        success = check_dependencies()
        sys.exit(0 if success else 1)

    # 必须提供输入文件
    if not args.input:
        parser.error("需要提供输入文件路径，或使用 --check-deps 检查环境")

    # 检查输入文件
    if not os.path.exists(args.input):
        print(f"错误: 输入文件不存在: {args.input}")
        sys.exit(1)

    # 确保输出目录存在
    output_dir = os.path.dirname(args.output)
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir)

    # 添加脚本目录到路径
    _add_to_path()

    # 导入处理器
    from ppt_processor import PPTProcessor

    print(f"处理文件: {args.input}")
    print(f"输出到: {args.output}")
    print(f"语言: {args.lang}")
    print(f"置信度阈值: {args.confidence}")

    # 处理PPT
    processor = PPTProcessor(lang=args.lang, confidence_threshold=args.confidence)
    processor.process(args.input, args.output)

    print("\n处理完成!")


if __name__ == "__main__":
    main()
