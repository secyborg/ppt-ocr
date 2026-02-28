#!/usr/bin/env python3
"""OCR处理模块 - 使用PaddleOCR检测和识别图片中的文字"""

import numpy as np
from PIL import Image
import io

from paddleocr import PaddleOCR


class OCRProcessor:
    """OCR处理器，用于检测图片中的文字位置和内容"""

    def __init__(self, use_gpu=False, lang='ch', confidence_threshold: float = 0.7):
        """
        初始化OCR处理器

        Args:
            use_gpu: 是否使用GPU
            lang: 语言，'ch'表示中英文混合
            confidence_threshold: 置信度阈值，低于此值的结果会被过滤
        """
        self.confidence_threshold = confidence_threshold
        self.ocr = PaddleOCR(
            use_angle_cls=True,
            lang=lang,
            use_gpu=use_gpu,
            show_log=False
        )

    def _is_chinese(self, char: str) -> bool:
        """
        判断是否为中文字符

        Args:
            char: 单个字符

        Returns:
            bool: 是否为中文字符
        """
        return '\u4e00' <= char <= '\u9fff'

    def _is_valid_text(self, text: str) -> bool:
        """
        验证识别的文本是否有效

        过滤规则:
        1. 过滤空文本
        2. 单字符：仅保留中文、字母、数字，过滤符号
        3. 多字符：检查是否包含有效字符（中文、字母、数字）

        Args:
            text: 识别的文本

        Returns:
            bool: 是否为有效文本
        """
        if not text or len(text) == 0:
            return False

        # 单字符处理
        if len(text) == 1:
            char = text[0]
            # 保留中文字符
            if self._is_chinese(char):
                return True
            # 保留字母和数字
            if char.isalnum():
                return True
            # 过滤其他单字符（符号等）
            return False

        # 多字符：检查是否包含有效字符
        has_valid_char = any(
            c.isalnum() or self._is_chinese(c) for c in text
        )
        return has_valid_char

    def detect_and_recognize(self, image_bytes: bytes) -> list:
        """
        检测图片中的文字位置和内容

        Args:
            image_bytes: 图片的字节数据

        Returns:
            list: OCR结果列表，每个元素为字典:
                {
                    "box": [x1, y1, x2, y2, x3, y3, x4, y4],  # 四个角点坐标
                    "text": "识别的文字",
                    "confidence": 0.95  # 置信度
                }
        """
        # 将字节转换为numpy数组
        image = Image.open(io.BytesIO(image_bytes))
        image_array = np.array(image)

        # 执行OCR
        result = self.ocr.ocr(image_array, cls=True)

        if result is None or len(result) == 0 or result[0] is None:
            return []

        # 解析结果
        ocr_results = []
        for line in result[0]:
            box = line[0]  # [[x1,y1], [x2,y2], [x3,y3], [x4,y4]]
            text = line[1][0]  # 识别的文字
            confidence = line[1][1]  # 置信度

            # 置信度过滤
            if confidence < self.confidence_threshold:
                continue

            # 文本有效性过滤
            if not self._is_valid_text(text):
                continue

            # 将box转换为平面列表 [x1, y1, x2, y2, x3, y3, x4, y4]
            flat_box = [coord for point in box for coord in point]

            ocr_results.append({
                "box": flat_box,
                "text": text,
                "confidence": confidence
            })

        return ocr_results
