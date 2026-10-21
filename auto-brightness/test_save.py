"""测试图片保存功能"""
import cv2
import numpy as np
import os

# 创建测试图片
test_image = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)

# 测试保存路径
output_dir = r"D:\EFT-AutoNVFilter\auto-brightness\data\raw_images"
os.makedirs(output_dir, exist_ok=True)

test_path = os.path.join(output_dir, "test_save.png")

print(f"输出目录: {output_dir}")
print(f"目录存在: {os.path.exists(output_dir)}")
print(f"测试文件路径: {test_path}")

# 尝试保存
success = cv2.imwrite(test_path, test_image)

print(f"保存结果: {success}")
print(f"文件存在: {os.path.exists(test_path)}")

if os.path.exists(test_path):
    print(f"文件大小: {os.path.getsize(test_path)} 字节")
    # 清理测试文件
    os.remove(test_path)
    print("测试文件已删除")
