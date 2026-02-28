#!/usr/bin/env python3
"""图像处理模块 - 使用背景色采样填充技术去除图片中的文字"""

import cv2
import numpy as np
from PIL import Image
import io


class ImageProcessor:
    """图像处理器，用于去除图片中的文字区域"""

    def __init__(self, sample_margin: int = 15, expand_ratio: float = 0.09,
                 min_expand: int = 3, max_expand: int = 20):
        """
        初始化图像处理器

        Args:
            sample_margin: 背景色采样的外围边距（避免采样到文字边缘）
            expand_ratio: 动态扩展比例（基于文字box尺寸）
            min_expand: 最小扩展像素数
            max_expand: 最大扩展像素数
        """
        self.sample_margin = sample_margin
        self.expand_ratio = expand_ratio
        self.min_expand = min_expand
        self.max_expand = max_expand

    def _calculate_expand_margin(self, box: list) -> int:
        """
        根据文字box大小动态计算扩展边距

        Args:
            box: 文字区域坐标 [x1, y1, x2, y2, x3, y3, x4, y4]

        Returns:
            扩展像素数
        """
        x_coords = [box[0], box[2], box[4], box[6]]
        y_coords = [box[1], box[3], box[5], box[7]]

        box_width = max(x_coords) - min(x_coords)
        box_height = max(y_coords) - min(y_coords)

        # 基于较小维度计算扩展边距
        min_dimension = min(box_width, box_height)
        expand_margin = int(min_dimension * self.expand_ratio)

        # 限制在最小和最大值之间
        return max(self.min_expand, min(expand_margin, self.max_expand))

    def _sample_background_color(self, image_array: np.ndarray, box: list, margin: int = 10) -> np.ndarray:
        """
        从文字区域外围采样背景色

        Args:
            image_array: 图像数组 (RGB格式)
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

        samples = []

        # 上边外围
        if min_y > margin:
            region = image_array[max(0, min_y - margin):min_y,
                                max(0, min_x - margin):min(width, max_x + margin)]
            if region.size > 0:
                samples.append(region.reshape(-1, 3))

        # 下边外围
        if max_y < height - margin:
            region = image_array[max_y:min(height, max_y + margin),
                                max(0, min_x - margin):min(width, max_x + margin)]
            if region.size > 0:
                samples.append(region.reshape(-1, 3))

        # 左边外围
        if min_x > margin:
            region = image_array[max(0, min_y - margin):min(height, max_y + margin),
                                max(0, min_x - margin):min_x]
            if region.size > 0:
                samples.append(region.reshape(-1, 3))

        # 右边外围
        if max_x < width - margin:
            region = image_array[max(0, min_y - margin):min(height, max_y + margin),
                                max_x:min(width, max_x + margin)]
            if region.size > 0:
                samples.append(region.reshape(-1, 3))

        if not samples:
            return np.array([255, 255, 255], dtype=np.uint8)

        # 合并所有采样点并计算中位数颜色
        all_samples = np.vstack(samples)
        bg_color = np.median(all_samples, axis=0).astype(np.uint8)

        return bg_color

    def _expand_polygon(self, points: np.ndarray, margin: int, img_shape: tuple) -> np.ndarray:
        """
        使用形态学膨胀均匀扩展多边形区域

        Args:
            points: 多边形顶点坐标数组 shape=(4, 2)
            margin: 扩展的像素数
            img_shape: 图像形状 (height, width)

        Returns:
            扩展后的mask
        """
        height, width = img_shape[:2]

        # 创建原始多边形mask
        mask = np.zeros((height, width), dtype=np.uint8)
        cv2.fillPoly(mask, [points.astype(np.int32)], 255)

        # 使用椭圆核进行形态学膨胀（更均匀的扩展）
        kernel_size = margin * 2 + 1
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel_size, kernel_size))
        dilated_mask = cv2.dilate(mask, kernel, iterations=1)

        return dilated_mask

    def _detect_gradient(self, image_array: np.ndarray, box: list,
                         margin: int = 15, bg_color: np.ndarray = None) -> dict:
        """
        检测背景是否为渐变，并提取渐变参数

        Args:
            image_array: 图像数组 (RGB格式)
            box: 文字区域坐标 [x1, y1, x2, y2, x3, y3, x4, y4]
            margin: 采样边距
            bg_color: 背景参考颜色（用于验证采样颜色是否合理）

        Returns:
            {
                'is_gradient': bool,
                'direction': 'horizontal' | 'vertical' | None,
                'start_color': np.ndarray | None,  # 起始色
                'end_color': np.ndarray | None      # 结束色
            }
        """
        x_coords = [box[0], box[2], box[4], box[6]]
        y_coords = [box[1], box[3], box[5], box[7]]
        min_x, max_x = int(min(x_coords)), int(max(x_coords))
        min_y, max_y = int(min(y_coords)), int(max(y_coords))

        height, width = image_array.shape[:2]

        def sample_region(y1, y2, x1, x2):
            """安全采样一个区域的中位数颜色"""
            y1, y2 = max(0, y1), min(height, y2)
            x1, x2 = max(0, x1), min(width, x2)
            if y2 <= y1 or x2 <= x1:
                return None
            region = image_array[y1:y2, x1:x2]
            if region.size == 0:
                return None
            return np.median(region.reshape(-1, 3), axis=0)

        # 采样上边和下边（检测垂直渐变）
        top_color = sample_region(min_y - margin, min_y, min_x, max_x)
        bottom_color = sample_region(max_y, max_y + margin, min_x, max_x)

        # 采样左边和右边（检测水平渐变）
        left_color = sample_region(min_y, max_y, min_x - margin, min_x)
        right_color = sample_region(min_y, max_y, max_x, max_x + margin)

        # 计算颜色差异
        vertical_diff = 0
        horizontal_diff = 0

        if top_color is not None and bottom_color is not None:
            vertical_diff = np.sqrt(np.sum((top_color - bottom_color) ** 2))

        if left_color is not None and right_color is not None:
            horizontal_diff = np.sqrt(np.sum((left_color - right_color) ** 2))

        # 渐变阈值
        GRADIENT_THRESHOLD = 30

        # 验证采样颜色是否与背景色相近（避免采样到文字颜色）
        MAX_DEVIATION = 80  # 采样颜色与背景色的最大允许偏差

        def is_valid_color(color):
            """检查采样颜色是否与背景色足够接近"""
            if color is None or bg_color is None:
                return True  # 没有参考背景色时不验证
            diff = np.sqrt(np.sum((color - bg_color) ** 2))
            return diff < MAX_DEVIATION

        # 判断渐变方向
        if vertical_diff > horizontal_diff and vertical_diff > GRADIENT_THRESHOLD:
            # 验证颜色有效性
            if is_valid_color(top_color) and is_valid_color(bottom_color):
                return {
                    'is_gradient': True,
                    'direction': 'vertical',
                    'start_color': top_color.astype(np.uint8),
                    'end_color': bottom_color.astype(np.uint8)
                }
        elif horizontal_diff > GRADIENT_THRESHOLD:
            if is_valid_color(left_color) and is_valid_color(right_color):
                return {
                    'is_gradient': True,
                    'direction': 'horizontal',
                    'start_color': left_color.astype(np.uint8),
                    'end_color': right_color.astype(np.uint8)
                }

        return {
            'is_gradient': False,
            'direction': None,
            'start_color': None,
            'end_color': None
        }

    def _fill_gradient(self, image_array: np.ndarray, mask: np.ndarray,
                       direction: str, start_color: np.ndarray,
                       end_color: np.ndarray) -> np.ndarray:
        """
        用渐变色填充mask区域（向量化版本）

        Args:
            image_array: 图像数组
            mask: 填充区域mask
            direction: 'horizontal' 或 'vertical'
            start_color: 起始色 RGB
            end_color: 结束色 RGB

        Returns:
            填充后的图像数组
        """
        result = image_array.copy()

        # 获取mask区域的边界
        coords = np.where(mask > 0)
        if len(coords[0]) == 0:
            return result

        min_y, max_y = coords[0].min(), coords[0].max()
        min_x, max_x = coords[1].min(), coords[1].max()

        # 创建坐标网格
        y_range = max_y - min_y + 1
        x_range = max_x - min_x + 1

        # 计算权重矩阵
        if direction == 'vertical':
            t = np.linspace(0, 1, y_range).reshape(-1, 1)
            t = np.broadcast_to(t, (y_range, x_range))
        else:
            t = np.linspace(0, 1, x_range).reshape(1, -1)
            t = np.broadcast_to(t, (y_range, x_range))

        # 计算渐变颜色（向量化）
        gradient = (start_color * (1 - t[:, :, np.newaxis]) +
                    end_color * t[:, :, np.newaxis]).astype(np.uint8)

        # 只填充mask区域
        region_mask = mask[min_y:max_y+1, min_x:max_x+1] > 0
        result[min_y:max_y+1, min_x:max_x+1][region_mask] = gradient[region_mask]

        return result

    def remove_text(self, image_bytes: bytes, ocr_results: list) -> bytes:
        """
        根据OCR结果去除图片中的文字，使用背景色采样填充

        Args:
            image_bytes: 原图片的字节数据
            ocr_results: OCR结果列表，每个元素包含box信息

        Returns:
            bytes: 处理后的图片字节数据
        """
        # 将字节转换为numpy数组
        image = Image.open(io.BytesIO(image_bytes))
        image_array = np.array(image)

        # 确保是RGB格式
        if len(image_array.shape) == 2:
            # 灰度图转RGB
            image_array = cv2.cvtColor(image_array, cv2.COLOR_GRAY2RGB)
        elif image_array.shape[2] == 4:
            # 保存alpha通道
            alpha_channel = image_array[:, :, 3].copy()
            has_alpha = True
            image_array = image_array[:, :, :3]
        else:
            has_alpha = False
            alpha_channel = None

        # 创建工作副本
        result_array = image_array.copy()
        height, width = result_array.shape[:2]

        # 对每个文字区域进行处理
        for result in ocr_results:
            box = result["box"]
            # box格式: [x1, y1, x2, y2, x3, y3, x4, y4]
            points = np.array([
                [box[0], box[1]],
                [box[2], box[3]],
                [box[4], box[5]],
                [box[6], box[7]]
            ], dtype=np.float32)

            # 动态计算扩展边距（基于文字大小）
            expand_margin = self._calculate_expand_margin(box)

            # 先采样背景色（用于后续验证）
            bg_color = self._sample_background_color(result_array, box, margin=self.sample_margin)

            # 使用形态学膨胀扩展多边形区域
            expanded_mask = self._expand_polygon(points, expand_margin, (height, width))

            # 检测渐变（传入背景色进行验证）
            gradient_info = self._detect_gradient(result_array, box, margin=self.sample_margin, bg_color=bg_color)

            if gradient_info['is_gradient']:
                # 渐变填充
                result_array = self._fill_gradient(
                    result_array, expanded_mask,
                    gradient_info['direction'],
                    gradient_info['start_color'],
                    gradient_info['end_color']
                )
            else:
                # 纯色填充（原有逻辑）
                result_array[expanded_mask > 0] = tuple(int(c) for c in bg_color)

            # 对填充区域边缘进行高斯模糊以平滑过渡
            # 找到膨胀区域的边界
            contours, _ = cv2.findContours(expanded_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            if contours:
                x, y, w, h = cv2.boundingRect(contours[0])
                # 扩展模糊区域边界
                blur_margin = 3
                blur_x1 = max(0, x - blur_margin)
                blur_y1 = max(0, y - blur_margin)
                blur_x2 = min(width, x + w + blur_margin)
                blur_y2 = min(height, y + h + blur_margin)

                # 提取区域并模糊
                region = result_array[blur_y1:blur_y2, blur_x1:blur_x2].copy()
                region_mask = expanded_mask[blur_y1:blur_y2, blur_x1:blur_x2]

                # 对整个区域进行模糊
                blurred = cv2.GaussianBlur(region, (5, 5), 0)

                # 只在mask的边缘区域混合模糊结果
                # 找到边缘（膨胀后的边界）
                eroded_mask = cv2.erode(region_mask, np.ones((3, 3), np.uint8), iterations=2)
                edge_mask = region_mask - eroded_mask  # 边缘区域

                # 混合边缘
                for c in range(3):
                    region[:, :, c] = np.where(
                        edge_mask > 0,
                        blurred[:, :, c],
                        region[:, :, c]
                    )

                result_array[blur_y1:blur_y2, blur_x1:blur_x2] = region

        # 恢复alpha通道
        if has_alpha:
            result_array = np.dstack([result_array, alpha_channel])

        # 转换为图像
        result_image = Image.fromarray(result_array)

        # 转换为字节
        output_buffer = io.BytesIO()
        # 保持原格式保存
        format_hint = Image.open(io.BytesIO(image_bytes)).format or 'PNG'
        if format_hint == 'JPEG':
            result_image.save(output_buffer, format='JPEG', quality=95)
        else:
            result_image.save(output_buffer, format='PNG')
        output_buffer.seek(0)

        return output_buffer.read()
