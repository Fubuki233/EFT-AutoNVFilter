"""
场景标注工具 - 自动版本
从文件夹结构自动识别场景类型
用户将图片放入 day/night/indoor 文件夹即可自动标注
"""

import os
import sys
import json
from pathlib import Path
from typing import Dict

import gradio as gr

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import (
    RAW_IMAGES_DIR,
    ANNOTATIONS_FILE,
    GRADIO_SERVER_NAME,
    GRADIO_SERVER_PORT
)


class AutoSceneLabeler:
    """自动场景标注工具 - 从文件夹结构读取场景"""
    
    def __init__(self, images_dir: str, annotations_file: str):
        """
        初始化标注工具
        
        参数:
            images_dir: 图片根目录（应包含 day/night/indoor 子文件夹）
            annotations_file: 标注文件路径
        """
        self.images_dir = images_dir
        self.annotations_file = annotations_file
        
        # 场景文件夹映射（支持多种命名）
        self.scene_folders = {
            'day': 'day',
            'night': 'night', 
            'indoor': 'indoor',
            'room': 'indoor'  # room 映射到 indoor
        }
        
        # 加载现有标注
        self.annotations = self.load_annotations()
        
        # 扫描文件夹并自动标注
        self.auto_label_from_folders()
    
    def load_annotations(self) -> Dict:
        """加载现有标注"""
        if os.path.exists(self.annotations_file):
            with open(self.annotations_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}
    
    def save_annotations(self):
        """保存标注"""
        os.makedirs(os.path.dirname(self.annotations_file), exist_ok=True)
        with open(self.annotations_file, 'w', encoding='utf-8') as f:
            json.dump(self.annotations, f, indent=2, ensure_ascii=False)
    
    def get_image_id(self, filename: str) -> str:
        """从文件名生成ID"""
        return Path(filename).stem
    
    def auto_label_from_folders(self):
        """从文件夹结构自动标注场景"""
        print("\n开始自动标注...")
        print(f"扫描目录: {self.images_dir}")
        
        extensions = {'.png', '.jpg', '.jpeg'}
        new_labels = 0
        updated_labels = 0
        
        # 遍历场景文件夹
        for folder_name, scene_type in self.scene_folders.items():
            folder_path = os.path.join(self.images_dir, folder_name)
            
            if not os.path.exists(folder_path):
                print(f"⚠️  文件夹不存在: {folder_name}/")
                continue
            
            # 扫描文件夹中的图片
            image_files = [f for f in os.listdir(folder_path) 
                          if Path(f).suffix.lower() in extensions]
            
            if not image_files:
                print(f"📁 {folder_name}/ - 没有图片")
                continue
            
            print(f"📁 {folder_name}/ - 找到 {len(image_files)} 张图片")
            
            for filename in image_files:
                filepath = os.path.join(folder_path, filename)
                image_id = self.get_image_id(filename)
                
                # 自动标注场景
                if image_id not in self.annotations:
                    self.annotations[image_id] = {}
                    new_labels += 1
                elif self.annotations[image_id].get('scene') != scene_type:
                    updated_labels += 1
                
                self.annotations[image_id]['filename'] = filename
                self.annotations[image_id]['filepath'] = filepath
                self.annotations[image_id]['scene'] = scene_type
                self.annotations[image_id]['image_id'] = image_id
                self.annotations[image_id]['folder'] = folder_name
        
        # 保存标注
        self.save_annotations()
        
        print(f"\n✅ 自动标注完成！")
        print(f"   新增: {new_labels} 张")
        print(f"   更新: {updated_labels} 张")
        print(f"   总计: {len(self.annotations)} 张已标注")
    
    def get_statistics(self) -> str:
        """获取统计信息"""
        total_count = len(self.annotations)
        
        if total_count == 0:
            return """
## ⚠️ 没有找到图片

请将图片放入以下文件夹：
- `data/raw_images/day/` - 白天场景
- `data/raw_images/night/` - 黑夜场景  
- `data/raw_images/indoor/` 或 `room/` - 室内场景

然后点击"重新扫描"按钮
"""
        
        # 场景统计
        scene_counts = {'day': 0, 'night': 0, 'indoor': 0}
        brightness_labeled = 0
        
        for anno in self.annotations.values():
            scene = anno.get('scene', 'unknown')
            if scene in scene_counts:
                scene_counts[scene] += 1
            if 'brightness_param' in anno or 'gamma' in anno:
                brightness_labeled += 1
        
        brightness_pct = (brightness_labeled / total_count * 100) if total_count > 0 else 0
        
        stats_text = f"""
## 📊 标注进度

- **总图片数**: {total_count}
- **场景标注**: {total_count} (100% - 自动完成 ✅)
- **亮度标注**: {brightness_labeled} ({brightness_pct:.1f}%)

## 🎯 场景分布

- **☀️ 白天 (day)**: {scene_counts.get('day', 0)} 张
- **🌙 黑夜 (night)**: {scene_counts.get('night', 0)} 张
- **🏠 室内 (indoor)**: {scene_counts.get('indoor', 0)} 张

---

**下一步**: 
使用 `brightness_labeler.py` 标注亮度参数
"""
        
        return stats_text


def create_interface(labeler: AutoSceneLabeler):
    """创建简单的监控界面"""
    
    with gr.Blocks(title="场景自动标注") as demo:
        gr.Markdown("# 🎮 EFT 场景自动标注工具")
        gr.Markdown("""
        ## 📖 使用说明
        
        1. **整理图片**: 将图片放入对应文件夹
           - `data/raw_images/day/` → 白天场景
           - `data/raw_images/night/` → 黑夜场景  
           - `data/raw_images/indoor/` 或 `room/` → 室内场景
        
        2. **自动标注**: 点击"重新扫描"，场景自动标注
        
        3. **下一步**: 运行 `brightness_labeler.py` 标注亮度参数
        """)
        
        with gr.Row():
            with gr.Column():
                # 统计信息
                stats_display = gr.Markdown(labeler.get_statistics())
                
                # 操作按钮
                with gr.Row():
                    btn_rescan = gr.Button("🔄 重新扫描文件夹", variant="primary", size="lg")
                    btn_open_folder = gr.Button("📁 打开图片目录", size="lg")
                
                # 状态显示
                status_display = gr.Textbox(
                    label="状态",
                    interactive=False,
                    lines=3
                )
        
        def rescan_folders():
            """重新扫描文件夹"""
            labeler.auto_label_from_folders()
            stats = labeler.get_statistics()
            return stats, "✅ 扫描完成！场景已自动标注"
        
        def open_folder():
            """打开图片目录"""
            import subprocess
            try:
                subprocess.Popen(f'explorer "{labeler.images_dir}"')
                return labeler.get_statistics(), "📁 已打开图片目录"
            except Exception as e:
                return labeler.get_statistics(), f"❌ 打开失败: {e}"
        
        # 事件绑定
        btn_rescan.click(
            rescan_folders,
            outputs=[stats_display, status_display]
        )
        
        btn_open_folder.click(
            open_folder,
            outputs=[stats_display, status_display]
        )
    
    return demo


def main():
    """主函数"""
    print("=" * 60)
    print("场景自动标注工具")
    print("=" * 60)
    print(f"图片目录: {RAW_IMAGES_DIR}")
    print(f"标注文件: {ANNOTATIONS_FILE}")
    
    # 创建标注器
    labeler = AutoSceneLabeler(RAW_IMAGES_DIR, ANNOTATIONS_FILE)
    
    # 创建界面
    demo = create_interface(labeler)
    
    # 启动
    print(f"\n启动Web界面: http://localhost:{GRADIO_SERVER_PORT}")
    demo.launch(
        server_name=GRADIO_SERVER_NAME,
        server_port=GRADIO_SERVER_PORT,
        share=False
    )


if __name__ == "__main__":
    main()
