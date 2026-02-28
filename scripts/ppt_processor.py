#!/usr/bin/env python3
"""PPT处理模块 - 读取、处理和重建PPT幻灯片"""

import io
import os
import numpy as np
from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.util import Pt, Emu
from pptx.dml.color import RGBColor

from ocr_processor import OCRProcessor
from image_processor import ImageProcessor


class PPTProcessor:
    """PPT处理器，整合OCR和图像处理功能"""

    def __init__(self, lang: str = 'ch', confidence_threshold: float = 0.7):
        """
        初始化PPT处理器

        Args:
            lang: OCR语言，'ch'表示中英文混合，'en'表示英文
            confidence_threshold: OCR置信度阈值
        """
        self.ocr_processor = OCRProcessor(lang=lang, confidence_threshold=confidence_threshold)
        self.image_processor = ImageProcessor()
        # 缓存原始图片数组用于颜色提取
        self._current_image_array = None

    def process(self, input_path: str, output_path: str):
        """
        处理PPT文件，识别图片中的文字并替换为可编辑文本框

        Args:
            input_path: 输入PPT文件路径
            output_path: 输出PPT文件路径
        """
        prs = Presentation(input_path)
        total_slides = len(prs.slides)
        print(f"共 {total_slides} 张幻灯片")

        for slide_idx, slide in enumerate(prs.slides):
            print(f"\n处理幻灯片 {slide_idx + 1}/{total_slides}")

            # 收集需要处理的图片shape
            shapes_to_process = []
            for shape in slide.shapes:
                if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                    shapes_to_process.append(shape)

            print(f"  发现 {len(shapes_to_process)} 张图片")

            for shape in shapes_to_process:
                self._process_picture_shape(slide, shape)

        # 保存结果
        prs.save(output_path)

    def _process_picture_shape(self, slide, shape):
        """
        处理单个图片shape

        Args:
            slide: 幻灯片对象
            shape: 图片shape对象
        """
        # 保存原始位置和大小信息
        left = shape.left
        top = shape.top
        width = shape.width
        height = shape.height

        print(f"    处理图片: 位置=({left}, {top}), 大小=({width}x{height})")

        # 提取图片数据
        image_bytes = shape.image.blob

        # 缓存原始图片数组用于颜色提取
        pil_image = Image.open(io.BytesIO(image_bytes))
        self._current_image_array = np.array(pil_image)

        # 获取原始图片的像素尺寸
        img_pixel_width, img_pixel_height = pil_image.size

        # OCR检测文字
        ocr_results = self.ocr_processor.detect_and_recognize(image_bytes)
        print(f"    检测到 {len(ocr_results)} 个文字区域")

        if not ocr_results:
            return

        # 去除文字
        cleaned_image_bytes = self.image_processor.remove_text(image_bytes, ocr_results)

        # 删除原shape
        shape._element.getparent().remove(shape._element)

        # 插入处理后的图片
        cleaned_image_stream = io.BytesIO(cleaned_image_bytes)
        new_picture = slide.shapes.add_picture(
            cleaned_image_stream,
            left, top, width, height
        )

        # 在文字位置添加文本框
        for result in ocr_results:
            self._add_textbox(
                slide, result, left, top, width, height,
                img_pixel_width, img_pixel_height
            )

    def _sample_background_color_from_outside(self, image_array: np.ndarray, box: list, margin: int = 10) -> np.ndarray:
        """
        从文字区域外围采样背景色（避免采样到文字边缘的抗锯齿像素）

        Args:
            image_array: 图像数组
            box: 文字区域坐标 [x1, y1, x2, y2, x3, y3, x4, y4]
            margin: 采样边距

        Returns:
            背景颜色 (RGB)
        """
        x_coords = [box[0], box[2], box[4], box[6]]
        y_coords = [box[1], box[3], box[5], box[7]]
        min_x, max_x = int(min(x_coords)), int(max(x_coords))
        min_y, max_y = int(min(y_coords)), int(max(y_coords))

        height, width = image_array.shape[:2]

        # 确保是RGB格式
        if len(image_array.shape) == 2:
            image_array = np.stack([image_array, image_array, image_array], axis=2)
        elif image_array.shape[2] == 4:
            image_array = image_array[:, :, :3]

        samples = []

        # 上边外围
        if min_y > margin:
            region = image_array[max(0, min_y - margin):min_y,
                                max(0, min_x):min(width, max_x)]
            if region.size > 0:
                samples.append(region.reshape(-1, 3))

        # 下边外围
        if max_y < height - margin:
            region = image_array[max_y:min(height, max_y + margin),
                                max(0, min_x):min(width, max_x)]
            if region.size > 0:
                samples.append(region.reshape(-1, 3))

        # 左边外围
        if min_x > margin:
            region = image_array[max(0, min_y):min(height, max_y),
                                max(0, min_x - margin):min_x]
            if region.size > 0:
                samples.append(region.reshape(-1, 3))

        # 右边外围
        if max_x < width - margin:
            region = image_array[max(0, min_y):min(height, max_y),
                                max_x:min(width, max_x + margin)]
            if region.size > 0:
                samples.append(region.reshape(-1, 3))

        if not samples:
            return np.array([128, 128, 128], dtype=np.uint8)

        # 合并所有采样点并计算中位数颜色
        all_samples = np.vstack(samples)
        bg_color = np.median(all_samples, axis=0).astype(np.uint8)

        return bg_color

    def _extract_text_color(self, box) -> RGBColor:
        """
        从文字区域提取文字颜色

        改进逻辑：
        - 从OCR box外围采样背景色（避免抗锯齿像素干扰）
        - 在box内部找出与背景色差异最大的像素作为文字色

        Args:
            box: 文字区域坐标 [x1, y1, x2, y2, x3, y3, x4, y4]

        Returns:
            RGBColor: 文字颜色
        """
        if self._current_image_array is None:
            return RGBColor(0, 0, 0)

        image_array = self._current_image_array

        x_coords = [box[0], box[2], box[4], box[6]]
        y_coords = [box[1], box[3], box[5], box[7]]
        min_x, max_x = int(min(x_coords)), int(max(x_coords))
        min_y, max_y = int(min(y_coords)), int(max(y_coords))

        height, width = image_array.shape[:2]

        # 边界检查
        min_x = max(0, min_x)
        max_x = min(width, max_x)
        min_y = max(0, min_y)
        max_y = min(height, max_y)

        # 裁剪文字区域
        region = image_array[min_y:max_y, min_x:max_x]
        h, w = region.shape[:2]

        if h < 3 or w < 3:
            return RGBColor(0, 0, 0)

        # 确保是RGB格式
        if len(region.shape) == 2:
            region = np.stack([region, region, region], axis=2)
        elif region.shape[2] == 4:
            region = region[:, :, :3]

        # 1. 从box外围采样背景色
        bg_color = self._sample_background_color_from_outside(image_array, box, margin=10)

        # 2. 获取区域内所有像素
        all_pixels = region.reshape(-1, 3)

        # 3. 计算每个像素与背景色的距离
        distances = np.sqrt(np.sum((all_pixels.astype(float) - bg_color.astype(float)) ** 2, axis=1))

        # 4. 找出与背景色差异最大的像素（这些是文字像素）
        max_distance = np.max(distances)

        if max_distance < 30:
            # 差异太小，根据背景亮度决定文字颜色
            bg_brightness = 0.299 * bg_color[0] + 0.587 * bg_color[1] + 0.114 * bg_color[2]
            if bg_brightness > 128:
                return RGBColor(0, 0, 0)  # 浅色背景用深色文字
            else:
                return RGBColor(255, 255, 255)  # 深色背景用浅色文字

        # 选择与背景差异最大的前30%像素作为文字像素
        threshold = np.percentile(distances, 70)
        text_mask = distances > threshold

        if text_mask.sum() > 0:
            text_pixels = all_pixels[text_mask]
            # 使用中位数来获得代表性的文字颜色
            text_color = np.median(text_pixels, axis=0).astype(int)
        else:
            # 根据背景亮度决定文字颜色
            bg_brightness = 0.299 * bg_color[0] + 0.587 * bg_color[1] + 0.114 * bg_color[2]
            if bg_brightness > 128:
                return RGBColor(0, 0, 0)
            else:
                return RGBColor(255, 255, 255)

        # 确保颜色值在有效范围内
        text_color = np.clip(text_color, 0, 255).astype(int)

        return RGBColor(int(text_color[0]), int(text_color[1]), int(text_color[2]))

    def _calculate_font_size(self, box, img_pixel_height, pic_height_emu) -> int:
        """
        根据文字box高度计算字体大小

        Args:
            box: 文字区域坐标 [x1, y1, x2, y2, x3, y3, x4, y4]
            img_pixel_height: 原始图片像素高度
            pic_height_emu: PPT中图片高度(EMU)

        Returns:
            int: 字体大小(PT)
        """
        y_coords = [box[1], box[3], box[5], box[7]]
        text_height_px = max(y_coords) - min(y_coords)

        if img_pixel_height == 0:
            return 12

        # 计算比例
        ratio = text_height_px / img_pixel_height

        # 转换为PT (1 inch = 72pt, 1 inch = 914400 EMU)
        pic_height_inches = pic_height_emu / 914400
        font_size_pt = ratio * pic_height_inches * 72

        # 缩小字体以更接近实际文字大小（OCR box通常比实际文字大）
        font_size_pt = font_size_pt * 0.75

        # 限制范围在8-72pt之间
        return max(min(int(font_size_pt), 72), 8)

    def _add_textbox(self, slide, ocr_result, pic_left, pic_top, pic_width, pic_height,
                      img_pixel_width, img_pixel_height):
        """
        在幻灯片上添加文本框

        Args:
            slide: 幻灯片对象
            ocr_result: OCR结果字典
            pic_left: 图片左边距(EMU)
            pic_top: 图片上边距(EMU)
            pic_width: 图片宽度(EMU)
            pic_height: 图片高度(EMU)
            img_pixel_width: 原始图片像素宽度
            img_pixel_height: 原始图片像素高度
        """
        box = ocr_result["box"]
        text = ocr_result["text"]

        # box格式: [x1, y1, x2, y2, x3, y3, x4, y4] (图片像素坐标)
        # 计算文字框的边界
        x_coords = [box[0], box[2], box[4], box[6]]
        y_coords = [box[1], box[3], box[5], box[7]]

        min_x = min(x_coords)
        max_x = max(x_coords)
        min_y = min(y_coords)
        max_y = max(y_coords)

        # 计算相对位置 (0-1)
        rel_left = min_x / img_pixel_width
        rel_top = min_y / img_pixel_height
        rel_width = (max_x - min_x) / img_pixel_width
        rel_height = (max_y - min_y) / img_pixel_height

        # 文本框扩大5%以适应默认边距
        expand_ratio = 0.05
        rel_width_expanded = rel_width * (1 + expand_ratio)
        rel_height_expanded = rel_height * (1 + expand_ratio)

        # 调整位置使扩展后的框居中于原位置
        rel_left_expanded = rel_left - (rel_width_expanded - rel_width) / 2
        rel_top_expanded = rel_top - (rel_height_expanded - rel_height) / 2

        # 转换为EMU单位
        textbox_left = int(pic_left + rel_left_expanded * pic_width)
        textbox_top = int(pic_top + rel_top_expanded * pic_height)
        textbox_width = max(int(rel_width_expanded * pic_width), int(Pt(12).emu))  # 最小宽度
        textbox_height = max(int(rel_height_expanded * pic_height), int(Pt(12).emu))  # 最小高度

        # 添加文本框
        textbox = slide.shapes.add_textbox(
            textbox_left, textbox_top, textbox_width, textbox_height
        )

        # 设置文本内容
        text_frame = textbox.text_frame
        text_frame.word_wrap = True
        p = text_frame.paragraphs[0]
        p.text = text

        # 提取文字颜色
        text_color = self._extract_text_color(box)

        # 计算字体大小
        font_size = self._calculate_font_size(box, img_pixel_height, pic_height)

        # 应用样式到文本
        run = p.runs[0]
        run.font.size = Pt(font_size)
        run.font.color.rgb = text_color
