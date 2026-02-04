<?php
/**
 * 图片预处理接口
 * 接收原始图片，进行缩放、孤立像素移除、颜色分析等处理
 */

header('Content-Type: application/json; charset=utf-8');

// 允许跨域请求
header('Access-Control-Allow-Origin: *');
header('Access-Control-Allow-Methods: POST, OPTIONS');
header('Access-Control-Allow-Headers: Content-Type');

// 处理OPTIONS预检请求
if ($_SERVER['REQUEST_METHOD'] === 'OPTIONS') {
    http_response_code(200);
    exit;
}

// 只接受POST请求
if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    http_response_code(405);
    echo json_encode(['error' => '只支持POST请求']);
    exit;
}

// 检查是否有文件上传
if (!isset($_FILES['image']) || $_FILES['image']['error'] !== UPLOAD_ERR_OK) {
    http_response_code(400);
    echo json_encode(['error' => '没有上传图片或上传失败']);
    exit;
}

// 获取参数
$original_dpi = 72;
if (isset($_POST['original_dpi']) && !empty($_POST['original_dpi'])) {
    $original_dpi = floatval($_POST['original_dpi']);
}

$target_width_mm = 0;
if (isset($_POST['target_width_mm']) && !empty($_POST['target_width_mm'])) {
    $target_width_mm = floatval($_POST['target_width_mm']);
    if ($target_width_mm < 0) {
        $target_width_mm = 0;
    }
}

$color_mode = 'RYBW';
if (isset($_POST['color_mode']) && !empty($_POST['color_mode'])) {
    $color_mode = $_POST['color_mode'];
    $allowed_modes = ['RYBW', 'RYBK', 'RYBWK'];
    if (!in_array($color_mode, $allowed_modes)) {
        $color_mode = 'RYBW';
    }
}

$uploaded_file = $_FILES['image'];
$tmp_name = $uploaded_file['tmp_name'];
$original_name = $uploaded_file['name'];

// 验证文件类型
$allowed_types = ['image/jpeg', 'image/jpg', 'image/png', 'image/gif'];
$file_type = mime_content_type($tmp_name);
if (!in_array($file_type, $allowed_types)) {
    http_response_code(400);
    echo json_encode(['error' => '不支持的文件类型，请上传JPG或PNG图片']);
    exit;
}

// 获取脚本所在目录
$script_dir = dirname(__FILE__);

// 创建临时目录（如果不存在）
$temp_dir = $script_dir . '/temp';
if (!is_dir($temp_dir)) {
    mkdir($temp_dir, 0755, true);
}

// 生成唯一文件名
$unique_id = uniqid('preprocess_', true);
$input_file = $temp_dir . '/' . $unique_id . '_input.' . pathinfo($original_name, PATHINFO_EXTENSION);
$output_image = $temp_dir . '/' . $unique_id . '_output.png';
$output_json = $temp_dir . '/' . $unique_id . '_result.json';

try {
    // 移动上传的文件到临时目录
    if (!move_uploaded_file($tmp_name, $input_file)) {
        throw new Exception('无法保存上传的文件');
    }
    
    // Python脚本路径
    $python_script = $script_dir . '/process_image_preprocessing.py';
    
    // 检查Python脚本是否存在
    if (!file_exists($python_script)) {
        throw new Exception('Python预处理脚本不存在');
    }
    
    // 构建命令
    $python_cmd = 'python3';  // 如果服务器使用python，可以改为'python'
    $command = escapeshellcmd($python_cmd) . ' ' . 
               escapeshellarg($python_script) . ' ' . 
               escapeshellarg($input_file) . ' ' . 
               escapeshellarg($output_image) . ' ' . 
               escapeshellarg($output_json) . ' ' . 
               escapeshellarg(strval($original_dpi)) . ' ' . 
               escapeshellarg(strval($target_width_mm)) . ' ' . 
               escapeshellarg($color_mode) . ' 2>&1';
    
    // 执行Python脚本
    $output = [];
    $return_code = 0;
    exec($command, $output, $return_code);
    
    if ($return_code !== 0) {
        throw new Exception('Python脚本执行失败: ' . implode("\n", $output));
    }
    
    // 读取Python脚本的输出（JSON格式）
    $python_output = implode("\n", $output);
    $result = json_decode($python_output, true);
    
    if (json_last_error() !== JSON_ERROR_NONE) {
        throw new Exception('Python脚本返回格式错误: ' . $python_output);
    }
    
    if (isset($result['error'])) {
        throw new Exception($result['error']);
    }
    
    // 检查输出文件是否存在
    if (!file_exists($output_image)) {
        throw new Exception('处理后的图片文件不存在');
    }
    
    if (!file_exists($output_json)) {
        throw new Exception('分析结果文件不存在');
    }
    
    // 读取分析结果
    $analysis_result = json_decode(file_get_contents($output_json), true);
    if (json_last_error() !== JSON_ERROR_NONE) {
        throw new Exception('无法读取分析结果');
    }
    
    // 读取处理后的图片并转换为base64
    $image_data = file_get_contents($output_image);
    $image_base64 = base64_encode($image_data);
    
    // 检查图片大小，如果太大则给出警告（但不阻止）
    $image_size_kb = strlen($image_base64) / 1024;
    if ($image_size_kb > 5000) {
        // 如果超过5MB，尝试进一步优化（但已经保存了，所以这里只是记录）
        error_log("Warning: Large image size: " . round($image_size_kb) . " KB");
    }
    
    // 返回结果
    echo json_encode([
        'success' => true,
        'image_base64' => $image_base64,
        'width' => $result['width'],
        'height' => $result['height'],
        'original_width' => $result['original_width'],
        'original_height' => $result['original_height'],
        'analysis' => $analysis_result,
        'image_size_kb' => round($image_size_kb) // 返回图片大小用于调试
    ], JSON_UNESCAPED_UNICODE);
    
    // 清理临时文件
    @unlink($input_file);
    @unlink($output_image);
    @unlink($output_json);
    
} catch (Exception $e) {
    // 清理临时文件（如果出错）
    if (isset($input_file) && file_exists($input_file)) {
        @unlink($input_file);
    }
    if (isset($output_image) && file_exists($output_image)) {
        @unlink($output_image);
    }
    if (isset($output_json) && file_exists($output_json)) {
        @unlink($output_json);
    }
    
    http_response_code(500);
    echo json_encode(['error' => $e->getMessage()]);
    exit;
}
?>
