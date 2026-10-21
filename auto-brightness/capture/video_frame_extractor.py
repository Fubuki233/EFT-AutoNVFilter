"""
视频帧提取工具
从游戏录像中提取关键帧，自动检测场景变化
"""

import os
import sys
import argparse
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
from tqdm import tqdm

# 添加父目录到路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import (
    RAW_IMAGES_DIR,
    SCENE_CHANGE_THRESHOLD
)
from capture.scene_detector import SceneDetector


class VideoFrameExtractor:
    """视频帧提取器"""
    
    def __init__(
        self,
        output_dir: str = None,
        threshold: float = 0.15,
        skip_frames: int = 1
    ):
        """
        初始化提取器
        
        参数:
            output_dir: 输出目录
            threshold: 场景变化阈值
            skip_frames: 跳过的帧数（每隔N帧检查一次）
        """
        self.output_dir = output_dir or RAW_IMAGES_DIR
        self.threshold = threshold
        self.skip_frames = skip_frames
        self.scene_detector = SceneDetector(threshold=threshold)
        
        # 确保输出目录存在
        os.makedirs(self.output_dir, exist_ok=True)
        
        # 统计信息
        self.stats = {
            'total_frames': 0,
            'checked_frames': 0,
            'saved_frames': 0,
            'video_info': {}
        }
    
    def get_video_info(self, video_path: str) -> dict:
        """
        获取视频信息
        
        参数:
            video_path: 视频路径
        
        返回:
            视频信息字典
        """
        # 检查文件是否存在
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"视频文件不存在: {video_path}")
        
        # 检查文件大小
        file_size = os.path.getsize(video_path)
        if file_size == 0:
            raise Exception(f"视频文件为空: {video_path}")
        
        print(f"视频文件大小: {file_size / (1024*1024):.2f} MB")
        
        cap = cv2.VideoCapture(video_path)
        
        if not cap.isOpened():
            raise Exception(
                f"无法打开视频: {video_path}\n"
                f"可能的原因：\n"
                f"  1. 视频编解码器不支持\n"
                f"  2. 文件已损坏\n"
                f"  3. 需要安装 opencv-python-headless 或重新安装 opencv-python\n"
                f"解决方案：\n"
                f"  pip uninstall opencv-python opencv-python-headless\n"
                f"  pip install opencv-python"
            )
        
        # 尝试读取第一帧来验证视频
        ret, test_frame = cap.read()
        if not ret or test_frame is None:
            cap.release()
            raise Exception(
                f"无法读取视频帧: {video_path}\n"
                f"视频可能已损坏或编码格式不支持"
            )
        
        # 重置到开头
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        
        info = {
            'width': int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            'height': int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            'fps': cap.get(cv2.CAP_PROP_FPS),
            'total_frames': int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
            'duration': 0,
            'codec': int(cap.get(cv2.CAP_PROP_FOURCC))
        }
        
        # 验证信息有效性
        if info['width'] == 0 or info['height'] == 0:
            cap.release()
            raise Exception(
                f"无法获取视频分辨率: {video_path}\n"
                f"请检查视频文件是否完整"
            )
        
        if info['fps'] <= 0:
            print("警告: 无法获取准确的FPS，将通过实际读取估算")
            info['fps'] = 30.0  # 默认假设30fps
        
        if info['total_frames'] <= 0:
            print("警告: 无法获取总帧数，将在提取过程中计数")
            info['total_frames'] = -1
        
        if info['fps'] > 0 and info['total_frames'] > 0:
            info['duration'] = info['total_frames'] / info['fps']
        
        cap.release()
        
        return info
    
    def extract_frames(
        self,
        video_path: str,
        max_frames: Optional[int] = None,
        start_time: float = 0,
        end_time: Optional[float] = None
    ) -> int:
        """
        从视频提取帧
        
        参数:
            video_path: 视频文件路径
            max_frames: 最大提取帧数（None表示不限制）
            start_time: 开始时间（秒）
            end_time: 结束时间（秒，None表示到结尾）
        
        返回:
            提取的帧数
        """
        # 检查文件是否存在
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"视频文件不存在: {video_path}")
        
        # 获取视频信息
        video_info = self.get_video_info(video_path)
        self.stats['video_info'] = video_info
        
        print("=" * 60)
        print("视频帧提取工具")
        print("=" * 60)
        print(f"视频文件: {video_path}")
        print(f"分辨率: {video_info['width']}x{video_info['height']}")
        print(f"帧率: {video_info['fps']:.2f} FPS")
        print(f"总帧数: {video_info['total_frames']}")
        print(f"时长: {video_info['duration']:.2f} 秒")
        print(f"输出目录: {self.output_dir}")
        print(f"场景变化阈值: {self.threshold}")
        print(f"帧采样间隔: 每{self.skip_frames + 1}帧检查一次")
        print("=" * 60)
        print()
        
        # 打开视频
        cap = cv2.VideoCapture(video_path)
        
        # 设置起始位置
        if start_time > 0:
            start_frame = int(start_time * video_info['fps'])
            cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)
            print(f"从 {start_time:.2f} 秒开始提取")
        
        # 计算结束帧
        if end_time is not None:
            end_frame = int(end_time * video_info['fps'])
        else:
            end_frame = video_info['total_frames']
        
        # 重置场景检测器
        self.scene_detector.reset()
        
        # 提取帧
        frame_count = 0
        saved_count = 0
        
        # 获取视频文件名（不含扩展名）
        video_name = Path(video_path).stem
        
        # 创建进度条
        if video_info['total_frames'] > 0:
            total_to_process = (end_frame - int(start_time * video_info['fps'])) // (self.skip_frames + 1)
            pbar = tqdm(total=total_to_process, desc="提取帧")
        else:
            # 如果无法获取总帧数，使用不定长进度条
            pbar = tqdm(desc="提取帧", unit="帧")
        
        try:
            while True:
                # 检查是否达到最大帧数
                if max_frames and saved_count >= max_frames:
                    print(f"\n已达到最大帧数 {max_frames}，停止提取")
                    break
                
                ret, frame = cap.read()
                
                if not ret:
                    break
                
                current_frame = int(cap.get(cv2.CAP_PROP_POS_FRAMES))
                
                # 检查是否超过结束帧
                if current_frame > end_frame:
                    break
                
                frame_count += 1
                self.stats['total_frames'] = frame_count
                
                # 跳帧
                if frame_count % (self.skip_frames + 1) != 0:
                    continue
                
                self.stats['checked_frames'] += 1
                
                # 检测场景变化
                is_changed, diff, info = self.scene_detector.is_scene_changed(frame)
                
                if is_changed:
                    # 生成文件名
                    timestamp = current_frame / video_info['fps']
                    filename = f"{video_name}_frame_{current_frame:08d}_t{timestamp:.2f}s.png"
                    filepath = os.path.join(self.output_dir, filename)
                    
                    # 保存帧
                    success = cv2.imwrite(filepath, frame)
                    
                    if success:
                        saved_count += 1
                        self.stats['saved_frames'] = saved_count
                    else:
                        print(f"\n警告: 无法保存文件 {filepath}")
                    
                    # 更新进度条描述
                    pbar.set_postfix({
                        '已保存': saved_count,
                        '差异': f"{diff:.3f}",
                        '亮度': f"{info['brightness']:.0f}"
                    })
                
                pbar.update(1)
        
        finally:
            pbar.close()
            cap.release()
        
        print()
        print("=" * 60)
        print("提取完成")
        print("=" * 60)
        print(f"总帧数: {frame_count}")
        print(f"检查帧数: {self.stats['checked_frames']}")
        print(f"保存帧数: {saved_count}")
        
        if self.stats['checked_frames'] > 0:
            save_rate = (saved_count / self.stats['checked_frames']) * 100
            print(f"保存率: {save_rate:.1f}%")
        
        print("=" * 60)
        
        return saved_count
    
    def extract_from_multiple_videos(
        self,
        video_paths: list,
        max_frames_per_video: Optional[int] = None
    ) -> int:
        """
        从多个视频提取帧
        
        参数:
            video_paths: 视频文件路径列表
            max_frames_per_video: 每个视频最大提取帧数
        
        返回:
            总共提取的帧数
        """
        total_saved = 0
        
        print(f"\n准备从 {len(video_paths)} 个视频提取帧\n")
        
        for i, video_path in enumerate(video_paths, 1):
            print(f"\n[{i}/{len(video_paths)}] 处理: {Path(video_path).name}")
            print("-" * 60)
            
            try:
                # 重置场景检测器
                self.scene_detector.reset()
                
                saved = self.extract_frames(
                    video_path,
                    max_frames=max_frames_per_video
                )
                total_saved += saved
                
            except Exception as e:
                print(f"✗ 错误: {e}")
                continue
        
        print("\n" + "=" * 60)
        print("全部提取完成")
        print("=" * 60)
        print(f"处理视频数: {len(video_paths)}")
        print(f"总提取帧数: {total_saved}")
        print("=" * 60)
        
        return total_saved


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description='从游戏录像中提取关键帧',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 从单个视频提取帧
  python video_frame_extractor.py video.mp4
  
  # 从多个视频提取帧
  python video_frame_extractor.py video1.mp4 video2.mp4 video3.mp4
  
  # 指定输出目录和阈值
  python video_frame_extractor.py video.mp4 --output ./frames --threshold 0.2
  
  # 只提取前100帧
  python video_frame_extractor.py video.mp4 --max-frames 100
  
  # 从第10秒到第60秒提取
  python video_frame_extractor.py video.mp4 --start 10 --end 60
  
  # 每5帧检查一次（加快处理速度）
  python video_frame_extractor.py video.mp4 --skip 4
        """
    )
    
    parser.add_argument(
        'videos',
        nargs='+',
        help='视频文件路径（支持多个）'
    )
    
    parser.add_argument(
        '--output', '-o',
        type=str,
        default=RAW_IMAGES_DIR,
        help=f'输出目录（默认: {RAW_IMAGES_DIR}）'
    )
    
    parser.add_argument(
        '--threshold', '-t',
        type=float,
        default=SCENE_CHANGE_THRESHOLD,
        help=f'场景变化阈值 0-1（默认: {SCENE_CHANGE_THRESHOLD}）'
    )
    
    parser.add_argument(
        '--skip', '-s',
        type=int,
        default=1,
        help='跳过的帧数，每隔N帧检查一次（默认: 1，即每2帧检查一次）'
    )
    
    parser.add_argument(
        '--max-frames', '-m',
        type=int,
        default=None,
        help='每个视频最大提取帧数（默认: 无限制）'
    )
    
    parser.add_argument(
        '--start',
        type=float,
        default=0,
        help='开始时间（秒，默认: 0）'
    )
    
    parser.add_argument(
        '--end',
        type=float,
        default=None,
        help='结束时间（秒，默认: 到视频结尾）'
    )
    
    args = parser.parse_args()
    
    # 创建提取器
    extractor = VideoFrameExtractor(
        output_dir=args.output,
        threshold=args.threshold,
        skip_frames=args.skip
    )
    
    # 处理视频
    if len(args.videos) == 1:
        # 单个视频
        extractor.extract_frames(
            args.videos[0],
            max_frames=args.max_frames,
            start_time=args.start,
            end_time=args.end
        )
    else:
        # 多个视频
        extractor.extract_from_multiple_videos(
            args.videos,
            max_frames_per_video=args.max_frames
        )


if __name__ == "__main__":
    main()
