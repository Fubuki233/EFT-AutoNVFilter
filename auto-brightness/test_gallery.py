"""测试图片网格显示"""
import os
import gradio as gr
from PIL import Image
import base64
from io import BytesIO

# 获取几张测试图片
raw_images_dir = r"D:\EFT-AutoNVFilter\auto-brightness\data\raw_images"
image_files = [f for f in os.listdir(raw_images_dir) if f.endswith(('.png', '.jpg', '.jpeg'))][:10]

print(f"找到 {len(image_files)} 张测试图片")

# 转换为base64
images_data = []
for filename in image_files:
    filepath = os.path.join(raw_images_dir, filename)
    try:
        with Image.open(filepath) as img:
            img.thumbnail((200, 200), Image.Resampling.LANCZOS)
            buffered = BytesIO()
            img.save(buffered, format="JPEG", quality=80)
            img_base64 = base64.b64encode(buffered.getvalue()).decode()
            images_data.append({
                'filename': filename,
                'data': f"data:image/jpeg;base64,{img_base64}"
            })
            print(f"✓ 加载: {filename}")
    except Exception as e:
        print(f"✗ 失败: {filename} - {e}")

print(f"成功加载 {len(images_data)} 张图片")

# 生成HTML
import json
html = f"""
<style>
    #test-grid {{
        display: grid;
        grid-template-columns: repeat(5, 1fr);
        gap: 10px;
        padding: 10px;
        background: #f5f5f5;
    }}
    .test-item {{
        border: 2px solid #999;
        border-radius: 5px;
        overflow: hidden;
        background: white;
    }}
    .test-item img {{
        width: 100%;
        height: 150px;
        object-fit: cover;
    }}
    .test-filename {{
        padding: 5px;
        font-size: 10px;
        text-align: center;
    }}
</style>

<div id="test-grid"></div>

<script>
const testImages = {json.dumps(images_data)};
console.log('测试图片数据:', testImages.length);

const grid = document.getElementById('test-grid');
testImages.forEach(img => {{
    const item = document.createElement('div');
    item.className = 'test-item';
    item.innerHTML = `
        <img src="${{img.data}}" alt="${{img.filename}}">
        <div class="test-filename">${{img.filename.substring(0, 20)}}</div>
    `;
    grid.appendChild(item);
}});
console.log('渲染完成:', grid.children.length, '个图片');
</script>
"""

# 创建界面
with gr.Blocks() as demo:
    gr.Markdown("# 图片网格测试")
    gr.HTML(html)

demo.launch(server_port=7862)
