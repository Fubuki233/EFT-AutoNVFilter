"""
检测CUDA和GPU可用性
"""

import torch
import sys

print("=" * 70)
print("PyTorch CUDA 诊断工具")
print("=" * 70)

print(f"\nPyTorch 版本: {torch.__version__}")
print(f"CUDA 是否可用: {torch.cuda.is_available()}")

if torch.cuda.is_available():
    print(f"CUDA 版本: {torch.version.cuda}")
    print(f"GPU 数量: {torch.cuda.device_count()}")
    print(f"当前 GPU: {torch.cuda.current_device()}")
    print(f"GPU 名称: {torch.cuda.get_device_name(0)}")
    
    # 测试GPU
    print("\n测试 GPU...")
    try:
        x = torch.randn(100, 100).cuda()
        y = torch.randn(100, 100).cuda()
        z = torch.matmul(x, y)
        print("GPU 测试成功!")
    except Exception as e:
        print(f"GPU 测试失败: {e}")
else:
    print("\nCUDA 不可用!")
    print("\n可能原因:")
    print("1. PyTorch 是 CPU 版本")
    print("   解决: 卸载并安装 CUDA 版本")
    print("   pip uninstall torch torchvision")
    print("   pip install torch torchvision --index-url https://download.pytorch.org/whl/cu118")
    print("\n2. NVIDIA 驱动未安装或版本过低")
    print("   解决: 更新 NVIDIA 驱动")
    print("\n3. 没有 NVIDIA GPU")
    print("   解决: 使用 CPU 版本")

print("\n" + "=" * 70)
input("\n按Enter退出...")
