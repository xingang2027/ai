
/**
 * 优化模块集成 - 市场状态监控增强
 * AI黄金交易系统 v3.0.0
 */

// 7种市场状态的完整配置
const MARKET_REGIMES_CONFIG = {
    'strong_uptrend': {
        name: '强势上涨',
        icon: '🚀',
        color: '#10b981',
        glowColor: 'rgba(16, 185, 129, 0.6)',
        textShadow: '0 0 10px rgba(16, 185, 129, 0.8), 0 0 20px rgba(16, 185, 129, 0.4)',
        recommendedStrategy: 'trend_following',
        strategyName: '趋势跟踪策略',
        description: '价格强势上涨，动能强劲，适合追涨'
    },
    'weak_uptrend': {
        name: '弱势上涨',
        icon: '📈',
        color: '#34d399',
        glowColor: 'rgba(52, 211, 153, 0.6)',
        textShadow: '0 0 10px rgba(52, 211, 153, 0.8), 0 0 20px rgba(52, 211, 153, 0.4)',
        recommendedStrategy: 'momentum',
        strategyName: '动量策略',
        description: '温和上涨，动能尚可，适合动量交易'
    },
    'sideways': {
        name: '横盘整理',
        icon: '🔄',
        color: '#a78bfa',
        glowColor: 'rgba(167, 139, 250, 0.6)',
        textShadow: '0 0 10px rgba(167, 139, 250, 0.8), 0 0 20px rgba(167, 139, 250, 0.4)',
        recommendedStrategy: 'mean_reversion',
        strategyName: '均值回归策略',
        description: '价格在区间震荡，适合高抛低吸'
    },
    'weak_downtrend': {
        name: '弱势下跌',
        icon: '📉',
        color: '#f59e0b',
        glowColor: 'rgba(245, 158, 11, 0.6)',
        textShadow: '0 0 10px rgba(245, 158, 11, 0.8), 0 0 20px rgba(245, 158, 11, 0.4)',
        recommendedStrategy: 'contrarian',
        strategyName: '逆向交易策略',
        description: '温和下跌，可能反转，适合逆向交易'
    },
    'strong_downtrend': {
        name: '强势下跌',
        icon: '📉',
        color: '#ef4444',
        glowColor: 'rgba(239, 68, 68, 0.6)',
        textShadow: '0 0 10px rgba(239, 68, 68, 0.8), 0 0 20px rgba(239, 68, 68, 0.4)',
        recommendedStrategy: 'trend_following',
        strategyName: '趋势跟踪策略',
        description: '价格强势下跌，动能强劲，适合杀跌'
    },
    'high_volatility': {
        name: '高波动',
        icon: '⚡',
        color: '#fbbf24',
        glowColor: 'rgba(251, 191, 36, 0.6)',
        textShadow: '0 0 10px rgba(251, 191, 36, 0.8), 0 0 20px rgba(251, 191, 36, 0.4)',
        recommendedStrategy: 'breakout',
        strategyName: '突破策略',
        description: '价格波动剧烈，可能出现突破机会'
    },
    'low_volatility': {
        name: '低波动',
        icon: '🌊',
        color: '#34d399',
        glowColor: 'rgba(52, 211, 153, 0.6)',
        textShadow: '0 0 10px rgba(52, 211, 153, 0.8), 0 0 20px rgba(52, 211, 153, 0.4)',
        recommendedStrategy: 'scalping',
        strategyName: '剥头皮策略',
        description: '价格波动平缓，适合快速小盈利'
    }
};

/**
 * 🎯 增强版市场状态更新函数 - 支持7种状态
 */
function updateMarketRegimeEnhanced(regimeData) {
    console.log('🔄 updateMarketRegimeEnhanced 被调用', regimeData);
    
    const regimeElement = document.getElementById('currentMarketRegime');
    const strategyElement = document.getElementById('currentActiveStrategy');
    const strategyDetailsElement = document.getElementById('currentStrategyDetails');
    
    if (!regimeElement) {
        console.error('❌ 找不到元素: currentMarketRegime');
        return;
    }
    if (!strategyElement) {
        console.error('❌ 找不到元素: currentActiveStrategy');
        return;
    }
    
    // 获取数据
    let regime = regimeData.regime || 'sideways';
    let confidence = regimeData.confidence || 0.5;
    let trendStrength = regimeData.trend_strength || 0;
    let volatility = regimeData.volatility || 0;
    let isWeekend = regimeData.is_weekend || false;
    
    // 兼容旧数据格式
    if (regime === 'trending_market') {
        regime = trendStrength > 0.5 ? 'strong_uptrend' : 'weak_uptrend';
    } else if (regime === 'ranging_market') {
        regime = 'sideways';
    }
    
    // 获取配置
    const config = MARKET_REGIMES_CONFIG[regime] || MARKET_REGIMES_CONFIG['sideways'];
    
    console.log('📊 使用配置:', config);
    
    // 构建显示HTML
    let regimeHTML = '';
    
    // 如果是周末休市时间
    if (isWeekend) {
        regimeHTML = '<div style="font-size: 2.5rem; margin-bottom: 8px; filter: drop-shadow(0 0 10px rgba(167, 139, 250, 0.6);">🌙</div>' +
            '<div style="color: #a78bfa; text-shadow: 0 0 10px rgba(167, 139, 250, 0.8), 0 0 20px rgba(167, 139, 250, 0.4); font-size: 1.7rem;">周末休市</div>' +
            '<div style="font-size: 0.8rem; color: #94a3b8; margin-top: 8px;">市场休市中</div>';
    } else {
        regimeHTML = '<div style="font-size: 2.5rem; margin-bottom: 8px; filter: drop-shadow(0 0 10px ' + config.glowColor + ');">' + config.icon + '</div>' +
            '<div style="color: ' + config.color + '; text-shadow: ' + config.textShadow + '; font-size: 1.7rem;">' + config.name + '</div>' +
            '<div style="font-size: 0.8rem; color: #94a3b8; margin-top: 8px;">置信度: ' + Math.round(confidence * 100) + '%</div>';
    }
    
    regimeElement.innerHTML = regimeHTML;
    regimeElement.title = isWeekend ? '当前是周末，市场休市' : config.description;
    
    console.log('✅ 市场状态已更新:', regimeElement.innerHTML);
    
    // 更新当前策略显示 - 优先使用策略库当前策略
    let displayStrategyName = isWeekend ? '休市中' : config.strategyName;
    
    // 如果有策略库数据，优先使用当前策略
        if (regimeData.current_strategy_name) {
            displayStrategyName = regimeData.current_strategy_name;
        } else if (regimeData.current_strategy) {
            // 根据策略ID获取名称 - 与后端保持一致
            const strategyNames = {
                'trend_following': '趋势跟踪策略',
                'mean_reversion': '均值回归策略',
                'breakout': '突破策略',
                'momentum': '动量策略',
                'multi_timeframe': '多周期共振策略',
                'grid_trading': '网格交易策略',
                'scalping': '剥头皮策略',
                'smart_entry': '智能入场策略',
                'contrarian': '逆向交易策略',
                'swing_trading': '波段交易策略',
                'hybrid': '混合策略'
            };
            displayStrategyName = strategyNames[regimeData.current_strategy] || config.strategyName;
        }
    
    strategyElement.textContent = displayStrategyName;
    strategyElement.title = isWeekend ? '周末休市，不进行交易' : displayStrategyName;
    
    // 🎯 显示策略切换提示
    if (regimeData.strategy_switched && !isWeekend) {
        const strategyNames = {
            'trend_following': '趋势跟踪策略',
            'mean_reversion': '均值回归策略',
            'breakout': '突破策略',
            'momentum': '动量策略',
            'multi_timeframe': '多周期共振策略',
            'grid_trading': '网格交易策略',
            'scalping': '剥头皮策略',
            'smart_entry': '智能入场策略',
            'contrarian': '逆向交易策略',
            'swing_trading': '波段交易策略',
            'hybrid': '混合策略'
        };
        
        const oldName = strategyNames[regimeData.old_strategy] || regimeData.old_strategy;
        const newName = strategyNames[regimeData.current_strategy] || regimeData.current_strategy;
        
        console.log(`🔄 策略切换: ${oldName} -> ${newName}`);
        
        // 显示提示（避免打扰用户，只在控制台和可选的小提示）
        if (window.showToast) {
            window.showToast(`策略已自动切换: ${oldName} → ${newName}`, 'info');
        }
        
        // 🔄 策略切换后，刷新策略库显示！
        if (regimeData.strategy_switched) {
            refreshStrategyLibrary();
        }
    }
    
    // 更新策略详情
    if (strategyDetailsElement) {
        let detailsHTML = '';
        if (isWeekend) {
            detailsHTML = '<div style="padding: 8px; background: rgba(255,255,255,0.03); border-radius: 6px; text-align: center;">' +
                '<div style="font-size: 0.75rem; color: #94a3b8; margin-bottom: 4px;">市场状态</div>' +
                '<div style="font-size: 1.2rem; font-weight: bold; color: #a78bfa;">休市</div>' +
            '</div>' +
            '<div style="padding: 8px; background: rgba(255,255,255,0.03); border-radius: 6px; text-align: center;">' +
                '<div style="font-size: 0.75rem; color: #94a3b8; margin-bottom: 4px;">交易建议</div>' +
                '<div style="font-size: 1.0rem; font-weight: bold; color: #6b7280;">休息等待</div>' +
            '</div>' +
            '<div style="padding: 8px; background: rgba(255,255,255,0.03); border-radius: 6px; text-align: center;">' +
                '<div style="font-size: 0.75rem; color: #94a3b8; margin-bottom: 4px;">下次开市</div>' +
                '<div style="font-size: 1.0rem; font-weight: bold; color: #6b7280;">周一</div>' +
            '</div>';
        } else {
            detailsHTML = '<div style="padding: 8px; background: rgba(255,255,255,0.03); border-radius: 6px; text-align: center;">' +
                '<div style="font-size: 0.75rem; color: #94a3b8; margin-bottom: 4px;">趋势强度</div>' +
                '<div style="font-size: 1.2rem; font-weight: bold; color: #0ea5e9;">' + Math.round(trendStrength * 100) + '%</div>' +
            '</div>' +
            '<div style="padding: 8px; background: rgba(255,255,255,0.03); border-radius: 6px; text-align: center;">' +
                '<div style="font-size: 0.75rem; color: #94a3b8; margin-bottom: 4px;">波动率</div>' +
                '<div style="font-size: 1.2rem; font-weight: bold; color: #f59e0b;">' + Math.round(volatility * 100) + '%</div>' +
            '</div>' +
            '<div style="padding: 8px; background: rgba(255,255,255,0.03); border-radius: 6px; text-align: center;">' +
                '<div style="font-size: 0.75rem; color: #94a3b8; margin-bottom: 4px;">推荐策略</div>' +
                '<div style="font-size: 1.0rem; font-weight: bold; color: #8b5cf6;">' + config.name + '</div>' +
            '</div>' +
            '<div style="padding: 8px; background: rgba(255,255,255,0.03); border-radius: 6px; text-align: center;">' +
                '<div style="font-size: 0.75rem; color: #94a3b8; margin-bottom: 4px;">置信度</div>' +
                '<div style="font-size: 1.2rem; font-weight: bold; color: #10b981;">' + Math.round(confidence * 100) + '%</div>' +
            '</div>';
        }
        strategyDetailsElement.innerHTML = detailsHTML;
    }
    
    // 更新ADX/ATR显示（如果有数据）
    if (regimeData.indicators) {
        if (regimeData.indicators.adx !== undefined) {
            const adxElement = document.getElementById('currentAdxValue');
            if (adxElement) {
                adxElement.textContent = '当前: ' + regimeData.indicators.adx.toFixed(1);
            }
        }
    }
    
    console.log('🌍 市场状态: ' + regime + ' (' + (isWeekend ? '周末休市' : config.name) + ') - 置信度: ' + (confidence * 100).toFixed(0) + '%');
}

/**
 * 🚀 从新API获取市场状态
 */
async function fetchMarketRegime() {
    try {
        console.log('📡 正在获取市场状态...');
        const response = await fetch('/api/optimization/market_regime');
        if (!response.ok) {
            throw new Error('API调用失败');
        }
        const data = await response.json();
        console.log('📡 收到市场状态数据:', data);
        if (data.success) {
            return data;
        } else {
            throw new Error(data.error || '获取数据失败');
        }
    } catch (error) {
        console.warn('⚠️ 获取市场状态失败:', error);
        return null;
    }
}

/**
 * 🎯 获取优化综合数据
 */
async function fetchOptimizationSummary() {
    try {
        const response = await fetch('/api/optimization/summary');
        if (!response.ok) {
            throw new Error('API调用失败');
        }
        const data = await response.json();
        if (data.success) {
            return data.summary;
        } else {
            throw new Error(data.error || '获取数据失败');
        }
    } catch (error) {
        console.warn('⚠️ 获取优化摘要失败:', error);
        return null;
    }
}

/**
 * 💎 集成优化数据到分析结果
 */
function integrateOptimizationData(analysisResult, optimizationData) {
    if (!optimizationData) return;
    
    // 添加市场状态到结果
    if (optimizationData.market_regime) {
        updateMarketRegimeEnhanced(optimizationData.market_regime);
    }
    
    // 添加策略库信息
    if (optimizationData.strategy_library) {
        console.log('🎯 策略库:', optimizationData.strategy_library);
    }
    
    // 添加入场点优化信息
    if (optimizationData.entry_optimizer) {
        console.log('🎯 入场点优化:', optimizationData.entry_optimizer);
    }
    
    // 添加动态仓位信息
    if (optimizationData.position_sizer) {
        console.log('🎯 动态仓位:', optimizationData.position_sizer);
    }
}

/**
 * 🔄 定时刷新市场状态
 */
let marketRegimeRefreshInterval = null;

function startMarketRegimeRefresh() {
    if (marketRegimeRefreshInterval) {
        clearInterval(marketRegimeRefreshInterval);
    }
    
    console.log('🔄 启动市场状态自动刷新...');
    
    // 每30秒刷新一次
    marketRegimeRefreshInterval = setInterval(async function() {
        console.log('⏰ 定时刷新市场状态...');
        const data = await fetchMarketRegime();
        if (data) {
            updateMarketRegimeEnhanced(data);
        }
    }, 30000);
    
    // 立即刷新一次
    fetchMarketRegime().then(function(data) {
        if (data) {
            updateMarketRegimeEnhanced(data);
        }
    });
    
    console.log('✅ 市场状态自动刷新已启动');
}

/**
 * 🛑 停止市场状态刷新
 */
function stopMarketRegimeRefresh() {
    if (marketRegimeRefreshInterval) {
        clearInterval(marketRegimeRefreshInterval);
        marketRegimeRefreshInterval = null;
        console.log('🛑 市场状态自动刷新已停止');
    }
}

/**
 * 🔄 刷新策略库显示
 */
async function refreshStrategyLibrary() {
    try {
        console.log('🔄 正在刷新策略库...');
        const response = await fetch('/api/optimization/strategy_library');
        if (!response.ok) {
            throw new Error('API调用失败');
        }
        const data = await response.json();
        if (data.success) {
            console.log('🎯 策略库数据:', data);
            if (window.updateStrategyLibrary) {
                window.updateStrategyLibrary(data);
            } else if (typeof updateStrategyLibrary !== 'undefined') {
                updateStrategyLibrary(data);
            } else {
                console.warn('⚠️ 没有找到 updateStrategyLibrary 函数，尝试使用 market_regime 数据来更新');
                // 如果策略库API没有返回完整数据，我们也可以等待下一次市场状态刷新
            }
        }
    } catch (error) {
        console.error('❌ 刷新策略库失败:', error);
    }
}

/**
 * 🎯 初始化优化模块集成
 */
function initOptimizationIntegration() {
    console.log('🚀 正在初始化优化模块集成...');
    
    // 检查必要的HTML元素是否存在
    const regimeElement = document.getElementById('currentMarketRegime');
    const strategyElement = document.getElementById('currentActiveStrategy');
    
    if (!regimeElement || !strategyElement) {
        console.warn('⚠️ 市场状态显示元素未找到，等待500ms后重试...');
        // 稍后重试
        setTimeout(initOptimizationIntegration, 500);
        return;
    }
    
    console.log('✅ 市场状态显示元素已就绪');
    console.log('   - currentMarketRegime:', regimeElement);
    console.log('   - currentActiveStrategy:', strategyElement);
    
    // 先显示一个默认状态
    const defaultData = {
        regime: 'sideways',
        confidence: 0.5,
        trend_strength: 0.5,
        volatility: 0.5
    };
    
    console.log('🎯 显示默认市场状态...');
    updateMarketRegimeEnhanced(defaultData);
    
    // 启动市场状态自动刷新
    startMarketRegimeRefresh();
    
    console.log('✅ 优化模块集成初始化完成！');
}

// 导出函数供外部使用
window.OptimizationIntegration = {
    updateMarketRegimeEnhanced: updateMarketRegimeEnhanced,
    fetchMarketRegime: fetchMarketRegime,
    fetchOptimizationSummary: fetchOptimizationSummary,
    integrateOptimizationData: integrateOptimizationData,
    startMarketRegimeRefresh: startMarketRegimeRefresh,
    stopMarketRegimeRefresh: stopMarketRegimeRefresh,
    initOptimizationIntegration: initOptimizationIntegration,
    MARKET_REGIMES_CONFIG: MARKET_REGIMES_CONFIG
};

// 同时也将 initOptimizationIntegration 暴露到全局作用域，方便直接调用
window.initOptimizationIntegration = initOptimizationIntegration;
window.updateMarketRegimeEnhanced = updateMarketRegimeEnhanced;

console.log('✅ 优化模块集成脚本已加载');
