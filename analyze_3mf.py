#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
分析3MF文件，提取object数量和颜色信息
支持命令行调用和JSON输出
"""
import zipfile
import xml.etree.ElementTree as ET
import json
import sys
import io
import os
import base64

# 设置输出编码
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

def analyze_3mf(filename, output_json=False):
    """分析3MF文件"""
    result = {
        'success': False,
        'error': None,
        'objects': [],
        'total_objects': 0,
        'total_vertices': 0,
        'total_triangles': 0,
        'colors': [],
        'thumbnail': None  # base64编码的缩略图
    }
    
    try:
        with zipfile.ZipFile(filename, 'r') as z:
            namespaces = {
                '3mf': 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02',
                'p': 'http://schemas.microsoft.com/3dmanufacturing/production/2015/06'
            }
            
            # 1. 读取颜色配置
            try:
                config_content = z.read('Metadata/project_settings.config')
                config_data = json.loads(config_content.decode('utf-8'))
                filament_colours = config_data.get('filament_colour', [])
                filament_settings_id = config_data.get('filament_settings_id', [])
            except Exception as e:
                filament_colours = []
                filament_settings_id = []
                if not output_json:
                    print(f"警告: 无法读取颜色配置: {e}", file=sys.stderr)
            
            # 2. 读取主模型文件
            try:
                model_content = z.read('3D/3dmodel.model')
                root = ET.fromstring(model_content)
                objects = root.findall('.//3mf:object', namespaces)
            except Exception as e:
                objects = []
                if not output_json:
                    print(f"警告: 无法读取主模型文件: {e}", file=sys.stderr)
            
            # 3. 提取缩略图
            thumbnail_paths = [
                'Auxiliaries/.thumbnails/thumbnail_3mf.png',
                'Metadata/plate_1.png',
                'Thumbnails/thumbnail.png'
            ]
            for thumb_path in thumbnail_paths:
                try:
                    if thumb_path in [f.filename for f in z.filelist]:
                        thumbnail_data = z.read(thumb_path)
                        # 转换为base64
                        result['thumbnail'] = base64.b64encode(thumbnail_data).decode('utf-8')
                        break
                except Exception:
                    continue
            
            # 4. 读取外部object文件
            object_files = [info for info in z.filelist if info.filename.startswith('3D/Objects/') and info.filename.endswith('.model')]
            
            if object_files:
                obj_content = z.read(object_files[0].filename)
                obj_root = ET.fromstring(obj_content)
                
                resources = obj_root.find('.//resources')
                if resources is None:
                    resources = obj_root.find('.//3mf:resources', namespaces)
                
                if resources is not None:
                    sub_objects = resources.findall('.//object') or resources.findall('.//3mf:object', namespaces)
                    
                    total_vertices = 0
                    total_triangles = 0
                    
                    for i, sub_obj in enumerate(sub_objects):
                        obj_id = sub_obj.get('id', 'unknown')
                        obj_type = sub_obj.get('type', 'unknown')
                        
                        # 获取mesh信息
                        mesh = sub_obj.find('.//mesh')
                        if mesh is None:
                            mesh = sub_obj.find('.//3mf:mesh', namespaces)
                        
                        vertex_count = 0
                        triangle_count = 0
                        
                        if mesh is not None:
                            vertices = mesh.findall('.//vertex')
                            if not vertices:
                                vertices = mesh.findall('.//3mf:vertex', namespaces)
                            vertex_count = len(vertices)
                            total_vertices += vertex_count
                            
                            triangles = mesh.findall('.//triangle')
                            if not triangles:
                                triangles = mesh.findall('.//3mf:triangle', namespaces)
                            triangle_count = len(triangles)
                            total_triangles += triangle_count
                        
                        # 获取颜色信息
                        color_hex = None
                        color_rgb = None
                        color_rgb_key = None
                        filament_id = None
                        
                        if i < len(filament_colours):
                            color_hex = filament_colours[i]
                            hex_color = color_hex.lstrip('#')
                            r = int(hex_color[0:2], 16)
                            g = int(hex_color[2:4], 16)
                            b = int(hex_color[4:6], 16)
                            color_rgb = [r, g, b]
                            color_rgb_key = f"{r},{g},{b}"
                            
                            if i < len(filament_settings_id):
                                filament_id = filament_settings_id[i]
                        
                        obj_info = {
                            'index': i + 1,
                            'object_id': obj_id,
                            'type': obj_type,
                            'hex_color': color_hex,
                            'rgb': color_rgb,
                            'rgb_key': color_rgb_key,
                            'filament_settings_id': filament_id,
                            'vertex_count': vertex_count,
                            'triangle_count': triangle_count
                        }
                        
                        result['objects'].append(obj_info)
                        result['total_vertices'] += vertex_count
                        result['total_triangles'] += triangle_count
                    
                    result['total_objects'] = len(result['objects'])
                    result['colors'] = filament_colours
                    result['success'] = True
                    
    except Exception as e:
        result['error'] = str(e)
        if not output_json:
            print(f"错误: {e}", file=sys.stderr)
            import traceback
            traceback.print_exc()
    
    return result

def main():
    """主函数"""
    if len(sys.argv) < 2:
        print("用法: python analyze_3mf.py <3mf文件路径> [--json]")
        sys.exit(1)
    
    filename = sys.argv[1]
    output_json = '--json' in sys.argv
    
    if not os.path.exists(filename):
        if output_json:
            print(json.dumps({'success': False, 'error': f'文件不存在: {filename}'}))
        else:
            print(f"错误: 文件不存在: {filename}", file=sys.stderr)
        sys.exit(1)
    
    result = analyze_3mf(filename, output_json=output_json)
    
    if output_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("=" * 80)
        print(f"3MF文件分析结果: {filename}")
        print("=" * 80)
        print(f"\n总Object数量: {result['total_objects']}")
        print(f"总顶点数: {result['total_vertices']:,}")
        print(f"总三角形数: {result['total_triangles']:,}")
        print(f"\n各Object详细信息:")
        print("-" * 80)
        print(f"{'索引':<6} {'Object ID':<12} {'HEX颜色':<10} {'RGB值':<20} {'顶点数':<10} {'三角形数':<10}")
        print("-" * 80)
        for obj in result['objects']:
            rgb_str = f"({obj['rgb'][0]},{obj['rgb'][1]},{obj['rgb'][2]})" if obj['rgb'] else "N/A"
            hex_color = obj['hex_color'] or "N/A"
            print(f"{obj['index']:<6} {obj['object_id']:<12} {hex_color:<10} {rgb_str:<20} {obj['vertex_count']:<10} {obj['triangle_count']:<10}")

if __name__ == '__main__':
    main()
