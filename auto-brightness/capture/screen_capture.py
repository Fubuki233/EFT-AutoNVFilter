"""
自动屏幕截图工具
带场景变化检测，避免重复采样
"""

import os
import sys
import time
import json
from datetime import datetime
from pathlib import Path

import mss
import cv2
import numpy as np
from PIL import Image

# 添加父目录到路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import (
    CAPTURE_INTERVAL,
    RAW_IMAGES_DIR,
    CAPTURE_QUALITY,
    SCENE_CHANGE_THRESHOLD
)
from capture.scene_detector import SceneDetector


class ScreenCapture:
    """屏幕截图工具"""
    
    def __init__(self, output_dir: str = None, interval: float = 5.0):
        """
        初始化截图工具
        
        参数:
            output_dir: 输出目录
            interval: 截图间隔（秒）
        """
        self.output_dir = output_dir or RAW_IMAGES_DIR
        self.interval = interval
        self.scene_detector = SceneDetector(threshold=SCENE_CHANGE_THRESHOLD)
        
        # 确保输出目录存在
        os.makedirs(self.output_dir, exist_ok=True)
        
        # 统计信息
        self.stats = {
            'total_captures': 0,
            'saved_images': 0,
            'skipped_images': 0,
            'start_time': None,
            'captures': []
        }
    
    def capture_screen(self, monitor_number: int = 1) -> np.ndarray:
        """
        捕获屏幕
        
        参数:
            monitor_number: 显示器编号（1为主显示器）
        
        返回:
            numpy数组格式的图像（BGR）
        """
        with mss.mss() as sct:
            # 获取显示器
            if monitor_number == 0:
                monitor = sct.monitors[0]  # 所有显示器
            else:
                monitor = sct.monitors[monitor_number]
            
            # 截图
            screenshot = sct.grab(monitor)
            
            # 转换为numpy数组
            img = np.array(screenshot)
            
            # 转换颜色空间：BGRA -> BGR
            img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
            
            return img
    
    def generate_filename(self) -> str:
        """
        生成文件名
        
        返回:
            格式: raw_YYYYMMDD_HHMMSS.png
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"raw_{timestamp}.png"
    
    def save_image(self, image: np.ndarray, filename: str = None) -> str:
        """
        保存图像
        
        参数:
            image: 图像数组
            filename: 文件名（可选）
        
        返回:
            保存的文件路径
        """
        if filename is None:
            filename = self.generate_filename()
        
        filepath = os.path.join(self.output_dir, filename)
        
        # 使用PIL保存以控制质量
        img_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        pil_image = Image.fromarray(img_rgb)
        pil_image.save(filepath, 'PNG', optimize=True)
        
        return filepath
    
    def run_continuous(self, duration: int = None):
        """
        持续运行截图
        
        参数:
            duration: 运行时长（秒），None表示无限运行
        """
        print("=" * 60)
        print("自动截图工具启动")
        print("=" * 60)
        print(f"输出目录: {self.output_dir}")
        print(f"截图间隔: {self.interval}秒")
        print(f"场景变化阈值: {SCENE_CHANGE_THRESHOLD}")
        print(f"运行时长: {'无限' if duration is None else f'{duration}秒'}")
        print("按 Ctrl+C 停止")
        print("=" * 60)
        print()
        
        self.stats['start_time'] = datetime.now().isoformat()
        start_time = time.time()
        
        try:
            while True:
                # 检查是否超时
                if duration and (time.time() - start_time) > duration:
                    print("\n达到运行时长，停止截图")
                    break
                
                # 捕获屏幕
                image = self.capture_screen()
                self.stats['total_captures'] += 1
                
                # 检测场景变化
                is_changed, diff, info = self.scene_detector.is_scene_changed(image)
                
                # 获取场景统计
                stats = self.scene_detector.get_scene_statistics(image)
                
                timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                
                if is_changed:
                    # 保存图像
                    filename = self.generate_filename()
                    filepath = self.save_image(image, filename)
                    
                    self.stats['saved_images'] += 1
                    
                    # 记录捕获信息
                    capture_info = {
                        'filename': filename,
                        'timestamp': timestamp,
                        'brightness': stats['mean_brightness'],
                        'estimated_scene': stats['estimated_scene'],
                        'hist_diff': info.get('hist_diff', 0),
                        'reason': info.get('reason', 'unknown')
                    }
                    self.stats['captures'].append(capture_info)
                    
                    print(f"[{timestamp}] ✓ 保存: {filename}")
                    print(f"              亮度: {stats['mean_brightness']:.1f}, "
                          f"场景: {stats['estimated_scene']}, "
                          f"差异: {diff:.3f}")
                else:
                    self.stats['skipped_images'] += 1
                    print(f"[{timestamp}] ○ 跳过 (场景未变化, 差异: {diff:.3f})")
                
                # 等待下一次截图
                time.sleep(self.interval)
        
        except KeyboardInterrupt:
            print("\n\n用户中断，正在保存统计信息...")
        
        finally:
            self.save_stats()
            self.print_summary()
    
    def save_stats(self):
        """保存统计信息"""
        stats_file = os.path.join(self.output_dir, 'capture_stats.json')
        
        self.stats['end_time'] = datetime.now().isoformat()
        self.stats['duration_seconds'] = (
            datetime.fromisoformat(self.stats['end_time']) - 
            datetime.fromisoformat(self.stats['start_time'])
        ).total_seconds()
        
        with open(stats_file, 'w', encoding='utf-8') as f:
            json.dump(self.stats, f, indent=2, ensure_ascii=False)
        
        print(f"\n统计信息已保存到: {stats_file}")
    
    def print_summary(self):
        """打印摘要信息"""
        print("\n" + "=" * 60)
        print("截图统计")
        print("=" * 60)
        print(f"总截图次数: {self.stats['total_captures']}")
        print(f"保存图片数: {self.stats['saved_images']}")
        print(f"跳过图片数: {self.stats['skipped_images']}")
        
        if self.stats['total_captures'] > 0:
            save_rate = (self.stats['saved_images'] / self.stats['total_captures']) * 100
            print(f"保存率: {save_rate:.1f}%")
        
        if 'duration_seconds' in self.stats:
            print(f"运行时长: {self.stats['duration_seconds']:.0f}秒")
        
        print("=" * 60)


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='自动截图工具')
    parser.add_argument('--interval', type=float, default=CAPTURE_INTERVAL,
                        help='截图间隔（秒）')
    parser.add_argument('--duration', type=int, default=None,
                        help='运行时长（秒），不指定则无限运行')
    parser.add_argument('--output', type=str, default=RAW_IMAGES_DIR,
                        help='输出目录')
    parser.add_argument('--threshold', type=float, default=SCENE_CHANGE_THRESHOLD,
                        help='场景变化阈值（0-1）')
    
    args = parser.parse_args()
    
    # 创建截图工具
    capturer = ScreenCapture(
        output_dir=args.output,
        interval=args.interval
    )
    
    # 更新场景检测阈值
    capturer.scene_detector.threshold = args.threshold
    
    # 运行
    capturer.run_continuous(duration=args.duration)


if __name__ == "__main__":
    main()
