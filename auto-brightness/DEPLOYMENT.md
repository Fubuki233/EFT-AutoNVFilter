# 前后端分离部署文档

## 架构说明

```
云服务器 (后端)                    本地客户端 (前端)
┌─────────────────────┐           ┌──────────────────────┐
│  backend_server.py  │           │     client.py        │
│                     │           │                      │
│  - FastAPI服务      │◄──────────│  - 截图              │
│  - 模型推理         │  HTTP     │  - 发送图片          │
│  - GPU加速          │  请求     │  - 接收结果          │
│  - 多用户并发       │──────────►│  - Gamma调整         │
│                     │  JSON     │                      │
└─────────────────────┘           └──────────────────────┘
```

## 1. 后端部署（云服务器）

### 安装依赖

```bash
# 安装FastAPI和uvicorn
pip install fastapi uvicorn python-multipart

# 安装PyTorch (CUDA版本)
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu118

# 其他依赖
pip install pillow
```

### 启动后端服务

```bash
# 上传代码到服务器
cd /path/to/auto-brightness

# 启动服务（监听所有网络接口）
python backend_server.py

# 或使用nohup后台运行
nohup python backend_server.py > server.log 2>&1 &
```

### 配置防火墙

```bash
# 开放8000端口
sudo ufw allow 8000/tcp

# 或云服务商控制台配置安全组规则
# 允许入站: TCP 8000端口
```

### API接口

- `GET /` - 健康检查
- `GET /stats` - 服务统计
- `POST /predict` - 场景预测（文件上传）
- `POST /predict_base64` - 场景预测（Base64编码）

### API文档

启动后访问: `http://your-server-ip:8000/docs`

## 2. 客户端部署（本地）

### 安装依赖

```bash
# 安装客户端依赖
pip install requests gradio mss pillow
```

### 配置后端地址

编辑 `client.py` 中的后端地址:

```python
# 本地测试
backend_url = "http://localhost:8000"

# 云服务器部署
backend_url = "http://your-server-ip:8000"
```

### 启动客户端

```bash
python client.py
```

## 3. 性能优化

### 后端优化

**GPU加速**
- 确保安装CUDA版本PyTorch
- 模型自动使用GPU推理
- GPU预热减少首次推理延迟

**并发处理**
- FastAPI自动支持异步并发
- 使用线程池处理推理任务
- 单个worker避免模型重复加载

### 客户端优化

**图片压缩**
- JPEG格式，quality=85
- 减少网络传输时间
- 保证推理精度

**超时设置**
- 请求超时10秒
- 自动重试机制

## 4. 扩展部署

### 多worker部署（高并发）

```bash
# 使用Gunicorn启动多个worker
gunicorn backend_server:app \
    --workers 4 \
    --worker-class uvicorn.workers.UvicornWorker \
    --bind 0.0.0.0:8000
```

**注意**: 每个worker会加载一次模型，需要足够的GPU显存

### 负载均衡

使用Nginx进行负载均衡:

```nginx
upstream backend {
    server 127.0.0.1:8001;
    server 127.0.0.1:8002;
    server 127.0.0.1:8003;
}

server {
    listen 8000;
    location / {
        proxy_pass http://backend;
    }
}
```

### Docker部署

创建 `Dockerfile`:

```dockerfile
FROM pytorch/pytorch:2.0.0-cuda11.7-cudnn8-runtime

WORKDIR /app
COPY . .

RUN pip install fastapi uvicorn python-multipart pillow

EXPOSE 8000
CMD ["python", "backend_server.py"]
```

构建和运行:

```bash
docker build -t scene-classifier .
docker run -d -p 8000:8000 --gpus all scene-classifier
```

## 5. 监控与日志

### 服务监控

```bash
# 查看运行日志
tail -f server.log

# 查看服务统计
curl http://localhost:8000/stats
```

### 性能指标

- 总请求数
- 平均推理时间
- GPU使用率
- 内存占用

## 6. 安全建议

### API认证

添加API Key验证:

```python
from fastapi import Header, HTTPException

async def verify_token(x_api_key: str = Header(...)):
    if x_api_key != "your-secret-key":
        raise HTTPException(status_code=401)

@app.post("/predict", dependencies=[Depends(verify_token)])
async def predict_scene(...):
    ...
```

### HTTPS部署

使用Nginx + Let's Encrypt:

```bash
# 安装certbot
sudo apt install certbot python3-certbot-nginx

# 获取SSL证书
sudo certbot --nginx -d your-domain.com
```

## 7. 测试

### 后端测试

```bash
# 健康检查
curl http://localhost:8000/

# 测试预测
curl -X POST "http://localhost:8000/predict" \
  -F "file=@test_image.jpg"
```

### 压力测试

```bash
# 使用ab进行压力测试
ab -n 1000 -c 10 -p image.jpg -T image/jpeg \
  http://localhost:8000/predict
```

## 8. 常见问题

**Q: GPU不可用？**
A: 检查PyTorch CUDA版本: `python check_cuda.py`

**Q: 端口被占用？**
A: 修改 `backend_server.py` 中的 `port = 8000`

**Q: 连接超时？**
A: 检查防火墙和安全组配置

**Q: 显存不足？**
A: 减少batch size或使用CPU推理

## 9. 开发建议

### 本地开发

1. 后端和前端都在本地运行
2. 后端地址使用 `http://localhost:8000`
3. 便于调试

### 生产部署

1. 后端部署到云服务器
2. 使用域名而非IP
3. 启用HTTPS
4. 配置监控告警
