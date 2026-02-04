<?php
/**
 * 分析3MF文件 - PHP API
 * 接收3MF文件上传，调用Python脚本分析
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
if (!isset($_FILES['file']) || $_FILES['file']['error'] !== UPLOAD_ERR_OK) {
    http_response_code(400);
    echo json_encode(['error' => '没有上传文件或上传失败']);
    exit;
}

// 验证文件类型
$allowed_types = ['application/zip', 'application/x-zip-compressed', 'model/3mf'];
$file_type = $_FILES['file']['type'];
$file_ext = strtolower(pathinfo($_FILES['file']['name'], PATHINFO_EXTENSION));

if ($file_ext !== '3mf' && !in_array($file_type, $allowed_types)) {
    http_response_code(400);
    echo json_encode(['error' => '不支持的文件类型，请上传3MF文件']);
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
$unique_id = uniqid('3mf_', true);
$input_file = $temp_dir . '/' . $unique_id . '_input.3mf';

try {
    // 移动上传的文件到临时目录
    if (!move_uploaded_file($_FILES['file']['tmp_name'], $input_file)) {
        throw new Exception('无法移动上传的文件');
    }
    
    // 构建Python命令
    $python_script = $script_dir . '/analyze_3mf.py';
    if (!file_exists($python_script)) {
        throw new Exception('Python脚本不存在');
    }
    
    $command = 'python3 ' . escapeshellarg($python_script) . ' ' . escapeshellarg($input_file) . ' --json 2>&1';
    
    // 执行Python脚本
    $output = [];
    $return_code = 0;
    exec($command, $output, $return_code);
    
    // 清理临时文件
    @unlink($input_file);
    
    if ($return_code !== 0) {
        $error_msg = implode("\n", $output);
        throw new Exception('Python脚本执行失败: ' . $error_msg);
    }
    
    // 解析JSON输出
    $json_output = implode("\n", $output);
    $result = json_decode($json_output, true);
    
    if (json_last_error() !== JSON_ERROR_NONE) {
        throw new Exception('无法解析Python脚本输出: ' . json_last_error_msg());
    }
    
    if (!$result || !isset($result['success']) || !$result['success']) {
        $error_msg = isset($result['error']) ? $result['error'] : '分析失败';
        throw new Exception($error_msg);
    }
    
    // 返回成功结果
    echo json_encode($result, JSON_UNESCAPED_UNICODE);
    
} catch (Exception $e) {
    // 清理临时文件
    if (isset($input_file) && file_exists($input_file)) {
        @unlink($input_file);
    }
    
    http_response_code(500);
    echo json_encode(['error' => $e->getMessage()]);
    exit;
}
