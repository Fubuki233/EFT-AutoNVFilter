"""
场景变化检测器
使用直方图差异和亮度估计来检测场景是否发生显著变化
"""

import cv2
import numpy as np
from typing import Optional, Tuple


class SceneDetector:
    """场景变化检测器"""
    
    def __init__(self, threshold: float = 0.15):
        """
        初始化场景检测器
        
        参数:
            threshold: 场景变化阈值（0-1），越小越敏感
        """
        self.threshold = threshold
        self.last_hist: Optional[np.ndarray] = None
        self.last_brightness: Optional[float] = None
    
    def compute_histogram(self, image: np.ndarray, bins: int = 256) -> np.ndarray:
        """
        计算图像的直方图
        
        参数:
            image: 输入图像（BGR或RGB）
            bins: 直方图bin数量
        
        返回:
            归一化的直方图
        """
        # 转换为灰度图
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image
        
        # 计算直方图
        hist = cv2.calcHist([gray], [0], None, [bins], [0, 256])
        
        # 归一化
        hist = cv2.normalize(hist, hist).flatten()
        
        return hist
    
    def compute_brightness(self, image: np.ndarray) -> float:
        """
        计算图像的平均亮度
        
        参数:
            image: 输入图像
        
        返回:
            平均亮度（0-255）
        """
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image
        
        return np.mean(gray)
    
    def histogram_difference(self, hist1: np.ndarray, hist2: np.ndarray) -> float:
        """
        计算两个直方图的差异
        
        参数:
            hist1: 第一个直方图
            hist2: 第二个直方图
        
        返回:
            差异值（0-1），0表示完全相同，1表示完全不同
        """
        # 使用巴氏距离（Bhattacharyya distance）
        return cv2.compareHist(hist1, hist2, cv2.HISTCMP_BHATTACHARYYA)
    
    def is_scene_changed(self, image: np.ndarray) -> Tuple[bool, float, dict]:
        """
        检测场景是否发生变化
        
        参数:
            image: 当前帧图像
        
        返回:
            (是否变化, 差异值, 详细信息)
        """
        # 计算当前帧的直方图和亮度
        current_hist = self.compute_histogram(image)
        current_brightness = self.compute_brightness(image)
        
        # 如果是第一帧，保存并返回True
        if self.last_hist is None:
            self.last_hist = current_hist
            self.last_brightness = current_brightness
            return True, 1.0, {
                'reason': 'first_frame',
                'brightness': current_brightness,
                'hist_diff': 0.0
            }
        
        # 计算直方图差异
        hist_diff = self.histogram_difference(self.last_hist, current_hist)
        
        # 计算亮度变化
        brightness_diff = abs(current_brightness - self.last_brightness)
        brightness_change_ratio = brightness_diff / 255.0
        
        # 判断是否发生场景变化
        is_changed = hist_diff > self.threshold or brightness_change_ratio > 0.2
        
        # 详细信息
        info = {
            'hist_diff': float(hist_diff),
            'brightness': float(current_brightness),
            'brightness_diff': float(brightness_diff),
            'brightness_change_ratio': float(brightness_change_ratio),
            'threshold': self.threshold
        }
        
        # 如果场景变化，更新参考帧
        if is_changed:
            self.last_hist = current_hist
            self.last_brightness = current_brightness
            info['reason'] = 'scene_changed'
        else:
            info['reason'] = 'no_change'
        
        return is_changed, hist_diff, info
    
    def reset(self):
        """重置检测器状态"""
        self.last_hist = None
        self.last_brightness = None
    
    def get_scene_statistics(self, image: np.ndarray) -> dict:
        """
        获取场景的统计信息
        
        参数:
            image: 输入图像
        
        返回:
            统计信息字典
        """
        # 转换为灰度图
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image
        
        # 计算统计信息
        stats = {
            'mean_brightness': float(np.mean(gray)),
            'std_brightness': float(np.std(gray)),
            'min_brightness': float(np.min(gray)),
            'max_brightness': float(np.max(gray)),
            'median_brightness': float(np.median(gray)),
        }
        
        # 估计场景类型（简单规则）
        mean_brightness = stats['mean_brightness']
        if mean_brightness > 150:
            stats['estimated_scene'] = 'day'
        elif mean_brightness < 80:
            stats['estimated_scene'] = 'night'
        else:
            stats['estimated_scene'] = 'indoor'
        
        return stats


def test_scene_detector():
    """测试场景检测器"""
    import matplotlib.pyplot as plt
    
    detector = SceneDetector(threshold=0.15)
    
    # 创建测试图像
    # 场景1: 白天（亮）
    day_scene = np.random.randint(150, 255, (480, 640, 3), dtype=np.uint8)
    
    # 场景2: 黑夜（暗）
    night_scene = np.random.randint(0, 80, (480, 640, 3), dtype=np.uint8)
    
    # 场景3: 室内（中等亮度）
    indoor_scene = np.random.randint(80, 150, (480, 640, 3), dtype=np.uint8)
    
    scenes = [
        ('Day', day_scene),
        ('Day Similar', day_scene + np.random.randint(-10, 10, day_scene.shape, dtype=np.int16).astype(np.uint8)),
        ('Night', night_scene),
        ('Indoor', indoor_scene),
    ]
    
    print("场景变化检测测试:\n")
    
    for name, scene in scenes:
        is_changed, diff, info = detector.is_scene_changed(scene)
        stats = detector.get_scene_statistics(scene)
        
        print(f"场景: {name}")
        print(f"  变化: {is_changed}")
        print(f"  直方图差异: {diff:.3f}")
        print(f"  平均亮度: {stats['mean_brightness']:.1f}")
        print(f"  估计类型: {stats['estimated_scene']}")
        print(f"  详细信息: {info}")
        print()


if __name__ == "__main__":
    test_scene_detector()
