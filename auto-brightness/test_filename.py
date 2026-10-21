"""测试文件名处理"""
from pathlib import Path
import re

video_path = r"D:\EFT-AutoNVFilter\resource\【K总录播】2025.11.24直播录屏（逃离塔科夫）（全7P） - 2.Kellermanx_2025-11-24_20-03-45_001(Av115608909842983,P2).mp4"

# 原始方法
video_name = Path(video_path).stem
print(f"原始文件名（stem）: {video_name}")
print(f"文件名长度: {len(video_name)}")

# 生成示例文件名
filename = f"{video_name}_frame_00000100_t3.33s.png"
print(f"\n生成的文件名: {filename}")
print(f"生成文件名长度: {len(filename)}")

# 检查是否有非法字符
illegal_chars = r'<>:"|?*'
has_illegal = any(char in filename for char in illegal_chars)
print(f"\n包含非法字符: {has_illegal}")

# 清理文件名中的非法字符
def sanitize_filename(filename):
    """清理文件名中的非法字符"""
    # Windows不允许的字符
    illegal_chars = r'<>:"|?*'
    for char in illegal_chars:
        filename = filename.replace(char, '_')
    # 移除中文括号等可能有问题的字符
    filename = filename.replace('【', '[').replace('】', ']')
    filename = filename.replace('（', '(').replace('）', ')')
    return filename

clean_name = sanitize_filename(video_name)
print(f"\n清理后的视频名: {clean_name}")

clean_filename = f"{clean_name}_frame_00000100_t3.33s.png"
print(f"清理后的文件名: {clean_filename}")
print(f"清理后文件名长度: {len(clean_filename)}")

# 测试路径长度
test_path = r"D:\EFT-AutoNVFilter\auto-brightness\data\raw_images" + "\\" + filename
print(f"\n完整路径长度: {len(test_path)}")
print(f"Windows路径长度限制: 260")
print(f"超过限制: {len(test_path) > 260}")
