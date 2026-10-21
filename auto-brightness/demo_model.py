"""
场景分类模型演示脚本
展示如何使用训练好的模型进行实时场景分类
"""

import torch
from torchvision import transforms
from PIL import Image
import sys
from pathlib import Path

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent))

from config import IMAGE_SIZE
from models.brightness_model import BrightnessRecommendationModel


class SceneClassifierDemo:
    def __init__(self, checkpoint_path: str):
        """初始化场景分类器"""
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        print(f"🚀 使用设备: {self.device}")
        
        # 加载模型
        print(f"📦 加载模型: {checkpoint_path}")
        checkpoint = torch.load(checkpoint_path, map_location=self.device)
        
        num_scenes = len(checkpoint['scenes'])
        self.model = BrightnessRecommendationModel(num_scenes=num_scenes, pretrained=False)
        self.model.load_state_dict(checkpoint['model_state_dict'])
        self.model.to(self.device)
        self.model.eval()
        
        self.idx_to_scene = checkpoint['idx_to_scene']
        self.scenes = checkpoint['scenes']
        
        print(f"✅ 模型加载成功！支持场景: {self.scenes}\n")
        
        # 图片预处理
        self.transform = transforms.Compose([
            transforms.Resize(IMAGE_SIZE),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
        ])
    
    def predict(self, image_path: str):
        """预测单张图片的场景"""
        # 加载图片
        image = Image.open(image_path).convert('RGB')
        image_tensor = self.transform(image).unsqueeze(0).to(self.device)
        
        # 预测
        with torch.no_grad():
            scene_logits, _, _ = self.model(image_tensor)
            probs = torch.softmax(scene_logits, dim=1)
            confidence, predicted = probs.max(1)
        
        scene = self.idx_to_scene[predicted.item()]
        confidence_pct = confidence.item() * 100
        
        # 获取所有类别的概率
        all_probs = {
            self.idx_to_scene[idx]: prob.item() * 100
            for idx, prob in enumerate(probs[0])
        }
        
        return scene, confidence_pct, all_probs
    
    def batch_predict(self, image_paths: list):
        """批量预测多张图片"""
        results = []
        for img_path in image_paths:
            try:
                scene, conf, probs = self.predict(img_path)
                results.append({
                    'path': img_path,
                    'scene': scene,
                    'confidence': conf,
                    'probabilities': probs
                })
            except Exception as e:
                print(f"❌ 预测失败 {img_path}: {e}")
        return results
    
    def print_result(self, image_path: str, scene: str, confidence: float, all_probs: dict):
        """格式化打印结果"""
        print(f"\n{'='*70}")
        print(f"📷 图片: {Path(image_path).name}")
        print(f"{'='*70}")
        print(f"🎯 预测场景: {scene}")
        print(f"📊 置信度: {confidence:.2f}%")
        print(f"\n📈 各场景概率:")
        for scene_name, prob in sorted(all_probs.items(), key=lambda x: x[1], reverse=True):
            bar = '█' * int(prob / 2)  # 进度条
            print(f"  {scene_name:10s} {prob:6.2f}% {bar}")
        print(f"{'='*70}\n")


def demo_single_image():
    """演示1: 预测单张图片"""
    print("=" * 70)
    print("🎬 演示1: 单张图片预测")
    print("=" * 70 + "\n")
    
    checkpoint_path = "models/checkpoints/best_scene_classifier.pth"
    classifier = SceneClassifierDemo(checkpoint_path)
    
    # 查找一张测试图片
    data_dir = Path("data/processed_images")
    test_image = None
    
    for folder in ["day", "indoor"]:
        folder_path = data_dir / folder
        if folder_path.exists():
            images = list(folder_path.glob("*.png")) + list(folder_path.glob("*.jpg"))
            if images:
                test_image = images[0]
                break
    
    if test_image:
        scene, confidence, all_probs = classifier.predict(str(test_image))
        classifier.print_result(str(test_image), scene, confidence, all_probs)
    else:
        print("❌ 未找到测试图片，请确保 data/processed_images/ 中有图片")


def demo_batch_prediction():
    """演示2: 批量预测"""
    print("=" * 70)
    print("🎬 演示2: 批量预测")
    print("=" * 70 + "\n")
    
    checkpoint_path = "models/checkpoints/best_scene_classifier.pth"
    classifier = SceneClassifierDemo(checkpoint_path)
    
    # 收集测试图片
    data_dir = Path("data/processed_images")
    test_images = []
    
    for folder in ["day", "indoor"]:
        folder_path = data_dir / folder
        if folder_path.exists():
            images = list(folder_path.glob("*.png"))[:5]  # 每个场景取5张
            test_images.extend([str(img) for img in images])
    
    if test_images:
        print(f"📦 批量预测 {len(test_images)} 张图片...\n")
        results = classifier.batch_predict(test_images)
        
        # 统计结果
        scene_count = {}
        for result in results:
            scene = result['scene']
            scene_count[scene] = scene_count.get(scene, 0) + 1
        
        print(f"\n{'='*70}")
        print(f"📊 预测统计:")
        print(f"{'='*70}")
        for scene, count in sorted(scene_count.items()):
            print(f"  {scene}: {count} 张图片")
        print(f"  总计: {len(results)} 张")
        print(f"{'='*70}\n")
    else:
        print("❌ 未找到测试图片")


def demo_realtime_classification():
    """演示3: 实时分类（可用于游戏截图）"""
    print("=" * 70)
    print("🎬 演示3: 实时场景分类演示")
    print("=" * 70 + "\n")
    
    checkpoint_path = "models/checkpoints/best_scene_classifier.pth"
    classifier = SceneClassifierDemo(checkpoint_path)
    
    print("💡 使用说明:")
    print("  在实际应用中，可以每隔一段时间捕获游戏截图并分类")
    print("  根据分类结果自动调整屏幕亮度/对比度\n")
    
    # 模拟实时分类
    data_dir = Path("data/processed_images")
    test_images = []
    
    for folder in ["day", "indoor"]:
        folder_path = data_dir / folder
        if folder_path.exists():
            images = list(folder_path.glob("*.png"))[:3]
            test_images.extend(images)
    
    if test_images:
        print(f"🎮 模拟游戏场景切换...\n")
        for i, img_path in enumerate(test_images, 1):
            print(f"[{i}/{len(test_images)}] 截图分析中...")
            scene, confidence, _ = classifier.predict(str(img_path))
            
            # 根据场景建议gamma值
            gamma_recommendations = {
                'day': 1.0,     # 白天：正常
                'indoor': 1.3,  # 室内：提亮
                'night': 1.5    # 夜晚：大幅提亮
            }
            
            suggested_gamma = gamma_recommendations.get(scene, 1.0)
            
            print(f"  ✓ 场景: {scene} ({confidence:.1f}%)")
            print(f"  💡 建议Gamma: {suggested_gamma}")
            print(f"  🎨 操作: 调用 gamma_control.set_gamma({suggested_gamma})\n")
    else:
        print("❌ 未找到测试图片")


def main():
    """主演示函数"""
    print("\n" + "🌟" * 35)
    print("    场景分类模型演示")
    print("🌟" * 35 + "\n")
    
    # 检查CUDA
    if torch.cuda.is_available():
        print(f"✅ CUDA 可用: {torch.cuda.get_device_name(0)}\n")
    else:
        print("⚠️  CUDA 不可用，使用CPU运行\n")
    
    # 运行所有演示
    try:
        demo_single_image()
        input("按Enter继续下一个演示...")
        
        demo_batch_prediction()
        input("按Enter继续下一个演示...")
        
        demo_realtime_classification()
        
    except FileNotFoundError as e:
        print(f"\n❌ 错误: {e}")
        print("请确保:")
        print("  1. 模型文件存在: models/checkpoints/best_scene_classifier.pth")
        print("  2. 测试图片存在: data/processed_images/day/ 或 indoor/")
    except Exception as e:
        print(f"\n❌ 发生错误: {e}")
    
    print("\n" + "🌟" * 35)
    print("    演示完成！")
    print("🌟" * 35 + "\n")


if __name__ == "__main__":
    main()
