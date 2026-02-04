# Multi-Color 3D Model Generator

This is an H5 web application that converts images into multi-color 3D models (3MF format), suitable for 3D printing software such as Bambu Studio. Designed for LAMP architecture (Linux + Apache + MySQL + PHP) server deployment.

## Features

- 📤 **Image Upload**: Support drag-and-drop or click to upload images (JPG, PNG formats)
- 🎨 **Color Analysis**: Automatically identifies colors in images and matches them to the closest color layer combinations
- 📏 **Size Control**: Support custom target size (0 means no limit, maximum 306mm)
- 🏗️ **3D Model Generation**: Generates 3D models based on color block contours
- 🎯 **Color Mapping**: Supports multiple color modes (RYBW, RYBK, RYBWK, RYBW-vertical)
- 📦 **Layer Stacking**: Each color block generates multiple layers, 0.1mm per layer
- 🔗 **Color Merging**: Parts with the same color are automatically merged into corresponding objects (R, Y, B, W, K)
- 🔄 **Color Replacement**: Supports manual color mapping replacement with real-time preview
- 📊 **3MF Analysis**: The `makerlab.html` page can analyze existing 3MF files and extract object and color information

## Server Requirements

- **Web Server**: Apache (with PHP support)
- **PHP**: Version 7.0 or higher
- **Python**: Version 3.8 or higher
- **Python Libraries**: See `requirements.txt`

## Installation and Deployment

### 1. Upload Files to Server

Upload all files to the web server's document root directory (e.g., `/var/www/html/` or `public_html/`)

### 2. Install Python Dependencies

Install Python dependencies on the server:

```bash
pip3 install -r requirements.txt
```

Or use a virtual environment:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 3. Set File Permissions

```bash
chmod +x process_image.py
chmod +x process_image_preprocessing.py
chmod +x process_vertical.py
chmod +x analyze_3mf.py
chmod 755 process.php
chmod 755 process_image_preprocessing.php
chmod 755 analyze_3mf.php
chmod 755 check_file.php
chmod 777 temp/  # If temp directory exists, write permission is required
```

### 4. Configure Apache

Ensure the following Apache modules are enabled:
- `mod_rewrite` (optional, for .htaccess)
- PHP module

### 5. Test Python Scripts

Test if Python scripts can run normally:

```bash
python3 process_image_preprocessing.py <test_image_path>
python3 process_image.py <test_image_path> <output_3mf_path>
```

### 6. Access Web Pages

Open in browser:
- Main page: `http://your-domain.com/index.html`
- 3MF Analysis page: `http://your-domain.com/makerlab.html`

## Usage

### Main Page (index.html)

1. **Upload Image**: Click or drag image to the upload area
2. **Set Parameters**:
   - Select color mode (RYBW, RYBK, RYBWK, RYBW-vertical)
   - Set target size (mm, 0 means no limit)
   - Select base thickness and color
   - Select generation mode (single-sided, double-sided, vertical)
3. **Process Image**: Click "Process" button and wait for image analysis and color matching
4. **Adjust Colors**: Click "Replace" button in the color mapping list to manually adjust color mapping
5. **Generate 3MF**: Click "Generate 3MF File" button and wait for processing to complete
6. **Download File**: After processing is complete, click "Download 3MF File" button

### 3MF Analysis Page (makerlab.html)

1. **Select File**: Click the file selection area to choose the 3MF file to analyze
2. **Upload and Analyze**: Click "Upload & Analyze" button
3. **View Results**: View the analysis results table, including object IDs, color information, etc.
4. **Match Colors**: Select color mode and click "Match Colors" button to perform color matching
5. **Replace Colors**: Click "Replace" button in the table to adjust color mapping
6. **Save Results**: Click "Save Matching Results" button to save the table as an image

## Technical Details

### Color Layer Mapping

The system finds the closest color combination based on RGB values in color layer mapping files (`color-layers-1.txt`, `color-layers-2.txt`, `color-layers-3.txt`, etc.). Each color combination consists of 3 letters (R, Y, B, W, K), representing the 3 layers from bottom to top.

For example:
- RGB `222,21,21` → `R-R-Y` (bottom R, middle R, top Y)
- RGB `229,191,72` → `Y-Y-R` (bottom Y, middle Y, top R)

### 3D Model Generation

- Each color block's contour is extracted and extruded into 3D geometry
- Each layer is 0.1mm high, generating different numbers of layers based on color mode
- All parts with the same color are merged into one object
- Finally generates corresponding number of objects: R (red), Y (yellow), B (blue), W (white), K (black)

### File Format

The generated 3MF files comply with the 3D Manufacturing Format standard and can be opened and used normally in software such as Bambu Studio and PrusaSlicer.

## File Structure

```
multicolor/
├── index.html                      # Main frontend page
├── makerlab.html                   # 3MF analysis page
├── process.php                     # 3MF generation backend API
├── process_image_preprocessing.php # Image preprocessing backend API
├── analyze_3mf.php                # 3MF analysis backend API
├── check_file.php                 # File check API
├── process_image.py               # 3MF generation Python script
├── process_image_preprocessing.py # Image preprocessing Python script
├── process_vertical.py            # Vertical mode processing script
├── analyze_3mf.py                 # 3MF analysis Python script
├── color-layers.js                # Frontend color layer mapping table
├── color-layers-1.txt             # RYBW mode color mapping table
├── color-layers-2.txt             # RYBK mode color mapping table
├── color-layers-3.txt             # RYBWK mode color mapping table
├── color-layers-vertical.txt       # RYBW-vertical mode color mapping table
├── exif.js                        # EXIF data reading library
├── html2canvas.min.js             # HTML to image library
├── requirements.txt                # Python dependencies list
└── README.md                      # Documentation
```

## Dependencies

- **Pillow**: Image processing
- **NumPy**: Numerical computation
- **scikit-image**: Image processing and contour extraction

## File Descriptions

### Frontend Files

- `index.html` - Main frontend page, image upload, processing, 3MF generation
- `makerlab.html` - 3MF file analysis page, supports color matching and result export
- `color-layers.js` - Frontend color layer mapping table loading and lookup
- `exif.js` - EXIF data reading, used to get image DPI
- `html2canvas.min.js` - HTML to image conversion, used to export analysis results

### Backend Files

- `process.php` - 3MF generation backend API, calls `process_image.py` or `process_vertical.py`
- `process_image_preprocessing.php` - Image preprocessing backend API, calls `process_image_preprocessing.py`
- `analyze_3mf.php` - 3MF analysis backend API, calls `analyze_3mf.py`
- `check_file.php` - File check API, used to check if 3MF file generation is complete

### Python Scripts

- `process_image_preprocessing.py` - Image preprocessing script, implements image scaling, isolated pixel removal, color analysis
- `process_image.py` - 3MF generation script, handles single-sided and double-sided modes
- `process_vertical.py` - Vertical mode 3MF generation script
- `analyze_3mf.py` - 3MF file analysis script, extracts object, color, thumbnail and other information

### Configuration Files

- `color-layers-1.txt` - RYBW mode color layer mapping table
- `color-layers-2.txt` - RYBK mode color layer mapping table
- `color-layers-3.txt` - RYBWK mode color layer mapping table
- `color-layers-vertical.txt` - RYBW-vertical mode color layer mapping table
- `requirements.txt` - Python dependencies list

## Troubleshooting

### Python Scripts Cannot Execute

1. Check Python path: Modify `$python_cmd` variable in PHP files
2. Check file permissions: Ensure Python scripts have execution permissions
3. Check Python libraries: Ensure all dependencies are installed
4. Check PHP error logs and Python script output

### File Upload Fails

1. Check PHP configuration: `upload_max_filesize` and `post_max_size`
2. Check temporary directory permissions: Ensure `temp/` directory exists and is writable
3. Check PHP error logs

### 3MF File Generation Fails

1. Check image format: Ensure uploaded files are valid image files (JPG, PNG)
2. Check color recognition: Ensure images have sufficient color contrast
3. Check Python script output: Error output is included in PHP files
4. Check target size settings: Ensure size is within reasonable range

### Color Matching Inaccurate

1. Check color mode selection: Ensure correct color mode is selected
2. Manually adjust color mapping: Use "Replace" function to manually adjust colors
3. Check image quality: Ensure images are clear with obvious color contrast

## Notes

- Image processing may take some time, please be patient
- It is recommended to use images with obvious color contrast for better results
- Generated 3MF files can be directly imported into Bambu Studio for printing
- In Bambu Studio, you need to set the correct color correspondence (object1-red, object2-yellow, object3-blue, object4-white, object5-black)
- It is recommended to use smooth printing plate and apply glue to improve print quality
- This project is only a test project and does not guarantee the effect and printing quality of generated models

---

# 多色3D模型生成器

这是一个H5网页应用，可以将图片转换为多色3D模型（3MF格式），适用于Bambu Studio等3D打印软件。适用于LAMP架构（Linux + Apache + MySQL + PHP）服务器部署。

## 功能特点

- 📤 **图片上传**：支持拖拽或点击上传图片（JPG、PNG格式）
- 🎨 **颜色分析**：自动识别图片中的颜色并匹配到最接近的颜色层组合
- 📏 **尺寸控制**：支持自定义目标尺寸（0表示不限制，最大306mm）
- 🏗️ **3D模型生成**：根据颜色区块轮廓生成3D模型
- 🎯 **颜色映射**：支持RYBW、RYBK、RYBWK、RYBW-vertical等多种颜色模式
- 📦 **分层堆叠**：每个颜色区块生成多层，每层0.1mm
- 🔗 **颜色合并**：相同颜色的部件自动合并为对应的object（R、Y、B、W、K）
- 🔄 **颜色替换**：支持手动替换颜色映射，实时预览效果
- 📊 **3MF分析**：`makerlab.html` 页面可以分析现有3MF文件，提取对象和颜色信息

## 服务器要求

- **Web服务器**：Apache（支持PHP）
- **PHP**：7.0或更高版本
- **Python**：3.8或更高版本
- **Python库**：见`requirements.txt`

## 安装和部署

### 1. 上传文件到服务器

将所有文件上传到Web服务器的文档根目录（如`/var/www/html/`或`public_html/`）

### 2. 安装Python依赖

在服务器上安装Python依赖：

```bash
pip3 install -r requirements.txt
```

或者使用虚拟环境：

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 3. 设置文件权限

```bash
chmod +x process_image.py
chmod +x process_image_preprocessing.py
chmod +x process_vertical.py
chmod +x analyze_3mf.py
chmod 755 process.php
chmod 755 process_image_preprocessing.php
chmod 755 analyze_3mf.php
chmod 755 check_file.php
chmod 777 temp/  # 如果temp目录存在，需要写入权限
```

### 4. 配置Apache

确保Apache已启用以下模块：
- `mod_rewrite`（可选，用于.htaccess）
- PHP模块

### 5. 测试Python脚本

测试Python脚本是否能正常运行：

```bash
python3 process_image_preprocessing.py <测试图片路径>
python3 process_image.py <测试图片路径> <输出3MF路径>
```

### 6. 访问网页

在浏览器中打开：
- 主页面：`http://your-domain.com/index.html`
- 3MF分析页面：`http://your-domain.com/makerlab.html`

## 使用方法

### 主页面（index.html）

1. **上传图片**：点击或拖拽图片到上传区域
2. **设置参数**：
   - 选择颜色模式（RYBW、RYBK、RYBWK、RYBW-vertical）
   - 设置目标尺寸（mm，0表示不限制）
   - 选择底板厚度和颜色
   - 选择生成模式（单面、双面、立面）
3. **处理图片**：点击"处理"按钮，等待图片分析和颜色匹配
4. **调整颜色**：在颜色映射列表中点击"替换"按钮，可以手动调整颜色映射
5. **生成3MF**：点击"生成3MF文件"按钮，等待处理完成
6. **下载文件**：处理完成后点击"下载3MF文件"按钮

### 3MF分析页面（makerlab.html）

1. **选择文件**：点击文件选择区域，选择要分析的3MF文件
2. **上传分析**：点击"上传并分析"按钮
3. **查看结果**：查看分析结果表格，包括对象ID、颜色信息等
4. **匹配颜色**：选择颜色模式，点击"匹配颜色"按钮进行颜色匹配
5. **替换颜色**：在表格中点击"替换"按钮，可以调整颜色映射
6. **保存结果**：点击"保存匹配结果"按钮，将表格保存为图片

## 技术说明

### 颜色层映射

系统会根据颜色层映射文件（`color-layers-1.txt`、`color-layers-2.txt`、`color-layers-3.txt`等）中的RGB值，找到最接近的颜色组合。每个颜色组合由3个字母组成（R、Y、B、W、K），分别代表从下到上的3层颜色。

例如：
- RGB `222,21,21` → `R-R-Y`（底层R，中层R，顶层Y）
- RGB `229,191,72` → `Y-Y-R`（底层Y，中层Y，顶层R）

### 3D模型生成

- 每个颜色区块的轮廓被提取并挤压成3D几何体
- 每层高度为0.1mm，根据颜色模式生成不同层数
- 相同颜色的所有部件合并为一个object
- 最终生成对应数量的object：R（红色）、Y（黄色）、B（蓝色）、W（白色）、K（黑色）

### 文件格式

生成的3MF文件符合3D Manufacturing Format标准，可以在Bambu Studio、PrusaSlicer等软件中正常打开和使用。

## 文件结构

```
multicolor/
├── index.html                      # 主前端页面
├── makerlab.html                   # 3MF分析页面
├── process.php                     # 3MF生成后端API
├── process_image_preprocessing.php # 图片预处理后端API
├── analyze_3mf.php                # 3MF分析后端API
├── check_file.php                 # 文件检查API
├── process_image.py               # 3MF生成Python脚本
├── process_image_preprocessing.py # 图片预处理Python脚本
├── process_vertical.py            # 立面模式处理脚本
├── analyze_3mf.py                 # 3MF分析Python脚本
├── color-layers.js                # 前端颜色层映射表
├── color-layers-1.txt             # RYBW模式颜色映射表
├── color-layers-2.txt             # RYBK模式颜色映射表
├── color-layers-3.txt             # RYBWK模式颜色映射表
├── color-layers-vertical.txt       # RYBW-vertical模式颜色映射表
├── exif.js                        # EXIF数据读取库
├── html2canvas.min.js             # HTML转图片库
├── requirements.txt                # Python依赖列表
└── README.md                      # 说明文档
```

## 依赖库

- **Pillow**：图像处理
- **NumPy**：数值计算
- **scikit-image**：图像处理和轮廓提取

## 文件说明

### 前端文件

- `index.html` - 主前端页面，图片上传、处理、3MF生成
- `makerlab.html` - 3MF文件分析页面，支持颜色匹配和结果导出
- `color-layers.js` - 前端颜色层映射表加载和查找
- `exif.js` - EXIF数据读取，用于获取图片DPI
- `html2canvas.min.js` - HTML转图片，用于导出分析结果

### 后端文件

- `process.php` - 3MF生成后端API，调用`process_image.py`或`process_vertical.py`
- `process_image_preprocessing.php` - 图片预处理后端API，调用`process_image_preprocessing.py`
- `analyze_3mf.php` - 3MF分析后端API，调用`analyze_3mf.py`
- `check_file.php` - 文件检查API，用于检查3MF文件是否生成完成

### Python脚本

- `process_image_preprocessing.py` - 图片预处理脚本，实现图片缩放、孤立像素移除、颜色分析
- `process_image.py` - 3MF生成脚本，处理单面和双面模式
- `process_vertical.py` - 立面模式3MF生成脚本
- `analyze_3mf.py` - 3MF文件分析脚本，提取对象、颜色、缩略图等信息

### 配置文件

- `color-layers-1.txt` - RYBW模式颜色层映射表
- `color-layers-2.txt` - RYBK模式颜色层映射表
- `color-layers-3.txt` - RYBWK模式颜色层映射表
- `color-layers-vertical.txt` - RYBW-vertical模式颜色层映射表
- `requirements.txt` - Python依赖列表

## 故障排除

### Python脚本无法执行

1. 检查Python路径：在PHP文件中修改`$python_cmd`变量
2. 检查文件权限：确保Python脚本有执行权限
3. 检查Python库：确保所有依赖已安装
4. 查看PHP错误日志和Python脚本输出

### 文件上传失败

1. 检查PHP配置：`upload_max_filesize`和`post_max_size`
2. 检查临时目录权限：确保`temp/`目录存在且可写
3. 查看PHP错误日志

### 3MF文件生成失败

1. 检查图片格式：确保上传的是有效的图片文件（JPG、PNG）
2. 检查颜色识别：确保图片有足够的颜色对比度
3. 查看Python脚本输出：在PHP文件中已包含错误输出
4. 检查目标尺寸设置：确保尺寸在合理范围内

### 颜色匹配不准确

1. 检查颜色模式选择：确保选择了正确的颜色模式
2. 手动调整颜色映射：使用"替换"功能手动调整颜色
3. 检查图片质量：确保图片清晰，颜色对比明显

## 注意事项

- 图片处理可能需要一些时间，请耐心等待
- 建议使用颜色对比明显的图片以获得更好的效果
- 生成的3MF文件可以直接导入Bambu Studio进行打印
- 在Bambu Studio中需要设置正确的颜色对应关系（object1-红，object2-黄，object3-蓝，object4-白，object5-黑）
- 建议使用光面打印板，并喷胶以提高打印质量
- 本项目仅为测试项目，不保证生成模型的效果及打印质量
