#!/usr/bin/env python3
"""
图片预处理脚本
实现图片缩放、孤立像素移除、颜色分析等功能
与前端处理逻辑保持一致
"""
import os
import sys
import json
from collections import Counter
from PIL import Image
import numpy as np

# 常量
MAX_SIZE = 290  # 最大尺寸（像素）
PIXEL_SIZE_MM = 0.6  # 每个像素对应的尺寸（毫米）

# 颜色层映射表（从文件加载）
COLOR_LAYERS = {}
COLOR_RGB_ARRAY = None  # numpy数组，用于快速查找
COLOR_LAYER_MAP = {}  # RGB元组 -> layer字符串的映射

def load_color_layers(script_dir, color_mode='RYBW'):
    """加载颜色层映射表"""
    global COLOR_LAYERS, COLOR_RGB_ARRAY, COLOR_LAYER_MAP
    COLOR_LAYERS = {}
    COLOR_LAYER_MAP = {}
    
    if color_mode == 'RYBW':
        color_file = os.path.join(script_dir, 'color-layers-1.txt')
        with open(color_file, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                parts = line.split('\t')
                if len(parts) >= 2:
                    rgb_str = parts[0]
                    layer_str = parts[1]
                    r, g, b = map(int, rgb_str.split(','))
                    rgb_tuple = (r, g, b)
                    COLOR_LAYERS[rgb_tuple] = layer_str
                    COLOR_LAYER_MAP[rgb_tuple] = layer_str
    elif color_mode == 'RYBK':
        color_file = os.path.join(script_dir, 'color-layers-2.txt')
        with open(color_file, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                parts = line.split('\t')
                if len(parts) >= 2:
                    rgb_str = parts[0]
                    layer_str = parts[1]
                    r, g, b = map(int, rgb_str.split(','))
                    rgb_tuple = (r, g, b)
                    COLOR_LAYERS[rgb_tuple] = layer_str
                    COLOR_LAYER_MAP[rgb_tuple] = layer_str
    elif color_mode == 'RYBWK':
        # 合并两个文件
        color_file1 = os.path.join(script_dir, 'color-layers-1.txt')
        color_file2 = os.path.join(script_dir, 'color-layers-2.txt')
        for color_file in [color_file1, color_file2]:
            if os.path.exists(color_file):
                with open(color_file, 'r', encoding='utf-8') as f:
                    for line in f:
                        line = line.strip()
                        if not line:
                            continue
                        parts = line.split('\t')
                        if len(parts) >= 2:
                            rgb_str = parts[0]
                            layer_str = parts[1]
                            r, g, b = map(int, rgb_str.split(','))
                            rgb_tuple = (r, g, b)
                            COLOR_LAYERS[rgb_tuple] = layer_str
                            COLOR_LAYER_MAP[rgb_tuple] = layer_str
    elif color_mode == 'RYBW-vertical':
        # 加载 color-layers-vertical.txt
        color_file = os.path.join(script_dir, 'color-layers-vertical.txt')
        if os.path.exists(color_file):
            with open(color_file, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    parts = line.split('\t')
                    if len(parts) >= 2:
                        rgb_str = parts[0]
                        layer_str = parts[1]
                        r, g, b = map(int, rgb_str.split(','))
                        rgb_tuple = (r, g, b)
                        COLOR_LAYERS[rgb_tuple] = layer_str
                        COLOR_LAYER_MAP[rgb_tuple] = layer_str
    
    # 预计算numpy数组用于快速查找
    if COLOR_LAYERS:
        rgb_list = list(COLOR_LAYERS.keys())
        COLOR_RGB_ARRAY = np.array(rgb_list, dtype=np.int32)

def find_closest_color(r, g, b):
    """找到最接近的颜色（使用numpy加速）"""
    if COLOR_RGB_ARRAY is None or len(COLOR_RGB_ARRAY) == 0:
        return (212, 19, 19)  # 默认值
    
    # 检查是否是黑色或接近黑色
    if r < 30 and g < 30 and b < 30:
        for rgb_tuple, layer in COLOR_LAYERS.items():
            if layer == 'K-K-K':
                cr, cg, cb = rgb_tuple
                dist = ((r - cr) ** 2 + (g - cg) ** 2 + (b - cb) ** 2) ** 0.5
                if dist < 50:
                    return rgb_tuple
    
    # 检查是否是灰色
    rgb_avg = (r + g + b) / 3
    rgb_diff = max(r, g, b) - min(r, g, b)
    if rgb_diff < 30 and 50 <= rgb_avg <= 150:
        min_dist = float('inf')
        closest_k = None
        for rgb_tuple, layer in COLOR_LAYERS.items():
            if layer and layer.startswith('K-'):
                cr, cg, cb = rgb_tuple
                dist = ((r - cr) ** 2 + (g - cg) ** 2 + (b - cb) ** 2) ** 0.5
                if dist < min_dist:
                    min_dist = dist
                    closest_k = rgb_tuple
        if closest_k and min_dist < 100:
            return closest_k
    
    # 检查是否比所有颜色都深
    min_r = np.min(COLOR_RGB_ARRAY[:, 0])
    min_g = np.min(COLOR_RGB_ARRAY[:, 1])
    min_b = np.min(COLOR_RGB_ARRAY[:, 2])
    
    if r < min_r and g < min_g and b < min_b:
        for rgb_tuple, layer in COLOR_LAYERS.items():
            if layer == 'K-K-K':
                return rgb_tuple
        return (105, 125, 143)  # B-R-B
    
    # 使用numpy向量化计算距离（最快的方法）
    target = np.array([r, g, b], dtype=np.int32)
    distances = np.sum((COLOR_RGB_ARRAY - target) ** 2, axis=1)
    closest_idx = np.argmin(distances)
    closest_rgb_tuple = COLOR_RGB_ARRAY[closest_idx]
    # 转换为Python原生int类型，避免JSON序列化错误
    closest_rgb = (int(closest_rgb_tuple[0]), int(closest_rgb_tuple[1]), int(closest_rgb_tuple[2]))
    
    return closest_rgb

def scale_image_with_box_filter(image, target_width, target_height):
    """使用区域重采样（box filter）缩放图片（使用numpy加速）"""
    original_width, original_height = image.size
    
    # 如果尺寸相同，直接返回
    if original_width == target_width and original_height == target_height:
        return image
    
    # 转换为numpy数组
    img_array = np.array(image)
    if len(img_array.shape) == 3:
        has_alpha = img_array.shape[2] == 4
    else:
        has_alpha = False
    
    # 计算缩放比例
    scale_x = original_width / target_width
    scale_y = original_height / target_height
    
    # 创建目标数组（使用float32以提高精度）
    if has_alpha:
        target_array = np.zeros((target_height, target_width, 4), dtype=np.float32)
    else:
        target_array = np.zeros((target_height, target_width, 3), dtype=np.float32)
    
    # 使用numpy向量化操作加速区域重采样
    for y in range(target_height):
        # 计算源图像中对应的区域范围
        src_y_start = y * scale_y
        src_y_end = (y + 1) * scale_y
        y_start = max(0, int(src_y_start))
        y_end = min(original_height, int(np.ceil(src_y_end)))
        
        if y_start >= y_end:
            continue
        
        for x in range(target_width):
            src_x_start = x * scale_x
            src_x_end = (x + 1) * scale_x
            x_start = max(0, int(src_x_start))
            x_end = min(original_width, int(np.ceil(src_x_end)))
            
            if x_start >= x_end:
                continue
            
            # 使用numpy切片和mean加速
            region = img_array[y_start:y_end, x_start:x_end]
            if has_alpha:
                target_array[y, x] = np.mean(region.reshape(-1, 4), axis=0)
            else:
                target_array[y, x] = np.mean(region.reshape(-1, 3), axis=0)
    
    # 转换为uint8并转换回PIL Image
    target_array = np.round(target_array).astype(np.uint8)
    if has_alpha:
        return Image.fromarray(target_array, 'RGBA')
    else:
        return Image.fromarray(target_array, 'RGB')

def remove_isolated_pixels(image):
    """移除孤立像素（使用numpy加速）"""
    img_array = np.array(image)
    height, width = img_array.shape[:2]
    has_alpha = len(img_array.shape) == 3 and img_array.shape[2] == 4
    
    new_array = img_array.copy()
    data = img_array
    has_changes = True
    iterations = 0
    max_iterations = 1
    
    # 创建alpha通道掩码
    if has_alpha:
        alpha_mask = data[:, :, 3] >= 128
    else:
        alpha_mask = np.ones((height, width), dtype=bool)
    
    while has_changes and iterations < max_iterations:
        has_changes = False
        iterations += 1
        
        # 只处理RGB通道
        rgb_data = data[:, :, :3] if has_alpha else data
        
        for y in range(1, height - 1):  # 跳过边缘，避免边界检查
            for x in range(1, width - 1):
                # 跳过透明像素
                if not alpha_mask[y, x]:
                    continue
                
                center_color = tuple(rgb_data[y, x])
                
                # 获取九宫格邻居（使用numpy切片）
                neighbors_rgb = rgb_data[y-1:y+2, x-1:x+2].reshape(-1, 3)
                neighbors_alpha = alpha_mask[y-1:y+2, x-1:x+2].flatten()
                
                # 只保留有效的邻居（排除中心点和透明像素）
                valid_neighbors = []
                for i, (nr, ng, nb) in enumerate(neighbors_rgb):
                    if i != 4 and neighbors_alpha[i]:  # 排除中心点（索引4）
                        valid_neighbors.append((nr, ng, nb))
                
                if len(valid_neighbors) == 0:
                    continue
                
                # 检查中心像素是否与所有邻居都不同
                center_in_neighbors = any(
                    tuple(center_color) == tuple(n) for n in valid_neighbors
                )
                
                if not center_in_neighbors:
                    # 统计每个邻居颜色的出现次数
                    color_count = Counter(valid_neighbors)
                    most_common_color = color_count.most_common(1)[0][0]
                    
                    # 替换为占比最大的颜色
                    if has_alpha:
                        new_array[y, x, 0] = most_common_color[0]
                        new_array[y, x, 1] = most_common_color[1]
                        new_array[y, x, 2] = most_common_color[2]
                    else:
                        new_array[y, x, 0] = most_common_color[0]
                        new_array[y, x, 1] = most_common_color[1]
                        new_array[y, x, 2] = most_common_color[2]
                    has_changes = True
        
        if has_changes:
            data = new_array.copy()
            if has_alpha:
                rgb_data = data[:, :, :3]
    
    if has_alpha:
        return Image.fromarray(new_array, 'RGBA')
    else:
        return Image.fromarray(new_array, 'RGB')

def analyze_colors_and_mapping(image):
    """分析颜色并生成映射（使用numpy加速）"""
    img_array = np.array(image)
    height, width = img_array.shape[:2]
    has_alpha = len(img_array.shape) == 3 and img_array.shape[2] == 4
    
    # 提取RGB通道
    if has_alpha:
        rgb_data = img_array[:, :, :3]
        alpha_data = img_array[:, :, 3]
        alpha_mask = alpha_data >= 128
    else:
        rgb_data = img_array
        alpha_mask = np.ones((height, width), dtype=bool)
    
    # 获取所有唯一颜色（只处理不透明的像素）
    # 将RGB数据重塑为 (height*width, 3) 并只保留不透明像素
    rgb_flat = rgb_data.reshape(-1, 3)
    alpha_flat = alpha_mask.flatten()
    opaque_rgb = rgb_flat[alpha_flat]
    
    # 获取唯一颜色
    unique_colors, inverse_indices, counts = np.unique(
        opaque_rgb, axis=0, return_inverse=True, return_counts=True
    )
    
    original_color_map = {}  # 原始颜色 -> 映射信息
    mapped_color_set = set()  # 映射后的唯一颜色
    layer_pixel_count = {}  # 每个颜色层对应的像素数量
    total_pixels = int(len(opaque_rgb))  # 转换为Python原生int
    
    # 批量处理唯一颜色
    for i, (r, g, b) in enumerate(unique_colors):
        # 转换为Python原生int类型
        r_int = int(r)
        g_int = int(g)
        b_int = int(b)
        rgb_key = f"{r_int},{g_int},{b_int}"
        
        # 找到最接近的数据库颜色
        closest_rgb = find_closest_color(r_int, g_int, b_int)
        mapped_layer = COLOR_LAYERS.get(closest_rgb, 'R-R-R')
        
        original_color_map[rgb_key] = {
            'type': 'color',
            'rgb': [r_int, g_int, b_int],
            'mapped_layer': mapped_layer,
            'mapped_rgb': list(closest_rgb)  # closest_rgb已经是Python原生int元组
        }
        
        mapped_color_set.add(mapped_layer)
        
        # 统计每个颜色层的像素数量（转换为Python原生int）
        pixel_count = int(counts[i])
        layer_pixel_count[mapped_layer] = layer_pixel_count.get(mapped_layer, 0) + pixel_count
    
    # 处理透明像素（转换为Python原生int）
    transparent_count = int(np.sum(~alpha_mask))
    if transparent_count > 0:
        key = 'transparent'
        original_color_map[key] = {
            'type': 'transparent',
            'rgb': None,
            'mapped_layer': None,
            'mapped_rgb': None
        }
        mapped_color_set.add('transparent')
        layer_pixel_count['transparent'] = transparent_count
    
    # 构建映射后的颜色列表（按百分比排序）
    # 需要为每个layer找到对应的RGB值
    layer_to_rgb = {}
    for rgb_tuple, layer_str in COLOR_LAYERS.items():
        if layer_str not in layer_to_rgb:
            # 对于同一个layer，优先使用更亮的RGB值（来自RYBW文件）
            layer_to_rgb[layer_str] = list(rgb_tuple)
        else:
            # 如果已经有映射，比较RGB值的总和（更亮的优先）
            current_sum = sum(layer_to_rgb[layer_str])
            new_sum = sum(rgb_tuple)
            if new_sum > current_sum:
                layer_to_rgb[layer_str] = list(rgb_tuple)
    
    mapped_colors = []
    total_pixels_with_transparent = total_pixels + layer_pixel_count.get('transparent', 0)
    
    for layer in mapped_color_set:
        if layer == 'transparent':
            mapped_colors.append({
                'layer': None,
                'rgb': None,
                'type': 'transparent',
                'count': layer_pixel_count.get('transparent', 0),
                'totalPixels': total_pixels_with_transparent
            })
        else:
            pixel_count = layer_pixel_count.get(layer, 0)
            rgb = layer_to_rgb.get(layer, [212, 19, 19])  # 默认红色
            mapped_colors.append({
                'layer': layer,
                'rgb': rgb,
                'type': 'color',
                'count': pixel_count,
                'totalPixels': total_pixels_with_transparent
            })
    
    # 按百分比降序排序（透明像素放在最后）
    mapped_colors.sort(key=lambda x: (
        1 if x['type'] == 'transparent' else 0,  # 透明像素排在后面
        -(x['count'] / x['totalPixels'] if x['totalPixels'] > 0 else 0)  # 按百分比降序
    ))
    
    return {
        'original_colors': list(original_color_map.values()),
        'mapped_colors': mapped_colors,
        'width': width,
        'height': height
    }

def main():
    """主函数"""
    if len(sys.argv) < 6:
        print(json.dumps({'error': '参数不足'}))
        sys.exit(1)
    
    input_image = sys.argv[1]
    output_image = sys.argv[2]
    output_json = sys.argv[3]
    original_dpi = float(sys.argv[4])
    target_width_mm = float(sys.argv[5])
    color_mode = sys.argv[6] if len(sys.argv) > 6 else 'RYBW'
    
    # 获取脚本所在目录
    script_dir = os.path.dirname(os.path.abspath(__file__))
    
    try:
        # 加载颜色层映射表
        load_color_layers(script_dir, color_mode)
        
        # 读取图片
        image = Image.open(input_image)
        if image.mode == 'RGBA':
            pass
        elif image.mode != 'RGB':
            image = image.convert('RGB')
        
        original_width, original_height = image.size
        
        # 计算缩放尺寸（与前端逻辑一致）
        width = original_width
        height = original_height
        
        # 第一步：如果DPI高于72，先降低到72 DPI
        if original_dpi > 72:
            dpi_scale = 72 / original_dpi
            width = int(width * dpi_scale)
            height = int(height * dpi_scale)
        
        # 第二步：根据用户输入的尺寸（最大边）计算目标尺寸
        if target_width_mm > 0:
            target_max_size_pixels = int(target_width_mm / PIXEL_SIZE_MM)
            # 计算当前图片的最大边
            current_max_size = max(width, height)
            # 按最大边缩放
            scale = target_max_size_pixels / current_max_size
            width = int(width * scale)
            height = int(height * scale)
        else:
            if width > MAX_SIZE or height > MAX_SIZE:
                scale = min(MAX_SIZE / width, MAX_SIZE / height)
                width = int(width * scale)
                height = int(height * scale)
        
        # 缩放图片（使用区域重采样）
        if width != original_width or height != original_height:
            image = scale_image_with_box_filter(image, width, height)
        
        # 移除孤立像素
        image = remove_isolated_pixels(image)
        
        # 分析颜色并生成映射
        analysis_result = analyze_colors_and_mapping(image)
        
        # 保存处理后的图片（使用优化压缩）
        # 对于处理后的图片，由于颜色已经量化，可以使用更激进的压缩
        # optimize=True 会尝试找到最优的压缩方式
        # compress_level=9 是最高压缩率（虽然慢一点，但文件会小很多）
        # 由于图片已经处理过且尺寸不大，压缩时间可以接受
        try:
            image.save(output_image, 'PNG', optimize=True, compress_level=9)
        except:
            # 如果compress_level不支持，使用optimize
            image.save(output_image, 'PNG', optimize=True)
        
        # 保存分析结果
        with open(output_json, 'w', encoding='utf-8') as f:
            json.dump(analysis_result, f, ensure_ascii=False, indent=2)
        
        print(json.dumps({
            'success': True,
            'width': width,
            'height': height,
            'original_width': original_width,
            'original_height': original_height
        }))
        
    except Exception as e:
        print(json.dumps({'error': str(e)}))
        sys.exit(1)

if __name__ == '__main__':
    main()
