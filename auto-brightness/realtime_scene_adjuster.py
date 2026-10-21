"""
实时场景检测与亮度自动调整
基于屏幕截图实时分析游戏场景，自动调整显示器亮度/对比度/Gamma
"""

import torch
from torchvision import transforms
from PIL import Image
import gradio as gr
import threading
import time
import sys
from pathlib import Path
from datetime import datetime
import numpy as np

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "NV-API"))  # 添加NV-API路径

from config import IMAGE_SIZE
from models.brightness_model import BrightnessRecommendationModel

# 截图功能
try:
    from mss import mss
    MSS_AVAILABLE = True
except ImportError:
    MSS_AVAILABLE = False
    print(" mss未安装，请运行: pip install mss")

# Gamma控制功能
try:
    from gamma_control import set_all, reset_gamma
    GAMMA_AVAILABLE = True
except ImportError as e:
    GAMMA_AVAILABLE = False
    print(f" gamma_control导入失败: {e}")
    print(f"   请确保 NV-API/gamma_control.py 存在")


# 暗部增强预设（对应brightness_labeler中的配置）
VISUAL_PRESETS = {
    "室外": {
        "brightness": 0,
        "contrast": 0,
        "gamma": 1.0,
        "desc": "室外白天，不调整"
    },
    "室内暗部增强": {
        "brightness": 20,
        "contrast": 15,
        "gamma": 1.3,
        "desc": "室内环境，暗部增强"
    }
}


class RealtimeSceneAdjuster:
    def __init__(self, checkpoint_path: str):
        """初始化实时场景调整器"""
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        print(f"使用设备: {self.device}")
        
        # 加载模型
        print(f"加载模型: {checkpoint_path}")
        checkpoint = torch.load(checkpoint_path, map_location=self.device)
        
        num_scenes = len(checkpoint['scenes'])
        self.model = BrightnessRecommendationModel(num_scenes=num_scenes, pretrained=False)
        self.model.load_state_dict(checkpoint['model_state_dict'])
        self.model.to(self.device)
        self.model.eval()
        
        self.idx_to_scene = checkpoint['idx_to_scene']
        self.scenes = checkpoint['scenes']
        
        print(f" 模型加载成功！支持场景: {self.scenes}\n")
        
        # 图片预处理
        self.transform = transforms.Compose([
            transforms.Resize(IMAGE_SIZE),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
        ])
        
        # 运行状态
        self.is_running = False
        self.worker_thread = None
        self.interval = 5.0  # 默认5秒
        self.current_scene = "未知"
        self.current_confidence = 0.0
        self.last_screenshot = None
        self.screenshot_count = 0
        self.adjustment_count = 0
        self.last_inference_time = 0.0  # 上次推理耗时
        self.avg_inference_time = 0.0  # 平均推理耗时
        
        # GPU预热（如果使用CUDA）
        if self.device.type == 'cuda':
            print(f" GPU预热中...")
            dummy_input = torch.randn(1, 3, IMAGE_SIZE[0], IMAGE_SIZE[1]).to(self.device)
            with torch.no_grad():
                _ = self.model(dummy_input)
            print(f" GPU预热完成")
        
        # 场景到预设的映射
        self.scene_to_preset = {
            "day": "室外",
            "indoor": "室内暗部增强"
        }
        
        # 测试gamma控制是否真正可用
        self.gamma_control_available = False
        if GAMMA_AVAILABLE:
            try:
                from gamma_control import set_all, reset_gamma
                # 尝试应用并立即重置
                reset_gamma()
                self.gamma_control_available = True
                print(" Gamma控制可用")
            except Exception as e:
                print(f" Gamma控制不可用: {e}")
                print("   程序将继续运行，仅记录场景检测结果")
        else:
            print(" Gamma控制模块未导入")
            print("   程序将继续运行，仅记录场景检测结果")
    
    def capture_screen(self):
        """截取屏幕"""
        if not MSS_AVAILABLE:
            return None
        
        try:
            with mss() as sct:
                # 截取主显示器
                monitor = sct.monitors[1]
                screenshot = sct.grab(monitor)
                
                # 转换为PIL Image
                img = Image.frombytes('RGB', screenshot.size, screenshot.rgb)
                return img
        except Exception as e:
            print(f" 截图失败: {e}")
            return None
    
    def predict_scene(self, image: Image.Image):
        """预测场景"""
        try:
            # 开始计时
            start_time = time.perf_counter()
            
            # 预处理
            image_tensor = self.transform(image).unsqueeze(0).to(self.device)
            
            # 预测
            with torch.no_grad():
                scene_logits, _, _ = self.model(image_tensor)
                probs = torch.softmax(scene_logits, dim=1)
                confidence, predicted = probs.max(1)
            
            # 如果使用GPU，同步等待完成
            if self.device.type == 'cuda':
                torch.cuda.synchronize()
            
            # 计算耗时
            inference_time = (time.perf_counter() - start_time) * 1000  # 转换为毫秒
            self.last_inference_time = inference_time
            
            # 更新平均耗时
            if self.avg_inference_time == 0:
                self.avg_inference_time = inference_time
            else:
                self.avg_inference_time = 0.9 * self.avg_inference_time + 0.1 * inference_time
            
            scene = self.idx_to_scene[predicted.item()]
            confidence_pct = confidence.item() * 100
            
            return scene, confidence_pct
        except Exception as e:
            print(f" 场景预测失败: {e}")
            return None, 0.0
    
    def apply_preset(self, preset_name: str):
        """应用视觉预设"""
        if not self.gamma_control_available:
            return False
        
        if preset_name not in VISUAL_PRESETS:
            return False
        
        preset = VISUAL_PRESETS[preset_name]
        
        try:
            set_all(
                brightness=preset["brightness"],
                contrast=preset["contrast"],
                gamma=preset["gamma"]
            )
            return True
        except Exception as e:
            # 第一次失败时标记为不可用，避免后续重复尝试
            self.gamma_control_available = False
            print(f" Gamma应用失败: {e}")
            print("   后续将不再尝试应用Gamma")
            return False
    
    def process_screenshot(self):
        """处理一次截图"""
        # 截取屏幕
        screenshot = self.capture_screen()
        if screenshot is None:
            return None, "截图失败", 0.0, 0
        
        self.screenshot_count += 1
        self.last_screenshot = screenshot
        
        # 预测场景
        scene, confidence = self.predict_scene(screenshot)
        if scene is None:
            return screenshot, "预测失败", 0.0, self.screenshot_count
        
        self.current_scene = scene
        self.current_confidence = confidence
        
        # 应用滤镜
        preset_name = self.scene_to_preset.get(scene, "室外")
        
        if preset_name == "室外":
            # 室外场景，重置滤镜
            if self.gamma_control_available:
                try:
                    reset_gamma()
                    status = f" 室外场景 - 已重置滤镜"
                except:
                    status = f" 室外场景"
            else:
                status = f" 室外场景"
        else:
            # 室内场景，应用暗部增强
            if self.apply_preset(preset_name):
                self.adjustment_count += 1
                status = f"🏠 室内场景 - 已应用暗部增强 ✓"
            else:
                status = f"🏠 室内场景 (仅检测)"
        
        print(f"\n[{datetime.now().strftime('%H:%M:%S')}] {status}")
        print(f"  场景: {scene} | 置信度: {confidence:.1f}%")
        print(f"  推理耗时: {self.last_inference_time:.1f}ms | 平均: {self.avg_inference_time:.1f}ms")
        print(f"  截图次数: {self.screenshot_count} | 设备: {self.device}")
        
        return screenshot, status, confidence, self.screenshot_count
    
    def worker_loop(self):
        """后台工作循环"""
        print(f"\n🎮 开始实时场景检测 (间隔: {self.interval}秒)")
        
        while self.is_running:
            self.process_screenshot()
            time.sleep(self.interval)
        
        print("\ 停止场景检测")
    
    def start(self, interval: float):
        """启动自动检测"""
        if self.is_running:
            return " 已经在运行中"
        
        if not MSS_AVAILABLE:
            return " 缺少mss库，无法截图"
        
        self.interval = max(1.0, interval)  # 最小1秒
        self.is_running = True
        self.screenshot_count = 0
        self.adjustment_count = 0
        
        # 启动后台线程
        self.worker_thread = threading.Thread(target=self.worker_loop, daemon=True)
        self.worker_thread.start()
        
        return f" 已启动自动检测 (间隔: {self.interval}秒)"
    
    def stop(self):
        """停止自动检测"""
        if not self.is_running:
            return " 未在运行"
        
        self.is_running = False
        
        # 重置滤镜
        if GAMMA_AVAILABLE:
            try:
                reset_gamma()
                print("\n 已重置显示器设置")
            except:
                pass
        
        return f"已停止检测 (共截图 {self.screenshot_count} 次，调整 {self.adjustment_count} 次)"


def create_gradio_interface(adjuster: RealtimeSceneAdjuster):
    """创建Gradio界面"""
    
    with gr.Blocks(title="实时场景检测与亮度调整") as demo:
        gr.Markdown("# 🎮 实时场景检测与亮度自动调整")
        gr.Markdown("""
        自动检测游戏场景，智能调整屏幕亮度：
        - **室外场景 (day)**: 保持原始设置，不应用滤镜
        - **室内场景 (indoor)**: 自动应用暗部增强，提升能见度
        """)
        
        with gr.Row():
            with gr.Column(scale=1):
                gr.Markdown("### ⚙️ 控制面板")
                
                interval_slider = gr.Slider(
                    minimum=1,
                    maximum=30,
                    value=5,
                    step=1,
                    label="截图间隔 (秒)",
                    info="设置多久截取一次屏幕进行分析"
                )
                
                with gr.Row():
                    start_btn = gr.Button(" 开始检测", variant="primary")
                    stop_btn = gr.Button("停止检测", variant="stop")
                
                status_text = gr.Textbox(
                    label="运行状态",
                    value="⏸️ 就绪",
                    interactive=False
                )
                
                gr.Markdown("### 📊 检测信息")
                scene_text = gr.Textbox(label="当前场景", value="未检测", interactive=False)
                confidence_text = gr.Textbox(label="置信度", value="0%", interactive=False)
                count_text = gr.Textbox(label="截图次数", value="0", interactive=False)
                
                # 性能信息
                device_text = gr.Textbox(
                    label="计算设备",
                    value=f"{adjuster.device} {'(CUDA: ' + torch.cuda.get_device_name(0) + ')' if adjuster.device.type == 'cuda' else ''}",
                    interactive=False
                )
                inference_time_text = gr.Textbox(label="推理耗时", value="0.0ms", interactive=False)
                
                gr.Markdown("### 💡 使用说明")
                gr.Markdown("""
                1. 设置截图间隔（建议5-10秒）
                2. 点击"开始检测"
                3. 程序会自动截图并分析场景
                4. 根据场景自动调整屏幕亮度
                5. 完成后点击"停止检测"
                
                **注意**: 需要管理员权限或关闭HDR才能调整Gamma
                """)
            
            with gr.Column(scale=2):
                gr.Markdown("### 📸 最新截图")
                screenshot_img = gr.Image(
                    label="屏幕截图",
                    type="pil",
                    interactive=False,
                    height=500
                )
                
                detail_text = gr.Textbox(
                    label="详细信息",
                    value="等待开始检测...",
                    interactive=False,
                    lines=3
                )
        
        # 定时刷新函数
        def update_display():
            """更新显示"""
            if adjuster.is_running and adjuster.last_screenshot is not None:
                return (
                    adjuster.last_screenshot,
                    adjuster.current_scene,
                    f"{adjuster.current_confidence:.1f}%",
                    str(adjuster.screenshot_count),
                    f"{adjuster.last_inference_time:.1f}ms (平均: {adjuster.avg_inference_time:.1f}ms)",
                    f"场景: {adjuster.current_scene}\n置信度: {adjuster.current_confidence:.1f}%\n已应用预设: {adjuster.scene_to_preset.get(adjuster.current_scene, '未知')}\n推理耗时: {adjuster.last_inference_time:.1f}ms"
                )
            return gr.update(), gr.update(), gr.update(), gr.update(), gr.update(), gr.update()
        
        # 按钮事件
        def on_start(interval):
            status = adjuster.start(interval)
            return status
        
        def on_stop():
            status = adjuster.stop()
            return status
        
        start_btn.click(
            fn=on_start,
            inputs=[interval_slider],
            outputs=[status_text]
        )
        
        stop_btn.click(
            fn=on_stop,
            outputs=[status_text]
        )
        
        # 自动刷新（每2秒）- 使用Timer组件
        timer = gr.Timer(value=2, active=True)
        timer.tick(
            fn=update_display,
            outputs=[screenshot_img, scene_text, confidence_text, count_text, inference_time_text, detail_text]
        )
    
    return demo


def main():
    """主函数"""
    print("\n" + "." * 35)
    print("    实时场景检测与亮度自动调整")
    print("." * 35 + "\n")
    
    # 检查依赖
    missing_deps = []
    if not MSS_AVAILABLE:
        missing_deps.append("mss")
    if not GAMMA_AVAILABLE:
        missing_deps.append("gamma_control (可选)")
    
    if "mss" in missing_deps:
        print(" 缺少必要依赖，请安装:")
        print(f"   pip install {' '.join(missing_deps)}")
        return
    
    # 检查模型文件
    checkpoint_path = Path("models/checkpoints/best_scene_classifier.pth")
    if not checkpoint_path.exists():
        print(f" 模型文件不存在: {checkpoint_path}")
        print("   请先训练模型或确保模型文件路径正确")
        return
    
    # 初始化调整器
    try:
        adjuster = RealtimeSceneAdjuster(str(checkpoint_path))
    except Exception as e:
        print(f" 初始化失败: {e}")
        return
    
    # 创建并启动Gradio界面
    demo = create_gradio_interface(adjuster)
    
    print("\n 启动Web界面...")
    demo.launch(
        server_name="127.0.0.1",
        server_port=7860,
        share=False,
        inbrowser=True
    )


if __name__ == "__main__":
    main()
