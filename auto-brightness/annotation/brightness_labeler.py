"""
亮度标注工具 - 批量标注图片的最佳gamma值
支持按组浏览、gamma预览、批量选择（Shift键范围选择）
"""
import gradio as gr
import json
import os
from pathlib import Path
import sys
from typing import List, Dict, Set, Tuple

# 添加gamma_control.py所在路径
# brightness_labeler.py 位于: auto-brightness/annotation/
# gamma_control.py 位于: NV-API/
# 需要向上两级到项目根目录，然后进入NV-API
NV_API_PATH = Path(__file__).parent.parent.parent / "NV-API"
sys.path.insert(0, str(NV_API_PATH))

try:
    from gamma_control import set_gamma, reset_gamma
except ImportError:
    print(f"警告: 无法导入gamma_control.py，请确保路径正确: {NV_API_PATH}")
    # 提供模拟函数以便开发调试
    def set_gamma(value):
        print(f"[模拟] 设置gamma: {value}")
    def reset_gamma():
        print("[模拟] 重置gamma")

# 配置
RAW_IMAGE_DIR = Path(__file__).parent.parent / "data" / "raw_images"
LABELS_FILE = Path(__file__).parent.parent / "data" / "brightness_labels.json"
IMAGES_PER_GROUP = 50

# 视觉效果预设值 (亮度, 对比度, Gamma)
VISUAL_PRESETS = {
    "暗场增强": {"brightness": 20, "contrast": 15, "gamma": 1.3, "desc": "夜晚/暗场景"},
    "正常": {"brightness": 0, "contrast": 0, "gamma": 1.0, "desc": "白天/标准"},
    "室内提亮": {"brightness": 10, "contrast": 10, "gamma": 1.15, "desc": "室内/昏暗"},
    "高对比": {"brightness": -5, "contrast": 25, "gamma": 0.95, "desc": "强化细节"}
}


class BrightnessLabeler:
    def __init__(self):
        self.all_images: List[Path] = []
        self.groups: List[List[Path]] = []
        self.current_group_idx = 0
        self.labels: Dict[str, Dict] = {}  # {image_path: {"preset": name, "settings": {...}}}
        self.selected_indices: Set[int] = set()  # 当前组中选中的图片索引
        self.current_preset = "正常"
        self.current_settings = {"brightness": 0, "contrast": 0, "gamma": 1.0}
        self.gamma_available = None  # None=未测试, True=可用, False=不可用
        
        self.load_images()
        self.load_labels()
    
    def load_images(self):
        """从room、day、night文件夹加载所有图片"""
        self.all_images = []
        folders = ["room", "day", "night"]
        
        for folder in folders:
            folder_path = RAW_IMAGE_DIR / folder
            if folder_path.exists():
                # 支持常见图片格式
                for ext in ["*.jpg", "*.jpeg", "*.png", "*.bmp"]:
                    self.all_images.extend(folder_path.glob(ext))
        
        self.all_images.sort()
        
        # 按50张一组分组
        self.groups = []
        for i in range(0, len(self.all_images), IMAGES_PER_GROUP):
            self.groups.append(self.all_images[i:i + IMAGES_PER_GROUP])
        
        print(f"加载了 {len(self.all_images)} 张图片，共 {len(self.groups)} 组")
    
    def load_labels(self):
        """加载已有的标注"""
        if LABELS_FILE.exists():
            try:
                with open(LABELS_FILE, 'r', encoding='utf-8') as f:
                    content = f.read().strip()
                    if content:
                        self.labels = json.loads(content)
                    else:
                        # 文件为空
                        self.labels = {}
                        print("标注文件为空，已初始化")
            except json.JSONDecodeError as e:
                print(f"标注文件格式错误: {e}")
                print("将备份旧文件并创建新的标注文件")
                # 备份损坏的文件
                backup_file = LABELS_FILE.with_suffix('.json.backup')
                LABELS_FILE.rename(backup_file)
                self.labels = {}
            except Exception as e:
                print(f"加载标注文件时出错: {e}")
                self.labels = {}
        else:
            self.labels = {}
    
    def save_labels(self):
        """保存标注到JSON文件"""
        LABELS_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(LABELS_FILE, 'w', encoding='utf-8') as f:
            json.dump(self.labels, f, indent=2, ensure_ascii=False)
    
    def get_group_images(self, group_idx: int, filter_labeled: bool = True) -> List[str]:
        """获取指定组的图片路径列表
        
        参数:
            group_idx: 组索引
            filter_labeled: 是否过滤已标注的图片（在当前预设下）
        """
        if 0 <= group_idx < len(self.groups):
            images = [str(img) for img in self.groups[group_idx]]
            
            if filter_labeled:
                # 过滤掉已经在当前预设下标注过的图片
                filtered_images = []
                for img_path in images:
                    if img_path not in self.labels:
                        # 完全未标注的图片
                        filtered_images.append(img_path)
                    else:
                        label_data = self.labels[img_path]
                        # 检查当前预设是否已标注
                        if isinstance(label_data, dict):
                            if self.current_preset not in label_data:
                                # 当前预设未标注
                                filtered_images.append(img_path)
                            # 如果当前预设已标注，跳过
                        else:
                            # 未知格式，保留
                            filtered_images.append(img_path)
                
                return filtered_images
            else:
                return images
        return []
    
    def get_group_progress(self) -> str:
        """获取各组标注进度（有任意标注就计入进度）"""
        progress = []
        for i, group in enumerate(self.groups):
            # 统计有任意预设标注的图片数
            labeled_count = 0
            for img in group:
                img_path = str(img)
                if img_path in self.labels:
                    label_data = self.labels[img_path]
                    # 只要有任何预设的标注就计数
                    if isinstance(label_data, dict):
                        # 新格式：检查是否有任何预设键（排除旧格式的特殊键）
                        has_any_preset = any(
                            key for key in label_data.keys() 
                            if key not in ["preset", "settings", "suitable"]
                        )
                        if has_any_preset or "preset" in label_data:
                            labeled_count += 1
                    else:
                        labeled_count += 1
            
            total = len(group)
            status = "✅" if labeled_count == total else f"{labeled_count}/{total}"
            progress.append(f"第 {i+1} 组: {status}")
        return "\n".join(progress)
    
    def apply_visual_preset(self, preset_name: str):
        """应用视觉效果预设"""
        print(f"\n{'='*60}")
        print(f"[DEBUG] 切换预设: {preset_name}")
        print(f"[DEBUG] Gamma可用状态: {self.gamma_available}")
        
        if preset_name not in VISUAL_PRESETS:
            print(f"[ERROR] 未知预设: {preset_name}")
            return f"❌ 未知的预设: {preset_name}"
        
        self.current_preset = preset_name
        self.current_settings = VISUAL_PRESETS[preset_name].copy()
        self.current_settings.pop('desc', None)  # 移除描述字段
        
        print(f"[DEBUG] 预设配置: {self.current_settings}")
        
        # 清除当前选择，因为切换预设了
        self.selected_indices.clear()
        print(f"[DEBUG] 已清除选择")
        
        # 尝试应用gamma控制（只在首次或已知可用时尝试）
        if self.gamma_available is None or self.gamma_available:
            print(f"[DEBUG] 尝试应用gamma控制...")
            try:
                from gamma_control import set_all
                print(f"[DEBUG] 导入gamma_control成功")
                
                set_all(
                    brightness=self.current_settings["brightness"],
                    contrast=self.current_settings["contrast"],
                    gamma=self.current_settings["gamma"]
                )
                print(f"[DEBUG] set_all调用成功")
                
                self.gamma_available = True  # 标记为可用
                status_msg = (f"✨ 已应用预设: {preset_name}\n"
                             f"亮度: {self.current_settings['brightness']:+d} | "
                             f"对比度: {self.current_settings['contrast']:+d} | "
                             f"Gamma: {self.current_settings['gamma']:.2f}")
                print(f"[SUCCESS] Gamma应用成功")
                
            except Exception as e:
                import traceback
                print(f"[ERROR] Gamma应用失败")
                print(f"[ERROR] 异常类型: {type(e).__name__}")
                print(f"[ERROR] 异常信息: {str(e)}")
                print(f"[ERROR] 堆栈跟踪:")
                traceback.print_exc()
                
                self.gamma_available = False  # 标记为不可用
                error_str = str(e)
                if "需要管理员权限" in error_str or "错误代码: 0" in error_str:
                    status_msg = (f"⚠️ 预设: {preset_name} (仅模拟)\n"
                                 f"亮度: {self.current_settings['brightness']:+d} | "
                                 f"对比度: {self.current_settings['contrast']:+d} | "
                                 f"Gamma: {self.current_settings['gamma']:.2f}\n\n"
                                 f"💡 需要管理员权限或关闭HDR")
                else:
                    status_msg = (f"❌ 预设: {preset_name} (应用失败)\n"
                                 f"错误: {error_str}")
        else:
            # gamma不可用，仅模拟
            print(f"[INFO] Gamma已知不可用，跳过应用")
            status_msg = (f"📋 预设: {preset_name} (仅记录)\n"
                         f"亮度: {self.current_settings['brightness']:+d} | "
                         f"对比度: {self.current_settings['contrast']:+d} | "
                         f"Gamma: {self.current_settings['gamma']:.2f}")
        
        print(f"[DEBUG] 返回状态消息: {status_msg[:50]}...")
        print(f"{'='*60}\n")
        return status_msg
    
    def toggle_selection(self, evt: gr.SelectData, gallery_data):
        """切换单张图片的选择状态"""
        idx = evt.index
        if idx in self.selected_indices:
            self.selected_indices.remove(idx)
        else:
            self.selected_indices.add(idx)
        
        return self.update_gallery_display()
    
    def shift_select(self, start_idx: int, end_idx: int):
        """Shift+点击范围选择"""
        if start_idx > end_idx:
            start_idx, end_idx = end_idx, start_idx
        
        for i in range(start_idx, end_idx + 1):
            self.selected_indices.add(i)
        
        return self.update_gallery_display()
    
    def update_gallery_display(self) -> List[Tuple[str, str]]:
        """更新画廊显示，高亮选中的图片（标签与文件名绑定）"""
        current_images = self.get_group_images(self.current_group_idx)
        gallery_items = []
        
        for i, img_path in enumerate(current_images):
            # 检查该文件是否已有任何预设的标注（用于显示标签）
            labels_info = []
            if img_path in self.labels and isinstance(self.labels[img_path], dict):
                for preset_name in self.labels[img_path].keys():
                    if preset_name != "preset" and preset_name != "settings":
                        labels_info.append(preset_name)
            
            # 如果图片在当前选择中，添加当前预设标记
            if i in self.selected_indices:
                caption = f"✓ {self.current_preset}"
            elif labels_info:
                # 显示该图片已有的其他预设标注
                caption = f"已标注: {', '.join(labels_info)}"
            else:
                caption = ""
            
            gallery_items.append((img_path, caption))
        
        return gallery_items
    
    def save_current_selection(self, auto_save=False):
        """保存当前选择的标注"""
        current_images = self.get_group_images(self.current_group_idx)
        
        # 保存选中的图片
        for idx in self.selected_indices:
            if idx < len(current_images):
                img_path = current_images[idx]
                # 如果图片已有其他预设的标注，保留它们
                if img_path not in self.labels:
                    self.labels[img_path] = {}
                
                # 使用预设名称作为键，保存该预设下的标注
                if not isinstance(self.labels[img_path], dict) or "preset" in self.labels[img_path]:
                    # 旧格式，需要转换
                    old_data = self.labels[img_path]
                    self.labels[img_path] = {}
                    if isinstance(old_data, dict) and "preset" in old_data:
                        preset_key = old_data["preset"]
                        self.labels[img_path][preset_key] = {
                            "settings": old_data.get("settings", {}),
                            "suitable": old_data.get("suitable", True)
                        }
                
                # 保存当前预设的标注
                self.labels[img_path][self.current_preset] = {
                    "settings": self.current_settings.copy(),
                    "suitable": True
                }
        
        self.save_labels()
        count = len(self.selected_indices)
        
        # 检查当前组是否已经全部标注完成
        remaining_images = self.get_group_images(self.current_group_idx, filter_labeled=True)
        
        if auto_save:
            msg = f"✅ 自动保存 {count} 张（{self.current_preset}）"
            # 如果当前组完成，自动跳转下一组
            if len(remaining_images) == 0:
                if self.current_group_idx < len(self.groups) - 1:
                    self.current_group_idx += 1
                    self.selected_indices.clear()
                    msg += f"\n🎉 当前组已完成！已跳转到第 {self.current_group_idx + 1} 组"
                else:
                    msg += "\n🎊 恭喜！所有组都已完成标注！"
            return msg
        else:
            return f"💾 已保存 {count} 张图片标注（预设: {self.current_preset}）"
    
    def go_to_group(self, group_num: int):
        """跳转到指定组"""
        target_idx = group_num - 1
        if 0 <= target_idx < len(self.groups):
            self.current_group_idx = target_idx
            self.selected_indices.clear()
            # 重新加载该组已有的标注
            self.load_group_selections()
            return self.update_gallery_display(), self.get_group_info()
        else:
            return None, f"❌ 无效的组号，请输入 1-{len(self.groups)}"
    
    def load_group_selections(self):
        """加载当前组已有的标注选择"""
        # 注意：这里不需要再加载已标注的图片，因为get_group_images已经过滤了
        # 当用户切换预设时，已标注的图片不会显示，所以无需选中
        current_images = self.get_group_images(self.current_group_idx)
        self.selected_indices.clear()
    
    def next_group(self):
        """下一组"""
        if self.current_group_idx < len(self.groups) - 1:
            self.current_group_idx += 1
            self.selected_indices.clear()
            self.load_group_selections()
            return self.update_gallery_display(), self.get_group_info()
        else:
            return None, "⚠️ 已经是最后一组"
    
    def prev_group(self):
        """上一组"""
        if self.current_group_idx > 0:
            self.current_group_idx -= 1
            self.selected_indices.clear()
            self.load_group_selections()
            return self.update_gallery_display(), self.get_group_info()
        else:
            return None, "⚠️ 已经是第一组"
    
    def get_group_info(self) -> str:
        """获取当前组信息"""
        total_groups = len(self.groups)
        current_images = self.get_group_images(self.current_group_idx)
        labeled = sum(1 for img in current_images if img in self.labels)
        return f"第 {self.current_group_idx + 1}/{total_groups} 组 | 已标注: {labeled}/{len(current_images)}"
    
    def select_all(self):
        """全选当前组"""
        current_images = self.get_group_images(self.current_group_idx)
        self.selected_indices = set(range(len(current_images)))
        return self.update_gallery_display()
    
    def mark_all_current_group(self):
        """一键标记当前组所有图片为当前预设"""
        current_images = self.get_group_images(self.current_group_idx, filter_labeled=True)
        
        if len(current_images) == 0:
            return "⚠️ 当前组没有未标注的图片", None, None
        
        # 全选所有未标注的图片
        self.selected_indices = set(range(len(current_images)))
        
        # 保存标注
        for idx, img_path in enumerate(current_images):
            if img_path not in self.labels:
                self.labels[img_path] = {}
            
            # 保存当前预设的标注
            self.labels[img_path][self.current_preset] = {
                "settings": self.current_settings.copy(),
                "suitable": True
            }
        
        self.save_labels()
        count = len(current_images)
        
        # 自动跳转下一组
        if self.current_group_idx < len(self.groups) - 1:
            self.current_group_idx += 1
            self.selected_indices.clear()
            msg = f"✅ 已标记 {count} 张（{self.current_preset}）\n🎉 已跳转到第 {self.current_group_idx + 1} 组"
        else:
            msg = f"✅ 已标记 {count} 张（{self.current_preset}）\n🎊 恭喜！所有组都已完成标注！"
        
        return msg, self.update_gallery_display(), self.get_group_progress()
    
    def clear_selection(self):
        """清除选择"""
        self.selected_indices.clear()
        return self.update_gallery_display()


def create_ui():
    """创建Gradio界面"""
    labeler = BrightnessLabeler()
    
    # 存储上次点击的索引，用于Shift范围选择
    last_click_idx = {"value": None}
    
    with gr.Blocks(title="亮度标注工具") as app:
        gr.Markdown("# 🎨 亮度标注工具")
        gr.Markdown("为图片标注最佳gamma值 | 支持批量选择（按住Shift点击范围选择）")
        
        with gr.Row():
            with gr.Column(scale=1):
                gr.Markdown("### 📊 进度总览")
                progress_text = gr.Textbox(
                    value=labeler.get_group_progress(),
                    label="各组标注进度",
                    lines=10,
                    interactive=False
                )
                
                gr.Markdown("### ⚙️ 视觉效果预设")
                preset_status = gr.Textbox(
                    label="当前预设",
                    value="正常 | 亮度: 0 | 对比度: 0 | Gamma: 1.0",
                    interactive=False,
                    lines=2
                )
                
                preset_buttons = {}
                for preset_name, preset_info in VISUAL_PRESETS.items():
                    btn = gr.Button(
                        f"{preset_name} ({preset_info['desc']})",
                        variant="primary" if preset_name == "正常" else "secondary",
                        size="sm"
                    )
                    preset_buttons[preset_name] = btn
                
                reset_btn = gr.Button("🔄 重置到默认", variant="secondary")
                
                gr.Markdown("### 🎯 批量操作")
                mark_all_btn = gr.Button("🚀 一键标记全组", variant="primary", size="lg")
                select_all_btn = gr.Button("✅ 全选当前组")
                clear_sel_btn = gr.Button("❌ 清除选择")
                save_btn = gr.Button("💾 保存标注", variant="secondary", size="lg")
                save_status = gr.Textbox(label="保存状态", interactive=False)
            
            with gr.Column(scale=3):
                gr.Markdown("### 🖼️ 图片浏览")
                
                with gr.Row():
                    prev_btn = gr.Button("⬅️ 上一组")
                    group_info = gr.Textbox(
                        value=labeler.get_group_info(),
                        label="当前组",
                        interactive=False,
                        scale=2
                    )
                    next_btn = gr.Button("➡️ 下一组")
                
                with gr.Row():
                    jump_input = gr.Number(label="跳转到第几组", value=1, precision=0)
                    jump_btn = gr.Button("🔍 跳转")
                
                gallery = gr.Gallery(
                    value=labeler.update_gallery_display(),
                    label="图片网格（点击第一张图→点击第二张图→自动选中区间内所有图片）",
                    columns=5,
                    rows=10,
                    height="auto",
                    object_fit="contain",
                    preview=False,
                    allow_preview=False
                )
                
                gr.Markdown("""
                **使用说明：**
                1. 选择一个视觉效果预设，会实时调整屏幕的亮度/对比度/Gamma
                2. **点击第一张图片**标记起点（会清除之前的选择）
                3. **点击第二张图片**自动选中并保存从第一张到第二张的所有图片
                4. 同一张图片可以标注多个预设，切换预设不会删除其他预设的标注
                5. 切换到下一组继续标注
                
                **预设说明：**
                - 暗场增强：适合夜晚、暗场景
                - 正常：白天、标准场景
                - 室内提亮：室内、昏暗环境
                - 高对比：强化细节、边缘
                """)
        
        # 事件绑定
        def handle_gallery_select(evt: gr.SelectData):
            """处理画廊点击事件 - 范围选择模式"""
            idx = evt.index
            
            # 如果是第一次点击，记录起始位置
            if last_click_idx["value"] is None:
                last_click_idx["value"] = idx
                # 清空之前的选择
                labeler.selected_indices.clear()
                # 只选中当前点击的图片作为起点
                labeler.selected_indices.add(idx)
                return labeler.update_gallery_display(), "", labeler.get_group_progress()
            else:
                # 第二次点击，选择范围
                start, end = sorted([last_click_idx["value"], idx])
                labeler.selected_indices.clear()
                for i in range(start, end + 1):
                    labeler.selected_indices.add(i)
                
                # 自动保存
                save_msg = labeler.save_current_selection(auto_save=True)
                
                # 重置，准备下一次范围选择
                last_click_idx["value"] = None
                
                # 刷新显示（过滤掉已标注的图片）
                return labeler.update_gallery_display(), save_msg, labeler.get_group_progress()
        
        gallery.select(
            fn=handle_gallery_select,
            outputs=[gallery, save_status, progress_text]
        )
        
        save_btn.click(
            fn=lambda: (labeler.save_current_selection(), labeler.get_group_progress()),
            outputs=[save_status, progress_text]
        )
        
        next_btn.click(
            fn=lambda: labeler.next_group(),
            outputs=[gallery, group_info]
        )
        
        prev_btn.click(
            fn=lambda: labeler.prev_group(),
            outputs=[gallery, group_info]
        )
        
        jump_btn.click(
            fn=lambda num: labeler.go_to_group(int(num)),
            inputs=[jump_input],
            outputs=[gallery, group_info]
        )
        
        select_all_btn.click(
            fn=labeler.select_all,
            outputs=[gallery]
        )
        
        clear_sel_btn.click(
            fn=labeler.clear_selection,
            outputs=[gallery]
        )
        
        mark_all_btn.click(
            fn=labeler.mark_all_current_group,
            outputs=[save_status, gallery, progress_text]
        )
        
        # 绑定预设按钮的点击事件（在所有组件创建完成后）
        for preset_name, btn in preset_buttons.items():
            btn.click(
                fn=lambda p=preset_name: (
                    labeler.apply_visual_preset(p),
                    labeler.update_gallery_display(),
                    labeler.get_group_progress()
                ),
                outputs=[preset_status, gallery, progress_text]
            )
        
        reset_btn.click(
            fn=lambda: (
                labeler.apply_visual_preset("正常"),
                labeler.update_gallery_display(),
                labeler.get_group_progress()
            ),
            outputs=[preset_status, gallery, progress_text]
        )
    
    return app


if __name__ == "__main__":
    # 确保数据目录存在
    RAW_IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    
    # 启动应用
    app = create_ui()
    app.launch(
        server_name="127.0.0.1",
        server_port=7861,
        share=False,
        inbrowser=True,
        theme=gr.themes.Soft(),
        allowed_paths=[str(RAW_IMAGE_DIR.parent)]  # 允许访问data目录及其子目录
    )
