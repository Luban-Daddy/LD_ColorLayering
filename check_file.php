<?php
/**
 * 检查3MF文件是否已生成
 */
header('Content-Type: application/json; charset=utf-8');
header('Access-Control-Allow-Origin: *');
header('Access-Control-Allow-Methods: GET, OPTIONS');
header('Access-Control-Allow-Headers: Content-Type');

if ($_SERVER['REQUEST_METHOD'] === 'OPTIONS') {
    http_response_code(200);
    exit;
}

if ($_SERVER['REQUEST_METHOD'] !== 'GET') {
    http_response_code(405);
    echo json_encode(['error' => '只支持GET请求']);
    exit;
}

if (!isset($_GET['filename'])) {
    http_response_code(400);
    echo json_encode(['error' => '缺少文件名参数']);
    exit;
}

$filename = basename($_GET['filename']); // 防止路径遍历攻击
$script_dir = dirname(__FILE__);
$temp_dir = $script_dir . '/temp';
$file_path = $temp_dir . '/' . $filename;

if (file_exists($file_path)) {
    echo json_encode(['exists' => true, 'size' => filesize($file_path)]);
} else {
    echo json_encode(['exists' => false]);
}
?>
