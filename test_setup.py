"""
测试脚本 - 验证各个模块是否正常工作
"""

import sys
import os

print("=" * 60)
print("EFT 自动亮度调节系统 - 模块测试")
print("=" * 60)
print()

# 测试导入
print("1. 测试模块导入...")
try:
    import cv2
    print("   ✓ OpenCV")
except ImportError as e:
    print(f"   ✗ OpenCV: {e}")

try:
    import mss
    print("   ✓ MSS (屏幕截图)")
except ImportError as e:
    print(f"   ✗ MSS: {e}")

try:
    import gradio
    print("   ✓ Gradio")
except ImportError as e:
    print(f"   ✗ Gradio: {e}")

try:
    import torch
    print(f"   ✓ PyTorch {torch.__version__}")
    if torch.cuda.is_available():
        print(f"      CUDA可用: {torch.cuda.get_device_name(0)}")
    else:
        print("      CUDA不可用，将使用CPU训练")
except ImportError as e:
    print(f"   ✗ PyTorch: {e}")

try:
    import numpy
    print(f"   ✓ NumPy")
except ImportError as e:
    print(f"   ✗ NumPy: {e}")

print()

# 测试场景检测器
print("2. 测试场景检测器...")
try:
    sys.path.append(os.path.join(os.path.dirname(__file__), 'auto-brightness'))
    from capture.scene_detector import SceneDetector
    import numpy as np
    
    detector = SceneDetector(threshold=0.15)
    
    # 创建测试图像
    test_image = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
    is_changed, diff, info = detector.is_scene_changed(test_image)
    
    print(f"   ✓ 场景检测器工作正常")
    print(f"      场景变化: {is_changed}")
    print(f"      平均亮度: {info['brightness']:.1f}")
    
except Exception as e:
    print(f"   ✗ 场景检测器: {e}")

print()

# 测试Gamma控制
print("3. 测试Gamma控制...")
try:
    sys.path.append(os.path.join(os.path.dirname(__file__), 'NV-API'))
    from gamma_control import GammaControl
    
    gamma_ctrl = GammaControl()
    original = gamma_ctrl.get_gamma_ramp()
    
    print(f"   ✓ Gamma控制可用")
    print(f"      红色通道样本: {original['red'][128]}")
    
except Exception as e:
    print(f"   ✗ Gamma控制: {e}")

print()

# 测试模型
print("4. 测试深度学习模型...")
try:
    sys.path.append(os.path.join(os.path.dirname(__file__), 'auto-brightness'))
    from models.brightness_model import create_model
    import torch
    
    model, criterion = create_model('resnet50', pretrained=False)
    
    # 测试前向传播
    dummy_input = torch.randn(2, 3, 224, 224)
    scene_logits, gamma_logits, gamma_value = model(dummy_input)
    
    print(f"   ✓ 模型创建成功")
    print(f"      参数数量: {sum(p.numel() for p in model.parameters()):,}")
    print(f"      输入形状: {dummy_input.shape}")
    print(f"      场景输出: {scene_logits.shape}")
    print(f"      Gamma输出: {gamma_logits.shape}")
    
except Exception as e:
    print(f"   ✗ 模型: {e}")
    import traceback
    traceback.print_exc()

print()

# 检查目录结构
print("5. 检查目录结构...")
required_dirs = [
    'auto-brightness',
    'auto-brightness/capture',
    'auto-brightness/annotation',
    'auto-brightness/models',
    'auto-brightness/data',
    'auto-brightness/data/raw_images',
    'auto-brightness/data/processed',
    'NV-API'
]

all_exist = True
for dir_path in required_dirs:
    full_path = os.path.join(os.path.dirname(__file__), dir_path)
    if os.path.exists(full_path):
        print(f"   ✓ {dir_path}")
    else:
        print(f"   ✗ {dir_path} (缺失)")
        all_exist = False

print()

# 总结
print("=" * 60)
print("测试总结")
print("=" * 60)

print("""
下一步:
1. 安装缺失的依赖: pip install -r requirements.txt
2. 启动数据采集: python auto-brightness/capture/screen_capture.py
3. 查看快速开始指南: QUICKSTART.md
""")

print("=" * 60)
