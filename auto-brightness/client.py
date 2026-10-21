"""
场景检测客户端
连接到云端后端服务，进行实时场景检测和Gamma调整
"""

import requests
from PIL import Image
import io
import base64
import gradio as gr
import threading
import time
import sys
from pathlib import Path
from datetime import datetime

# 添加NV-API路径
sys.path.insert(0, str(Path(__file__).parent.parent / "NV-API"))

# 截图功能
try:
    from mss import mss
    MSS_AVAILABLE = True
except ImportError:
    MSS_AVAILABLE = False
    print("[警告] mss未安装，请运行: pip install mss")

# Gamma控制功能
try:
    from gamma_control import set_all, reset_gamma
    GAMMA_AVAILABLE = True
except ImportError as e:
    GAMMA_AVAILABLE = False
    print(f"[警告] gamma_control导入失败: {e}")


class RemoteSceneAdjuster:
    """远程场景调整客户端"""
    
    def __init__(self, backend_url: str):
        self.backend_url = backend_url.rstrip('/')
        self.predict_endpoint = f"{self.backend_url}/predict"
        
        # 运行状态
        self.is_running = False
        self.worker_thread = None
        self.interval = 5.0
        
        # 当前状态
        self.current_scene = "未知"
        self.current_confidence = 0.0
        self.current_preset = ""
        self.last_screenshot = None
        self.screenshot_count = 0
        self.adjustment_count = 0
        self.last_inference_time = 0.0
        self.avg_inference_time = 0.0
        
        # 测试连接
        self._test_connection()
        
        # 测试gamma控制
        self.gamma_control_available = False
        if GAMMA_AVAILABLE:
            try:
                reset_gamma()
                self.gamma_control_available = True
                print("[成功] Gamma控制可用")
            except Exception as e:
                print(f"[警告] Gamma控制不可用: {e}")
                print("   程序将继续运行，仅记录场景检测结果")
        else:
            print("[警告] Gamma控制模块未导入")
    
    def _test_connection(self):
        """测试后端连接"""
        try:
            response = requests.get(f"{self.backend_url}/", timeout=5)
            if response.status_code == 200:
                data = response.json()
                print(f"[成功] 连接到后端服务")
                print(f"  后端设备: {data.get('device', 'unknown')}")
                print(f"  GPU可用: {data.get('gpu_available', False)}")
            else:
                print(f"[警告] 后端响应异常: {response.status_code}")
        except Exception as e:
            print(f"[错误] 无法连接到后端: {e}")
            print(f"  请确保后端服务运行在: {self.backend_url}")
    
    def capture_screen(self):
        """截取屏幕"""
        if not MSS_AVAILABLE:
            return None
        
        try:
            with mss() as sct:
                monitor = sct.monitors[1]
                screenshot = sct.grab(monitor)
                img = Image.frombytes('RGB', screenshot.size, screenshot.rgb)
                return img
        except Exception as e:
            print(f"[错误] 截图失败: {e}")
            return None
    
    def predict_scene(self, image: Image.Image):
        """发送图片到后端进行预测"""
        try:
            start_time = time.perf_counter()
            
            # 将图片转换为字节流
            buffer = io.BytesIO()
            image.save(buffer, format='JPEG', quality=85)
            buffer.seek(0)
            
            # 发送POST请求
            files = {'file': ('screenshot.jpg', buffer, 'image/jpeg')}
            response = requests.post(
                self.predict_endpoint,
                files=files,
                timeout=10
            )
            
            if response.status_code == 200:
                result = response.json()
                
                # 计算总耗时（包括网络传输）
                total_time = (time.perf_counter() - start_time) * 1000
                
                # 更新平均耗时
                if self.avg_inference_time == 0:
                    self.avg_inference_time = total_time
                else:
                    self.avg_inference_time = 0.9 * self.avg_inference_time + 0.1 * total_time
                
                self.last_inference_time = total_time
                
                return result
            else:
                print(f"[错误] 后端返回错误: {response.status_code}")
                return None
        except requests.exceptions.Timeout:
            print("[错误] 请求超时")
            return None
        except Exception as e:
            print(f"[错误] 预测失败: {e}")
            return None
    
    def apply_settings(self, settings: dict):
        """应用显示设置"""
        if not self.gamma_control_available:
            return False
        
        try:
            set_all(
                brightness=settings['brightness'],
                contrast=settings['contrast'],
                gamma=settings['gamma']
            )
            return True
        except Exception as e:
            self.gamma_control_available = False
            print(f"[错误] Gamma应用失败: {e}")
            return False
    
    def process_screenshot(self):
        """处理一次截图"""
        # 截图
        screenshot = self.capture_screen()
        if screenshot is None:
            return None, "截图失败", 0.0, 0
        
        self.screenshot_count += 1
        self.last_screenshot = screenshot
        
        # 发送到后端预测
        result = self.predict_scene(screenshot)
        if result is None:
            return screenshot, "预测失败", 0.0, self.screenshot_count
        
        # 解析结果
        self.current_scene = result['scene']
        self.current_confidence = result['confidence']
        self.current_preset = result['preset']
        settings = result['settings']
        
        # 应用设置
        if self.current_preset == "室外":
            # 室外场景，重置滤镜
            if self.gamma_control_available:
                try:
                    reset_gamma()
                    status = f"[室外] 已重置滤镜"
                except:
                    status = f"[室外] 检测完成"
            else:
                status = f"[室外] 检测完成"
        else:
            # 室内场景，应用设置
            if self.apply_settings(settings):
                self.adjustment_count += 1
                status = f"[室内] 已应用暗部增强"
            else:
                status = f"[室内] 仅检测"
        
        # 打印日志
        print(f"\n[{datetime.now().strftime('%H:%M:%S')}] {status}")
        print(f"  场景: {self.current_scene} | 置信度: {self.current_confidence:.1f}%")
        print(f"  总耗时: {self.last_inference_time:.1f}ms (后端: {result['inference_time_ms']:.1f}ms)")
        print(f"  截图次数: {self.screenshot_count}")
        
        return screenshot, status, self.current_confidence, self.screenshot_count
    
    def worker_loop(self):
        """后台工作循环"""
        print(f"\n[启动] 开始实时场景检测 (间隔: {self.interval}秒)")
        
        while self.is_running:
            self.process_screenshot()
            time.sleep(self.interval)
        
        print("\n[停止] 停止场景检测")
    
    def start(self, interval: float):
        """启动检测"""
        if self.is_running:
            return "[警告] 已经在运行中"
        
        if not MSS_AVAILABLE:
            return "[错误] 缺少mss库，无法截图"
        
        self.interval = max(1.0, interval)
        self.is_running = True
        self.screenshot_count = 0
        self.adjustment_count = 0
        
        self.worker_thread = threading.Thread(target=self.worker_loop, daemon=True)
        self.worker_thread.start()
        
        return f"[成功] 已启动检测 (间隔: {self.interval}秒)"
    
    def stop(self):
        """停止检测"""
        if not self.is_running:
            return "[警告] 未在运行"
        
        self.is_running = False
        
        if self.gamma_control_available:
            try:
                reset_gamma()
                print("\n[信息] 已重置显示器设置")
            except:
                pass
        
        return f"[停止] 已停止检测 (共截图 {self.screenshot_count} 次，调整 {self.adjustment_count} 次)"


def create_gradio_interface(adjuster: RemoteSceneAdjuster):
    """创建Gradio界面"""
    
    with gr.Blocks(title="场景检测客户端") as demo:
        gr.Markdown("# 实时场景检测客户端")
        gr.Markdown("""
        连接到云端后端服务，进行实时场景检测和亮度调整
        - **室外场景**: 保持原始设置
        - **室内场景**: 自动应用暗部增强
        """)
        
        with gr.Row():
            with gr.Column(scale=1):
                gr.Markdown("### 控制面板")
                
                backend_url = gr.Textbox(
                    label="后端服务地址",
                    value=adjuster.backend_url,
                    interactive=False
                )
                
                interval_slider = gr.Slider(
                    minimum=1,
                    maximum=30,
                    value=5,
                    step=1,
                    label="截图间隔 (秒)"
                )
                
                with gr.Row():
                    start_btn = gr.Button("开始检测", variant="primary")
                    stop_btn = gr.Button("停止检测", variant="stop")
                
                status_text = gr.Textbox(label="运行状态", value="就绪", interactive=False)
                
                gr.Markdown("### 检测信息")
                scene_text = gr.Textbox(label="当前场景", value="未检测", interactive=False)
                confidence_text = gr.Textbox(label="置信度", value="0%", interactive=False)
                count_text = gr.Textbox(label="截图次数", value="0", interactive=False)
                time_text = gr.Textbox(label="总耗时", value="0.0ms", interactive=False)
                
                gr.Markdown("### 使用说明")
                gr.Markdown("""
                1. 确保后端服务已启动
                2. 设置截图间隔
                3. 点击"开始检测"
                4. 自动截图并发送到云端分析
                5. 根据结果调整屏幕亮度
                """)
            
            with gr.Column(scale=2):
                gr.Markdown("### 最新截图")
                screenshot_img = gr.Image(label="屏幕截图", type="pil", interactive=False, height=500)
                detail_text = gr.Textbox(label="详细信息", value="等待开始检测...", interactive=False, lines=3)
        
        # 更新显示
        def update_display():
            if adjuster.is_running and adjuster.last_screenshot is not None:
                return (
                    adjuster.last_screenshot,
                    adjuster.current_scene,
                    f"{adjuster.current_confidence:.1f}%",
                    str(adjuster.screenshot_count),
                    f"{adjuster.last_inference_time:.1f}ms (平均: {adjuster.avg_inference_time:.1f}ms)",
                    f"场景: {adjuster.current_scene}\n置信度: {adjuster.current_confidence:.1f}%\n预设: {adjuster.current_preset}\n总耗时: {adjuster.last_inference_time:.1f}ms"
                )
            return gr.update(), gr.update(), gr.update(), gr.update(), gr.update(), gr.update()
        
        # 按钮事件
        start_btn.click(
            fn=lambda interval: adjuster.start(interval),
            inputs=[interval_slider],
            outputs=[status_text]
        )
        
        stop_btn.click(
            fn=lambda: adjuster.stop(),
            outputs=[status_text]
        )
        
        # 定时刷新
        timer = gr.Timer(value=2, active=True)
        timer.tick(
            fn=update_display,
            outputs=[screenshot_img, scene_text, confidence_text, count_text, time_text, detail_text]
        )
    
    return demo


def main():
    """主函数"""
    print("=" * 70)
    print("    场景检测客户端")
    print("=" * 70)
    print()
    
    # 后端地址配置
    backend_url = "http://localhost:8000"  # 本地测试
    # backend_url = "http://your-server-ip:8000"  # 云服务器地址
    
    # 创建客户端
    try:
        adjuster = RemoteSceneAdjuster(backend_url)
    except Exception as e:
        print(f"[错误] 初始化失败: {e}")
        return
    
    # 创建界面
    demo = create_gradio_interface(adjuster)
    
    print("\n[启动] 启动Web界面...")
    demo.launch(
        server_name="127.0.0.1",
        server_port=7861,
        share=False,
        inbrowser=True
    )


if __name__ == "__main__":
    main()
