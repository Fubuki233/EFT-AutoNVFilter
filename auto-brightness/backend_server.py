"""
场景分类模型后端服务
使用FastAPI提供RESTful API，支持多用户并发
"""

import torch
from torchvision import transforms
from PIL import Image
import io
import base64
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn
import sys
from pathlib import Path
from typing import Dict, Optional
import asyncio
from concurrent.futures import ThreadPoolExecutor
import time
from datetime import datetime, timedelta
import threading

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent))

from config import IMAGE_SIZE
from models.brightness_model import BrightnessRecommendationModel


# 请求响应模型
class PredictionResponse(BaseModel):
    scene: str
    confidence: float
    inference_time_ms: float
    preset: str
    settings: Dict[str, float]


class HealthResponse(BaseModel):
    status: str
    device: str
    model_loaded: bool
    gpu_available: bool
    last_request_time: Optional[str]
    idle_time_seconds: Optional[float]


# 视觉预设配置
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


class SceneClassifierService:
    """场景分类服务（单例模式）"""
    
    _instance = None
    
    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self, checkpoint_path: str):
        # 避免重复初始化
        if hasattr(self, 'initialized'):
            return
        
        self.checkpoint_path = checkpoint_path
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        
        # 模型状态
        self.model = None
        self.model_loaded = False
        
        # 配置
        self.idx_to_scene = None
        self.scenes = None
        self.scene_to_preset = {
            "day": "室外",
            "indoor": "室内暗部增强"
        }
        
        # 图片预处理
        self.transform = transforms.Compose([
            transforms.Resize(IMAGE_SIZE),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
        ])
        
        # 统计信息
        self.total_requests = 0
        self.total_inference_time = 0.0
        self.last_request_time = None
        
        # 自动卸载配置
        self.idle_timeout = 600  # 10分钟（秒）
        self.unload_lock = threading.Lock()
        
        # 初始加载模型
        self.load_model()
        
        # 启动自动卸载监控
        self.monitor_thread = threading.Thread(target=self._monitor_idle, daemon=True)
        self.monitor_thread.start()
        
        self.initialized = True
        print(f"[成功] 服务初始化完成\n")
    
    def load_model(self):
        """加载模型到内存"""
        with self.unload_lock:
            if self.model_loaded:
                print("[信息] 模型已加载，跳过")
                return
            
            print(f"[加载] 开始加载模型...")
            print(f"[加载] 使用设备: {self.device}")
            print(f"[加载] 模型路径: {self.checkpoint_path}")
            
            start_time = time.time()
            
            # 加载checkpoint
            checkpoint = torch.load(self.checkpoint_path, map_location=self.device)
            
            num_scenes = len(checkpoint['scenes'])
            self.model = BrightnessRecommendationModel(num_scenes=num_scenes, pretrained=False)
            self.model.load_state_dict(checkpoint['model_state_dict'])
            self.model.to(self.device)
            self.model.eval()
            
            self.idx_to_scene = checkpoint['idx_to_scene']
            self.scenes = checkpoint['scenes']
            
            # GPU预热
            if self.device.type == 'cuda':
                print(f"[加载] GPU预热中...")
                dummy_input = torch.randn(1, 3, IMAGE_SIZE[0], IMAGE_SIZE[1]).to(self.device)
                with torch.no_grad():
                    _ = self.model(dummy_input)
                torch.cuda.empty_cache()
            
            self.model_loaded = True
            load_time = time.time() - start_time
            print(f"[成功] 模型加载完成! 耗时: {load_time:.2f}秒")
            print(f"[成功] 支持场景: {self.scenes}")
    
    def unload_model(self):
        """卸载模型释放内存"""
        with self.unload_lock:
            if not self.model_loaded:
                print("[信息] 模型未加载，跳过")
                return
            
            print(f"[卸载] 开始卸载模型...")
            
            # 删除模型
            if self.model is not None:
                del self.model
                self.model = None
            
            # 清理GPU缓存
            if self.device.type == 'cuda':
                torch.cuda.empty_cache()
            
            self.model_loaded = False
            print(f"[成功] 模型已卸载，内存已释放")
    
    def _monitor_idle(self):
        """监控空闲时间，自动卸载模型"""
        print(f"[监控] 空闲监控已启动 (超时: {self.idle_timeout}秒)")
        
        while True:
            time.sleep(60)  # 每分钟检查一次
            
            if not self.model_loaded:
                continue
            
            if self.last_request_time is None:
                continue
            
            # 计算空闲时间
            idle_time = (datetime.now() - self.last_request_time).total_seconds()
            
            if idle_time >= self.idle_timeout:
                print(f"[监控] 检测到空闲 {idle_time:.0f}秒，卸载模型")
                self.unload_model()
    
    def get_idle_time(self) -> Optional[float]:
        """获取空闲时间（秒）"""
        if self.last_request_time is None:
            return None
        return (datetime.now() - self.last_request_time).total_seconds()
    
    async def predict(self, image: Image.Image) -> Dict:
        """异步预测场景"""
        try:
            # 确保模型已加载
            if not self.model_loaded:
                print("[信息] 模型未加载，正在加载...")
                self.load_model()
            
            # 更新最后请求时间
            self.last_request_time = datetime.now()
            
            start_time = time.perf_counter()
            
            # 在线程池中执行推理（避免阻塞事件循环）
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(None, self._sync_predict, image)
            
            inference_time = (time.perf_counter() - start_time) * 1000
            
            # 更新统计
            self.total_requests += 1
            self.total_inference_time += inference_time
            
            # 获取预设
            preset_name = self.scene_to_preset.get(result['scene'], "室外")
            preset_settings = VISUAL_PRESETS[preset_name].copy()
            preset_settings.pop('desc', None)
            
            return {
                'scene': result['scene'],
                'confidence': result['confidence'],
                'inference_time_ms': inference_time,
                'preset': preset_name,
                'settings': preset_settings
            }
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"预测失败: {str(e)}")
    
    def _sync_predict(self, image: Image.Image) -> Dict:
        """同步推理（在线程池中执行）"""
        # 预处理
        image_tensor = self.transform(image).unsqueeze(0).to(self.device)
        
        # 推理
        with torch.no_grad():
            scene_logits, _, _ = self.model(image_tensor)
            probs = torch.softmax(scene_logits, dim=1)
            confidence, predicted = probs.max(1)
        
        # GPU同步
        if self.device.type == 'cuda':
            torch.cuda.synchronize()
        
        scene = self.idx_to_scene[predicted.item()]
        confidence_pct = confidence.item() * 100
        
        return {
            'scene': scene,
            'confidence': confidence_pct
        }
    
    def get_stats(self) -> Dict:
        """获取服务统计信息"""
        avg_time = self.total_inference_time / self.total_requests if self.total_requests > 0 else 0
        return {
            'total_requests': self.total_requests,
            'average_inference_time_ms': avg_time
        }


# 创建FastAPI应用
app = FastAPI(
    title="场景分类模型服务",
    description="实时场景检测与亮度推荐API",
    version="1.0.0"
)

# 配置CORS（允许跨域）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 全局服务实例
service: Optional[SceneClassifierService] = None


@app.on_event("startup")
async def startup_event():
    """启动时加载模型"""
    global service
    checkpoint_path = Path("/home/zyh/eftfil/auto-brightness/models/checkpoints/best_scene_classifier.pth")
    
    if not checkpoint_path.exists():
        print(f"[错误] 模型文件不存在: {checkpoint_path}")
        raise RuntimeError(f"模型文件不存在: {checkpoint_path}")
    
    service = SceneClassifierService(str(checkpoint_path))


@app.get("/", response_model=HealthResponse)
async def health_check():
    """健康检查"""
    return {
        "status": "ok",
        "device": str(service.device),
        "model_loaded": service.model_loaded,
        "gpu_available": torch.cuda.is_available(),
        "last_request_time": service.last_request_time.isoformat() if service.last_request_time else None,
        "idle_time_seconds": service.get_idle_time()
    }


@app.get("/stats")
async def get_stats():
    """获取服务统计"""
    stats = service.get_stats()
    return {
        "status": "ok",
        **stats,
        "device": str(service.device),
        "gpu_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU",
        "model_loaded": service.model_loaded,
        "idle_time_seconds": service.get_idle_time(),
        "idle_timeout_seconds": service.idle_timeout
    }


@app.post("/control/load")
async def manual_load():
    """手动加载模型"""
    try:
        service.load_model()
        return {"status": "ok", "message": "模型已加载"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/control/unload")
async def manual_unload():
    """手动卸载模型"""
    try:
        service.unload_model()
        return {"status": "ok", "message": "模型已卸载"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/predict", response_model=PredictionResponse)
async def predict_scene(file: UploadFile = File(...)):
    """
    场景预测接口
    
    上传图片文件，返回场景分类结果和推荐设置
    """
    try:
        # 读取图片
        contents = await file.read()
        image = Image.open(io.BytesIO(contents)).convert('RGB')
        
        # 预测
        result = await service.predict(image)
        
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/predict_base64", response_model=PredictionResponse)
async def predict_scene_base64(image_b64: str):
    """
    场景预测接口（Base64编码）
    
    接收Base64编码的图片，返回场景分类结果
    """
    try:
        # 解码Base64
        image_data = base64.b64decode(image_b64)
        image = Image.open(io.BytesIO(image_data)).convert('RGB')
        
        # 预测
        result = await service.predict(image)
        
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


def main():
    """启动服务器"""
    print("=" * 70)
    print("    场景分类模型后端服务")
    print("=" * 70)
    print()
    
    # 配置
    host = "0.0.0.0"  # 监听所有网络接口
    port = 8000
    workers = 1  # 使用单个worker（模型已加载在内存中）
    
    print(f"[配置] 主机: {host}")
    print(f"[配置] 端口: {port}")
    print(f"[配置] Workers: {workers}")
    print()
    print(f"[提示] API文档: http://localhost:{port}/docs")
    print(f"[提示] 健康检查: http://localhost:{port}/")
    print()
    print("=" * 70)
    print()
    
    # 启动服务器
    uvicorn.run(
        app,
        host=host,
        port=port,
        workers=workers,
        log_level="info"
    )


if __name__ == "__main__":
    main()
