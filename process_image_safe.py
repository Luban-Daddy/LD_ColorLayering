#!/usr/bin/env python3
"""
多色3D模型生成器 - 独立Python脚本
处理图片，以像素为单位生成3D模型
用于LAMP架构，通过命令行参数调用
"""
import os
import sys
import io
import zipfile
import xml.etree.ElementTree as ET
from PIL import Image
import numpy as np
from skimage import measure

# 常量
MAX_SIZE = 290  # 最大尺寸（像素），宽高都不超过
PIXEL_SIZE = 0.6  # 每个像素对应的立方体边长（毫米）
LAYER_HEIGHT = 0.1  # 每层高度（毫米）
NUM_LAYERS = 5  # 总层数（前3层根据颜色，后2层固定为W）

# 颜色层映射表
COLOR_LAYERS = {}
COLOR_NAMES = {'R': 0, 'Y': 1, 'B': 2, 'W': 3, 'K': 4}  # K有独立的索引4
COLOR_RGB = {
    0: (220, 20, 60),    # R - 红色
    1: (255, 215, 0),    # Y - 黄色
    2: (0, 90, 255),     # B - 蓝色
    3: (255, 255, 255),  # W - 白色
    4: (10, 10, 10)      # K - 黑色
}
# 底板颜色RGB映射
BASE_COLOR_RGB = {
    'white': (255, 255, 255),
    'black': (10, 10, 10),
    'blue': (0, 90, 255),
    'yellow': (255, 215, 0),
    'red': (220, 20, 60)
}

def create_layer_cube(z0):
    """创建单层立方体的顶点和面
    每层是0.5mm×0.5mm×0.1mm的立方体
    z0: 该层的底部Z坐标
    """
    z1 = z0 + LAYER_HEIGHT
    
    # 8个顶点（相对于像素左下角）
    vertices = [
        (0, 0, z0),                    # 0: 左下前
        (PIXEL_SIZE, 0, z0),           # 1: 右下前
        (PIXEL_SIZE, PIXEL_SIZE, z0), # 2: 右上前
        (0, PIXEL_SIZE, z0),           # 3: 左上前
        (0, 0, z1),                    # 4: 左下后
        (PIXEL_SIZE, 0, z1),           # 5: 右下后
        (PIXEL_SIZE, PIXEL_SIZE, z1),  # 6: 右上后
        (0, PIXEL_SIZE, z1)            # 7: 左上后
    ]
    
    # 12个三角形面（每个面2个三角形）
    faces = [
        # 底面（z=z0）
        (0, 2, 1), (0, 3, 2),
        # 顶面（z=z1）
        (4, 5, 6), (4, 6, 7),
        # 前面（y=0）
        (0, 1, 5), (0, 5, 4),
        # 后面（y=最大）
        (2, 3, 7), (2, 7, 6),
        # 左面（x=0）
        (0, 4, 7), (0, 7, 3),
        # 右面（x=最大）
        (1, 2, 6), (1, 6, 5)
    ]
    
    return vertices, faces

def load_color_layers(script_dir, color_mode='RYBW'):
    """加载颜色层映射表"""
    global COLOR_LAYERS
    COLOR_LAYERS = {}
    
    if color_mode == 'RYBW':
        # 加载 color-layers-1.txt
        color_file = os.path.join(script_dir, 'color-layers-1.txt')
        with open(color_file, 'r', encoding='utf-8') as f:
            lines = f.readlines()  # 没有标题行
            for line in lines:
                parts = line.strip().split('\t')
                if len(parts) >= 2:
                    rgb_str = parts[0]
                    layer_str = parts[1]
                    r, g, b = map(int, rgb_str.split(','))
                    COLOR_LAYERS[(r, g, b)] = layer_str
    elif color_mode == 'RYBK':
        # 加载 color-layers-2.txt
        color_file = os.path.join(script_dir, 'color-layers-2.txt')
        with open(color_file, 'r', encoding='utf-8') as f:
            lines = f.readlines()  # 没有标题行
            for line in lines:
                parts = line.strip().split('\t')
                if len(parts) >= 2:
                    rgb_str = parts[0]
                    layer_str = parts[1]
                    r, g, b = map(int, rgb_str.split(','))
                    COLOR_LAYERS[(r, g, b)] = layer_str
    elif color_mode == 'RYBWK':
        # 同时加载两个文件并合并
        color_file1 = os.path.join(script_dir, 'color-layers-1.txt')
        color_file2 = os.path.join(script_dir, 'color-layers-2.txt')
        
        # 先加载第一个文件
        with open(color_file1, 'r', encoding='utf-8') as f:
            lines = f.readlines()  # 没有标题行
            for line in lines:
                parts = line.strip().split('\t')
                if len(parts) >= 2:
                    rgb_str = parts[0]
                    layer_str = parts[1]
                    r, g, b = map(int, rgb_str.split(','))
                    COLOR_LAYERS[(r, g, b)] = layer_str
        
        # 再加载第二个文件（如果有相同的RGB，会被覆盖）
        with open(color_file2, 'r', encoding='utf-8') as f:
            lines = f.readlines()  # 没有标题行
            for line in lines:
                parts = line.strip().split('\t')
                if len(parts) >= 2:
                    rgb_str = parts[0]
                    layer_str = parts[1]
                    r, g, b = map(int, rgb_str.split(','))
                    COLOR_LAYERS[(r, g, b)] = layer_str

def find_closest_color(rgb):
    """找到最接近的RGB颜色"""
    r, g, b = rgb
    
    # 检查是否比所有已有数据都更深色（RGB值都更小）
    # 找到所有颜色中的最小RGB值
    min_r = min(cr for (cr, _, _) in COLOR_LAYERS.keys())
    min_g = min(cg for (_, cg, _) in COLOR_LAYERS.keys())
    min_b = min(cb for (_, _, cb) in COLOR_LAYERS.keys())
    
    # 如果识别到的颜色比所有已有数据都更深色，使用105,125,143 (B-R-B)
    if r < min_r and g < min_g and b < min_b:
        return 'B-R-B'  # RGB(105,125,143)对应的颜色层
    
    # 否则找到最接近的颜色
    min_dist = float('inf')
    closest = None
    
    for (cr, cg, cb), layer_str in COLOR_LAYERS.items():
        dist = ((r - cr) ** 2 + (g - cg) ** 2 + (b - cb) ** 2) ** 0.5
        if dist < min_dist:
            min_dist = dist
            closest = (cr, cg, cb)
    
    return COLOR_LAYERS[closest] if closest else 'R-R-R'

def resize_image(image):
    """等比例缩放图片，宽高都不超过290像素
    如果宽高都小于等于290像素，则保持原尺寸
    """
    width, height = image.size
    
    # 如果宽高都小于等于290像素，保持原尺寸
    if width <= MAX_SIZE and height <= MAX_SIZE:
        return image
    
    # 如果宽或高大于290像素，按比例缩小
    scale = min(MAX_SIZE / width, MAX_SIZE / height)
    new_width = int(width * scale)
    new_height = int(height * scale)
    
    return image.resize((new_width, new_height), Image.Resampling.LANCZOS)

def generate_cube_layers(layer_str):
    """根据颜色层字符串生成5层颜色列表
    例如：'R-R-B' -> ['R', 'R', 'B', 'W', 'W']
    """
    layers = layer_str.split('-')
    # 前3层使用颜色层组合
    result = layers[:3]
    # 后2层固定为W
    result.extend(['W', 'W'])
    return result

def generate_3mf_from_pixels(image, color_mapping=None, base_thickness=0.2, generate_mode='single', base_color='white', color_mode='RYBW'):
    """从像素生成3MF文件
    color_mapping: 自定义颜色映射字典，格式：{rgb_tuple: layer_str} 或 {rgb_tuple: None}表示透明
    base_thickness: 底板厚度（毫米），默认0.2mm
    generate_mode: 生成模式，'single'单面或'double'双面，默认'single'
    base_color: 底板颜色，'white'/'black'/'blue'/'yellow'/'red'，默认'white'
    color_mode: 颜色模式，'RYBW'/'RYBK'/'RYBWK'，默认'RYBW'
    """
    img_array = np.array(image)
    height, width = img_array.shape[:2]
    
    # 检查是否有alpha通道
    has_alpha = img_array.shape[2] == 4
    if has_alpha:
        # 提取alpha通道和RGB通道
        alpha_channel = img_array[:, :, 3]
        img_array = img_array[:, :, :3]
    else:
        alpha_channel = None
    
    # 创建XML结构
    NS = {'': 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
    for p, u in NS.items():
        ET.register_namespace(p, u)
    
    model = ET.Element('model', unit='millimeter')
    resources = ET.SubElement(model, 'resources')
    
    # 根据颜色模式创建对应数量的颜色object容器
    obj_data = {}
    if color_mode == 'RYBWK':
        # 5色模式：R, Y, B, W, K
        color_names_list = ['R', 'Y', 'B', 'W', 'K']
        num_colors = 5
    else:
        # 4色模式：R, Y, B, W 或 R, Y, B, K
        if color_mode == 'RYBK':
            color_names_list = ['R', 'Y', 'B', 'K']
        else:  # RYBW
            color_names_list = ['R', 'Y', 'B', 'W']
        num_colors = 4
    
    for ci in range(num_colors):
        obj = ET.SubElement(resources, 'object', id=str(ci+1), type='model')
        mesh = ET.SubElement(obj, 'mesh')
        ET.SubElement(obj, 'name').text = f'Color_{color_names_list[ci]}'
        obj_data[ci] = (obj, ET.SubElement(mesh, 'vertices'), ET.SubElement(mesh, 'triangles'))
    
    # 遍历每个像素
    for y in range(height):
        for x in range(width):
            # 获取像素RGB值
            r, g, b = img_array[y, x]
            rgb = (int(r), int(g), int(b))
            
            # 检查透明度或自定义映射
            skip_pixel = False
            layer_str = None
            
            # 优先使用自定义颜色映射
            if color_mapping:
                # 首先检查alpha通道（如果有）
                is_transparent_by_alpha = has_alpha and alpha_channel[y, x] < 128
                
                # 检查颜色映射中的transparent键（优先检查，因为前端可能已将透明转换为白色）
                if 'transparent' in color_mapping:
                    # 如果alpha通道显示透明，或者颜色映射中有transparent键，都检查
                    if is_transparent_by_alpha:
                        mapped = color_mapping['transparent']
                        if mapped is None:  # 透明区域映射为透明
                            skip_pixel = True
                        else:
                            layer_str = mapped
                    else:
                        # 即使没有alpha通道，如果颜色映射中有transparent键，也要检查
                        # 但这里我们只处理有alpha通道的情况，没有alpha通道的透明像素应该已经在颜色映射中
                        if rgb in color_mapping:
                            mapped = color_mapping[rgb]
                            if mapped is None:  # 映射为透明
                                skip_pixel = True
                            else:
                                layer_str = mapped
                        else:
                            # 如果不在颜色映射中，使用默认逻辑
                            layer_str = find_closest_color(rgb)
                elif rgb in color_mapping:
                    # 检查RGB是否在颜色映射中
                    mapped = color_mapping[rgb]
                    if mapped is None:  # 映射为透明
                        skip_pixel = True
                    else:
                        layer_str = mapped
                elif is_transparent_by_alpha:
                    # 有alpha通道且透明，但颜色映射中没有transparent键，跳过
                    skip_pixel = True
                else:
                    # 如果不在颜色映射中，使用默认逻辑
                    layer_str = find_closest_color(rgb)
            else:
                # 使用默认逻辑：检查透明度
                if has_alpha and alpha_channel[y, x] < 128:
                    skip_pixel = True
                else:
                    # 找到最接近的颜色层
                    layer_str = find_closest_color(rgb)
            
            if skip_pixel:
                continue
            
            if layer_str is None:
                layer_str = find_closest_color(rgb)
            
            layers = generate_cube_layers(layer_str)  # 生成5层颜色列表（前3层+后2层W）
            
            # 计算像素在3D空间中的位置（以左下角为原点）
            pixel_x = x * PIXEL_SIZE
            pixel_y = (height - 1 - y) * PIXEL_SIZE  # Y轴翻转，因为图片坐标系和3D坐标系不同
            
            # 只为前3层生成独立的立方体几何（底部3层）
            for layer_idx, layer_color in enumerate(layers[:3]):  # 只处理前3层
                z0 = layer_idx * LAYER_HEIGHT
                color_idx = COLOR_NAMES[layer_color]
                
                obj, vertices_elem, triangles_elem = obj_data[color_idx]
                v_local = len(vertices_elem)
                
                # 创建这一层的立方体顶点和面
                layer_vertices, layer_faces = create_layer_cube(z0)
                
                # 添加顶点到XML（加上像素位置偏移）
                for vx, vy, vz in layer_vertices:
                    r_color, g_color, b_color = COLOR_RGB[color_idx]
                    ET.SubElement(vertices_elem, 'vertex',
                                x=f'{pixel_x + vx:.3f}',
                                y=f'{pixel_y + vy:.3f}',
                                z=f'{vz:.3f}',
                                r=str(r_color), g=str(g_color), b=str(b_color))
                
                # 添加三角形面
                for face in layer_faces:
                    ET.SubElement(triangles_elem, 'triangle',
                                v1=str(v_local + face[0]),
                                v2=str(v_local + face[1]),
                                v3=str(v_local + face[2]))
            
            # 双面模式：在底板上方再生成3层反转颜色的方块
            if generate_mode == 'double':
                # 计算底板顶部Z坐标
                base_z_top = 3 * LAYER_HEIGHT + base_thickness
                
                # 反转颜色顺序：R-B-Y -> Y-B-R
                reversed_layers = list(reversed(layers[:3]))
                
                # 生成顶部3层（颜色顺序反转）
                for layer_idx, layer_color in enumerate(reversed_layers):
                    z0 = base_z_top + layer_idx * LAYER_HEIGHT
                    color_idx = COLOR_NAMES[layer_color]
                    
                    obj, vertices_elem, triangles_elem = obj_data[color_idx]
                    v_local = len(vertices_elem)
                    
                    # 创建这一层的立方体顶点和面
                    layer_vertices, layer_faces = create_layer_cube(z0)
                    
                    # 添加顶点到XML（加上像素位置偏移）
                    for vx, vy, vz in layer_vertices:
                        r_color, g_color, b_color = COLOR_RGB[color_idx]
                        ET.SubElement(vertices_elem, 'vertex',
                                    x=f'{pixel_x + vx:.3f}',
                                    y=f'{pixel_y + vy:.3f}',
                                    z=f'{vz:.3f}',
                                    r=str(r_color), g=str(g_color), b=str(b_color))
                    
                    # 添加三角形面
                    for face in layer_faces:
                        ET.SubElement(triangles_elem, 'triangle',
                                    v1=str(v_local + face[0]),
                                    v2=str(v_local + face[1]),
                                    v3=str(v_local + face[2]))
    
    # 生成底板（后两层）：提取轮廓并拉伸
    # 创建二值图像：所有非透明像素为1（前景），透明像素为0（背景）
    binary_image = np.zeros((height, width), dtype=np.uint8)  # 初始化为0（背景）
    for y in range(height):
        for x in range(width):
            # 检查透明度
            is_transparent = False
            if has_alpha and alpha_channel[y, x] < 128:
                is_transparent = True
            else:
                # 检查自定义映射
                r, g, b = img_array[y, x]
                rgb = (int(r), int(g), int(b))
                
                if color_mapping:
                    if rgb in color_mapping:
                        mapped = color_mapping[rgb]
                        if mapped is None:  # 映射为透明
                            is_transparent = True
                    elif 'transparent' in color_mapping and has_alpha and alpha_channel[y, x] < 128:
                        mapped = color_mapping['transparent']
                        if mapped is None:  # 透明区域映射为透明
                            is_transparent = True
            
            if not is_transparent:
                binary_image[y, x] = 1  # 非透明像素为1（前景）
    
    # 检查是否全图都是非透明像素（全图矩形的情况）
    non_transparent_count = np.sum(binary_image == 1)
    total_pixels = height * width
    is_full_image = (non_transparent_count == total_pixels)
    
    # 底板起始Z坐标（前3层的高度）
    base_z_start = 3 * LAYER_HEIGHT
    base_z_end = base_z_start + base_thickness
    
    # 为底板生成拉伸的3D几何（根据base_color参数和颜色模式）
    # 根据base_color和color_mode选择正确的object索引
    if base_color == 'black':
        if color_mode == 'RYBWK':
            base_color_idx = COLOR_NAMES['K']  # 5色模式使用K的索引
        elif color_mode == 'RYBK':
            base_color_idx = COLOR_NAMES['K']  # 4色模式使用K的索引
        else:
            # RYBW模式不支持黑色底板，使用白色
            base_color_idx = COLOR_NAMES['W']
    elif base_color == 'white':
        base_color_idx = COLOR_NAMES['W']  # 使用白色object的索引
    elif base_color == 'blue':
        base_color_idx = COLOR_NAMES['B']  # 使用蓝色object的索引
    elif base_color == 'yellow':
        base_color_idx = COLOR_NAMES['Y']  # 使用黄色object的索引
    elif base_color == 'red':
        base_color_idx = COLOR_NAMES['R']  # 使用红色object的索引
    else:
        base_color_idx = COLOR_NAMES['W']  # 默认使用白色
    
    obj, vertices_elem, triangles_elem = obj_data[base_color_idx]
    # 获取底板颜色的RGB值
    base_rgb = BASE_COLOR_RGB.get(base_color, BASE_COLOR_RGB['white'])
    
    if is_full_image:
        # 全图矩形：直接生成矩形底板，不需要轮廓提取
        # 矩形的四个角点（以左下角为原点）
        corners = [
            (0, 0),  # 左下
            (width * PIXEL_SIZE, 0),  # 右下
            (width * PIXEL_SIZE, height * PIXEL_SIZE),  # 右上
            (0, height * PIXEL_SIZE)  # 左上
        ]
        
        v_start = len(vertices_elem)
        r_color, g_color, b_color = base_rgb
        
        # 底部4个顶点
        for x_3d, y_3d in corners:
            ET.SubElement(vertices_elem, 'vertex',
                        x=f'{x_3d:.3f}',
                        y=f'{y_3d:.3f}',
                        z=f'{base_z_start:.3f}',
                        r=str(r_color), g=str(g_color), b=str(b_color))
        
        # 顶部4个顶点
        for x_3d, y_3d in corners:
            ET.SubElement(vertices_elem, 'vertex',
                        x=f'{x_3d:.3f}',
                        y=f'{y_3d:.3f}',
                        z=f'{base_z_end:.3f}',
                        r=str(r_color), g=str(g_color), b=str(b_color))
        
        # 生成底面三角形（矩形，分成2个三角形）
        ET.SubElement(triangles_elem, 'triangle',
                    v1=str(v_start),
                    v2=str(v_start + 2),
                    v3=str(v_start + 1))
        ET.SubElement(triangles_elem, 'triangle',
                    v1=str(v_start),
                    v2=str(v_start + 3),
                    v3=str(v_start + 2))
        
        # 生成顶面三角形（矩形，分成2个三角形，注意顶点顺序）
        ET.SubElement(triangles_elem, 'triangle',
                    v1=str(v_start + 4),
                    v2=str(v_start + 5),
                    v3=str(v_start + 6))
        ET.SubElement(triangles_elem, 'triangle',
                    v1=str(v_start + 4),
                    v2=str(v_start + 6),
                    v3=str(v_start + 7))
        
        # 生成侧面三角形（4个侧面，每个侧面2个三角形）
        # 前面（y=0）
        ET.SubElement(triangles_elem, 'triangle',
                    v1=str(v_start),
                    v2=str(v_start + 4),
                    v3=str(v_start + 1))
        ET.SubElement(triangles_elem, 'triangle',
                    v1=str(v_start + 1),
                    v2=str(v_start + 4),
                    v3=str(v_start + 5))
        # 右面（x=最大）
        ET.SubElement(triangles_elem, 'triangle',
                    v1=str(v_start + 1),
                    v2=str(v_start + 5),
                    v3=str(v_start + 2))
        ET.SubElement(triangles_elem, 'triangle',
                    v1=str(v_start + 2),
                    v2=str(v_start + 5),
                    v3=str(v_start + 6))
        # 后面（y=最大）
        ET.SubElement(triangles_elem, 'triangle',
                    v1=str(v_start + 2),
                    v2=str(v_start + 6),
                    v3=str(v_start + 3))
        ET.SubElement(triangles_elem, 'triangle',
                    v1=str(v_start + 3),
                    v2=str(v_start + 6),
                    v3=str(v_start + 7))
        # 左面（x=0）
        ET.SubElement(triangles_elem, 'triangle',
                    v1=str(v_start + 3),
                    v2=str(v_start + 7),
                    v3=str(v_start))
        ET.SubElement(triangles_elem, 'triangle',
                    v1=str(v_start),
                    v2=str(v_start + 7),
                    v3=str(v_start + 4))
    else:
        # 有透明区域：提取轮廓并拉伸
        # 提取轮廓（find_contours需要浮点图像，阈值0.5）
        contours = measure.find_contours(binary_image.astype(float), 0.5)
        
        for contour in contours:
            if len(contour) < 3:  # 至少需要3个点才能形成面
                continue
            
            # 将轮廓点转换为3D坐标（Y轴需要翻转）
            # find_contours返回的point格式是(row, column)，即(y, x)
            # 需要修正位置偏移：向右偏移0.3mm，向上偏移0.3mm
            OFFSET_X = 0.3  # 向右偏移（X轴正方向）
            OFFSET_Y = 0.3  # 向上偏移（Y轴正方向）
            contour_3d = []
            for point in contour:
                img_y, img_x = point
                # 转换为3D坐标（以左下角为原点）
                x_3d = img_x * PIXEL_SIZE + OFFSET_X  # 向右偏移0.3mm
                y_3d = (height - 1 - img_y) * PIXEL_SIZE + OFFSET_Y  # Y轴翻转并向上偏移0.3mm
                contour_3d.append((x_3d, y_3d))
            
            # 确保轮廓闭合（如果首尾不重合，添加首点）
            if len(contour_3d) > 0:
                first_point = contour_3d[0]
                last_point = contour_3d[-1]
                if abs(first_point[0] - last_point[0]) > 0.001 or abs(first_point[1] - last_point[1]) > 0.001:
                    contour_3d.append(first_point)
            
            num_points = len(contour_3d)
            if num_points < 3:  # 至少需要3个点才能形成面
                continue
            
            # 生成拉伸的几何体（从base_z_start到base_z_start + base_thickness）
            base_z_end = base_z_start + base_thickness
            
            # 添加轮廓顶点（底部和顶部）
            v_start = len(vertices_elem)
            r_color, g_color, b_color = base_rgb
            
            # 底部顶点
            for x_3d, y_3d in contour_3d:
                ET.SubElement(vertices_elem, 'vertex',
                            x=f'{x_3d:.3f}',
                            y=f'{y_3d:.3f}',
                            z=f'{base_z_start:.3f}',
                            r=str(r_color), g=str(g_color), b=str(b_color))
            
            # 顶部顶点
            for x_3d, y_3d in contour_3d:
                ET.SubElement(vertices_elem, 'vertex',
                            x=f'{x_3d:.3f}',
                            y=f'{y_3d:.3f}',
                            z=f'{base_z_end:.3f}',
                            r=str(r_color), g=str(g_color), b=str(b_color))
            
            # 生成底面三角形（扇形三角剖分，以第一个点为顶点）
            for i in range(1, num_points - 1):
                ET.SubElement(triangles_elem, 'triangle',
                            v1=str(v_start),
                            v2=str(v_start + i + 1),
                            v3=str(v_start + i))
            
            # 生成顶面三角形（扇形三角剖分，注意顶点顺序要反向以保持法线方向）
            for i in range(1, num_points - 1):
                ET.SubElement(triangles_elem, 'triangle',
                            v1=str(v_start + num_points),
                            v2=str(v_start + num_points + i),
                            v3=str(v_start + num_points + i + 1))
            
            # 生成侧面三角形（连接底部和顶部轮廓）
            for i in range(num_points - 1):  # 注意：轮廓已经闭合，所以是num_points-1
                next_i = i + 1
                # 第一个三角形（注意顶点顺序）
                ET.SubElement(triangles_elem, 'triangle',
                            v1=str(v_start + i),
                            v2=str(v_start + num_points + i),
                            v3=str(v_start + next_i))
                # 第二个三角形
                ET.SubElement(triangles_elem, 'triangle',
                            v1=str(v_start + next_i),
                            v2=str(v_start + num_points + i),
                            v3=str(v_start + num_points + next_i))
    
    # 剔除空object并重新编号
    non_empty = {ci: data for ci, data in obj_data.items() if len(data[1])}
    for new_id, (ci, (obj, _, _)) in enumerate(non_empty.items(), start=1):
        obj.set('id', str(new_id))
    
    # 创建build部分
    build = ET.SubElement(model, 'build')
    for new_id in range(1, len(non_empty) + 1):
        ET.SubElement(build, 'item', objectid=str(new_id))
    
    # 打包为ZIP
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml',
                   '<?xml version="1.0" encoding="UTF-8"?>'
                   '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
                   '</Types>')
        z.writestr('_rels/.rels',
                   '<?xml version="1.0" encoding="UTF-8"?>'
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel" Target="/3D/3dmodel.model"/>'
                   '</Relationships>')
        z.writestr('3D/3dmodel.model',
                   '<?xml version="1.0" encoding="UTF-8"?>' +
                   ET.tostring(model, encoding='unicode'))
    
    return out.getvalue()

def main():
    """主函数"""
    if len(sys.argv) < 4 or len(sys.argv) > 11:
        print("用法: python process_image.py <输入图片路径> <临时3MF路径> <最终3MF路径> [颜色映射JSON文件] [底板厚度] [生成模式] [目标宽度mm] [底板颜色] [颜色模式]", file=sys.stderr)
        print(f"实际参数数量: {len(sys.argv)}", file=sys.stderr)
        print(f"参数列表: {sys.argv}", file=sys.stderr)
        sys.exit(1)
    
    input_image = sys.argv[1]
    output_3mf_temp = sys.argv[2]  # 临时文件路径
    output_3mf_final = sys.argv[3]  # 最终文件路径
    
    # 判断第4个参数是颜色映射文件还是底板厚度
    # 如果第4个参数是JSON文件路径（包含.json），则认为是颜色映射文件
    color_mapping_file = None
    base_thickness = 0.2  # 默认值
    generate_mode = 'single'  # 默认单面
    target_width_mm = 0  # 默认值，0表示使用原有逻辑（前端已处理，这里仅接收）
    base_color = 'white'  # 默认白色
    color_mode = 'RYBW'  # 默认RYBW模式
    
    if len(sys.argv) >= 5:
        arg4 = sys.argv[4]
        # 检查是否是JSON文件路径
        if arg4.endswith('.json') or os.path.exists(arg4):
            color_mapping_file = arg4
            # 如果有颜色映射文件，底板厚度在第5个参数
            if len(sys.argv) >= 6:
                base_thickness = float(sys.argv[5])
            # 生成模式在第6个参数（如果有颜色映射文件）
            if len(sys.argv) >= 7:
                generate_mode = sys.argv[6]
            # 目标宽度在第7个参数（如果有颜色映射文件）
            if len(sys.argv) >= 8:
                target_width_mm = float(sys.argv[7])
            # 底板颜色在第8个参数（如果有颜色映射文件）
            if len(sys.argv) >= 9:
                base_color = sys.argv[8]
            # 颜色模式在第9个参数（如果有颜色映射文件）
            if len(sys.argv) >= 10:
                color_mode = sys.argv[9]
        else:
            # 第4个参数是底板厚度
            base_thickness = float(arg4)
            # 生成模式在第5个参数（如果没有颜色映射文件）
            if len(sys.argv) >= 6:
                generate_mode = sys.argv[5]
            # 目标宽度在第6个参数（如果没有颜色映射文件）
            if len(sys.argv) >= 7:
                target_width_mm = float(sys.argv[6])
            # 底板颜色在第7个参数（如果没有颜色映射文件）
            if len(sys.argv) >= 8:
                base_color = sys.argv[7]
            # 颜色模式在第8个参数（如果没有颜色映射文件）
            if len(sys.argv) >= 9:
                color_mode = sys.argv[8]
    
    # 获取脚本所在目录
    script_dir = os.path.dirname(os.path.abspath(__file__))
    
    try:
        # 加载颜色层映射表（根据颜色模式）
        load_color_layers(script_dir, color_mode)
        
        # 加载自定义颜色映射（如果提供）
        color_mapping = None
        if color_mapping_file and os.path.exists(color_mapping_file):
            import json
            with open(color_mapping_file, 'r', encoding='utf-8') as f:
                mapping_data = json.load(f)
                
                # 检查是否是新格式（像素映射），如果是，给出错误提示
                if 'pixel_mapping' in mapping_data:
                    raise ValueError(f"错误: 映射文件包含'pixel_mapping'（新格式），但当前模式（{generate_mode}）需要使用RGB映射格式（旧格式）。请确保使用正确的生成模式。")
                
                # 转换格式：将字符串键转换为元组
                color_mapping = {}
                for key, value in mapping_data.items():
                    if key == 'transparent':
                        color_mapping['transparent'] = value
                    elif key in ['pixel_mapping', 'width', 'height']:
                        # 跳过新格式的键
                        continue
                    else:
                        try:
                            # 解析RGB字符串 "r,g,b" 为元组
                            r, g, b = map(int, key.split(','))
                            color_mapping[(r, g, b)] = value
                        except (ValueError, AttributeError) as e:
                            # 如果无法解析，跳过这个键（可能是新格式的其他键）
                            print(f"警告: 跳过无法解析的映射键: {key}", file=sys.stderr)
                            continue
        
        # 读取图片（保留RGBA格式以处理透明像素）
        image = Image.open(input_image)
        
        # 如果是RGBA格式，保持RGBA；否则转换为RGB
        if image.mode == 'RGBA':
            # 保持RGBA格式，以便后续处理透明像素
            pass
        elif image.mode != 'RGB':
            # 其他格式（如P、L等）转换为RGB
            image = image.convert('RGB')
        
        # 图片已经在前端处理过（缩放和镜像），这里直接使用
        # 从像素生成3MF文件
        mf3_data = generate_3mf_from_pixels(image, color_mapping, base_thickness, generate_mode, base_color, color_mode)
        
        # 先写入临时文件
        with open(output_3mf_temp, 'wb') as f:
            f.write(mf3_data)
        
        # 生成完成后，移动到最终位置
        import shutil
        shutil.move(output_3mf_temp, output_3mf_final)
        
        # 清理输入文件和映射文件
        if os.path.exists(input_image):
            try:
                os.remove(input_image)
            except:
                pass
        
        if color_mapping_file and os.path.exists(color_mapping_file):
            try:
                os.remove(color_mapping_file)
            except:
                pass
        
        print(f"成功: 已生成 {output_3mf_final}")
        
    except Exception as e:
        print(f"错误: {str(e)}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == '__main__':
    main()
