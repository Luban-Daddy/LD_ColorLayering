#!/usr/bin/env python3
"""
多色3D模型生成器 - 立面模式（Vertical Mode）
处理图片，以像素为单位生成3D模型（立面模式：每个像素生成6条长方形，组合成正方形后拉伸5mm）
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
import json
from datetime import datetime

# 常量
MAX_SIZE = 290  # 最大尺寸（像素），宽高都不超过
PIXEL_SIZE = 0.6  # 每个像素对应的正方形边长（毫米）
STRIP_WIDTH = 0.1  # 每条长方形的宽度（毫米）
STRIP_LENGTH = 0.6  # 每条长方形的长度（毫米）
VERTICAL_HEIGHT = 5.0  # 拉伸高度（毫米）
NUM_STRIPS = 6  # 每个像素的条数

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

def create_strip(x0, y0, z0):
    """创建一条水平长方形的顶点和面
    每条条是0.1mm高×0.6mm宽×5mm高的长方体
    x0, y0: 长方形左下角的X、Y坐标（相对于像素左下角）
    z0: 长方形的底部Z坐标
    """
    z1 = z0 + VERTICAL_HEIGHT
    
    # 水平条：沿X轴方向，0.1mm高，0.6mm宽
    vertices = [
        (x0, y0, z0),                              # 0: 左下前
        (x0 + STRIP_LENGTH, y0, z0),               # 1: 右下前
        (x0 + STRIP_LENGTH, y0 + STRIP_WIDTH, z0), # 2: 右上前
        (x0, y0 + STRIP_WIDTH, z0),                # 3: 左上前
        (x0, y0, z1),                              # 4: 左下后
        (x0 + STRIP_LENGTH, y0, z1),               # 5: 右下后
        (x0 + STRIP_LENGTH, y0 + STRIP_WIDTH, z1), # 6: 右上后
        (x0, y0 + STRIP_WIDTH, z1)                 # 7: 左上后
    ]
    
    # 12个三角形面（每个面2个三角形）
    faces = [
        # 底面（z=z0）
        (0, 2, 1), (0, 3, 2),
        # 顶面（z=z1）
        (4, 5, 6), (4, 6, 7),
        # 前面（y=y0）
        (0, 1, 5), (0, 5, 4),
        # 后面（y=y0+STRIP_WIDTH）
        (2, 3, 7), (2, 7, 6),
        # 左面（x=x0）
        (0, 4, 7), (0, 7, 3),
        # 右面（x=x0+STRIP_LENGTH）
        (1, 2, 6), (1, 6, 5)
    ]
    
    return vertices, faces

def load_color_layers(script_dir, color_mode='RYBW-vertical'):
    """加载颜色层映射表"""
    global COLOR_LAYERS
    COLOR_LAYERS = {}
    
    if color_mode == 'RYBW-vertical':
        # 加载 color-layers-vertical.txt
        color_file = os.path.join(script_dir, 'color-layers-vertical.txt')
        with open(color_file, 'r', encoding='utf-8') as f:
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
    
    # 找到最接近的颜色
    min_dist = float('inf')
    closest = None
    
    for (cr, cg, cb), layer_str in COLOR_LAYERS.items():
        dist = ((r - cr) ** 2 + (g - cg) ** 2 + (b - cb) ** 2) ** 0.5
        if dist < min_dist:
            min_dist = dist
            closest = (cr, cg, cb)
    
    return COLOR_LAYERS[closest] if closest else 'R-R-R'

def generate_strip_colors(layer_str):
    """根据颜色层字符串生成6条的颜色列表
    例如：'R-Y-B' -> ['R', 'Y', 'B', 'R', 'Y', 'B']
    """
    # 支持多种分隔符
    if '-' in layer_str:
        layers = layer_str.split('-')
    elif ' ' in layer_str:
        layers = layer_str.split()
    elif ',' in layer_str:
        layers = layer_str.split(',')
    else:
        # 如果没有分隔符，按字符分割（如 'RYB' -> ['R', 'Y', 'B']）
        layers = list(layer_str)
    
    # 清理并转换为大写
    layers = [l.strip().upper() for l in layers]
    
    # 取前3个颜色，重复2次组成6条
    colors = layers[:3]
    result = colors * 2  # 重复2次
    
    print(f"generate_strip_colors: '{layer_str}' -> {result}", file=sys.stderr)
    return result

def generate_3mf_from_pixels(image, color_mapping=None, base_thickness=0.2, generate_mode='vertical', base_color='white', color_mode='RYBW-vertical', pixel_color_mapping=None, mapping_width=None, mapping_height=None):
    """从像素生成3MF文件（立面模式）
    color_mapping: 自定义颜色映射字典，格式：{rgb_tuple: layer_str} 或 {rgb_tuple: None}表示透明
    base_thickness: 底板厚度（毫米），默认0.2mm（立面模式不使用，但保留参数兼容性）
    generate_mode: 生成模式，'vertical'立面，默认'vertical'
    base_color: 底板颜色，'white'/'black'/'blue'/'yellow'/'red'，默认'white'
    color_mode: 颜色模式，'RYBW-vertical'，默认'RYBW-vertical'
    """
    print(f"generate_3mf_from_pixels: 开始处理", file=sys.stderr)
    print(f"  pixel_color_mapping: {'已提供' if pixel_color_mapping is not None else '未提供'}", file=sys.stderr)
    print(f"  color_mapping: {'已提供' if color_mapping is not None else '未提供'}", file=sys.stderr)
    
    img_array = np.array(image)
    height, width = img_array.shape[:2]
    print(f"  图片数组尺寸: {width} x {height}", file=sys.stderr)
    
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
    
    # 添加Bambu Studio命名空间
    ET.register_namespace('BambuStudio', 'http://schemas.bambulab.com/package/2021')
    ET.register_namespace('p', 'http://schemas.microsoft.com/3dmanufacturing/production/2015/06')
    
    model = ET.Element('model', unit='millimeter')
    model.set('xml:lang', 'en-US')
    model.set('xmlns:BambuStudio', 'http://schemas.bambulab.com/package/2021')
    model.set('xmlns:p', 'http://schemas.microsoft.com/3dmanufacturing/production/2015/06')
    model.set('requiredextensions', 'p')
    
    # 添加metadata
    metadata_app = ET.SubElement(model, 'metadata', {'name': 'Application'})
    metadata_app.text = 'BambuStudio-02.04.00.70'
    metadata_version = ET.SubElement(model, 'metadata', {'name': 'BambuStudio:3mfVersion'})
    metadata_version.text = '1'
    metadata_date = ET.SubElement(model, 'metadata', {'name': 'CreationDate'})
    metadata_date.text = datetime.now().strftime('%Y-%m-%d')
    
    resources = ET.SubElement(model, 'resources')
    
    # 创建4个颜色object容器（R, Y, B, W）
    color_names_list = ['R', 'Y', 'B', 'W']
    num_colors = 4
    obj_data = {}
    for ci in range(num_colors):
        obj = ET.SubElement(resources, 'object', id=str(ci+1), type='model')
        mesh = ET.SubElement(obj, 'mesh')
        ET.SubElement(obj, 'name').text = f'Color_{color_names_list[ci]}'
        obj_data[ci] = (obj, ET.SubElement(mesh, 'vertices'), ET.SubElement(mesh, 'triangles'))
    
    # 遍历每个像素
    processed_pixels = 0
    skipped_pixels = 0
    
    for y in range(height):
        for x in range(width):
            # 优先使用像素索引映射（新方式，更准确）
            layer_str = None
            if pixel_color_mapping is not None:
                # 使用像素索引映射
                pixel_index = y * width + x
                if pixel_index < len(pixel_color_mapping):
                    layer_str = pixel_color_mapping[pixel_index]
                    # 在vertical模式下，null/None表示透明像素，应该处理为W-W-W
                    if layer_str is None:
                        layer_str = 'W-W-W'
                else:
                    # 索引超出范围，使用默认处理（W-W-W）而不是跳过
                    skipped_pixels += 1
                    if skipped_pixels <= 10:  # 只打印前10个警告
                        print(f"警告: 像素索引 {pixel_index} 超出映射范围 ({len(pixel_color_mapping)})，使用默认W-W-W", file=sys.stderr)
                    layer_str = 'W-W-W'  # 使用默认值而不是跳过
            else:
                # 回退到RGB映射方式（旧方式，向后兼容）
                # 获取像素RGB值
                r, g, b = img_array[y, x]
                rgb = (int(r), int(g), int(b))
                
                # 检查透明度或自定义映射
                # 注意：透明像素会被处理为白色像素
                is_transparent_by_alpha = has_alpha and alpha_channel[y, x] < 128
                
                # 如果提供了color_mapping，严格使用映射关系，不再进行颜色匹配
                if color_mapping:
                    # 处理透明像素
                    if is_transparent_by_alpha and 'transparent' in color_mapping:
                        mapped = color_mapping['transparent']
                        if mapped is None:
                            # 映射为透明，但处理为白色
                            layer_str = 'W-W-W'
                        else:
                            layer_str = mapped
                    # 处理普通RGB像素
                    elif rgb in color_mapping:
                        mapped = color_mapping[rgb]
                        if mapped is None:
                            # 映射为透明，但处理为白色
                            layer_str = 'W-W-W'
                        else:
                            layer_str = mapped
                    # 如果RGB不在映射中，且不是透明像素，跳过此像素（不生成几何体）
                    else:
                        # 不在映射中的像素，跳过
                        if x < 3 and y < 3:
                            print(f"像素 ({x}, {y}) RGB={rgb} 不在color_mapping中，跳过", file=sys.stderr)
                        continue  # 跳过此像素，不生成任何几何体
                else:
                    # 如果没有提供color_mapping，使用默认的颜色匹配逻辑
                    if is_transparent_by_alpha:
                        # 透明像素处理为白色
                        layer_str = 'W-W-W'
                    else:
                        layer_str = find_closest_color(rgb)
                
                # 确保layer_str不为None
                if layer_str is None:
                    if color_mapping:
                        # 如果有映射但找不到，跳过
                        continue
                    else:
                        # 如果没有映射，使用默认匹配
                        layer_str = find_closest_color(rgb)
            
            # 调试信息（只打印前几个像素，且只在有pixel_color_mapping时打印）
            if x < 3 and y < 3 and pixel_color_mapping is not None:
                print(f"像素 ({x}, {y}) -> layer_str='{layer_str}'", file=sys.stderr)
            
            # 确保layer_str不为空
            if not layer_str or layer_str.strip() == '':
                print(f"警告: 像素 ({x}, {y}) layer_str为空，跳过", file=sys.stderr)
                skipped_pixels += 1
                continue
            
            # 生成6条的颜色列表
            strip_colors = generate_strip_colors(layer_str)
            
            # 确保生成了颜色列表
            if not strip_colors or len(strip_colors) == 0:
                print(f"警告: 像素 ({x}, {y}) 无法生成颜色列表，layer_str='{layer_str}'", file=sys.stderr)
                skipped_pixels += 1
                continue
            
            processed_pixels += 1
            
            # 计算像素在3D空间中的位置（以左下角为原点）
            pixel_x = x * PIXEL_SIZE
            pixel_y = (height - 1 - y) * PIXEL_SIZE  # Y轴翻转
            
            # 生成6条平行的水平长方形条
            # 每条条：0.1mm高 × 0.6mm宽 × 5mm高
            # 6条条排列在一起组成0.6mm × 0.6mm的正方形
            # 每条条的y坐标：0, 0.1, 0.2, 0.3, 0.4, 0.5
            for strip_idx in range(6):
                # 计算当前条的位置（相对于像素左下角）
                strip_y0 = strip_idx * STRIP_WIDTH  # 每条条的高度是0.1mm
                
                color_name = strip_colors[strip_idx]
                
                # 检查颜色是否有效
                if color_name not in COLOR_NAMES:
                    print(f"警告: 像素 ({x}, {y}) 的条 {strip_idx} 颜色 '{color_name}' 不在支持的颜色列表中，跳过", file=sys.stderr)
                    continue
                
                color_idx = COLOR_NAMES[color_name]
                
                obj, vertices_elem, triangles_elem = obj_data[color_idx]
                v_local = len(vertices_elem)
                
                # 创建条（相对于像素左下角，x=0, y=strip_y0, z=0）
                strip_vertices, strip_faces = create_strip(0, strip_y0, 0)
                
                # 添加顶点到XML（加上像素位置偏移）
                for vx, vy, vz in strip_vertices:
                    r_color, g_color, b_color = COLOR_RGB[color_idx]
                    ET.SubElement(vertices_elem, 'vertex',
                                x=f'{pixel_x + vx:.3f}',
                                y=f'{pixel_y + vy:.3f}',
                                z=f'{vz:.3f}',
                                r=str(r_color), g=str(g_color), b=str(b_color))
                
                # 添加三角形面
                for face in strip_faces:
                    ET.SubElement(triangles_elem, 'triangle',
                                v1=str(v_local + face[0]),
                                v2=str(v_local + face[1]),
                                v3=str(v_local + face[2]))
    
    # 打印处理统计
    total_pixels = height * width
    print(f"像素处理统计: 总像素={total_pixels}, 已处理={processed_pixels}, 跳过={skipped_pixels}", file=sys.stderr)
    
    if processed_pixels == 0:
        print("=" * 60, file=sys.stderr)
        print("错误: 没有处理任何像素！", file=sys.stderr)
        print("=" * 60, file=sys.stderr)
        print(f"可能的原因:", file=sys.stderr)
        if pixel_color_mapping is not None:
            print(f"  1. 像素映射长度 ({len(pixel_color_mapping)}) 与图片尺寸 ({width}x{height}={total_pixels}) 不匹配", file=sys.stderr)
            # 检查映射数组中的值
            non_null_count = sum(1 for v in pixel_color_mapping if v is not None and v != '')
            print(f"  2. 映射数组中有 {non_null_count} 个非空值，{len(pixel_color_mapping) - non_null_count} 个空值", file=sys.stderr)
        else:
            print(f"  1. 没有提供像素映射 (pixel_color_mapping=None)", file=sys.stderr)
            if color_mapping is None:
                print(f"  2. 也没有提供RGB映射 (color_mapping=None)", file=sys.stderr)
            else:
                print(f"  2. RGB映射中有 {len(color_mapping)} 个映射", file=sys.stderr)
        print("=" * 60, file=sys.stderr)
        # 如果处理了0个像素，这是一个严重错误，应该抛出异常
        raise Exception(f"没有处理任何像素！总像素={total_pixels}, 已处理={processed_pixels}, 跳过={skipped_pixels}")
    
    # 剔除空object并重新编号
    non_empty = {ci: data for ci, data in obj_data.items() if len(data[1])}
    
    # 只在调试模式下输出详细信息
    if len(non_empty) > 0:
        print(f"生成了 {len(non_empty)} 个有效的object", file=sys.stderr)
    
    for new_id, (ci, (obj, _, _)) in enumerate(non_empty.items(), start=1):
        obj.set('id', str(new_id))
    
    # 创建外部对象文件（包含所有mesh对象）
    external_model = ET.Element('model', unit='millimeter')
    external_model.set('xml:lang', 'en-US')
    external_model.set('xmlns', 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02')
    external_model.set('xmlns:p', 'http://schemas.microsoft.com/3dmanufacturing/production/2015/06')
    external_model.set('requiredextensions', 'p')
    external_resources = ET.SubElement(external_model, 'resources')
    
    # 收集所有要移动的对象ID
    objects_to_move = []
    for new_id, (ci, (obj, _, _)) in enumerate(non_empty.items(), start=1):
        objects_to_move.append((new_id, obj))
    
    # 从主文件的resources中移除所有mesh对象
    objects_to_remove = []
    for child in list(resources):
        if child.tag.endswith('object'):
            obj_id = child.get('id')
            # 检查是否是mesh对象（不是组合对象）
            if obj_id and obj_id in [str(nid) for nid, _ in objects_to_move]:
                objects_to_remove.append(child)
    
    for obj in objects_to_remove:
        resources.remove(obj)
    
    # 将所有mesh对象添加到外部文件，并移除顶点颜色属性
    for new_id, obj in objects_to_move:
        # 移除所有顶点中的颜色属性（r, g, b）
        for vertex in obj.iter():
            if vertex.tag.endswith('vertex'):
                if 'r' in vertex.attrib:
                    del vertex.attrib['r']
                if 'g' in vertex.attrib:
                    del vertex.attrib['g']
                if 'b' in vertex.attrib:
                    del vertex.attrib['b']
        external_resources.append(obj)
    
    # 创建组合object（在主文件中，使用components引用外部对象）
    main_object_id = str(len(non_empty) + 1)
    main_object = ET.SubElement(resources, 'object', {'id': main_object_id, 'type': 'model'})
    components_elem = ET.SubElement(main_object, 'components')
    for new_id in range(1, len(non_empty) + 1):
        # 使用p:path属性引用外部对象文件
        component = ET.SubElement(components_elem, 'component', {'objectid': str(new_id)})
        component.set('{http://schemas.microsoft.com/3dmanufacturing/production/2015/06}path', '/3D/Objects/object_1.model')
    
    # 创建build部分
    build = ET.SubElement(model, 'build')
    item = ET.SubElement(build, 'item', {'objectid': main_object_id})
    
    # 打包为ZIP
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        # Content_Types
        z.writestr('[Content_Types].xml',
                   '<?xml version="1.0" encoding="UTF-8"?>'
                   '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
                   '<Default Extension="config" ContentType="application/vnd.ms-package.3dmanufacturing.config+xml"/>'
                   '</Types>')
        # _rels/.rels
        z.writestr('_rels/.rels',
                   '<?xml version="1.0" encoding="UTF-8"?>'
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel" Target="/3D/3dmodel.model"/>'
                   '</Relationships>')
        # 3D/3dmodel.model（主文件，只包含组合对象）
        # 确保根元素有完整的命名空间（与ok0205一致）
        # 清除所有命名空间相关的属性，重新设置
        for key in list(model.attrib.keys()):
            if 'xmlns' in key:
                model.attrib.pop(key)
        # 使用完整命名空间标签
        model.tag = '{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}model'
        model.set('xmlns', 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02')
        model.set('xmlns:BambuStudio', 'http://schemas.bambulab.com/package/2021')
        model.set('xmlns:p', 'http://schemas.microsoft.com/3dmanufacturing/production/2015/06')
        
        # 使用minidom来格式化XML，避免重复属性
        import xml.dom.minidom as minidom
        model_str = ET.tostring(model, encoding='utf-8')
        try:
            dom = minidom.parseString(model_str)
            formatted_xml = dom.toprettyxml(indent=' ', encoding='utf-8').decode('utf-8')
            # 移除XML声明
            if '<?xml' in formatted_xml:
                formatted_xml = formatted_xml.split('?>', 1)[1].lstrip()
            # 检查并移除重复的命名空间声明
            import re
            if formatted_xml.count('xmlns=') > 1:
                formatted_xml = re.sub(r'xmlns="[^"]*"\s*', '', formatted_xml, count=1)
            if formatted_xml.count('xmlns:p=') > 1:
                formatted_xml = re.sub(r'xmlns:p="[^"]*"\s*', '', formatted_xml, count=1)
            model_str = formatted_xml
        except:
            model_str = ET.tostring(model, encoding='unicode')
            # 手动移除重复的命名空间
            import re
            if model_str.count('xmlns=') > 1:
                model_str = re.sub(r'xmlns="[^"]*"\s*', '', model_str, count=1)
            if model_str.count('xmlns:p=') > 1:
                model_str = re.sub(r'xmlns:p="[^"]*"\s*', '', model_str, count=1)
        
        z.writestr('3D/3dmodel.model',
                   '<?xml version="1.0" encoding="UTF-8"?>\n' + model_str)
        
        # 3D/Objects/object_1.model（外部对象文件，包含所有mesh对象）
        external_model_str = ET.tostring(external_model, encoding='utf-8')
        try:
            dom = minidom.parseString(external_model_str)
            formatted_xml = dom.toprettyxml(indent=' ', encoding='utf-8').decode('utf-8')
            # 移除XML声明
            if '<?xml' in formatted_xml:
                formatted_xml = formatted_xml.split('?>', 1)[1].lstrip()
            # 移除命名空间前缀，使用默认命名空间
            formatted_xml = formatted_xml.replace('ns0:', '')
            formatted_xml = formatted_xml.replace('xmlns:ns0=', 'xmlns=')
            external_model_str = formatted_xml
        except:
            external_model_str = ET.tostring(external_model, encoding='unicode')
            external_model_str = external_model_str.replace('ns0:', '')
            external_model_str = external_model_str.replace('xmlns:ns0=', 'xmlns=')
        
        z.writestr('3D/Objects/object_1.model',
                   '<?xml version="1.0" encoding="UTF-8"?>\n' + external_model_str)
        
        # 3D/_rels/3dmodel.model.rels（关系文件，建立主文件到外部对象的引用）
        rels_xml = '''<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Target="/3D/Objects/object_1.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>'''
        z.writestr('3D/_rels/3dmodel.model.rels', rels_xml)
        
        # Metadata目录
        # 1. model_settings.config
        model_settings = ET.Element('config')
        object_elem = ET.SubElement(model_settings, 'object', {'id': main_object_id})
        
        # 根据color_mode设置extruder映射（RYBW-vertical模式使用1234）
        if color_mode == 'RYBW-vertical':
            extruder_map = {'R': 1, 'Y': 2, 'B': 3, 'W': 4}
        else:
            extruder_map = {'R': 1, 'Y': 2, 'B': 3, 'W': 4}  # 默认
        
        for new_id, (ci, (obj, _, _)) in enumerate(non_empty.items(), start=1):
            color_name = color_names_list[ci]
            part = ET.SubElement(object_elem, 'part', {'id': str(new_id), 'subtype': 'normal_part'})
            ET.SubElement(part, 'metadata', {'key': 'name', 'value': f'Object_{new_id}'})
            ET.SubElement(part, 'metadata', {'key': 'extruder', 'value': str(extruder_map.get(color_name, new_id))})
            ET.SubElement(part, 'metadata', {'key': 'source_object_id', 'value': str(new_id-1)})
            ET.SubElement(part, 'metadata', {'key': 'source_volume_id', 'value': '0'})
        
        plate = ET.SubElement(model_settings, 'plate')
        ET.SubElement(plate, 'metadata', {'key': 'plater_id', 'value': '1'})
        ET.SubElement(plate, 'metadata', {'key': 'filament_map_mode', 'value': 'Auto For Flush'})
        filament_maps = ' '.join([str(extruder_map.get(color_names_list[ci], i+1)) for i, (ci, _) in enumerate(non_empty.items())])
        ET.SubElement(plate, 'metadata', {'key': 'filament_maps', 'value': filament_maps})
        
        model_instance = ET.SubElement(plate, 'model_instance')
        ET.SubElement(model_instance, 'metadata', {'key': 'object_id', 'value': main_object_id})
        ET.SubElement(model_instance, 'metadata', {'key': 'instance_id', 'value': '0'})
        
        model_settings_str = ET.tostring(model_settings, encoding='unicode')
        z.writestr('Metadata/model_settings.config',
                   '<?xml version="1.0" encoding="UTF-8"?>\n' + model_settings_str)
        
        # 2. project_settings.config
        # 固定5种颜色：R, Y, B, W, K（无论实际使用多少种）
        filament_colours = ['#FF0000', '#F4EE2A', '#0A2989', '#FFFFFF', '#000000']  # R, Y, B, W, K
        filament_settings_ids = ['Generic PLA @BBL P2S'] * 5
        filament_colour_type = ['1'] * 5
        
        project_settings = {
            "from": "project",  # 必需：表示这是项目级别的设置
            "name": "project_settings",  # 必需：设置名称
            "printer_model": "Bambu Lab P2S",
            "curr_bed_type": "Cool Plate",
            "nozzle_diameter": ["0.4"],
            "print_settings_id": "0.20mm Standard @BBL P2S",
            "printer_settings_id": "Bambu Lab P2S 0.4 nozzle",
            "print_compatible_printers": ["Bambu Lab P2S 0.4 nozzle"],
            "default_print_profile": "0.20mm Standard @BBL P2S",  # 必需：默认打印配置文件
            "layer_height": "0.1",
            "initial_layer_print_height": "0.1",
            "line_width": "0.3",
            "initial_layer_line_width": "0.3",
            "sparse_infill_density": "100%",
            "sparse_infill_pattern": "zig-zag",
            "enable_prime_tower": "0",
            "different_settings_to_system": [
                "enable_prime_tower;initial_layer_line_width;initial_layer_print_height;layer_height;line_width;sparse_infill_density;sparse_infill_pattern",
                "", "", "", "", "", ""
            ],  # 必需：列出与系统默认值不同的设置
            "filament_colour": filament_colours,
            "filament_colour_type": filament_colour_type,
            "filament_settings_id": filament_settings_ids,
            "filament_type": ["PLA"] * 5,  # 必需：耗材类型
            "filament_vendor": ["Generic"] * 5,  # 必需：耗材供应商
            "filament_density": ["1.24"] * 5,  # 必需：耗材密度
            "filament_diameter": ["1.75"] * 5,  # 必需：耗材直径
            "filament_ids": ["GFL99"] * 5,  # 必需：耗材ID
            "filament_map": ["1"] * 5,  # 必需：耗材映射
            "default_filament_profile": ["Generic PLA @BBL P2S"],
            "version": "02.04.00.70"
        }
        
        z.writestr('Metadata/project_settings.config',
                   json.dumps(project_settings, indent=4, ensure_ascii=False))
        
        # 3. filament_sequence.json（不添加layer_config_ranges.xml，因为vertical模式不需要层高修改器）
        filament_sequence = {"plate_1": {"sequence": []}}
        z.writestr('Metadata/filament_sequence.json',
                   json.dumps(filament_sequence, indent=2, ensure_ascii=False))
    
    return out.getvalue()

def main():
    """主函数"""
    if len(sys.argv) < 4 or len(sys.argv) > 11:
        print("用法: python process_vertical.py <输入图片路径> <临时3MF路径> <最终3MF路径> [颜色映射JSON文件] [底板厚度] [生成模式] [目标宽度mm] [底板颜色] [颜色模式]", file=sys.stderr)
        print(f"实际参数数量: {len(sys.argv)}", file=sys.stderr)
        print(f"参数列表: {sys.argv}", file=sys.stderr)
        sys.exit(1)
    
    input_image = sys.argv[1]
    output_3mf_temp = sys.argv[2]
    output_3mf_final = sys.argv[3]
    
    print(f"process_vertical.py: 接收到的参数:", file=sys.stderr)
    print(f"  参数数量: {len(sys.argv)}", file=sys.stderr)
    for i, arg in enumerate(sys.argv):
        if i < 5:  # 只打印前5个参数，避免输出过长
            print(f"  argv[{i}] = {arg}", file=sys.stderr)
    
    color_mapping_file = None
    base_thickness = 0.2  # 默认值（立面模式不使用）
    generate_mode = 'vertical'  # 默认立面
    target_width_mm = 0  # 默认值
    base_color = 'white'  # 默认白色
    color_mode = 'RYBW-vertical'  # 默认RYBW-vertical模式
    
    if len(sys.argv) >= 5:
        arg4 = sys.argv[4]
        print(f"检查第4个参数 (arg4): '{arg4}'", file=sys.stderr)
        if arg4.endswith('.json') or os.path.exists(arg4):
            color_mapping_file = arg4
            print(f"  识别为映射文件: {color_mapping_file}", file=sys.stderr)
            if len(sys.argv) >= 6:
                base_thickness = float(sys.argv[5])
            if len(sys.argv) >= 7:
                generate_mode = sys.argv[6]
            if len(sys.argv) >= 8:
                target_width_mm = float(sys.argv[7])
            if len(sys.argv) >= 9:
                base_color = sys.argv[8]
            if len(sys.argv) >= 10:
                color_mode = sys.argv[9]
        else:
            print(f"  不是映射文件，作为base_thickness处理", file=sys.stderr)
            base_thickness = float(arg4)
            if len(sys.argv) >= 6:
                generate_mode = sys.argv[5]
            if len(sys.argv) >= 7:
                target_width_mm = float(sys.argv[6])
            if len(sys.argv) >= 8:
                base_color = sys.argv[7]
            if len(sys.argv) >= 9:
                color_mode = sys.argv[8]
    
    script_dir = os.path.dirname(os.path.abspath(__file__))
    
    try:
        # 加载颜色层映射表
        load_color_layers(script_dir, color_mode)
        
        # 加载自定义颜色映射（如果提供）
        pixel_color_mapping = None
        mapping_image_width = None
        mapping_image_height = None
        color_mapping = None  # 兼容旧版本
        
        if color_mapping_file and os.path.exists(color_mapping_file):
            print(f"找到映射文件: {color_mapping_file}", file=sys.stderr)
            import json
            try:
                with open(color_mapping_file, 'r', encoding='utf-8') as f:
                    mapping_data = json.load(f)
                    print(f"映射文件内容键: {list(mapping_data.keys())[:10]}", file=sys.stderr)  # 显示前10个键
            except Exception as e:
                print(f"读取映射文件失败: {e}", file=sys.stderr)
                import traceback
                traceback.print_exc()
                mapping_data = {}
        else:
            if color_mapping_file:
                print(f"警告: 映射文件不存在: {color_mapping_file}", file=sys.stderr)
            else:
                print(f"没有提供映射文件路径 (color_mapping_file=None)", file=sys.stderr)
            mapping_data = {}
        
        if mapping_data:
            # 检查是新格式（像素映射）还是旧格式（RGB映射）
            if 'pixel_mapping' in mapping_data:
                # 新格式：像素索引映射
                pixel_color_mapping = mapping_data['pixel_mapping']
                mapping_image_width = mapping_data.get('width')
                mapping_image_height = mapping_data.get('height')
                print(f"加载像素颜色映射: 共 {len(pixel_color_mapping)} 个像素", file=sys.stderr)
                # 简化统计，只快速检查是否有null值（不遍历所有像素以提高性能）
                # 只在调试时统计前1000个像素的null数量作为示例
                sample_size = min(1000, len(pixel_color_mapping))
                null_sample = sum(1 for i in range(sample_size) if pixel_color_mapping[i] is None)
                if null_sample > 0:
                    print(f"  前{sample_size}个像素中有 {null_sample} 个null值（将处理为W-W-W）", file=sys.stderr)
            else:
                # 旧格式：RGB映射（向后兼容）
                color_mapping = {}
                for key, value in mapping_data.items():
                    if key == 'transparent':
                        color_mapping['transparent'] = value
                    else:
                        r, g, b = map(int, key.split(','))
                        color_mapping[(r, g, b)] = value
                
                print(f"加载RGB颜色映射（旧格式）: 共 {len(color_mapping)} 个映射", file=sys.stderr)
                transparent_count = 1 if 'transparent' in color_mapping else 0
                rgb_count = len(color_mapping) - transparent_count
                print(f"  - RGB映射: {rgb_count} 个", file=sys.stderr)
                print(f"  - 透明映射: {transparent_count} 个", file=sys.stderr)
        
        # 读取图片
        print(f"正在读取图片: {input_image}", file=sys.stderr)
        image = Image.open(input_image)
        if image.mode == 'RGBA':
            pass
        elif image.mode != 'RGB':
            image = image.convert('RGB')
        
        img_width, img_height = image.size
        print(f"图片尺寸: {img_width} x {img_height} (共 {img_width * img_height} 个像素)", file=sys.stderr)
        
        # 检查映射尺寸是否匹配
        if pixel_color_mapping is not None:
            expected_pixels = img_width * img_height
            actual_pixels = len(pixel_color_mapping)
            print(f"映射尺寸: {actual_pixels} 个像素 (期望: {expected_pixels})", file=sys.stderr)
            if actual_pixels != expected_pixels:
                print(f"警告: 映射尺寸不匹配！图片有 {expected_pixels} 个像素，但映射只有 {actual_pixels} 个", file=sys.stderr)
        
        # 从像素生成3MF文件
        print(f"开始生成3MF文件...", file=sys.stderr)
        mf3_data = generate_3mf_from_pixels(image, color_mapping, base_thickness, generate_mode, base_color, color_mode, pixel_color_mapping, mapping_image_width, mapping_image_height)
        print(f"3MF文件生成完成，大小: {len(mf3_data)} 字节", file=sys.stderr)
        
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
