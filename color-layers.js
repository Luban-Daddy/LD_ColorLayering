// 颜色层映射表 - 从color-layers.txt动态加载
let COLOR_LAYERS = {};
let COLOR_LAYERS_LOADED = false;
let CURRENT_COLOR_MODE = null;

// 加载颜色层映射表
async function loadColorLayers(colorMode = 'RYBW') {
    // 如果已经加载了相同的颜色模式，直接返回
    if (COLOR_LAYERS_LOADED && CURRENT_COLOR_MODE === colorMode) {
        return COLOR_LAYERS;
    }
    
    try {
        COLOR_LAYERS = {};
        
        if (colorMode === 'RYBW') {
            // 加载 color-layers-1.txt
            const response = await fetch('color-layers-1.txt');
            if (!response.ok) {
                throw new Error('无法加载color-layers-1.txt');
            }
            const text = await response.text();
            const lines = text.split('\n').filter(line => line.trim());
            lines.forEach(line => {
                const parts = line.trim().split('\t');
                if (parts.length >= 2) {
                    const rgbStr = parts[0].trim();
                    const layerStr = parts[1].trim();
                    COLOR_LAYERS[rgbStr] = layerStr;
                }
            });
        } else if (colorMode === 'RYBK') {
            // 加载 color-layers-2.txt
            const response = await fetch('color-layers-2.txt');
            if (!response.ok) {
                throw new Error('无法加载color-layers-2.txt');
            }
            const text = await response.text();
            const lines = text.split('\n').filter(line => line.trim());
            lines.forEach(line => {
                const parts = line.trim().split('\t');
                if (parts.length >= 2) {
                    const rgbStr = parts[0].trim();
                    const layerStr = parts[1].trim();
                    COLOR_LAYERS[rgbStr] = layerStr;
                }
            });
        } else if (colorMode === 'RYBWK') {
            // 同时加载三个文件并合并
            const [response1, response2, response3] = await Promise.all([
                fetch('color-layers-1.txt'),
                fetch('color-layers-2.txt'),
                fetch('color-layers-3.txt')
            ]);
            
            if (!response1.ok) {
                throw new Error('无法加载color-layers-1.txt');
            }
            if (!response2.ok) {
                throw new Error('无法加载color-layers-2.txt');
            }
            if (!response3.ok) {
                throw new Error('无法加载color-layers-3.txt');
            }
            
            const [text1, text2, text3] = await Promise.all([
                response1.text(),
                response2.text(),
                response3.text()
            ]);
            
            const lines1 = text1.split('\n').filter(line => line.trim());
            const lines2 = text2.split('\n').filter(line => line.trim());
            const lines3 = text3.split('\n').filter(line => line.trim());
            
            // 记录每个layer_str对应的RGB（用于检测重复）
            const layerToRgb = {};
            
            // 先加载第一个文件
            lines1.forEach(line => {
                const parts = line.trim().split('\t');
                if (parts.length >= 2) {
                    const rgbStr = parts[0].trim();
                    const layerStr = parts[1].trim();
                    COLOR_LAYERS[rgbStr] = layerStr;
                    // 记录layer_str对应的RGB（使用1的RGB）
                    layerToRgb[layerStr] = rgbStr;
                }
            });
            
            // 再加载第二个文件（如果layer_str已在1中存在，跳过；否则添加）
            lines2.forEach(line => {
                const parts = line.trim().split('\t');
                if (parts.length >= 2) {
                    const rgbStr = parts[0].trim();
                    const layerStr = parts[1].trim();
                    // 如果这个layer_str已经在1中存在，跳过（使用1的RGB）
                    if (!(layerStr in layerToRgb)) {
                        COLOR_LAYERS[rgbStr] = layerStr;
                        layerToRgb[layerStr] = rgbStr;
                    }
                }
            });
            
            // 最后加载第三个文件（添加所有内容）
            lines3.forEach(line => {
                const parts = line.trim().split('\t');
                if (parts.length >= 2) {
                    const rgbStr = parts[0].trim();
                    const layerStr = parts[1].trim();
                    COLOR_LAYERS[rgbStr] = layerStr;
                }
            });
        } else if (colorMode === 'RYBW-vertical') {
            // 加载 color-layers-vertical.txt
            const response = await fetch('color-layers-vertical.txt');
            if (!response.ok) {
                throw new Error('无法加载color-layers-vertical.txt');
            }
            const text = await response.text();
            const lines = text.split('\n').filter(line => line.trim());
            lines.forEach(line => {
                const parts = line.trim().split('\t');
                if (parts.length >= 2) {
                    const rgbStr = parts[0].trim();
                    const layerStr = parts[1].trim();
                    COLOR_LAYERS[rgbStr] = layerStr;
                }
            });
        }
        
        COLOR_LAYERS_LOADED = true;
        CURRENT_COLOR_MODE = colorMode;
        return COLOR_LAYERS;
    } catch (error) {
        console.error('加载颜色层映射表失败:', error);
        // 返回空对象，后续代码会处理
        return {};
    }
}

function findClosestColor(r, g, b) {
    if (Object.keys(COLOR_LAYERS).length === 0) {
        console.warn('颜色层映射表未加载');
        return '212,19,19'; // 默认值
    }
    
    // 检查是否是黑色或接近黑色（RGB值都很小）
    // 如果RGB值都小于30，优先查找K-K-K
    if (r < 30 && g < 30 && b < 30) {
        // 查找K-K-K对应的RGB值
        for (const rgbStr of Object.keys(COLOR_LAYERS)) {
            if (COLOR_LAYERS[rgbStr] === 'K-K-K') {
                const [cr, cg, cb] = rgbStr.split(',').map(Number);
                const dist = Math.sqrt((r - cr) ** 2 + (g - cg) ** 2 + (b - cb) ** 2);
                // 如果距离很近（小于50），直接返回K-K-K
                if (dist < 50) {
                    return rgbStr;
                }
            }
        }
    }
    
    // 检查是否是灰色（RGB值接近，且都在中等范围）
    // 如果RGB值的差异小于30，且都在50-150之间，优先查找K开头的组合
    const rgbAvg = (r + g + b) / 3;
    const rgbDiff = Math.max(r, g, b) - Math.min(r, g, b);
    if (rgbDiff < 30 && rgbAvg >= 50 && rgbAvg <= 150) {
        // 优先查找K开头的组合
        let minDist = Infinity;
        let closestK = null;
        for (const rgbStr of Object.keys(COLOR_LAYERS)) {
            const layer = COLOR_LAYERS[rgbStr];
            if (layer && layer.startsWith('K-')) {
                const [cr, cg, cb] = rgbStr.split(',').map(Number);
                const dist = Math.sqrt((r - cr) ** 2 + (g - cg) ** 2 + (b - cb) ** 2);
                if (dist < minDist) {
                    minDist = dist;
                    closestK = rgbStr;
                }
            }
        }
        // 如果找到的K组合距离小于100，使用它
        if (closestK && minDist < 100) {
            return closestK;
        }
    }
    
    // 检查是否比所有已有数据都更深色
    const allR = Object.keys(COLOR_LAYERS).map(k => parseInt(k.split(',')[0]));
    const allG = Object.keys(COLOR_LAYERS).map(k => parseInt(k.split(',')[1]));
    const allB = Object.keys(COLOR_LAYERS).map(k => parseInt(k.split(',')[2]));
    
    const minR = Math.min(...allR);
    const minG = Math.min(...allG);
    const minB = Math.min(...allB);
    
    // 如果比所有颜色都深，优先查找K-K-K
    if (r < minR && g < minG && b < minB) {
        // 查找K-K-K
        for (const rgbStr of Object.keys(COLOR_LAYERS)) {
            if (COLOR_LAYERS[rgbStr] === 'K-K-K') {
                return rgbStr;
            }
        }
        // 如果找不到K-K-K，使用B-R-B作为备选
        return '105,125,143'; // B-R-B
    }
    
    // 找到最接近的颜色
    let minDist = Infinity;
    let closest = '212,19,19';
    
    for (const rgbStr of Object.keys(COLOR_LAYERS)) {
        const [cr, cg, cb] = rgbStr.split(',').map(Number);
        const dist = Math.sqrt((r - cr) ** 2 + (g - cg) ** 2 + (b - cb) ** 2);
        if (dist < minDist) {
            minDist = dist;
            closest = rgbStr;
        }
    }
    
    return closest;
}
