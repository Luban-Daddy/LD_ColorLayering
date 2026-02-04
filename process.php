<?php
/**
 * 多色3D模型生成器 - PHP API
 * 处理图片上传，调用Python脚本生成3MF文件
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

// 检查是否为矢量模式（矢量模式不需要文件上传）
$vector_mode = false;
if (isset($_POST['vector_mode']) && $_POST['vector_mode'] === '1') {
    $vector_mode = true;
}

// 检查是否有文件上传（非矢量模式需要）
if (!$vector_mode) {
    if (!isset($_FILES['image']) || $_FILES['image']['error'] !== UPLOAD_ERR_OK) {
        http_response_code(400);
        echo json_encode(['error' => '没有上传图片或上传失败']);
        exit;
    }
}

// 获取文件名（如果提供）
$output_filename = null;
if (isset($_POST['output_filename']) && !empty($_POST['output_filename'])) {
    $output_filename = basename($_POST['output_filename']); // 防止路径遍历攻击
    // 确保文件名格式正确
    if (!preg_match('/^LD_multicolor_\d+\.3mf$/', $output_filename)) {
        http_response_code(400);
        echo json_encode(['error' => '文件名格式错误']);
        exit;
    }
} else {
    // 如果没有提供文件名，生成默认文件名
    $output_filename = 'LD_multicolor_' . time() . '.3mf';
}

// 获取像素颜色映射数据（如果提供）
$pixel_color_mapping = null;
$image_width = null;
$image_height = null;
if (isset($_POST['pixel_color_mapping']) && !empty($_POST['pixel_color_mapping'])) {
    error_log("process.php: 接收到 pixel_color_mapping，长度: " . strlen($_POST['pixel_color_mapping']));
    $pixel_color_mapping = json_decode($_POST['pixel_color_mapping'], true);
    if (json_last_error() !== JSON_ERROR_NONE) {
        error_log("process.php: JSON解析失败: " . json_last_error_msg());
        http_response_code(400);
        echo json_encode(['error' => '像素颜色映射数据格式错误']);
        exit;
    }
    error_log("process.php: 解析成功，像素映射数组长度: " . (is_array($pixel_color_mapping) ? count($pixel_color_mapping) : '不是数组'));
    // 获取图片尺寸
    if (isset($_POST['image_width']) && isset($_POST['image_height'])) {
        $image_width = intval($_POST['image_width']);
        $image_height = intval($_POST['image_height']);
        error_log("process.php: 图片尺寸: {$image_width} x {$image_height}");
    }
} else {
    error_log("process.php: 未接收到 pixel_color_mapping (isset: " . (isset($_POST['pixel_color_mapping']) ? 'true' : 'false') . ", empty: " . (empty($_POST['pixel_color_mapping']) ? 'true' : 'false') . ")");
}

// 兼容旧版本的color_mapping（向后兼容）
$color_mapping = null;
if (isset($_POST['color_mapping']) && !empty($_POST['color_mapping'])) {
    $color_mapping = json_decode($_POST['color_mapping'], true);
    if (json_last_error() !== JSON_ERROR_NONE) {
        http_response_code(400);
        echo json_encode(['error' => '颜色映射数据格式错误']);
        exit;
    }
}

// 获取底板厚度（如果提供，默认0.2mm）
$base_thickness = 0.2;
if (isset($_POST['base_thickness']) && !empty($_POST['base_thickness'])) {
    $base_thickness = floatval($_POST['base_thickness']);
    // 验证厚度值是否在允许范围内
    $allowed_thickness = [0.2, 0.6, 0.8, 1.0, 2.0];
    if (!in_array($base_thickness, $allowed_thickness)) {
        $base_thickness = 0.2; // 如果不在允许范围内，使用默认值
    }
}

// 获取生成模式（如果提供，默认single单面）
$generate_mode = 'single';
if (isset($_POST['generate_mode']) && !empty($_POST['generate_mode'])) {
    $generate_mode = $_POST['generate_mode'];
    // 验证模式值
    if (!in_array($generate_mode, ['single', 'double', 'vertical'])) {
        $generate_mode = 'single'; // 如果不在允许范围内，使用默认值
    }
}

// 获取目标宽度（毫米，如果提供，默认0表示使用原有逻辑）
$target_width_mm = 0;
if (isset($_POST['target_width_mm']) && !empty($_POST['target_width_mm'])) {
    $target_width_mm = floatval($_POST['target_width_mm']);
    if ($target_width_mm < 0) {
        $target_width_mm = 0; // 如果为负数，使用默认值
    }
}

// 获取底板颜色（如果提供，默认white）
$base_color = 'white';
if (isset($_POST['base_color']) && !empty($_POST['base_color'])) {
    $base_color = $_POST['base_color'];
    // 验证颜色值
    $allowed_colors = ['white', 'black', 'blue', 'yellow', 'red'];
    if (!in_array($base_color, $allowed_colors)) {
        $base_color = 'white'; // 如果不在允许范围内，使用默认值
    }
}

// 获取颜色模式（如果提供，默认RYBW）
$color_mode = 'RYBW';
if (isset($_POST['color_mode']) && !empty($_POST['color_mode'])) {
    $color_mode = $_POST['color_mode'];
    // 验证模式值
    $allowed_modes = ['RYBW', 'RYBK', 'RYBWK', 'RYBW-vertical'];
    if (!in_array($color_mode, $allowed_modes)) {
        $color_mode = 'RYBW'; // 如果不在允许范围内，使用默认值
    }
}

// 获取软件版本（如果提供，默认2.5）
$software_version = '2.5';
if (isset($_POST['software_version']) && !empty($_POST['software_version'])) {
    $software_version = $_POST['software_version'];
    // 验证版本值
    $allowed_versions = ['2.4', '2.5', 'others'];
    if (!in_array($software_version, $allowed_versions)) {
        $software_version = '2.5'; // 如果不在允许范围内，使用默认值
    }
}

    // 如果是矢量模式，处理SVG内容
    if ($vector_mode) {
        // 矢量模式：接收SVG内容（全矢量模式）
        $svg_content = null;
        
        if (isset($_POST['svg_content']) && !empty($_POST['svg_content'])) {
            $svg_content = $_POST['svg_content'];
        } else {
            http_response_code(400);
            echo json_encode(['error' => '矢量模式需要提供SVG内容']);
            exit;
        }
        
        // 获取颜色映射（如果提供）
        $color_mapping = null;
        if (isset($_POST['color_mapping']) && !empty($_POST['color_mapping'])) {
            $color_mapping = json_decode($_POST['color_mapping'], true);
            if (json_last_error() !== JSON_ERROR_NONE) {
                $color_mapping = null;
            }
        }
        
        // 获取脚本所在目录
        $script_dir = dirname(__FILE__);
        
        // 创建临时目录（如果不存在）
        $temp_dir = $script_dir . '/temp';
        if (!is_dir($temp_dir)) {
            mkdir($temp_dir, 0755, true);
        }
        
        // 生成唯一文件名
        $unique_id = uniqid('svg_', true);
        $input_svg = $temp_dir . '/' . $unique_id . '_input.svg';
        $output_file_temp = $temp_dir . '/' . $unique_id . '_output_temp.3mf';
        $output_file_final = $temp_dir . '/' . $output_filename;
        
        try {
            // 保存SVG内容到临时文件
            file_put_contents($input_svg, $svg_content);
            
            // 使用process_image_svg.py（不需要区分版本）
            $python_script = $script_dir . '/process_image_svg.py';
            
            // 检查Python脚本是否存在
            if (!file_exists($python_script)) {
                throw new Exception('Python处理脚本不存在: ' . $python_script);
            }
            
            // 构建命令（全矢量模式）
            $python_cmd = 'python3';
            $command = escapeshellcmd($python_cmd) . ' ' . 
                       escapeshellarg($python_script) . ' ' . 
                       escapeshellarg($input_svg) . ' ' . 
                       escapeshellarg($output_file_temp) . ' ' . 
                       escapeshellarg(strval($base_thickness)) . ' ' . 
                       escapeshellarg($generate_mode) . ' ' . 
                       escapeshellarg($base_color) . ' ' . 
                       escapeshellarg($color_mode) . ' ' . 
                       escapeshellarg(strval($target_width_mm)) . ' ' .
                       escapeshellarg('full');  // 全矢量模式
            
            // 如果有颜色映射，写入临时JSON文件
            if ($color_mapping !== null) {
                $mapping_file = $temp_dir . '/' . $unique_id . '_mapping.json';
                file_put_contents($mapping_file, json_encode($color_mapping, JSON_UNESCAPED_UNICODE));
                $command .= ' ' . escapeshellarg($mapping_file);
            }
            
            $command .= ' 2>&1';
        
        // 执行Python脚本
        $output = [];
        $return_code = 0;
        exec($command, $output, $return_code);
        
        // 检查Python脚本的输出（可能包含JSON成功消息）
        $python_output = implode("\n", $output);
        if ($return_code !== 0) {
            throw new Exception('Python脚本执行失败: ' . $python_output);
        }
        
        // 检查输出文件是否存在
        if (!file_exists($output_file_temp)) {
            throw new Exception('生成的3MF文件不存在。Python输出: ' . $python_output);
        }
        
        // 检查文件大小
        $file_size = filesize($output_file_temp);
        if ($file_size < 1000) {
            // 文件太小，可能有问题
            $file_content_preview = file_get_contents($output_file_temp, false, null, 0, 200);
            throw new Exception("生成的3MF文件异常小（{$file_size}字节），可能生成失败。文件预览: " . $file_content_preview);
        }
        
        // 移动文件到最终位置
        if (!rename($output_file_temp, $output_file_final)) {
            throw new Exception('无法移动生成的3MF文件');
        }
        
        // 清理临时文件
        @unlink($input_svg);
        if (isset($mapping_file) && file_exists($mapping_file)) {
            @unlink($mapping_file);
        }
        
        // 返回文件
        header('Content-Type: application/octet-stream');
        header('Content-Disposition: attachment; filename="' . basename($output_filename) . '"');
        header('Content-Length: ' . filesize($output_file_final));
        readfile($output_file_final);
        
        // 清理最终文件（可选，如果需要保留则注释掉）
        // @unlink($output_file_final);
        
        exit;
        
    } catch (Exception $e) {
        // 清理临时文件
        if (isset($input_svg) && file_exists($input_svg)) {
            @unlink($input_svg);
        }
        if (isset($mapping_file) && file_exists($mapping_file)) {
            @unlink($mapping_file);
        }
        if (isset($output_file_temp) && file_exists($output_file_temp)) {
            @unlink($output_file_temp);
        }
        
        http_response_code(500);
        echo json_encode(['error' => $e->getMessage()]);
        exit;
    }
}

// 非矢量模式：处理图片文件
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
$unique_id = uniqid('img_', true);
$input_file = $temp_dir . '/' . $unique_id . '_input.' . pathinfo($original_name, PATHINFO_EXTENSION);
// 输出文件先保存在临时位置，生成完成后才移动到temp文件夹
$output_file_temp = $temp_dir . '/' . $unique_id . '_output_temp.3mf';
$output_file_final = $temp_dir . '/' . $output_filename;

try {
    // 移动上传的文件到临时目录
    if (!move_uploaded_file($tmp_name, $input_file)) {
        throw new Exception('无法保存上传的文件');
    }
    
    // 根据生成模式和软件版本选择Python脚本
    if ($software_version === '2.5') {
        // Bambu Studio 2.5 使用 safe 版本
        if ($generate_mode === 'vertical') {
            $python_script = $script_dir . '/process_vertical_safe.py';
        } else {
            $python_script = $script_dir . '/process_image_safe.py';
        }
    } else {
        // Bambu Studio 2.4 或其他版本使用原版本
        if ($generate_mode === 'vertical') {
            $python_script = $script_dir . '/process_vertical.py';
        } else {
            $python_script = $script_dir . '/process_image.py';
        }
    }
    
    // 检查Python脚本是否存在
    if (!file_exists($python_script)) {
        throw new Exception('Python处理脚本不存在: ' . $python_script);
    }
    
    // 根据生成模式保存不同格式的映射文件
    $mapping_file = null;
    if ($generate_mode === 'vertical') {
        // vertical模式：使用新格式的像素映射
        if ($pixel_color_mapping !== null) {
            $mapping_file = $temp_dir . '/' . $unique_id . '_pixel_mapping.json';
            $mapping_data = [
                'pixel_mapping' => $pixel_color_mapping,
                'width' => $image_width,
                'height' => $image_height
            ];
            file_put_contents($mapping_file, json_encode($mapping_data, JSON_UNESCAPED_UNICODE));
            error_log("process.php: 保存像素映射文件: " . $mapping_file . " (像素数: " . count($pixel_color_mapping) . ")");
        } elseif ($color_mapping !== null) {
            // 兼容：如果有旧格式的color_mapping，也保存为新格式（但vertical模式应该使用pixel_mapping）
            error_log("process.php: 警告 - vertical模式应该使用pixel_color_mapping，但只提供了color_mapping");
            $mapping_file = $temp_dir . '/' . $unique_id . '_mapping.json';
            file_put_contents($mapping_file, json_encode($color_mapping, JSON_UNESCAPED_UNICODE));
            error_log("process.php: 保存RGB映射文件: " . $mapping_file);
        } else {
            error_log("process.php: 警告 - vertical模式没有提供任何颜色映射！");
        }
    } else {
        // 其他模式：使用旧格式的RGB映射
        if ($color_mapping !== null) {
            $mapping_file = $temp_dir . '/' . $unique_id . '_mapping.json';
            file_put_contents($mapping_file, json_encode($color_mapping, JSON_UNESCAPED_UNICODE));
            error_log("process.php: 保存RGB映射文件: " . $mapping_file);
        } elseif ($pixel_color_mapping !== null) {
            // 如果只有pixel_color_mapping，需要转换为color_mapping格式（但这不应该发生）
            error_log("process.php: 警告 - 非vertical模式提供了pixel_color_mapping，但需要color_mapping格式");
            // 不处理pixel_color_mapping，因为没有RGB信息无法转换
            error_log("process.php: 跳过pixel_color_mapping，因为没有对应的RGB映射");
        } else {
            error_log("process.php: 警告 - 没有提供任何颜色映射！");
        }
    }
    
    // 构建命令
    // 注意：根据服务器配置，可能需要使用 python3 或 /usr/bin/python3
    $python_cmd = 'python3';  // 如果服务器使用python，可以改为'python'
    // 参数顺序：输入图片、临时输出文件、最终输出文件、颜色映射文件（可选）、底板厚度（可选）、生成模式（可选）、目标宽度（可选）、底板颜色（可选）、颜色模式（可选）
    $command = escapeshellcmd($python_cmd) . ' ' . 
               escapeshellarg($python_script) . ' ' . 
               escapeshellarg($input_file) . ' ' . 
               escapeshellarg($output_file_temp) . ' ' . 
               escapeshellarg($output_file_final);
    if ($mapping_file) {
        $command .= ' ' . escapeshellarg($mapping_file);
    }
    // 添加底板厚度参数
    $command .= ' ' . escapeshellarg(strval($base_thickness));
    // 添加生成模式参数
    $command .= ' ' . escapeshellarg($generate_mode);
    // 添加目标宽度参数（毫米）
    $command .= ' ' . escapeshellarg(strval($target_width_mm));
    // 添加底板颜色参数
    $command .= ' ' . escapeshellarg($base_color);
    // 添加颜色模式参数
    $command .= ' ' . escapeshellarg($color_mode);
    // 创建日志文件路径
    $log_file = $temp_dir . '/' . $unique_id . '_python.log';
    
    // 记录命令到错误日志（用于调试）
    error_log("process.php: 执行命令 = " . $command);
    error_log("process.php: 日志文件 = " . $log_file);
    
    // 在后台执行Python脚本（不等待），但将输出保存到日志文件
    if (strtoupper(substr(PHP_OS, 0, 3)) === 'WIN') {
        // Windows系统
        $command = 'start /B ' . $command . ' > ' . escapeshellarg($log_file) . ' 2>&1';
    } else {
        // Linux/Unix系统
        $command = 'nohup ' . $command . ' > ' . escapeshellarg($log_file) . ' 2>&1 &';
    }
    
    // 启动后台进程
    exec($command);
    
    // 记录日志文件路径到错误日志，方便查看
    error_log("process.php: Python输出将保存到: " . $log_file);
    
    // 立即返回JSON响应，告诉前端已开始处理
    header('Content-Type: application/json; charset=utf-8');
    echo json_encode([
        'success' => true,
        'message' => '已开始生成3MF文件',
        'filename' => $output_filename
    ]);
    
} catch (Exception $e) {
    // 清理临时文件（如果出错）
    if (isset($input_file) && file_exists($input_file)) {
        @unlink($input_file);
    }
    if (isset($output_file_temp) && file_exists($output_file_temp)) {
        @unlink($output_file_temp);
    }
    if (isset($mapping_file) && $mapping_file && file_exists($mapping_file)) {
        @unlink($mapping_file);
    }
    
    http_response_code(500);
    header('Content-Type: application/json; charset=utf-8');
    echo json_encode(['error' => $e->getMessage()]);
    exit;
}
?>
