/**
 * AI 黄金交易系统 - 前端交互逻辑
 * 负责 UI 交互、数据更新和 API 通信
 */

// ============================================
// 全局状态管理
// ============================================
const AppState = {
    isRunning: false,
    systemStatus: 'ready', // ready, running, stopped, error
    autoTradingEnabled: true,  // 自动交易开关（默认启用）
    isSavingConfig: false,  // 正在保存配置标志
    config: {
        mt5: {},
        risk: {},
        stopLoss: {},
        positionSize: {},
        strategy: {}
    },
    marketData: {
        symbol: 'XAUUSD',
        price: 0,
        change: 0,
        changePercent: 0
    },
    accountInfo: {
        balance: 10000.00,
        equity: 10000.00,
        profit: 0.00,
        drawdown: 0.00
    },
    positions: [],
    trades: [],
    charts: {
        priceChart: null,
        equityChart: null
    }
};

// ============================================
// 初始化
// ============================================
document.addEventListener('DOMContentLoaded', function() {
    console.log('🚀 AI 黄金交易系统前端初始化...');
    
    // 🎯 强制展开 MT5 配置面板（使用多种方式确保生效）
    setTimeout(() => {
        const mt5Panel = document.querySelector('.accordion-item.active');
        if (mt5Panel) {
            // 方式1: 添加 active class
            mt5Panel.classList.add('active');
            
            // 方式2: 直接设置 content 的 max-height
            const content = mt5Panel.querySelector('.accordion-content');
            if (content) {
                content.style.maxHeight = '2000px';
            }
            
            console.log('✅ MT5 配置面板已强制展开');
            console.log('   Panel:', mt5Panel);
            console.log('   Content height:', content ? content.style.maxHeight : 'N/A');
        } else {
            console.error('❌ 未找到 MT5 配置面板！');
        }
    }, 100);
    
    // 初始化时钟
    updateClock();
    setInterval(updateClock, 1000);
    
    // 🔧 初始化风控表单
    setTimeout(() => {
        console.log('⏰ 延迟初始化风控表单...');
        initRiskManagementForm();
    }, 100);
    
    // 初始化自定义服务器管理
    CustomServers.init();
    
    // 🎯 初始化 MT5 账号管理
    AccountManager.init();
    
    // 加载保存的配置
    loadSavedConfig();
    
    // 🔍 调试：输出所有折叠面板状态
    setTimeout(() => {
        const panels = document.querySelectorAll('.accordion-item');
        console.log(`📊 找到 ${panels.length} 个折叠面板:`);
        panels.forEach((panel, index) => {
            const header = panel.querySelector('.accordion-header span');
            const isActive = panel.classList.contains('active');
            const content = panel.querySelector('.accordion-content');
            const contentHeight = content ? content.style.maxHeight : 'N/A';
            console.log(`   [${index}] ${header ? header.textContent : 'Unknown'} - active: ${isActive}, height: ${contentHeight}`);
        });
    }, 200);
    
    // 初始化图表
    initCharts();
    
    // 启动数据轮询
    startDataPolling();
    
    // 绑定事件
    bindEvents();
    
    // 初始化订单类型监听器
    setupOrderTypeListener();
    
    // 🎯 初始化优化模块集成（如果已加载）
    setTimeout(() => {
        initOptimizationIntegration();
    }, 500);
    
    showToast('系统初始化完成', 'info');
});

// ============================================
// 时钟更新
// ============================================
function updateClock() {
    const now = new Date();
    const timeString = now.toLocaleTimeString('zh-CN', { hour12: false });
    document.getElementById('currentTime').textContent = timeString;
}

// ============================================
// 自定义服务器管理
// ============================================
const CustomServers = {
    STORAGE_KEY: 'custom_mt5_servers',
    
    // 初始化自定义服务器输入框
    init: function() {
        const serverSelect = document.getElementById('mt5Server');
        const customInput = document.getElementById('customServerInput');
        
        if (!serverSelect || !customInput) return;
        
        // 监听服务器选择变化
        serverSelect.addEventListener('change', (e) => {
            if (e.target.value === 'custom') {
                customInput.style.display = 'block';
                customInput.focus();
            } else {
                customInput.style.display = 'none';
            }
        });
        
        // 加载保存的自定义服务器到下拉框
        this.loadToDropdown();
        
        // 如果当前值是自定义的，显示输入框
        const currentValue = serverSelect.value;
        const savedServers = this.getSavedServers();
        if (savedServers.includes(currentValue)) {
            serverSelect.value = 'custom';
            customInput.value = currentValue;
            customInput.style.display = 'block';
        }
    },
    
    // 获取保存的自定义服务器列表
    getSavedServers: function() {
        try {
            const saved = localStorage.getItem(this.STORAGE_KEY);
            return saved ? JSON.parse(saved) : [];
        } catch (e) {
            console.error('加载自定义服务器失败:', e);
            return [];
        }
    },
    
    // 保存自定义服务器
    addServer: function(serverName) {
        if (!serverName || serverName.trim() === '') {
            showToast('服务器名称不能为空', 'warning');
            return false;
        }
        
        const servers = this.getSavedServers();
        if (servers.includes(serverName)) {
            showToast('该服务器已存在', 'warning');
            return false;
        }
        
        servers.push(serverName);
        localStorage.setItem(this.STORAGE_KEY, JSON.stringify(servers));
        
        // 添加到下拉框
        this.addToDropdown(serverName);
        
        // 自动选中
        const serverSelect = document.getElementById('mt5Server');
        const customInput = document.getElementById('customServerInput');
        serverSelect.value = serverName;
        customInput.style.display = 'none';
        
        showToast(`已添加服务器：${serverName}`, 'success');
        addLog('CONFIG', 'INFO', `添加了自定义 MT5 服务器：${serverName}`);
        return true;
    },
    
    // 添加到下拉框选项
    addToDropdown: function(serverName) {
        const serverSelect = document.getElementById('mt5Server');
        if (!serverSelect) return;
        
        // 检查是否已存在
        const existing = Array.from(serverSelect.options).some(opt => opt.value === serverName);
        if (existing) return;
        
        // 创建新选项（在"自定义"选项之前）
        const customOption = Array.from(serverSelect.options).find(opt => opt.value === 'custom');
        if (customOption) {
            const newOption = document.createElement('option');
            newOption.value = serverName;
            newOption.textContent = serverName;
            serverSelect.insertBefore(newOption, customOption);
        }
    },
    
    // 从下拉框加载所有保存的服务器
    loadToDropdown: function() {
        const servers = this.getSavedServers();
        servers.forEach(server => this.addToDropdown(server));
    },
    
    // 获取当前选择的服务器（包括自定义输入）
    getCurrentServer: function() {
        const serverSelect = document.getElementById('mt5Server');
        const customInput = document.getElementById('customServerInput');
        
        if (!serverSelect) return '';
        
        if (serverSelect.value === 'custom' && customInput && customInput.style.display !== 'none') {
            return customInput.value.trim();
        }
        
        return serverSelect.value;
    }
};

// ============================================
// MT5 账号密码管理
// ============================================
const AccountManager = {
    STORAGE_KEY: 'mt5_saved_accounts',
    
    // 初始化账号管理
    init: function() {
        this.loadAccountsToSelect();
        this.bindEvents();
    },
    
    // 绑定事件
    bindEvents: function() {
        const loginSelect = document.getElementById('mt5LoginSelect');
        const loginInput = document.getElementById('mt5Login');
        const passwordInput = document.getElementById('mt5Password');
        
        if (loginSelect) {
            // 选择账号时自动填充
            loginSelect.addEventListener('change', (e) => {
                const accountName = e.target.value;
                if (accountName) {
                    const accounts = this.getSavedAccounts();
                    const account = accounts.find(acc => acc.login === accountName);
                    if (account) {
                        loginInput.value = account.login;
                        if (account.password) {
                            passwordInput.value = this.decryptPassword(account.password);
                            document.getElementById('rememberPassword').checked = true;
                        }
                        if (account.server) {
                            document.getElementById('mt5Server').value = account.server;
                        }
                    }
                }
            });
        }
        
        if (loginInput) {
            // 输入框失去焦点时保存账号
            loginInput.addEventListener('blur', () => {
                this.autoSaveAccount();
            });
        }
    },
    
    // 获取保存的账号列表
    getSavedAccounts: function() {
        try {
            const saved = localStorage.getItem(this.STORAGE_KEY);
            return saved ? JSON.parse(saved) : [];
        } catch (e) {
            console.error('加载保存的账号失败:', e);
            return [];
        }
    },
    
    // 保存账号到列表
    saveAccount: function(login, password, server) {
        if (!login || login.trim() === '') return;
        
        const accounts = this.getSavedAccounts();
        const existingIndex = accounts.findIndex(acc => acc.login === login);
        
        const accountData = {
            login: login,
            server: server || '',
            password: password ? this.encryptPassword(password) : null,
            lastUsed: new Date().toISOString()
        };
        
        if (existingIndex >= 0) {
            // 更新已有账号
            accounts[existingIndex] = accountData;
        } else {
            // 添加新账号
            accounts.push(accountData);
        }
        
        // 最多保存10个账号
        if (accounts.length > 10) {
            accounts.sort((a, b) => new Date(b.lastUsed) - new Date(a.lastUsed));
            accounts.splice(10);
        }
        
        localStorage.setItem(this.STORAGE_KEY, JSON.stringify(accounts));
        this.loadAccountsToSelect();
    },
    
    // 自动保存账号（根据记住密码选项）
    autoSaveAccount: function() {
        const loginInput = document.getElementById('mt5Login');
        const passwordInput = document.getElementById('mt5Password');
        const serverSelect = document.getElementById('mt5Server');
        const rememberCheckbox = document.getElementById('rememberPassword');
        
        if (!loginInput || !loginInput.value.trim()) return;
        
        const login = loginInput.value.trim();
        const password = rememberCheckbox && rememberCheckbox.checked ? passwordInput.value : null;
        const server = serverSelect ? serverSelect.value : '';
        
        this.saveAccount(login, password, server);
    },
    
    // 加载账号到下拉框
    loadAccountsToSelect: function() {
        const select = document.getElementById('mt5LoginSelect');
        if (!select) return;
        
        const accounts = this.getSavedAccounts();
        
        // 清空现有选项（保留第一个）
        select.innerHTML = '<option value="">— 选择已保存的账号 —</option>';
        
        // 按最后使用时间排序
        accounts.sort((a, b) => new Date(b.lastUsed) - new Date(a.lastUsed));
        
        // 添加选项
        accounts.forEach(account => {
            const option = document.createElement('option');
            option.value = account.login;
            const hasPassword = account.password ? '🔒' : '🔓';
            option.textContent = `${hasPassword} ${account.login}${account.server ? ` @ ${account.server}` : ''}`;
            select.appendChild(option);
        });
    },
    
    // 简单加密密码（Base64 + 盐值）
    encryptPassword: function(password) {
        try {
            const salt = 'MT5_SALT_2024';
            const encrypted = btoa(salt + password + salt);
            return encrypted;
        } catch (e) {
            console.error('密码加密失败:', e);
            return null;
        }
    },
    
    // 解密密码
    decryptPassword: function(encrypted) {
        try {
            const salt = 'MT5_SALT_2024';
            const decrypted = atob(encrypted);
            if (decrypted.startsWith(salt) && decrypted.endsWith(salt)) {
                return decrypted.slice(salt.length, -salt.length);
            }
            return '';
        } catch (e) {
            console.error('密码解密失败:', e);
            return '';
        }
    },
    
    // 清空所有保存的账号
    clearAll: function() {
        if (!confirm('⚠️ 确定要清空所有保存的账号吗？\n\n此操作不可恢复！')) {
            return;
        }
        
        localStorage.removeItem(this.STORAGE_KEY);
        this.loadAccountsToSelect();
        showToast('✅ 已清空所有保存的账号', 'success');
    }
};

// ============================================
// Accordion 折叠面板
// ============================================
function toggleAccordion(header) {
    const item = header.parentElement;
    const wasActive = item.classList.contains('active');
    
    // 关闭所有面板
    document.querySelectorAll('.accordion-item').forEach(i => {
        i.classList.remove('active');
    });
    
    // 如果之前未激活，则打开当前面板
    if (!wasActive) {
        item.classList.add('active');
    }
}

// ============================================
// 系统启动/停止控制
// ============================================
function toggleSystem() {
    const btn = document.getElementById('startBtn');
    const statusEl = document.getElementById('systemStatus');
    
    if (AppState.isRunning) {
        // 停止系统
        if (confirm('确定要停止交易系统吗？')) {
            AppState.isRunning = false;
            btn.innerHTML = '<i class="fas fa-play"></i><span>启动系统</span>';
            btn.classList.remove('btn-danger');
            btn.classList.add('btn-primary');
            
            statusEl.innerHTML = '<i class="fas fa-circle"></i><span>已停止</span>';
            statusEl.style.color = 'var(--text-muted)';
            
            showToast('系统已停止', 'warning');
            addLog('SYSTEM', 'INFO', '交易系统已手动停止');
            
            // 发送停止请求到后端
            sendToBackend('/api/system/stop');
        }
    } else {
        // 启动系统
        // 验证配置
        if (!validateConfig()) {
            showToast('请先完善配置参数', 'warning');
            return;
        }
        
        // 保存配置
        saveAllSettings();
        
        // 先显示"正在连接..."状态
        btn.disabled = true;
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i><span>正在连接 MT5...</span>';
        statusEl.innerHTML = '<i class="fas fa-circle"></i><span>正在连接...</span>';
        statusEl.style.color = 'var(--warning-color)';
        
        // 发送启动请求到后端
        sendToBackend('/api/system/start', {
            config: collectAllConfig()
        })
        .then(response => {
            if (response && response.success) {
                // 启动成功
                AppState.isRunning = true;
                btn.disabled = false;
                btn.innerHTML = '<i class="fas fa-stop"></i><span>停止系统</span>';
                btn.classList.remove('btn-primary');
                btn.classList.add('btn-danger');
                
                statusEl.innerHTML = '<i class="fas fa-circle"></i><span>运行中</span>';
                statusEl.style.color = 'var(--success-color)';
                
                showToast('系统启动成功', 'success');
                addLog('SYSTEM', 'INFO', '交易系统已启动 - MT5 已连接');
                
                // 检查 MT5 连接状态
                checkMT5Status();
            } else {
                // 启动失败
                btn.disabled = false;
                btn.innerHTML = '<i class="fas fa-play"></i><span>启动系统</span>';
                btn.classList.remove('btn-danger');
                btn.classList.add('btn-primary');
                
                statusEl.innerHTML = '<i class="fas fa-circle"></i><span>启动失败</span>';
                statusEl.style.color = 'var(--danger-color)';
                
                const errorMsg = response ? (response.error || response.message || '未知错误') : '服务器无响应';
                showToast('MT5 连接失败：' + errorMsg, 'error');
                addLog('SYSTEM', 'ERROR', 'MT5 连接失败：' + errorMsg);
            }
        })
        .catch(error => {
            // 网络错误
            btn.disabled = false;
            btn.innerHTML = '<i class="fas fa-play"></i><span>启动系统</span>';
            btn.classList.remove('btn-danger');
            btn.classList.add('btn-primary');
            
            statusEl.innerHTML = '<i class="fas fa-circle"></i><span>连接错误</span>';
            statusEl.style.color = 'var(--danger-color)';
            
            showToast('网络错误：' + error.message, 'error');
            addLog('SYSTEM', 'ERROR', '网络错误：' + error.message);
        });
    }
}

/**
 * 检查 MT5 连接状态
 */
function checkMT5Status() {
    fetch('/api/system/status')
        .then(res => res.json())
        .then(status => {
            if (status.mt5_connected) {
                addLog('MT5', 'INFO', 'MT5 连接正常');
            } else {
                addLog('MT5', 'WARNING', 'MT5 未连接，账户数据可能不准确');
                showToast('警告：MT5 未连接，显示的是模拟数据', 'warning');
            }
        })
        .catch(err => {
            console.error('获取 MT5 状态失败:', err);
        });
}

// ============================================
// 配置管理
// ============================================
function collectAllConfig() {
    const config = {
        mt5: getFormValues('mt5ConfigForm'),
        risk: getFormValues('riskConfigForm'),
        stopLoss: getFormValues('stopLossConfigForm'),
        positionSize: getFormValues('positionSizeConfigForm'),
        strategy: getFormValues('strategyConfigForm')
    };
    
    // 🎯 新增: 收集智能挂单配置
    const pendingLifetime = document.getElementById('pendingOrderLifetime');
    const pendingCheckInterval = document.getElementById('pendingOrderCheckInterval');
    
    if (pendingLifetime && pendingCheckInterval) {
        // 确保 risk 对象存在
        if (!config.risk) {
            config.risk = {};
        }
        config.risk.pending_order_lifetime_minutes = parseInt(pendingLifetime.value) || 60;
        config.risk.pending_order_check_interval = parseInt(pendingCheckInterval.value) || 30;
    }
    
    // 转换数据类型
    // MT5 login 必须是整数
    if (config.mt5 && config.mt5.login) {
        config.mt5.login = parseInt(config.mt5.login);
    }
    
    convertNumberFields(config.risk, [
        'profit_target', 'max_loss', 'forced_liquidation', 'warning_drawdown',
        'per_trade_max_loss', 'risk_per_trade', 'max_position_pct',
        'pending_order_lifetime_minutes', 'pending_order_check_interval',  // 🎯 新增
        'max_positions', 'max_position_volume',  // 🎯 持仓限制配置
        'max_daily_trades'  // 🎯 每日最大交易次数
    ]);
    
    convertNumberFields(config.stopLoss, [
        'trailing_activation', 'trailing_percent',
        'max_holding_minutes', 'expected_move_minutes',
        'atr_multiplier', 'atr_period'
    ]);
    
    return config;
}

function getFormValues(formId) {
    const form = document.getElementById(formId);
    const formData = new FormData(form);
    const values = {};
    
    for (let [key, value] of formData.entries()) {
        // 处理 checkbox
        const input = form.querySelector(`[name="${key}"]`);
        if (input && input.type === 'checkbox') {
            values[key] = input.checked;
        } else {
            values[key] = value;
        }
    }
    
    // 特殊处理：MT5 服务器（支持自定义输入）
    if (formId === 'mt5ConfigForm') {
        const currentServer = CustomServers.getCurrentServer();
        if (currentServer) {
            values.server = currentServer;
        }
    }
    
    return values;
}

function convertNumberFields(obj, fields) {
    fields.forEach(field => {
        if (obj[field] !== undefined) {
            obj[field] = parseFloat(obj[field]);
        }
    });
}

function saveAllSettings() {
    const config = collectAllConfig();
    
    // 保存到 localStorage
    localStorage.setItem('aiTradingConfig', JSON.stringify(config));
    
    // 显示正在保存和测试连接的提示
    showToast('正在保存配置并测试 MT5 连接...', 'info');
    
    // 发送到后端保存并测试连接
    sendToBackend('/api/config/save', config)
        .then(response => {
            if (response && response.success) {
                // 检查是否有连接测试结果
                if (response.test_result) {
                    if (response.test_result.connected) {
                        showToast(`配置已保存 - MT5 连接成功！账户：${response.test_result.account_login}`, 'success');
                        addLog('CONFIG', 'INFO', `MT5 连接成功 - 账户：${response.test_result.account_login}, 服务器：${response.test_result.server}`);
                        
                        // 显示账户信息
                        if (response.test_result.account_balance) {
                            addLog('MT5', 'INFO', `账户余额：$${response.test_result.account_balance.toFixed(2)}`);
                        }
                    } else {
                        const errorMsg = response.test_result.error || '连接失败';
                        showToast(`配置已保存 - MT5 连接失败：${errorMsg}`, 'error');
                        addLog('CONFIG', 'ERROR', `MT5 连接失败：${errorMsg}`);
                        
                        // 提供详细建议
                        if (errorMsg.includes('Authorization failed') || errorMsg.includes('授权失败')) {
                            addLog('SYSTEM', 'WARNING', '请检查：1) 账号是否正确 2) 密码是否正确（注意大小写和特殊字符）3) 服务器名称是否匹配');
                        } else if (errorMsg.includes('timeout') || errorMsg.includes('超时')) {
                            addLog('SYSTEM', 'WARNING', '连接超时，请检查：1) MT5 终端是否运行 2) 网络连接是否正常');
                        }
                    }
                } else {
                    showToast('配置已保存', 'success');
                    addLog('CONFIG', 'INFO', '用户保存了配置参数');
                }
            } else {
                const errorMsg = response ? (response.error || response.message) : '未知错误';
                showToast('保存失败：' + errorMsg, 'error');
            }
        })
        .catch(err => {
            console.error('保存配置失败:', err);
            showToast('网络错误，配置保存到本地', 'warning');
        });
}

function loadSavedConfig() {
    const saved = localStorage.getItem('aiTradingConfig');
    if (saved) {
        try {
            const config = JSON.parse(saved);
            setFormValues('mt5ConfigForm', config.mt5);
            setFormValues('riskConfigForm', config.risk);
            setFormValues('stopLossConfigForm', config.stopLoss);
            setFormValues('positionSizeConfigForm', config.positionSize);
            setFormValues('strategyConfigForm', config.strategy);
            
            // 🎯 新增: 加载智能挂单配置
            if (config.risk) {
                const pendingLifetime = document.getElementById('pendingOrderLifetime');
                const pendingCheckInterval = document.getElementById('pendingOrderCheckInterval');
                
                if (pendingLifetime && config.risk.pending_order_lifetime_minutes) {
                    pendingLifetime.value = config.risk.pending_order_lifetime_minutes;
                }
                if (pendingCheckInterval && config.risk.pending_order_check_interval) {
                    pendingCheckInterval.value = config.risk.pending_order_check_interval;
                }
            }
            
            // 监听仓位计算方法变化
            setupPositionSizingListener();
            
            console.log('✅ 配置已从 localStorage 加载');
        } catch (e) {
            console.error('加载配置失败:', e);
        }
    }
    
    // 🎯 新增: 从 API 获取最新的风控配置并同步到表单
    syncRiskConfigFromAPI();
}

function setFormValues(formId, values) {
    if (!values) return;
    
    const form = document.getElementById(formId);
    for (let [key, value] of Object.entries(values)) {
        const input = form.querySelector(`[name="${key}"]`);
        if (input) {
            if (input.type === 'checkbox') {
                input.checked = value === true || value === 'true';
            } else {
                // 特殊处理：MT5 服务器（支持自定义输入）
                if (formId === 'mt5ConfigForm' && key === 'server') {
                    const customInput = document.getElementById('customServerInput');
                    const serverSelect = document.getElementById('mt5Server');
                    
                    // 检查是否是已保存的自定义服务器
                    const savedServers = CustomServers.getSavedServers();
                    if (savedServers.includes(value)) {
                        serverSelect.value = value;
                        if (customInput) customInput.style.display = 'none';
                    } else {
                        // 新的自定义服务器
                        serverSelect.value = 'custom';
                        if (customInput) {
                            customInput.value = value;
                            customInput.style.display = 'block';
                        }
                    }
                } else {
                    input.value = value;
                }
            }
        }
    }
}

function validateConfig() {
    // 演示模式：跳过配置验证
    if (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1') {
        console.log('[演示模式] 跳过配置验证');
        return true;
    }
    
    // 检查 MT5 配置
    const login = document.getElementById('mt5Login').value;
    const password = document.getElementById('mt5Password').value;
    const server = CustomServers.getCurrentServer();
    
    if (!login || login === '12345678') {
        showToast('请填写正确的 MT5 登录账号', 'error');
        openAccordion('mt5ConfigForm');
        return false;
    }
    
    if (!password) {
        showToast('请填写 MT5 密码', 'error');
        openAccordion('mt5ConfigForm');
        return false;
    }
    
    if (!server || server === '' || server === 'custom') {
        showToast('请选择或输入 MT5 服务器', 'error');
        openAccordion('mt5ConfigForm');
        return false;
    }
    
    // 检查风控配置
    const profitTarget = parseFloat(document.getElementById('dailyProfitTarget').value);
    const maxLoss = parseFloat(document.getElementById('dailyMaxLoss').value);
    
    if (profitTarget <= 0) {
        showToast('日盈利目标必须大于 0', 'error');
        openAccordion('riskConfigForm');
        return false;
    }
    
    if (maxLoss <= 0) {
        showToast('日最大回撤必须大于 0', 'error');
        openAccordion('riskConfigForm');
        return false;
    }
    
    return true;
}

function openAccordion(formId) {
    const form = document.getElementById(formId);
    const accordionItem = form.closest('.accordion-item');
    if (accordionItem) {
        accordionItem.classList.add('active');
    }
}

function setupPositionSizingListener() {
    const methodSelect = document.getElementById('positionSizingMethod');
    if (methodSelect) {
        methodSelect.addEventListener('change', function() {
            const kellyOptions = document.querySelector('.kelly-options');
            const fixedOptions = document.querySelector('.fixed-options');
            
            if (this.value === 'kelly') {
                kellyOptions.style.display = 'block';
                fixedOptions.style.display = 'none';
            } else {
                kellyOptions.style.display = 'none';
                fixedOptions.style.display = 'block';
            }
        });
    }
}

// ============================================
// 数据更新
// ============================================
function updateAccountInfo(info) {
    // 数据验证
    if (!info) {
        console.warn('[updateAccountInfo] 收到空数据，使用默认值');
        info = {
            balance: 10000.00,
            equity: 10000.00,
            profit: 0.00,
            drawdown: 0.00,
            daily_pnl_pct: 0.00,
            trade_count: 0,
            max_daily_trades: 5,
            remaining_trades: 5
        };
    }
    
    // 确保所有字段都是有效数字
    info.balance = (typeof info.balance === 'number' && !isNaN(info.balance)) ? info.balance : 10000.00;
    info.equity = (typeof info.equity === 'number' && !isNaN(info.equity)) ? info.equity : 10000.00;
    info.profit = (typeof info.profit === 'number' && !isNaN(info.profit)) ? info.profit : 0.00;
    info.drawdown = (typeof info.drawdown === 'number' && !isNaN(info.drawdown)) ? info.drawdown : 0.00;
    info.daily_pnl_pct = (typeof info.daily_pnl_pct === 'number' && !isNaN(info.daily_pnl_pct)) ? info.daily_pnl_pct : 0.00;
    info.trade_count = (typeof info.trade_count === 'number' && !isNaN(info.trade_count)) ? info.trade_count : 0;
    info.remaining_trades = (typeof info.remaining_trades === 'number' && !isNaN(info.remaining_trades)) ? info.remaining_trades : 5;
    
    AppState.accountInfo = info;
    
    // 更新显示
    document.getElementById('accountBalance').textContent = formatCurrency(info.balance);
    document.getElementById('accountEquity').textContent = formatCurrency(info.equity);
    
    // 🎯 第三阶段修复: 显示当日盈亏(美元)，而非浮动盈亏
    const dailyPnlUSD = info.balance * info.daily_pnl_pct;
    const profitEl = document.getElementById('dailyProfit');
    profitEl.textContent = formatCurrency(dailyPnlUSD);
    profitEl.className = 'card-value ' + (dailyPnlUSD >= 0 ? 'text-success' : 'text-danger');
    
    // 🎯 第三阶段修复: 显示基于峰值的真实回撤
    const drawdownEl = document.getElementById('currentDrawdown');
    drawdownEl.textContent = formatPercent(info.drawdown);
    
    // 🎯 第三阶段修复: 显示交易次数
    const tradeCountEl = document.getElementById('tradeCount');
    if (tradeCountEl) {
        tradeCountEl.textContent = `${info.trade_count} / ${info.max_daily_trades}`;
    }
    
    // 🆕 新增: 显示账户累计盈亏
    const cumulativeProfitEl = document.getElementById('cumulativeProfit');
    if (cumulativeProfitEl && info.cumulative_profit !== undefined) {
        cumulativeProfitEl.textContent = formatCurrency(info.cumulative_profit);
        cumulativeProfitEl.className = 'card-value ' + (info.cumulative_profit >= 0 ? 'text-success' : 'text-danger');
    }
    
    // 更新风险状态
    updateRiskStatus(info);
}

function updateRiskStatus(accountInfo) {
    const profitTarget = parseFloat(document.getElementById('dailyProfitTarget').value) / 100;
    const maxLoss = parseFloat(document.getElementById('dailyMaxLoss').value) / 100;
    
    // 🎯 第三阶段修复: 使用 daily_pnl_pct 而非 profit/balance
    const profitProgress = Math.min(100, accountInfo.daily_pnl_pct / profitTarget * 100);
    const lossProgress = Math.min(100, accountInfo.drawdown / maxLoss * 100);
    
    // 更新进度条
    document.getElementById('profitTargetProgress').style.width = profitProgress + '%';
    document.getElementById('profitTargetValue').textContent = 
        `${formatPercent(accountInfo.daily_pnl_pct)} / ${formatPercent(profitTarget)}`;
    
    document.getElementById('lossBudgetProgress').style.width = (100 - lossProgress) + '%';
    document.getElementById('lossBudgetValue').textContent = 
        `${formatPercent(maxLoss - accountInfo.drawdown)}`;
    
    // 更新风险等级
    const badge = document.getElementById('riskLevelBadge');
    let riskLevel = 'NORMAL';
    
    if (accountInfo.drawdown >= maxLoss) {
        riskLevel = 'FORCE_LIQUIDATION';
    } else if (accountInfo.drawdown >= maxLoss * 0.8) {
        riskLevel = 'DANGER';
    } else if (accountInfo.drawdown >= maxLoss * 0.5) {
        riskLevel = 'WARNING';
    }
    
    badge.textContent = riskLevel;
    badge.className = 'risk-level-badge ' + riskLevel;
}



function updatePositions(positions) {
    AppState.positions = positions;
    
    const tbody = document.getElementById('positionsTableBody');
    
    if (!positions || positions.length === 0) {
        tbody.innerHTML = '<tr><td colspan="10" class="empty-state">暂无持仓</td></tr>';
        return;
    }
    
    tbody.innerHTML = positions.map(pos => `
        <tr>
            <td>#${pos.ticket}</td>
            <td>${pos.symbol}</td>
            <td><span class="position-badge ${pos.type}">${pos.type}</span></td>
            <td>${pos.volume}</td>
            <td>${pos.price_open.toFixed(2)}</td>
            <td>${pos.price_current.toFixed(2)}</td>
            <td>${pos.sl > 0 ? pos.sl.toFixed(2) : '-'}</td>
            <td>${pos.tp > 0 ? pos.tp.toFixed(2) : '-'}</td>
            <td class="${pos.profit >= 0 ? 'profit-positive' : 'profit-negative'}">
                $${pos.profit.toFixed(2)}
            </td>
            <td>
                <button class="btn-sm btn-danger" onclick="closePosition(${pos.ticket})">
                    <i class="fas fa-times"></i>
                </button>
            </td>
        </tr>
    `).join('');
}

function updateTrades(trades) {
    AppState.trades = trades;
    
    const tbody = document.getElementById('tradesTableBody');
    
    if (!trades || trades.length === 0) {
        tbody.innerHTML = '<tr><td colspan="8" class="empty-state">暂无交易记录</td></tr>';
        return;
    }
    
    tbody.innerHTML = trades.map(trade => {
        // 🎯 修复: 适配实际API返回的字段结构
        const action = trade.action || 'UNKNOWN';
        const symbol = trade.symbol || '-';
        const volume = trade.volume || 0;
        const entryPrice = trade.price || 0;
        const sl = trade.sl || 0;
        const tp = trade.tp || 0;
        const ticket = trade.ticket || '-';
        const confidence = trade.confidence ? (trade.confidence * 100).toFixed(1) : '-';
        const orderType = trade.order_type || 'market';
        const timeStr = trade.time ? new Date(trade.time).toLocaleString('zh-CN') : '-';
        
        // 判断订单类型显示
        const typeBadge = orderType === 'limit' ? 
            `<span class="position-badge SELL">限价单</span>` : 
            `<span class="position-badge BUY">市价单</span>`;
        
        // 判断方向颜色
        const directionClass = action.includes('BUY') ? 'text-success' : 
                              action.includes('SELL') ? 'text-danger' : '';
        
        return `
        <tr>
            <td>${timeStr}</td>
            <td>${symbol}</td>
            <td><span class="position-badge ${action}">${action}</span></td>
            <td>${volume.toFixed(2)}</td>
            <td>${entryPrice.toFixed(2)}</td>
            <td>SL:${sl.toFixed(0)} / TP:${tp.toFixed(0)}</td>
            <td>${typeBadge}</td>
            <td title="置信度: ${confidence}%">${ticket}</td>
        </tr>
        `;
    }).join('');
}

// ============================================
// 图表
// ============================================
function initCharts() {
    // 价格图表
    const priceCtx = document.getElementById('priceChart').getContext('2d');
    AppState.charts.priceChart = new Chart(priceCtx, {
        type: 'line',
        data: {
            labels: [],
            datasets: [{
                label: 'XAUUSD 价格',
                data: [],
                borderColor: '#4f46e5',
                backgroundColor: 'rgba(79, 70, 229, 0.1)',
                borderWidth: 2,
                fill: true,
                tension: 0.4,
                pointRadius: 0
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: {
                intersect: false,
                mode: 'index'
            },
            plugins: {
                legend: {
                    display: false
                }
            },
            scales: {
                x: {
                    grid: {
                        color: 'rgba(255, 255, 255, 0.05)'
                    },
                    ticks: {
                        color: '#cbd5e1'
                    }
                },
                y: {
                    grid: {
                        color: 'rgba(255, 255, 255, 0.05)'
                    },
                    ticks: {
                        color: '#cbd5e1'
                    }
                }
            }
        }
    });
    
    // 权益曲线图表
    const equityCtx = document.getElementById('equityChart').getContext('2d');
    AppState.charts.equityChart = new Chart(equityCtx, {
        type: 'line',
        data: {
            labels: [],
            datasets: [{
                label: '账户净值',
                data: [],
                borderColor: '#10b981',
                backgroundColor: (context) => {
                    const ctx = context.chart.ctx;
                    const gradient = ctx.createLinearGradient(0, 0, 0, 400);
                    gradient.addColorStop(0, 'rgba(16, 185, 129, 0.3)');
                    gradient.addColorStop(1, 'rgba(16, 185, 129, 0.05)');
                    return gradient;
                },
                borderWidth: 3,
                fill: true,
                tension: 0.3,
                pointRadius: 4,
                pointBackgroundColor: '#10b981',
                pointBorderColor: '#fff',
                pointBorderWidth: 2,
                pointHoverRadius: 6
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: {
                mode: 'index',
                intersect: false
            },
            plugins: {
                legend: {
                    display: false
                },
                tooltip: {
                    backgroundColor: 'rgba(0, 0, 0, 0.8)',
                    titleColor: '#fff',
                    bodyColor: '#fff',
                    borderColor: '#10b981',
                    borderWidth: 1,
                    padding: 12,
                    displayColors: false,
                    callbacks: {
                        label: function(context) {
                            const value = context.parsed.y;
                            return `净值: $${value.toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2})}`;
                        }
                    }
                }
            },
            scales: {
                x: {
                    grid: {
                        color: 'rgba(255, 255, 255, 0.05)',
                        drawBorder: false
                    },
                    ticks: {
                        color: '#cbd5e1',
                        maxRotation: 45,
                        minRotation: 45
                    }
                },
                y: {
                    grid: {
                        color: 'rgba(255, 255, 255, 0.05)',
                        drawBorder: false
                    },
                    ticks: {
                        color: '#cbd5e1',
                        callback: function(value) {
                            return '$' + value.toLocaleString();
                        }
                    },
                    // ✅ 不强制从0开始，让Chart.js自动调整范围
                    beginAtZero: false
                }
            }
        }
    });
    
    // 从后端获取真实数据
    updatePriceChartFromMT5('H4');
    updateEquityChartFromAccount();
}

function updatePriceChartDemo() {
    // 生成模拟数据（已废弃，保留用于兼容）
    const labels = [];
    const data = [];
    let basePrice = 2035;
    
    for (let i = 0; i < 100; i++) {
        const time = new Date();
        time.setMinutes(time.getMinutes() - (100 - i) * 5);
        labels.push(time.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }));
        
        basePrice += (Math.random() - 0.5) * 5;
        data.push(basePrice);
    }
    
    AppState.charts.priceChart.data.labels = labels;
    AppState.charts.priceChart.data.datasets[0].data = data;
    AppState.charts.priceChart.update();
}

/**
 * 从 MT5 获取真实价格数据并更新图表
 */
async function updatePriceChartFromMT5(timeframe = 'H4') {
    try {
        const response = await fetch(`/api/market/history?symbol=XAUUSD&timeframe=${timeframe}&bars=100`);
        const historyData = await response.json();
        
        if (response.ok && Array.isArray(historyData) && historyData.length > 0) {
            const labels = [];
            const prices = [];
            
            historyData.forEach(bar => {
                const date = new Date(bar.time * 1000);
                labels.push(date.toLocaleTimeString('zh-CN', { 
                    month: '2-digit', 
                    day: '2-digit',
                    hour: '2-digit', 
                    minute: '2-digit' 
                }));
                prices.push(bar.close);
            });
            
            AppState.charts.priceChart.data.labels = labels;
            AppState.charts.priceChart.data.datasets[0].data = prices;
            AppState.charts.priceChart.update();
            console.log(`✅ XAUUSD ${timeframe} 价格图表已更新（真实数据）`);
        } else {
            console.warn('⚠️ 未获取到历史数据，显示空图表');
            // ❌ 不再使用模拟数据
            // updatePriceChartDemo();
            
            // 显示提示信息
            AppState.charts.priceChart.data.labels = ['等待数据...'];
            AppState.charts.priceChart.data.datasets[0].data = [0];
            AppState.charts.priceChart.update();
        }
    } catch (error) {
        console.error('❌ 获取历史数据失败:', error);
        // ❌ 不再使用模拟数据
        // updatePriceChartDemo();
        
        // 显示错误提示
        AppState.charts.priceChart.data.labels = ['加载失败'];
        AppState.charts.priceChart.data.datasets[0].data = [0];
        AppState.charts.priceChart.update();
    }
}

/**
 * 从账户信息更新权益曲线
 */
async function updateEquityChartFromAccount() {
    try {
        // 🎯 获取权益历史数据（添加时间戳防止缓存）
        const timestamp = new Date().getTime();
        const response = await fetch(`/api/account/equity-history?t=${timestamp}`);
        const historyData = await response.json();
        
        if (response.ok && historyData.success && historyData.data && historyData.data.length > 0) {
            // ✅ 调试：打印完整数据
            console.log('=== 权益曲线数据调试 ===');
            console.log('数据点数量:', historyData.count);
            console.log('数据来源:', historyData.source || '未知');
            console.log('当前余额:', historyData.current_balance);
            console.log('当前净值:', historyData.current_equity);
            console.log('标签:', historyData.labels);
            console.log('数据:', historyData.data);
            console.log('第一个点:', historyData.data[0]);
            console.log('最后一个点:', historyData.data[historyData.data.length - 1]);
            console.log('最小值:', Math.min(...historyData.data));
            console.log('最大值:', Math.max(...historyData.data));
            console.log('========================');
            
            // 使用真实数据绘制曲线
            AppState.charts.equityChart.data.labels = historyData.labels;
            AppState.charts.equityChart.data.datasets[0].data = historyData.data;
            AppState.charts.equityChart.update();
            
            console.log(`✅ 权益曲线已更新 - ${historyData.count}个数据点`);
            console.log(`📊 数据来源: ${historyData.source || '未知'}`);
            
            // 显示额外信息
            if (historyData.current_balance && historyData.current_equity) {
                console.log(`💰 当前余额: $${historyData.current_balance.toLocaleString()}`);
                console.log(`💵 当前净值: $${historyData.current_equity.toLocaleString()}`);
                
                // 计算总盈亏
                if (historyData.data.length >= 2) {
                    const firstValue = historyData.data[0];
                    const lastValue = historyData.data[historyData.data.length - 1];
                    const totalChange = lastValue - firstValue;
                    const changePercent = (totalChange / firstValue * 100).toFixed(2);
                    const changeSymbol = totalChange >= 0 ? '+' : '';
                    console.log(`📈 期间变化: ${changeSymbol}$${totalChange.toFixed(2)} (${changeSymbol}${changePercent}%)`);
                }
            }
            
            if (historyData.note) {
                console.log(`ℹ️ ${historyData.note}`);
            }
        } else {
            // 降级方案：使用当前余额
            console.warn('⚠️ 未获取到历史数据，使用当前余额');
            const accountResponse = await fetch('/api/account/info');
            const accountInfo = await accountResponse.json();
            
            if (accountResponse.ok && accountInfo.balance) {
                const labels = ['当前'];
                const data = [accountInfo.equity || accountInfo.balance];
                
                AppState.charts.equityChart.data.labels = labels;
                AppState.charts.equityChart.data.datasets[0].data = data;
                AppState.charts.equityChart.update();
            }
        }
    } catch (error) {
        console.error('❌ 获取权益历史失败:', error);
        
        // 错误降级：使用模拟数据
        updateEquityChartDemo();
    }
}

function updateEquityChartDemo() {
    const labels = [];
    const data = [];
    let equity = 10000;
    
    for (let i = 0; i < 30; i++) {
        labels.push(`Day ${i + 1}`);
        equity += (Math.random() - 0.45) * 250;
        data.push(equity);
    }
    
    AppState.charts.equityChart.data.labels = labels;
    AppState.charts.equityChart.data.datasets[0].data = data;
    AppState.charts.equityChart.update();
}

function updateChart(timeframe) {
    // 更新按钮状态
    document.querySelectorAll('.chart-controls .btn-sm').forEach(btn => {
        btn.classList.remove('active');
    });
    event.target.classList.add('active');
    
    showToast(`切换到 ${timeframe} 周期`, 'info');
    addLog('CHART', 'INFO', `用户切换到 ${timeframe} 周期`);
    
    // 从后端获取真实数据
    updatePriceChartFromMT5(timeframe);
}

// ============================================
// 日志系统
// ============================================
function addLog(source, level, message) {
    const container = document.getElementById('logContainer');
    const now = new Date();
    const timeStr = `[${now.toLocaleTimeString('zh-CN', { hour12: false })}]`;
    
    const logEntry = document.createElement('div');
    logEntry.className = 'log-entry';
    logEntry.innerHTML = `
        <span class="log-time">${timeStr}</span>
        <span class="log-level ${level}">${level}</span>
        <span class="log-message">[${source}] ${message}</span>
    `;
    
    container.insertBefore(logEntry, container.firstChild);
    
    // 限制日志数量
    while (container.children.length > 100) {
        container.removeChild(container.lastChild);
    }
}

function clearLogs() {
    document.getElementById('logContainer').innerHTML = '';
    showToast('日志已清空', 'info');
}

// ============================================
// 交易操作
// ============================================
function closePosition(ticket) {
    showConfirmModal(
        '确认平仓',
        `确定要平掉持仓 #${ticket} 吗？`,
        () => {
            sendToBackend('/api/position/close', { ticket })
                .then(response => {
                    if (response?.success) {
                        showToast('平仓成功', 'success');
                        addLog('TRADE', 'INFO', `平仓 #${ticket} 成功`);
                    } else {
                        showToast('平仓失败：' + (response?.error || '未知错误'), 'error');
                    }
                });
        }
    );
}

function closeAllPositions() {
    showConfirmModal(
        '全部平仓',
        '确定要平掉所有持仓吗？此操作不可撤销！',
        () => {
            sendToBackend('/api/position/close-all')
                .then(response => {
                    if (response?.success) {
                        showToast('已全部平仓', 'success');
                        addLog('TRADE', 'INFO', '用户执行了全部平仓');
                    } else {
                        showToast('平仓失败：' + (response?.error || '未知错误'), 'error');
                    }
                });
        }
    );
}

function exportTrades() {
    const csv = generateTradesCSV();
    downloadFile(csv, 'trades_' + new Date().toISOString().split('T')[0] + '.csv', 'text/csv');
    showToast('交易记录已导出', 'success');
}

function generateTradesCSV() {
    if (!AppState.trades || AppState.trades.length === 0) {
        return '时间，品种，方向，手数，入场价，出场价，盈亏，状态\n';
    }
    
    let csv = '时间，品种，方向，手数，入场价，出场价，盈亏，状态\n';
    AppState.trades.forEach(trade => {
        csv += `${trade.time},${trade.symbol},${trade.type},${trade.volume},` +
               `${trade.entry_price},${trade.exit_price || ''},${trade.profit},` +
               `${trade.closed ? '已平仓' : '持仓中'}\n`;
    });
    
    return csv;
}

function downloadFile(content, filename, type) {
    const blob = new Blob([content], { type });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
}

// ============================================
// 模态框
// ============================================
function showConfirmModal(title, message, onConfirm) {
    document.getElementById('modalTitle').textContent = title;
    document.getElementById('modalMessage').textContent = message;
    document.getElementById('confirmModal').classList.add('show');
    
    const confirmBtn = document.getElementById('modalConfirmBtn');
    confirmBtn.onclick = () => {
        closeModal();
        onConfirm();
    };
}

function closeModal() {
    document.getElementById('confirmModal').classList.remove('show');
}

// ============================================
// Toast 通知
// ============================================
function showToast(message, type = 'info', duration = 3000) {
    const container = document.getElementById('toastContainer');
    
    console.log('🔔 显示 Toast:', { message, type, duration, container });
    
    if (!container) {
        console.error('❌ Toast 容器不存在！请检查 HTML 中是否有 <div id="toastContainer"></div>');
        // 降级方案：使用 alert
        alert(message);
        return;
    }
    
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    
    const iconMap = {
        success: 'fa-check-circle',
        error: 'fa-exclamation-circle',
        warning: 'fa-exclamation-triangle',
        info: 'fa-info-circle'
    };
    
    toast.innerHTML = `
        <i class="fas ${iconMap[type]}"></i>
        <span>${message}</span>
    `;
    
    container.appendChild(toast);
    console.log('✅ Toast 已添加到容器');
    
    // 指定时间后自动移除
    setTimeout(() => {
        toast.style.animation = 'slideIn 0.3s ease-out reverse';
        setTimeout(() => toast.remove(), 300);
    }, duration);
}

// ============================================
// 工具函数
// ============================================

// 🎯 新增: 从 API 同步风控配置到表单
function syncRiskConfigFromAPI() {
    fetch('/api/system/status')
        .then(res => res.json())
        .then(data => {
            if (data.risk && data.risk.report) {
                const report = data.risk.report;
                
                // 同步 max_daily_trades
                const maxDailyTradesEl = document.getElementById('maxDailyTrades');
                if (maxDailyTradesEl && report.max_daily_trades) {
                    maxDailyTradesEl.value = report.max_daily_trades;
                    console.log(`✅ 同步 max_daily_trades: ${report.max_daily_trades}`);
                }
                
                // 同步其他风控参数
                const profitTargetEl = document.getElementById('dailyProfitTarget');
                if (profitTargetEl && report.profit_target) {
                    profitTargetEl.value = parseFloat(report.profit_target) * 100;
                }
                
                const maxLossEl = document.getElementById('dailyMaxLoss');
                if (maxLossEl && report.max_loss) {
                    maxLossEl.value = parseFloat(report.max_loss) * 100;
                }
                
                console.log('✅ 风控配置已从 API 同步');
            }
        })
        .catch(err => {
            console.warn('⚠️ 从 API 同步风控配置失败:', err);
        });
}

// 📱 切换侧边栏（移动端）
function toggleSidebar() {
    const sidebar = document.querySelector('.sidebar');
    const overlay = document.querySelector('.sidebar-overlay');
    
    if (sidebar) {
        const isShowing = sidebar.classList.toggle('show');
        
        // 显示/隐藏遮罩层
        if (overlay) {
            overlay.style.display = isShowing ? 'block' : 'none';
        }
        
        console.log('📱 Sidebar toggled:', isShowing ? '显示' : '隐藏');
    }
}

// 导出到全局
window.toggleSidebar = toggleSidebar;
function formatCurrency(value) {
    // 处理 undefined, null, NaN 等情况
    if (value === undefined || value === null || isNaN(value)) {
        console.warn('[formatCurrency] 无效的值:', value, '使用默认值 0');
        value = 0;
    }
    return '$' + Number(value).toFixed(2).replace(/\d(?=(\d{3})+\.)/g, '$&,');
}

function formatPercent(value) {
    // 处理 undefined, null, NaN 等情况
    if (value === undefined || value === null || isNaN(value)) {
        console.warn('[formatPercent] 无效的值:', value, '使用默认值 0');
        value = 0;
    }
    return (Number(value) * 100).toFixed(2) + '%';
}

// ============================================
// 后端 API 通信
// ============================================
async function sendToBackend(endpoint, data = {}) {
    try {
        // 根据端点选择正确的方法
        const method = (endpoint === '/api/account/info' || endpoint === '/api/positions') ? 'GET' : 'POST';
        
        const response = await fetch(endpoint, {
            method: method,
            headers: {
                'Content-Type': 'application/json'
            },
            body: method === 'POST' ? JSON.stringify(data) : null
        });
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        return await response.json();
    } catch (error) {
        console.error('API 调用失败:', error);
        // 如果是演示模式，返回模拟响应
        return simulateBackendResponse(endpoint, data);
    }
}

function simulateBackendResponse(endpoint, data) {
    // 模拟后端响应（演示用）
    console.log('[模拟后端]', endpoint, data);
    
    return Promise.resolve({
        success: true,
        message: '演示模式 - 未连接真实后端'
    });
}

// ============================================
// 数据轮询
// ============================================
function startDataPolling() {
    // 🎯 立即获取自动交易状态
    fetchAutoTradingStatus();
    
    // 🎯 新增: 立即获取今日交易记录
    pollTrades();
    
    // 🔧 新增: 自动分析轮询定时器
    let autoAnalysisTimer = null;
    
    // 每 5 秒更新一次数据
    setInterval(() => {
        if (AppState.isRunning) {
            pollAccountInfo();
            pollPositions();
            pollTrades();  // 🎯 新增: 轮询交易记录
        }
    }, 5000);
    
    // 🔧 新增: 自动分析定时器（每 60 秒运行一次分析）
    setInterval(() => {
        if (AppState.isRunning && AppState.autoTradingEnabled) {
            console.log('🔄 自动交易: 运行定时分析...');
            addLog('SYSTEM', 'INFO', '执行定时分析...');
            // 静默运行分析（不显示loading）
            runAnalysisSilent();
        }
    }, 60000);
}

// 🔧 新增: 静默运行分析（不显示loading，不显示toast）
async function runAnalysisSilent() {
    try {
        const response = await fetch('/api/analysis/run');
        const result = await response.json();
        
        if (response.ok && result.success) {
            console.log('✅ 自动分析完成:', result.decision);
            // 🔧 更新决策结果显示
            if (result.decision !== 'HOLD') {
                showDecisionResult(result);
                if (result.trade_executed && result.trade_executed.executed) {
                    displayTradeExecution(result.trade_executed);
                } else if (result.trade_executed) {
                    showOrderFailedMessage(result.trade_executed);
                }
            }
        }
    } catch (error) {
        console.error('❌ 自动分析失败:', error);
    }
}

/**
 * 获取自动交易状态
 */
function fetchAutoTradingStatus() {
    fetch('/api/trading/auto')
        .then(res => res.json())
        .then(data => {
            if (data && typeof data.enabled === 'boolean') {
                AppState.autoTradingEnabled = data.enabled;
                updateAutoTradingUI();
                console.log(`🔄 自动交易状态: ${data.enabled ? '开启' : '关闭'}`);
            }
        })
        .catch(err => {
            console.error('获取自动交易状态失败:', err);
        });
}

function pollAccountInfo() {
    sendToBackend('/api/account/info')
        .then(info => {
            if (info) {
                updateAccountInfo(info);
            }
        });
}

function pollPositions() {
    sendToBackend('/api/positions')
        .then(positions => {
            if (positions) {
                updatePositions(positions);
            }
        });
}

/**
 * 🎯 新增: 轮询今日交易记录
 */
function pollTrades() {
    // 🎯 修复: 直接使用 GET 请求
    fetch('/api/trading/log?limit=20')
        .then(res => res.json())
        .then(data => {
            if (data && data.trades) {
                // 过滤出今天的交易
                const today = new Date().toDateString();
                const todayTrades = data.trades.filter(trade => {
                    const tradeDate = new Date(trade.time).toDateString();
                    return tradeDate === today;
                });
                
                // 更新今日交易记录显示
                updateTrades(todayTrades);
            }
        })
        .catch(err => {
            console.error('获取交易记录失败:', err);
        });
}

// ============================================
// 事件绑定
// ============================================
function bindEvents() {
    // 监听仓位计算方法变化
    setupPositionSizingListener();
    
    // 关闭模态框
    window.closeModal = closeModal;
    
    // 其他全局事件
    window.addEventListener('beforeunload', function(e) {
        // 只在系统运行且用户尝试关闭/刷新页面时显示警告
        // 如果正在保存配置，不显示警告
        if (AppState.isRunning && !AppState.isSavingConfig) {
            e.preventDefault();
            e.returnValue = '交易系统正在运行，确定要离开吗？';
            return e.returnValue;
        }
    });
}

// 导出全局函数
window.toggleAccordion = toggleAccordion;
window.toggleSystem = toggleSystem;
window.saveAllSettings = saveAllSettings;
window.updateChart = updateChart;
window.closePosition = closePosition;
window.closeAllPositions = closeAllPositions;
window.exportTrades = exportTrades;
window.clearLogs = clearLogs;
window.addCustomServer = addCustomServer;
window.runAnalysis = runAnalysis;  // 导出多智能体分析函数
window.refreshAgentStats = refreshAgentStats;
window.toggleAutoTrading = toggleAutoTrading;
window.refreshTradeLog = refreshTradeLog;
window.closeModal = closeModal;
window.displayTradeExecution = displayTradeExecution;

/**
 * 添加自定义服务器（全局函数）
 */
function addCustomServer() {
    const customInput = document.getElementById('customServerInput');
    const serverSelect = document.getElementById('mt5Server');
    
    if (!customInput || !serverSelect) return;
    
    // 如果输入框可见且有值，添加到列表
    if (customInput.style.display !== 'none' && customInput.value.trim()) {
        CustomServers.addServer(customInput.value.trim());
    } else {
        // 否则提示用户输入
        const serverName = prompt('请输入要添加的 MT5 服务器名称：');
        if (serverName && serverName.trim()) {
            CustomServers.addServer(serverName.trim());
        }
    }
}

console.log('前端脚本加载完成');

// ============================================
// 多智能体系统相关函数
// ============================================

/**
 * 运行多智能体分析
 */
async function runAnalysis() {
    const progressBar = document.getElementById('progressBar');
    const progressText = document.getElementById('progressText');
    const progressContainer = document.getElementById('analysisProgress');
    
    // 🎯 重置订单执行提示容器样式
    const tradeExecContainer = document.getElementById('tradeExecutionDetails');
    if (tradeExecContainer) {
        tradeExecContainer.style.display = 'none';
        tradeExecContainer.style.background = 'linear-gradient(135deg, rgba(16, 185, 129, 0.1) 0%, rgba(5, 150, 105, 0.1) 100%)';
        tradeExecContainer.style.borderColor = 'rgba(16, 185, 129, 0.5)';
        tradeExecContainer.style.boxShadow = '0 4px 20px rgba(16, 185, 129, 0.3), inset 0 1px 0 rgba(255, 255, 255, 0.1)';
        
        // 重置标题
        const titleEl = tradeExecContainer.querySelector('h5');
        if (titleEl) {
            titleEl.innerHTML = '<i class="fas fa-check-circle" style="font-size: 1.5rem; filter: drop-shadow(0 0 8px rgba(16, 185, 129, 0.6));"></i> ✅ 订单已成功执行';
            titleEl.style.color = '#10b981';
            titleEl.style.textShadow = '0 0 10px rgba(16, 185, 129, 0.5)';
        }
    }
    
    try {
        // 显示进度条
        if (progressContainer) {
            progressContainer.style.display = 'block';
        }
        if (progressBar) {
            progressBar.style.width = '0%';
        }
        if (progressText) {
            progressText.textContent = '正在初始化...';
        }
        
        showLoading('正在运行多智能体分析...');
        
        // 模拟进度更新（因为后端没有实时进度推送）
        updateProgress(10, '获取市场数据...');
        await sleep(500);
        
        updateProgress(30, '技术分析中...');
        await sleep(500);
        
        updateProgress(50, '基本面分析中（可能需要较长时间）...');
        await sleep(2000);  // 基本面分析通常较慢
        
        updateProgress(70, '情绪分析中...');
        await sleep(500);
        
        updateProgress(85, '风险评估中...');
        await sleep(500);
        
        updateProgress(95, '决策融合与 AI 预测...');
        
        // 实际调用 API
        const response = await fetch('/api/analysis/run');
        const result = await response.json();
        
        hideLoading();
        
        // 隐藏进度条
        if (progressContainer) {
            setTimeout(() => {
                progressContainer.style.display = 'none';
            }, 1000);
        }
        
        if (response.ok) {
            updateProgress(100, '分析完成！');
            
            // 🎯 定义决策 emoji 映射（在所有分支之前）
            const emoji = {
                'BUY': '🟢 买入',
                'SELL': '🔴 卖出',
                'HOLD': '⚪ 观望'
            };
            
            // 🎯 优先检查是否有交易执行结果
            if (result.trade_executed) {
                console.log('✅ 检测到 trade_executed 字段');
                console.log('   executed:', result.trade_executed.executed);
                console.log('   reason:', result.trade_executed.reason);
                console.log('   完整数据:', result.trade_executed);
                
                if (result.trade_executed.executed) {
                    console.log('🚀 调用 displayTradeExecution...');
                    displayTradeExecution(result.trade_executed);
                    showToast(`分析完成：${emoji[result.decision] || result.decision}`, 'success');
                } else {
                    console.log('⚠️ 订单未执行，原因:', result.trade_executed.reason);
                    
                    // 🔧 修复: 先显示决策结果（包括 HOLD 状态）
                    showDecisionResult(result);
                    
                    // 然后显示订单未执行提示
                    showOrderFailedMessage(result.trade_executed);
                    
                    // 根据原因显示不同的 Toast
                    const reason = result.trade_executed.reason || '';
                    if (reason === 'HOLD' || reason.includes('观望') || reason.includes('no signal')) {
                        showToast('无明确交易信号（保持观望）', 'info');
                    } else {
                        showToast(`订单未执行: ${reason}`, 'warning');
                    }
                }
            } else if (result.status === 'no_decision') {
                // 🎯 调试：添加详细日志
                console.log('🔍🔍🔍 检测到 no_decision 状态！');
                console.log('   完整结果:', result);
                console.log('   准备显示无信号详情面板...');
                
                // 隐藏其他面板
                const tradeExecContainer = document.getElementById('tradeExecutionDetails');
                const tradeFailureContainer = document.getElementById('tradeFailureDetails');
                if (tradeExecContainer) tradeExecContainer.style.display = 'none';
                if (tradeFailureContainer) tradeFailureContainer.style.display = 'none';
                
                // 🔧 修复: 显示最新决策容器并更新内容
                const latestDecisionContainer = document.getElementById('latestDecisionContainer');
                if (latestDecisionContainer) {
                    latestDecisionContainer.style.display = 'block';
                    
                    // 更新决策指示器为 HOLD
                    const indicator = document.getElementById('decisionIndicator');
                    if (indicator) {
                        indicator.textContent = '⚪ HOLD';
                        indicator.className = 'decision-indicator hold';
                    }
                    
                    // 更新置信度
                    const confidenceEl = document.getElementById('decisionConfidence');
                    if (confidenceEl) {
                        confidenceEl.textContent = result.confidence ? `${(result.confidence * 100).toFixed(1)}%` : 'N/A';
                    }
                    
                    // 更新仓位
                    const positionEl = document.getElementById('decisionPosition');
                    if (positionEl) {
                        positionEl.textContent = '0.00手';
                    }
                    
                    // 更新推理文本
                    const reasoningEl = document.getElementById('reasoningText');
                    if (reasoningEl) {
                        reasoningEl.textContent = result.reasoning || result.message || '多智能体系统未检测到明确的交易机会';
                    }
                    
                    // 显示各 Agent 观点
                    if (result.agent_signals) {
                        displayAgentSignals(result.agent_signals);
                    }
                }
                
                // 显示无信号详情面板
                const noSignalContainer = document.getElementById('noSignalDetails');
                if (noSignalContainer) {
                    noSignalContainer.style.display = 'block';
                    
                    // 🔧 填充具体原因
                    const reasonEl = document.getElementById('noSignalReason');
                    if (reasonEl) {
                        reasonEl.textContent = result.reasoning || result.message || '多智能体系统未检测到明确的交易机会';
                    }
                    
                    // 如果有 agent_signals，显示详细分析
                    if (result.agent_signals) {
                        const causesList = document.getElementById('noSignalCauses');
                        if (causesList) {
                            causesList.innerHTML = '';
                            
                            // 添加每个 Agent 的信号
                            for (const [agentName, signal] of Object.entries(result.agent_signals)) {
                                const li = document.createElement('li');
                                const signalType = signal.signal_type || 'UNKNOWN';
                                const confidence = signal.confidence ? `${(signal.confidence * 100).toFixed(1)}%` : 'N/A';
                                const reasoning = signal.reasoning || '无详细说明';
                                
                                li.innerHTML = `<strong>${agentName}:</strong> ${signalType} (置信度: ${confidence})<br><span style="color: #9ca3af; font-size: 0.9em;">${reasoning}</span>`;
                                causesList.appendChild(li);
                            }
                        }
                    }
                    
                    console.log('   ✅ 无信号详情面板已显示');
                }
                
                // 没有决策结果
                showToast('无明确交易信号（保持观望）', 'info');
                
                console.log('   ✅ showToast 已调用');
                console.log('   ✅ 决策结果已显示');
                console.log('🔍🔍🔍 处理完成');
            } else if (result.decision) {
                // 有决策但没有 trade_executed（可能自动交易未启用）
                showDecisionResult(result);
                
                showToast(`分析完成：${emoji[result.decision] || result.decision}`, 'success');
                
                // 如果决策是 HOLD，也显示提示
                if (result.decision === 'HOLD') {
                    showToast('无明确交易信号（保持观望）', 'info');
                }
                
                // 🎯 调试：打印完整的返回结果
                console.log('📊 分析结果:', result);
                console.log('⚠️ 返回结果中没有 trade_executed 字段');
                console.log('   可能原因: 自动交易未启用 或 决策为HOLD');
            } else {
                showToast('分析完成，无信号', 'info');
            }
        } else {
            showToast(`分析失败：${result.error || '未知错误'}`, 'error');
        }
    } catch (error) {
        hideLoading();
        
        // 隐藏进度条
        if (progressContainer) {
            progressContainer.style.display = 'none';
        }
        
        console.error('分析失败:', error);
        showToast(`网络错误：${error.message}`, 'error');
    }
}

/**
 * 更新进度条
 */
function updateProgress(percent, text) {
    const progressBar = document.getElementById('progressBar');
    const progressText = document.getElementById('progressText');
    
    if (progressBar) {
        progressBar.style.width = percent + '%';
    }
    if (progressText) {
        progressText.textContent = text;
    }
}

/**
 * 显示交易执行详情
 */
function displayTradeExecution(tradeData) {
    const container = document.getElementById('tradeExecutionDetails');
    if (!container) {
        console.error('❌ tradeExecutionDetails 容器不存在');
        return;
    }
    
    console.log('📋 开始填充订单执行数据...');
    console.log('   tradeData:', tradeData);
    
    // 显示容器
    container.style.display = 'block';
    console.log('✅ 容器已显示');
    
    // 填充数据
    const entryPriceEl = document.getElementById('entryPrice');
    const slPriceEl = document.getElementById('slPrice');
    const tpPriceEl = document.getElementById('tpPrice');
    const orderTicketEl = document.getElementById('orderTicket');
    const executionTimeEl = document.getElementById('executionTime');
    const riskRewardRatioEl = document.getElementById('riskRewardRatio');
    
    if (entryPriceEl) {
        entryPriceEl.textContent = tradeData.entry_price ? tradeData.entry_price.toFixed(2) : '-';
        console.log('   入场价格:', entryPriceEl.textContent);
    }
    
    if (slPriceEl) {
        slPriceEl.textContent = tradeData.sl ? tradeData.sl.toFixed(2) : '-';
        console.log('   止损价格:', slPriceEl.textContent);
    }
    
    if (tpPriceEl) {
        tpPriceEl.textContent = tradeData.tp ? tradeData.tp.toFixed(2) : '-';
        console.log('   止盈价格:', tpPriceEl.textContent);
    }
    
    if (orderTicketEl) {
        orderTicketEl.textContent = tradeData.ticket || '-';
        console.log('   订单号:', orderTicketEl.textContent);
    }
    
    if (executionTimeEl) {
        executionTimeEl.textContent = new Date().toLocaleTimeString('zh-CN');
        console.log('   执行时间:', executionTimeEl.textContent);
    }
    
    // 计算风险收益比
    if (tradeData.entry_price && tradeData.sl && tradeData.tp) {
        const risk = Math.abs(tradeData.entry_price - tradeData.sl);
        const reward = Math.abs(tradeData.tp - tradeData.entry_price);
        const ratio = reward / risk;
        if (riskRewardRatioEl) {
            riskRewardRatioEl.textContent = `1:${ratio.toFixed(1)}`;
            console.log('   风险收益比:', riskRewardRatioEl.textContent);
        }
    }
    
    addLog(`✅ 订单执行: ${tradeData.volume}手 @ ${tradeData.entry_price.toFixed(2)}`, 'success');
    console.log('✅ 订单执行提示显示完成');
}

/**
 * 显示订单执行失败提示（🎯 V2.1 增强版 - 显示具体原因和建议）
 */
function showOrderFailedMessage(failureData) {
    const container = document.getElementById('tradeFailureDetails');
    if (!container) {
        console.error('❌ tradeFailureDetails 容器不存在');
        return;
    }
    
    console.log('⚠️ 显示订单未执行提示...');
    console.log('   failureData:', failureData);
    
    // 隐藏成功提示，显示失败提示
    const successContainer = document.getElementById('tradeExecutionDetails');
    if (successContainer) {
        successContainer.style.display = 'none';
    }
    
    // 显示容器
    container.style.display = 'block';
    console.log('✅ 失败提示容器已显示');
    
    // 获取失败原因
    const reason = failureData.reason || '未知原因';
    console.log('   失败原因:', reason);
    
    // 填充失败原因
    const reasonEl = document.getElementById('failureReason');
    if (reasonEl) {
        reasonEl.textContent = reason;
        console.log('   已填充失败原因');
    }
    
    // 根据原因生成建议操作
    const suggestionEl = document.getElementById('failureSuggestion');
    if (suggestionEl) {
        // 🎯 优先使用后端返回的建议，如果没有则自动生成
        const suggestion = failureData.suggestion || generateFailureSuggestion(reason, failureData);
        suggestionEl.textContent = suggestion;
        console.log('   已填充建议操作:', suggestion);
    }
    
    // 添加日志和Toast
    addLog(`⚠️ 订单未执行: ${reason}`, 'warning');
    showToast(`订单未执行: ${reason}`, 'warning');
    
    console.log('✅ 订单未执行提示显示完成');
}

/**
 * 🎯 V2.1: 根据失败原因生成建议操作
 */
function generateFailureSuggestion(reason, failureData) {
    const reasonLower = reason.toLowerCase();
    
    // 持仓数量限制
    if (reasonLower.includes('持仓') && reasonLower.includes('上限') || 
        reasonLower.includes('max_positions') ||
        reasonLower.includes('position limit')) {
        return '当前持仓数已达上限。建议：1) 等待现有持仓止盈/止损 2) 手动平仓部分持仓 3) 在风控配置中调整max_positions参数';
    }
    
    // 手数限制
    if (reasonLower.includes('手数') || reasonLower.includes('volume') || 
        reasonLower.includes('lot size')) {
        return '订单手数超出限制。建议：1) 检查单笔最大手数配置 2) 降低风险比例 3) 调整仓位计算公式';
    }
    
    // 资金不足
    if (reasonLower.includes('资金') || reasonLower.includes('balance') || 
        reasonLower.includes('margin') || reasonLower.includes('保证金')) {
        return '账户资金不足。建议：1) 入金增加可用资金 2) 降低单笔风险比例 3) 减少同时持仓数量';
    }
    
    // 市场关闭
    if (reasonLower.includes('市场') && (reasonLower.includes('关闭') || reasonLower.includes('closed'))) {
        return '市场已关闭，无法交易。建议：等待市场开盘后再试（黄金交易时间：周一至周五 24小时，周末休市）';
    }
    
    // 价格异常
    if (reasonLower.includes('价格') || reasonLower.includes('price') || 
        reasonLower.includes('slippage') || reasonLower.includes('滑点')) {
        return '价格异常或滑点过大。建议：1) 等待市场稳定 2) 调整限价单偏移量 3) 使用市价单代替限价单';
    }
    
    // 风控拒绝
    if (reasonLower.includes('风控') || reasonLower.includes('risk') || 
        reasonLower.includes('drawdown') || reasonLower.includes('回撤')) {
        return '风控系统拒绝交易。建议：1) 检查当日回撤是否超限 2) 等待风控重置 3) 调整风控参数（盈利目标/最大回撤）';
    }
    
    // 决策为HOLD
    if (reasonLower.includes('hold') || reasonLower.includes('观望') || 
        reasonLower.includes('no signal')) {
        return '多智能体决策为观望。建议：1) 等待更明确的信号 2) 检查技术指标是否冲突 3) 查看各Agent详细分析';
    }
    
    // 自动交易未启用
    if (reasonLower.includes('自动交易') || reasonLower.includes('auto') || 
        reasonLower.includes('disabled')) {
        return '自动交易功能未启用。建议：点击页面上的“自动交易”按钮开启自动交易功能';
    }
    
    // MT5连接问题
    if (reasonLower.includes('mt5') || reasonLower.includes('连接') || 
        reasonLower.includes('connection')) {
        return 'MT5连接异常。建议：1) 检查MT5终端是否运行 2) 重新登录MT5账号 3) 重启系统服务';
    }
    
    // 周末休市
    if (reasonLower.includes('周末') || reasonLower.includes('休市')) {
        return '当前为周末休市时间，无法执行交易。建议：1) 周一至周五交易时间再执行 2) 提前设置挂单 3) 查看交易计划详情准备下周一入场';
    }
    
    // 非交易时间
    if (reasonLower.includes('交易时间') || reasonLower.includes('trading hours')) {
        return '当前不在交易时间内（建议交易时间：6:00-23:00）。建议：1) 在交易时间内执行 2) 设置挂单等待价格触发 3) 查看交易计划详情';
    }
    
    // 仅分析模式
    if (reasonLower.includes('analysis only') || reasonLower.includes('no trade')) {
        return '当前为分析模式，不执行实际交易。建议：1) 查看交易计划详情 2) 在交易时间手动执行 3) 开启自动交易模式';
    }
    
    // 未满足执行条件（演示模式）
    if (reasonLower.includes('未满足执行条件') || reasonLower.includes('not met')) {
        return '这是演示模式，订单随机决定是否执行。当信号确认时会有70%的概率执行订单。建议：再次运行分析尝试获得执行机会。';
    }
    
    // 默认建议
    return '未知错误。建议：1) 查看后端日志获取详细信息 2) 检查系统状态 3) 联系技术支持';
}

/**
 * 监听订单类型变化
 */
function setupOrderTypeListener() {
    const orderTypeSelect = document.getElementById('orderExecutionType');
    const limitOffsetGroup = document.getElementById('limitOrderOffsetGroup');
    
    if (orderTypeSelect && limitOffsetGroup) {
        orderTypeSelect.addEventListener('change', function() {
            if (this.value === 'limit') {
                limitOffsetGroup.style.display = 'block';
            } else {
                limitOffsetGroup.style.display = 'none';
            }
        });
    }
}

/**
 * 延迟函数
 */
function sleep(ms) {
    return new Promise(resolve => setTimeout(resolve, ms));
}

/**
 * 切换自动交易
 */
async function toggleAutoTrading() {
    try {
        const response = await fetch('/api/trading/auto', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({enabled: !AppState.autoTradingEnabled})
        });
        
        const result = await response.json();
        
        if (result.success) {
            AppState.autoTradingEnabled = result.enabled;
            updateAutoTradingUI();
            showToast(result.message, 'success');
        }
    } catch (error) {
        console.error('切换自动交易失败:', error);
        showToast('操作失败', 'error');
    }
}

/**
 * 更新自动交易 UI
 */
function updateAutoTradingUI() {
    const btn = document.getElementById('autoTradingBtn');
    const text = document.getElementById('autoTradingText');
    
    if (!btn || !text) return;
    
    if (AppState.autoTradingEnabled) {
        btn.style.background = '#27ae60';
        text.textContent = '自动交易: 开';
    } else {
        btn.style.background = '#95a5a6';
        text.textContent = '自动交易: 关';
    }
}

/**
 * 🔧 V2.8: 重置风控系统
 */
async function resetRiskSystem() {
    if (!confirm('⚠️ 确定要重置风控系统吗？\n\n这将：\n- 重置当日盈亏为 0%\n- 重置当前回撤为 0%\n- 重置交易次数为 0\n- 使用当前余额作为新的基准')) {
        return;
    }
    
    try {
        showToast('正在重置风控系统...', 'info');
        
        const response = await fetch('/api/risk/reset', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'}
        });
        
        const result = await response.json();
        
        if (result.success) {
            showToast('✅ 风控系统已重置！', 'success');
            // 立即刷新账户信息
            setTimeout(() => {
                updateAccountInfo();
            }, 500);
        } else {
            showToast('❌ 重置失败: ' + result.message, 'error');
        }
    } catch (error) {
        console.error('重置风控系统失败:', error);
        showToast('❌ 操作失败', 'error');
    }
}

/**
 * 刷新交易日志
 */
async function refreshTradeLog() {
    try {
        const response = await fetch('/api/trading/log?limit=50');
        const data = await response.json();
        
        const tbody = document.getElementById('autoTradeLogBody');
        if (!tbody) return;
        
        if (data.trades && data.trades.length > 0) {
            tbody.innerHTML = data.trades.map(trade => `
                <tr>
                    <td>${new Date(trade.time).toLocaleString('zh-CN')}</td>
                    <td><span class="badge badge-${trade.action === 'BUY' ? 'success' : 'danger'}">${trade.action}</span></td>
                    <td>${trade.symbol}</td>
                    <td>${trade.volume.toFixed(2)}</td>
                    <td>${trade.price.toFixed(2)}</td>
                    <td>${trade.sl ? trade.sl.toFixed(2) : '-'}</td>
                    <td>${trade.tp ? trade.tp.toFixed(2) : '-'}</td>
                    <td>${(trade.confidence * 100).toFixed(1)}%</td>
                    <td>${trade.ticket || '-'}</td>
                </tr>
            `).join('');
        } else {
            tbody.innerHTML = '<tr><td colspan="9" class="empty-state">暂无自动交易记录</td></tr>';
        }
    } catch (error) {
        console.error('获取交易日志失败:', error);
    }
}

/**
 * 刷新 Agent 统计信息
 */
async function refreshAgentStats() {
    try {
        const response = await fetch('/api/analysis/stats');
        const stats = await response.json();
        
        if (response.ok && stats.initialized) {
            updateAgentStats(stats);
            showToast('统计信息已更新', 'success');
        } else {
            showToast('多智能体系统未初始化或离线', 'warning');
        }
    } catch (error) {
        console.error('获取统计失败:', error);
        showToast('无法获取统计信息', 'error');
    }
}

/**
 * 更新 Agent 统计显示
 */
function updateAgentStats(stats) {
    const container = document.getElementById('agentStatsContainer');
    if (!container) return;
    
    container.style.display = 'block';
    
    // 更新统计值
    if (stats.last_cycle) {
        const time = new Date(stats.last_cycle).toLocaleString('zh-CN');
        document.getElementById('lastAnalysisTime').textContent = time;
    }
    
    if (stats.stats) {
        document.getElementById('totalAnalyses').textContent = stats.stats.total_cycles || 0;
        document.getElementById('tradesGenerated').textContent = stats.stats.trades_generated || 0;
    }
    
    document.getElementById('systemInitialized').textContent = stats.initialized ? '已初始化' : '未初始化';
    
    // 更新系统状态徽章
    const statusBadge = document.getElementById('agentSystemStatus');
    if (statusBadge) {
        if (stats.initialized) {
            statusBadge.textContent = '在线';
            statusBadge.className = 'agent-status-badge online';
        } else {
            statusBadge.textContent = '离线';
            statusBadge.className = 'agent-status-badge offline';
        }
    }
    
    // 如果有决策历史，显示最新决策
    if (stats.last_decision) {
        showDecisionResult(stats.last_decision);
    }
}

/**
 * 显示决策结果
 */
function showDecisionResult(decision) {
    const container = document.getElementById('latestDecisionContainer');
    if (!container) return;
    
    container.style.display = 'block';
    
    // 决策指示器
    const indicator = document.getElementById('decisionIndicator');
    const emoji = {
        'BUY': '🟢',
        'SELL': '🔴',
        'HOLD': '⚪',
        'STRONG_BUY': '🟢++',
        'STRONG_SELL': '🔴++'
    };
    
    indicator.textContent = `${emoji[decision.decision] || '⚪'} ${decision.decision}`;
    indicator.className = `decision-indicator ${decision.decision.toLowerCase()}`;
    
    // ✅ 修复: 置信度正确显示（不管是否达标）
    const confidence = (decision.confidence * 100).toFixed(1);
    document.getElementById('decisionConfidence').textContent = `${confidence}%`;
    
    // 仓位
    const position = decision.position_size || 0;
    document.getElementById('decisionPosition').textContent = `${position.toFixed(2)}手`;
    
    // 同意/反对计数
    document.getElementById('agreementCount').textContent = decision.agreement_count || 0;
    document.getElementById('disagreementCount').textContent = decision.disagreement_count || 0;
    
    // 推理
    const reasoning = decision.reasoning || '无';
    document.getElementById('reasoningText').textContent = reasoning.length > 100 ? reasoning.substring(0, 100) + '...' : reasoning;
    
    // 🆕 显示各 Agent 投票详情（增强版）
    if (decision.agent_signals) {
        displayAgentVotesDetailed(decision.agent_signals, decision.decision);
    }
    
    // 🆕 显示交易计划详情
    if (decision.trade_plan) {
        displayTradePlan(decision.trade_plan, decision.decision, decision.strategy_info, decision.price_source);
    }
    
    // 🆕 显示LLM分析师团队报告
    if (decision.analyst_team) {
        displayAnalystTeamReport(decision.analyst_team);
    }
}

function displayAnalystTeamReport(analystTeam) {
    const container = document.getElementById('analystTeamReport');
    const content = document.getElementById('analystTeamContent');
    if (!container || !content) return;
    
    container.style.display = 'block';
    
    let html = '';
    
    // 首席策略官总结
    if (analystTeam.results && analystTeam.results.final_summary) {
        const summary = analystTeam.results.final_summary;
        if (typeof summary === 'object' && summary.content) {
            html += `<div style="margin-bottom: 15px; padding-bottom: 10px; border-bottom: 1px solid rgba(99, 102, 241, 0.3);">`;
            html += `<strong style="color: #fbbf24;">${summary.avatar || '⭐'} ${summary.agent_name || '首席策略官'}:</strong><br>`;
            html += `<p style="margin: 5px 0 0 0; color: #e5e7eb; white-space: pre-wrap;">${summary.content}</p>`;
            html += `</div>`;
        }
    }
    
    // 各阶段报告
    const phases = {
        'phase1': '📊 数据采集阶段',
        'phase2': '⚔️ 多空辩论阶段',
        'phase3': '🎯 研究主管裁决',
        'phase4': '💼 交易执行方案',
        'phase5': '🔒 风险主管终裁'
    };
    
    for (const [phaseKey, phaseTitle] of Object.entries(phases)) {
        if (analystTeam.results && analystTeam.results[phaseKey]) {
            const phaseData = analystTeam.results[phaseKey];
            
            if (Array.isArray(phaseData)) {
                html += `<div style="margin-bottom: 12px;">`;
                html += `<strong style="color: #818cf8;">${phaseTitle}:</strong><br>`;
                phaseData.forEach((agent, idx) => {
                    if (typeof agent === 'object' && agent.content) {
                        const avatar = agent.avatar || '👤';
                        const name = agent.agent_name || `分析师${idx + 1}`;
                        const rec = agent.recommendation ? ` (${agent.recommendation})` : '';
                        html += `<div style="margin: 5px 0 0 15px; padding: 5px; background: rgba(0,0,0,0.2); border-radius: 4px;">`;
                        html += `<span style="color: #f3f4f6;">${avatar} ${name}${rec}:</span><br>`;
                        html += `<span style="font-size: 0.85rem; color: #9ca3af; white-space: pre-wrap;">${agent.content}</span>`;
                        html += `</div>`;
                    }
                });
                html += `</div>`;
            } else if (typeof phaseData === 'object' && phaseData.content) {
                html += `<div style="margin-bottom: 12px;">`;
                html += `<strong style="color: #818cf8;">${phaseTitle}:</strong><br>`;
                const avatar = phaseData.avatar || '👤';
                const name = phaseData.agent_name || '分析师';
                const rec = phaseData.recommendation ? ` (${phaseData.recommendation})` : '';
                html += `<div style="margin: 5px 0 0 15px; padding: 5px; background: rgba(0,0,0,0.2); border-radius: 4px;">`;
                html += `<span style="color: #f3f4f6;">${avatar} ${name}${rec}:</span><br>`;
                html += `<span style="font-size: 0.85rem; color: #9ca3af; white-space: pre-wrap;">${phaseData.content}</span>`;
                html += `</div>`;
                html += `</div>`;
            }
        }
    }
    
    content.innerHTML = html || '<span style="color: #6b7280;">暂无详细分析报告</span>';
}

/**
 * 🆕 显示交易计划详情
 */
function displayTradePlan(tradePlan, decision, strategyInfo, priceSource) {
    const tradePlanContainer = document.getElementById('tradePlanContainer');
    if (!tradePlanContainer) return;
    
    tradePlanContainer.style.display = 'block';
    
    const orderTypeLabels = {
        'MARKET': '市价单',
        'LIMIT': '限价单',
        'LIMIT_MARKET_COMBO': '限价单+市价单组合',
        'STOP': '止损单',
        'STOP_LIMIT': '止损限价单'
    };
    
    const strategyLabels = {
        '分批建仓': '分批建仓策略',
        '突破买入': '突破买入策略',
        '回调买入': '回调买入策略'
    };
    
    const strategyNames = {
        'trend_following': '趋势跟踪策略',
        'mean_reversion': '均值回归策略',
        'breakout': '突破策略',
        'momentum': '动量策略',
        'contrarian': '逆向策略',
        'scalping': '剥头皮策略',
        'swing': '波段交易策略',
        'position': '仓位交易策略',
        'grid': '网格交易策略',
        'martingale': '马丁格尔策略',
        'hybrid': '混合策略'
    };
    
    const priceSourceLabels = {
        'mt5_real': '✅ MT5真实数据',
        'simulated': '⚠️ 模拟数据（休市/MT5未连接）',
        'user_specified': '🔧 用户指定'
    };
    
    let targetsHtml = '';
    if (tradePlan.targets && tradePlan.targets.length > 0) {
        tradePlan.targets.forEach((target, index) => {
            targetsHtml += `<div style="display: flex; justify-content: space-between; margin-bottom: 5px;">
                <span style="color: #94a3b8;">目标位${index + 1}:</span>
                <span style="color: #10b981; font-weight: 600;">$${target.toFixed(2)}</span>
            </div>`;
        });
    }
    
    let entryRangeHtml = '';
    if (tradePlan.entry_range && tradePlan.entry_range.length > 0) {
        entryRangeHtml = `<div style="display: flex; justify-content: space-between; margin-bottom: 5px;">
            <span style="color: #94a3b8;">理想入场区间:</span>
            <span style="color: #f59e0b; font-weight: 600;">$${tradePlan.entry_range[0].toFixed(2)} - $${tradePlan.entry_range[1].toFixed(2)}</span>
        </div>`;
    }
    
    let strategyHtml = '';
    if (strategyInfo) {
        const currentStrategyName = strategyNames[strategyInfo.current_strategy] || strategyInfo.current_strategy;
        const filterResultColor = strategyInfo.strategy_filter_result === 'PASS' ? '#10b981' : 
                                   strategyInfo.strategy_filter_result === 'BLOCKED' ? '#ef4444' : '#f59e0b';
        const filterResultIcon = strategyInfo.strategy_filter_result === 'PASS' ? '✅' : 
                                  strategyInfo.strategy_filter_result === 'BLOCKED' ? '❌' : '⚠️';
        
        const reasonHtml = strategyInfo.strategy_selection_reason ? 
            `<div style="margin-top: 8px; padding: 8px; background: rgba(30, 41, 59, 0.8); border-radius: 6px; font-size: 0.85rem; line-height: 1.6; white-space: pre-wrap; color: #cbd5e1;">${strategyInfo.strategy_selection_reason}</div>` : '';
        
        strategyHtml = `
            <div style="margin-top: 10px; padding: 10px; background: rgba(139, 92, 246, 0.1); border-radius: 8px;">
                <div style="font-size: 0.85rem; color: #94a3b8; margin-bottom: 8px;">🎲 策略执行信息</div>
                <div style="display: flex; justify-content: space-between; margin-bottom: 5px;">
                    <span style="color: #94a3b8;">执行策略:</span>
                    <span style="color: #a855f7; font-weight: 600;">${currentStrategyName}</span>
                </div>
                <div style="display: flex; justify-content: space-between; margin-bottom: 5px;">
                    <span style="color: #94a3b8;">策略过滤:</span>
                    <span style="color: ${filterResultColor}; font-weight: 600;">${filterResultIcon} ${strategyInfo.strategy_filter_result}</span>
                </div>
                ${reasonHtml}
            </div>
        `;
    }
    
    let priceSourceHtml = '';
    if (priceSource) {
        priceSourceHtml = `
            <div style="margin-top: 10px; padding: 8px; background: rgba(16, 185, 129, 0.05); border-radius: 6px; text-align: center; font-size: 0.85rem; color: #94a3b8;">
                📡 数据来源: ${priceSourceLabels[priceSource] || priceSource}
            </div>
        `;
    }
    
    tradePlanContainer.innerHTML = `
        <div style="padding: 15px; background: linear-gradient(135deg, rgba(30, 41, 59, 0.95), rgba(15, 23, 42, 0.98)); border-radius: 12px; border: 1px solid rgba(59, 130, 246, 0.3);">
            <div style="display: flex; align-items: center; gap: 8px; margin-bottom: 15px;">
                <span style="font-size: 1.2rem;">📋</span>
                <h3 style="margin: 0; font-size: 1.1rem; color: #e2e8f0;">交易计划详情</h3>
            </div>
            
            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px;">
                <div style="padding: 10px; background: rgba(16, 185, 129, 0.1); border-radius: 8px; border-left: 3px solid #10b981;">
                    <div style="font-size: 0.85rem; color: #94a3b8; margin-bottom: 5px;">入场价格</div>
                    <div style="font-size: 1.1rem; color: #10b981; font-weight: 600;">$${tradePlan.entry_price?.toFixed(2) || '-'}</div>
                </div>
                
                <div style="padding: 10px; background: rgba(239, 68, 68, 0.1); border-radius: 8px; border-left: 3px solid #ef4444;">
                    <div style="font-size: 0.85rem; color: #94a3b8; margin-bottom: 5px;">止损位</div>
                    <div style="font-size: 1.1rem; color: #ef4444; font-weight: 600;">$${tradePlan.stop_loss?.toFixed(2) || '-'}</div>
                </div>
                
                <div style="padding: 10px; background: rgba(34, 197, 94, 0.1); border-radius: 8px; border-left: 3px solid #22c55e;">
                    <div style="font-size: 0.85rem; color: #94a3b8; margin-bottom: 5px;">止盈位</div>
                    <div style="font-size: 1.1rem; color: #22c55e; font-weight: 600;">$${tradePlan.take_profit?.toFixed(2) || '-'}</div>
                </div>
                
                <div style="padding: 10px; background: rgba(59, 130, 246, 0.1); border-radius: 8px; border-left: 3px solid #3b82f6;">
                    <div style="font-size: 0.85rem; color: #94a3b8; margin-bottom: 5px;">仓位大小</div>
                    <div style="font-size: 1.1rem; color: #3b82f6; font-weight: 600;">${(tradePlan.position_size * 100)?.toFixed(0)}%</div>
                </div>
            </div>
            
            <div style="margin-top: 15px; padding: 10px; background: rgba(107, 114, 128, 0.1); border-radius: 8px;">
                <div style="font-size: 0.85rem; color: #94a3b8; margin-bottom: 8px;">📈 止盈目标</div>
                ${targetsHtml || '<div style="color: #6b7280;">无明确目标</div>'}
            </div>
            
            <div style="margin-top: 10px; padding: 10px; background: rgba(245, 158, 11, 0.1); border-radius: 8px;">
                <div style="font-size: 0.85rem; color: #94a3b8; margin-bottom: 8px;">🎯 入场策略</div>
                <div style="display: flex; justify-content: space-between; margin-bottom: 5px;">
                    <span style="color: #94a3b8;">策略类型:</span>
                    <span style="color: #f59e0b; font-weight: 600;">${strategyLabels[tradePlan.entry_strategy] || tradePlan.entry_strategy}</span>
                </div>
                <div style="display: flex; justify-content: space-between; margin-bottom: 5px;">
                    <span style="color: #94a3b8;">订单类型:</span>
                    <span style="color: #f59e0b; font-weight: 600;">${orderTypeLabels[tradePlan.order_type] || tradePlan.order_type}</span>
                </div>
                ${entryRangeHtml}
            </div>
            
            <div style="margin-top: 10px; padding: 10px; background: rgba(14, 165, 233, 0.1); border-radius: 8px;">
                <div style="font-size: 0.85rem; color: #94a3b8; margin-bottom: 8px;">⚖️ 风险参数</div>
                <div style="display: flex; justify-content: space-between; margin-bottom: 5px;">
                    <span style="color: #94a3b8;">单笔风险:</span>
                    <span style="color: #0ea5e9; font-weight: 600;">${(tradePlan.risk_per_trade * 100)?.toFixed(2)}%</span>
                </div>
                <div style="display: flex; justify-content: space-between;">
                    <span style="color: #94a3b8;">盈亏比:</span>
                    <span style="color: #0ea5e9; font-weight: 600;">${tradePlan.risk_reward_ratio || '-'}</span>
                </div>
            </div>
            
            ${strategyHtml}
            
            ${priceSourceHtml}
        </div>
    `;
}

/**
 * 显示各 Agent 信号
 */
function displayAgentSignals(agentSignals) {
    const gridContainer = document.getElementById('agentGridContainer');
    if (!gridContainer) return;
    
    gridContainer.innerHTML = ''; // 清空
    
    const agentNames = {
        'TechnicalAgent': '技术分析',
        'FundamentalAgent': '基本面分析',
        'SentimentAgent': '情绪分析',
        'RiskAgent': '风险管理'
    };
    
    const signalEmojis = {
        'STRONG_BUY': '🟢++',
        'BUY': '🟢',
        'HOLD': '⚪',
        'SELL': '🔴',
        'STRONG_SELL': '🔴++',
        'ALLOWED': '✅',
        'VETO': '❌'
    };
    
    for (const [agentKey, signal] of Object.entries(agentSignals)) {
        const agentName = agentNames[agentKey] || agentKey;
        const signalType = signal.signal_type || 'HOLD';
        const confidence = (signal.confidence * 100).toFixed(0);
        const emoji = signalEmojis[signalType] || '⚪';
        
        const agentCard = document.createElement('div');
        agentCard.className = 'agent-card';
        agentCard.innerHTML = `
            <div class="agent-header">
                <span class="agent-name">${agentName}</span>
                <span class="agent-signal">${emoji}</span>
            </div>
            <div class="agent-body">
                <div class="agent-confidence">置信度：${confidence}%</div>
                <div class="agent-reasoning">${signal.reasoning || '-'}</div>
            </div>
        `;
        
        gridContainer.appendChild(agentCard);
    }
}

/**
 * 🆕 显示各 Agent 投票详情（增强版）
 * @param {Object} agentSignals - 各 Agent 的信号
 * @param {String} finalDecision - 最终决策
 */
function displayAgentVotesDetailed(agentSignals, finalDecision) {
    const gridContainer = document.getElementById('agentGridContainer');
    if (!gridContainer) return;
    
    gridContainer.innerHTML = ''; // 清空
    
    // 🔍 调试：打印原始数据
    console.log('📊 投票详情 - 原始数据:', {
        agentSignals,
        finalDecision,
        isArray: Array.isArray(agentSignals)
    });
    
    const signalEmojis = {
        'STRONG_BUY': '🟢++',
        'BUY': '🟢',
        'HOLD': '⚪',
        'SELL': '🔴',
        'STRONG_SELL': '🔴++',
        'ALLOWED': '✅',
        'VETO': '❌'
    };
    
    // 判断每个 Agent 的投票状态
    // 兼容数组格式（多智能体分析团队）和对象格式（旧格式）
    const signalsToProcess = Array.isArray(agentSignals) 
        ? agentSignals.map(s => ({ agentKey: s.agent_name, signal: s }))
        : Object.entries(agentSignals).map(([key, val]) => ({ agentKey: key, signal: val }));
    
    for (const { agentKey, signal } of signalsToProcess) {
        const agentName = signal.agent_name || agentKey;
        const agentAvatar = signal.avatar || '👤';
        const signalType = signal.recommendation || signal.signal_type || 'HOLD';
        const signalValue = getSignalValue(signalType);
        const finalDecisionValue = getSignalValue(finalDecision);
        
        // 🔍 调试：打印每个 Agent 的信号
        console.log(`🔍 ${agentKey}:`, {
            signalType,
            signalValue,
            confidence: signal.confidence,
            reasoning: signal.content?.substring(0, 50) || signal.reasoning?.substring(0, 50)
        });
        
        // ✅ 修复: 置信度正确显示（不管是否达标）
        const confidence = signal.confidence !== undefined ? (signal.confidence * 100).toFixed(1) : '0.0';
        const emoji = signalEmojis[signalType] || '⚪';
        
        // 判断投票状态
        let voteStatus = '';
        let voteColor = '';
        let voteIcon = '';
        
        if (signalType === 'ALLOWED') {
            // 风控通过，不参与方向投票
            voteStatus = '✅ 风控通过';
            voteColor = '#10b981';
            voteIcon = '✅';
        } else if (signalType === 'HOLD') {
            // 观望
            voteStatus = '⚪ 观望';
            voteColor = '#6b7280';
            voteIcon = '⚪';
        } else if (signalValue === finalDecisionValue && finalDecisionValue !== 0) {
            // 赞成
            voteStatus = '👍 赞成';
            voteColor = '#10b981';
            voteIcon = '👍';
        } else if (signalValue !== 0 && finalDecisionValue !== 0 && signalValue !== finalDecisionValue) {
            // 反对
            voteStatus = '👎 反对';
            voteColor = '#ef4444';
            voteIcon = '👎';
        } else {
            // 其他情况（如最终决策为 HOLD）
            voteStatus = '⚪ 中立';
            voteColor = '#6b7280';
            voteIcon = '⚪';
        }
        
        // 创建详细的 Agent 卡片
        const agentCard = document.createElement('div');
        agentCard.className = 'agent-card';
        agentCard.style.borderLeft = `4px solid ${voteColor}`;
        
        // 获取推理内容（兼容两种格式）
        const reasoningContent = signal.content || signal.reasoning || '未提供详细说明';
        const truncatedReasoning = reasoningContent.length > 100 ? reasoningContent.substring(0, 100) + '...' : reasoningContent;
        
        agentCard.innerHTML = `
            <div class="agent-header" style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;">
                <div style="display: flex; align-items: center; gap: 8px;">
                    <span style="font-size: 1.2rem;">${agentAvatar}</span>
                    <span class="agent-name" style="font-weight: 600; color: #e2e8f0;">${agentName}</span>
                </div>
                <span class="agent-signal" style="font-size: 1.3rem;">${emoji}</span>
            </div>
            
            <div class="agent-vote-status" style="margin-bottom: 10px; padding: 8px 12px; background: rgba(${voteColor === '#10b981' ? '16, 185, 129' : voteColor === '#ef4444' ? '239, 68, 68' : '107, 114, 128'}, 0.1); border-radius: 6px; border: 1px solid ${voteColor};">
                <span style="color: ${voteColor}; font-weight: 600; font-size: 0.95rem;">${voteIcon} ${voteStatus}</span>
            </div>
            
            <div class="agent-body">
                <div style="display: flex; justify-content: space-between; margin-bottom: 8px; font-size: 0.9rem;">
                    <span style="color: #94a3b8;">置信度：</span>
                    <span style="color: ${confidence > 0 ? '#0ea5e9' : '#6b7280'}; font-weight: 600;">${confidence}%</span>
                </div>
                
                <div style="margin-top: 10px; padding: 10px; background: rgba(14, 165, 233, 0.05); border-radius: 6px; border-left: 3px solid #0ea5e9;">
                    <div style="font-size: 0.85rem; color: #94a3b8; margin-bottom: 5px; font-weight: 500;">
                        <i class="fas fa-comment-dots"></i> 分析摘要：
                    </div>
                    <div style="font-size: 0.9rem; color: #e2e8f0; line-height: 1.5; white-space: pre-wrap;">
                        ${truncatedReasoning}
                    </div>
                </div>
            </div>
        `;
        
        gridContainer.appendChild(agentCard);
    }
    
    // 添加投票总结
    addVoteSummary(agentSignals, finalDecision, gridContainer);
}

/**
 * 获取信号值
 */
function getSignalValue(signalName) {
    const signalValues = {
        'STRONG_BUY': 2,
        'BUY': 1,
        'HOLD': 0,
        'SELL': -1,
        'STRONG_SELL': -2,
        'ALLOWED': 3
    };
    return signalValues[signalName] || 0;
}

/**
 * 添加投票总结
 */
function addVoteSummary(agentSignals, finalDecision, container) {
    const summaryDiv = document.createElement('div');
    summaryDiv.style.marginTop = '20px';
    summaryDiv.style.padding = '15px';
    summaryDiv.style.background = 'linear-gradient(135deg, rgba(14, 165, 233, 0.08) 0%, rgba(139, 92, 246, 0.08) 100%)';
    summaryDiv.style.borderRadius = '10px';
    summaryDiv.style.border = '1px solid rgba(14, 165, 233, 0.2)';
    
    // 统计投票情况
    let approveCount = 0;
    let rejectCount = 0;
    let holdCount = 0;
    let allowedCount = 0;
    
    const finalDecisionValue = getSignalValue(finalDecision);
    
    console.log('📊 投票统计 - 最终决策:', finalDecision, '值:', finalDecisionValue);
    
    // 兼容数组格式和对象格式
    const signalsToProcess = Array.isArray(agentSignals) 
        ? agentSignals.map(s => ({ agentKey: s.agent_name, signal: s }))
        : Object.entries(agentSignals).map(([key, val]) => ({ agentKey: key, signal: val }));
    
    for (const { agentKey, signal } of signalsToProcess) {
        const signalType = signal.recommendation || signal.signal_type || 'HOLD';
        const signalValue = getSignalValue(signalType);
        
        console.log(`  📋 ${agentKey}: type=${signalType}, value=${signalValue}`);
        
        if (signalType === 'ALLOWED') {
            allowedCount++;
            console.log(`    → ✅ 风控通过 (allowedCount=${allowedCount})`);
        } else if (signalType === 'HOLD') {
            holdCount++;
            console.log(`    → ⚪ 观望 (holdCount=${holdCount})`);
        } else if (signalValue === finalDecisionValue && finalDecisionValue !== 0) {
            approveCount++;
            console.log(`    → 👍 赞成 (approveCount=${approveCount})`);
        } else if (signalValue !== 0 && finalDecisionValue !== 0 && signalValue !== finalDecisionValue) {
            rejectCount++;
            console.log(`    → 👎 反对 (rejectCount=${rejectCount})`);
        } else {
            console.log(`    → ⚪ 中立（finalDecision=${finalDecision}, value=${finalDecisionValue}）`);
        }
    }
    
    console.log('📊 投票统计结果:', { approveCount, rejectCount, holdCount, allowedCount });
    
    summaryDiv.innerHTML = `
        <h5 style="margin: 0 0 12px 0; color: #0ea5e9; font-size: 1rem; font-weight: 600;">
            <i class="fas fa-chart-pie"></i> 投票总结
        </h5>
        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 10px; font-size: 0.9rem;">
            <div style="padding: 8px; background: rgba(16, 185, 129, 0.1); border-radius: 6px; text-align: center;">
                <div style="font-size: 1.5rem; font-weight: bold; color: #10b981;">${approveCount}</div>
                <div style="color: #94a3b8; font-size: 0.8rem;">👍 赞成</div>
            </div>
            <div style="padding: 8px; background: rgba(239, 68, 68, 0.1); border-radius: 6px; text-align: center;">
                <div style="font-size: 1.5rem; font-weight: bold; color: #ef4444;">${rejectCount}</div>
                <div style="color: #94a3b8; font-size: 0.8rem;">👎 反对</div>
            </div>
            <div style="padding: 8px; background: rgba(107, 114, 128, 0.1); border-radius: 6px; text-align: center;">
                <div style="font-size: 1.5rem; font-weight: bold; color: #6b7280;">${holdCount}</div>
                <div style="color: #94a3b8; font-size: 0.8rem;">⚪ 观望</div>
            </div>
            <div style="padding: 8px; background: rgba(16, 185, 129, 0.1); border-radius: 6px; text-align: center;">
                <div style="font-size: 1.5rem; font-weight: bold; color: #10b981;">${allowedCount}</div>
                <div style="color: #94a3b8; font-size: 0.8rem;">✅ 风控通过</div>
            </div>
        </div>
        <div style="margin-top: 12px; padding: 10px; background: rgba(245, 158, 11, 0.05); border-radius: 6px; border-left: 3px solid #f59e0b; font-size: 0.85rem; color: #94a3b8;">
            <strong style="color: #f59e0b;"><i class="fas fa-info-circle"></i> 说明：</strong>
            ${finalDecision === 'HOLD' ? 
                '当前无明确交易信号。可能原因：1) 多个 Agent 意见分歧；2) 置信度未达阈值；3) 市场条件不满足入场要求。请查看详细投票理由了解具体原因。' :
                `最终决策为 ${finalDecision}，基于 ${approveCount} 个 Agent 赞成，${rejectCount} 个反对，${holdCount} 个观望。`}
        </div>
    `;
    
    container.appendChild(summaryDiv);
}

/**
 * 隐藏决策显示
 */
function hideDecisionDisplay() {
    const container = document.getElementById('latestDecisionContainer');
    if (container) {
        container.style.display = 'none';
    }
}

/**
 * 隐藏加载提示
 */
let loadingToast = null;
function showLoading(message) {
    loadingToast = showToast(message, 'info', 30000); // 30 秒超时
}

function hideLoading() {
    if (loadingToast) {
        loadingToast.remove();
        loadingToast = null;
    }
}

// ============================================
// 动态风险管理配置
// ============================================

/**
 * 初始化风险管理表单
 */
function initRiskManagementForm() {
    const form = document.getElementById('riskManagementForm');
    const saveBtn = document.getElementById('saveRiskConfigBtn');
    
    console.log('🔍 初始化风控表单...', { form, saveBtn });
    
    if (!form || !saveBtn) {
        console.error('❌ 找不到表单或按钮元素');
        return;
    }
    
    // 加载当前配置
    loadRiskConfig();
    
    // 绑定按钮点击事件（不使用表单 submit）
    saveBtn.addEventListener('click', async function(e) {
        console.log('🖱️ 保存按钮被点击');
        e.preventDefault();
        e.stopPropagation();
        
        // 立即禁用按钮防止重复点击
        saveBtn.disabled = true;
        saveBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> 保存中...';
        
        try {
            await saveRiskConfig();
        } catch (error) {
            console.error('❌ 保存失败:', error);
        } finally {
            // 恢复按钮状态
            saveBtn.disabled = false;
            saveBtn.innerHTML = '<i class="fas fa-save"></i> 保存风控参数';
        }
    });
    
    console.log('✅ 风控表单初始化完成');
}

/**
 * 加载风控配置
 */
async function loadRiskConfig() {
    try {
        const response = await fetch('/api/config/risk');
        const data = await response.json();
        
        if (data.success && data.config) {
            const config = data.config;
            
            // 动态止损止盈
            if (config.dynamic_stop_loss) {
                document.getElementById('dynamicSlEnabled').checked = config.dynamic_stop_loss.enabled || false;
                document.getElementById('atrMultiplierSl').value = config.dynamic_stop_loss.atr_multiplier_sl || 2.0;
                document.getElementById('minStopLossPoints').value = config.dynamic_stop_loss.min_stop_loss_points || 500;
                document.getElementById('maxStopLossPoints').value = config.dynamic_stop_loss.max_stop_loss_points || 2000;
                document.getElementById('riskRewardRatio').value = config.dynamic_stop_loss.risk_reward_ratio || 2.0;
            }
            
            // 移动止损
            if (config.trailing_stop) {
                document.getElementById('trailingStopEnabled').checked = config.trailing_stop.enabled || false;
                document.getElementById('trailingActivationPoints').value = config.trailing_stop.activation_points || 300;
                document.getElementById('trailingDistancePoints').value = config.trailing_stop.trailing_distance_points || 200;
            }
            
            // 分批止盈
            if (config.partial_take_profit) {
                document.getElementById('partialTpEnabled').checked = config.partial_take_profit.enabled || false;
                
                // 从 levels 中提取第一级和第二级的盈利目标
                const levels = config.partial_take_profit.levels || [];
                if (levels.length >= 1) {
                    document.getElementById('level1ProfitPoints').value = levels[0].profit_points || 400;
                }
                if (levels.length >= 2) {
                    document.getElementById('level2ProfitPoints').value = levels[1].profit_points || 800;
                }
            }
            
            // 🎯 新增: 智能挂单配置
            if (config.pending_order_lifetime_minutes) {
                const pendingLifetime = document.getElementById('pendingOrderLifetime');
                if (pendingLifetime) {
                    pendingLifetime.value = config.pending_order_lifetime_minutes;
                }
            }
            if (config.pending_order_check_interval) {
                const pendingCheckInterval = document.getElementById('pendingOrderCheckInterval');
                if (pendingCheckInterval) {
                    pendingCheckInterval.value = config.pending_order_check_interval;
                }
            }
            
            console.log('✅ 风控配置加载成功');
            
            // 🎯 更新配置摘要显示
            updateConfigSummary(config);
        }
    } catch (error) {
        console.error('❌ 加载风控配置失败:', error);
    }
}

/**
 * 更新配置摘要显示
 */
function updateConfigSummary(config) {
    try {
        // 动态止损配置
        if (config.dynamic_stop_loss) {
            document.getElementById('currentMinSL').textContent = config.dynamic_stop_loss.min_stop_loss_points || 600;
            document.getElementById('currentMaxSL').textContent = config.dynamic_stop_loss.max_stop_loss_points || 2000;
            document.getElementById('currentRR').textContent = config.dynamic_stop_loss.risk_reward_ratio || 2.0;
        }
        
        // 风险比例
        document.getElementById('currentRisk').textContent = ((config.risk_per_trade || 0.01) * 100).toFixed(1);
        
        // 移动止损配置
        if (config.trailing_stop) {
            document.getElementById('currentTrailingAct').textContent = config.trailing_stop.activation_points || 400;
        }
        
        // 分批止盈配置
        if (config.partial_take_profit && config.partial_take_profit.levels) {
            const levels = config.partial_take_profit.levels;
            if (levels.length >= 1) {
                document.getElementById('currentTP1').textContent = levels[0].profit_points || 600;
            }
        }
        
        console.log('✅ 配置摘要已更新');
    } catch (error) {
        console.error('❌ 更新配置摘要失败:', error);
    }
}

/**
 * 保存风控配置
 */
async function saveRiskConfig() {
    // 设置保存标志，防止 beforeunload 警告
    AppState.isSavingConfig = true;
    
    try {
        showToast('正在保存风控参数...', 'info');
        
        const config = {
            dynamic_stop_loss: {
                enabled: document.getElementById('dynamicSlEnabled').checked,
                atr_multiplier_sl: parseFloat(document.getElementById('atrMultiplierSl').value),
                min_stop_loss_points: parseInt(document.getElementById('minStopLossPoints').value),
                max_stop_loss_points: parseInt(document.getElementById('maxStopLossPoints').value),
                risk_reward_ratio: parseFloat(document.getElementById('riskRewardRatio').value)
            },
            trailing_stop: {
                enabled: document.getElementById('trailingStopEnabled').checked,
                activation_points: parseInt(document.getElementById('trailingActivationPoints').value),
                trailing_distance_points: parseInt(document.getElementById('trailingDistancePoints').value),
                step_size_points: 50  // 固定值
            },
            partial_take_profit: {
                enabled: document.getElementById('partialTpEnabled').checked,
                check_interval: 10,  // 固定值
                levels: [
                    {
                        level: 1,
                        close_percentage: 50,
                        profit_points: parseInt(document.getElementById('level1ProfitPoints').value),
                        move_sl_to_breakeven: true,
                        description: "第一目标：半仓止盈，止损移至保本"
                    },
                    {
                        level: 2,
                        close_percentage: 30,
                        profit_points: parseInt(document.getElementById('level2ProfitPoints').value),
                        trail_remaining: true,
                        description: "第二目标：再平30%，剩余使用移动止损"
                    },
                    {
                        level: 3,
                        close_percentage: 20,
                        use_trailing_stop: true,
                        description: "第三目标：剩余20%让利润奔跑"
                    }
                ]
            }
        };
        
        console.log('📤 发送配置:', JSON.stringify(config, null, 2));
        
        const response = await fetch('/api/config/risk', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ config })
        });
        
        const data = await response.json();
        console.log('📥 收到响应:', data);
        
        if (data.success) {
            showToast('✅ 风控参数保存成功！重启系统后生效', 'success', 5000);
            console.log('✅ 风控配置已保存');
        } else {
            showToast('❌ 保存失败: ' + (data.error || '未知错误'), 'error', 5000);
        }
        
        return data;
    } catch (error) {
        console.error('❌ 保存风控配置失败:', error);
        showToast('❌ 保存失败: ' + error.message, 'error', 5000);
        throw error; // 重新抛出以便 finally 块执行
    } finally {
        // 清除保存标志
        AppState.isSavingConfig = false;
    }
}

// 暴露测试函数到全局
window.testSaveRiskConfig = async function() {
    console.log('🧪 手动测试保存风控配置...');
    await saveRiskConfig();
};

// 测试 Toast 功能
setTimeout(() => {
    console.log('🧪 测试 Toast 功能...');
    showToast('✅ Toast 功能正常！', 'success', 3000);
}, 2000);

// ============================================
// 全局函数暴露
// ============================================
window.clearSavedAccounts = function() {
    AccountManager.clearAll();
};

// ============================================
// ✅ Self-Improving Agent Web 界面功能 (Phase 5)
// ============================================

/**
 * 加载 Self-Improving Agent 综合报告
 */
async function loadSelfImprovingReport() {
    try {
        showToast('🔄 正在加载自我改进报告...', 'info', 2000);
        
        // 1. 加载综合报告
        const reportResponse = await fetch('/api/self-improving/report');
        const reportData = await reportResponse.json();
        
        if (reportData.success) {
            updateSelfImprovingUI(reportData.report);
            
            // 2. 🆕 加载真实技术指标
            try {
                const techResponse = await fetch('/api/self-improving/technical-indicators');
                const techData = await techResponse.json();
                
                if (techData.success) {
                    console.log('📊 获取到真实技术指标:', techData.indicators);
                    updateTechnicalIndicatorCharts(techData.indicators);
                } else {
                    console.warn('⚠️ 技术指标 API 返回失败:', techData.error);
                }
            } catch (techError) {
                console.error('❌ 加载技术指标失败:', techError);
            }
            
            showToast('✅ 报告加载成功', 'success', 3000);
        } else {
            showToast('❌ 加载失败: ' + (reportData.error || '未知错误'), 'error', 3000);
        }
    } catch (error) {
        console.error('❌ 加载自我改进报告失败:', error);
        showToast('❌ 网络错误: ' + error.message, 'error', 3000);
    }
}

/**
 * 更新 Self-Improving Agent UI
 */
function updateSelfImprovingUI(report) {
    console.log('📊 更新 Self-Improving Agent UI:', report);
    
    // 更新状态
    document.getElementById('selfImprovingStatus').textContent = '已激活';
    document.getElementById('selfImprovingStatus').style.background = 'rgba(46, 204, 113, 0.3)';
    
    // Phase 4: 更新市场状态
    if (report.phase4_continuous_learning && report.phase4_continuous_learning.market_regime) {
        updateMarketRegime(report.phase4_continuous_learning.market_regime);
    }
    
    // 🆕 初始化 ADX/ATR 技术指标图表
    initTechnicalIndicatorCharts();
    
    // Phase 4: 更新策略库
    if (report.phase4_continuous_learning && report.phase4_continuous_learning.strategy_library) {
        updateStrategyLibrary(report.phase4_continuous_learning.strategy_library);
    }
    
    // Phase 4: 更新学习指标
    if (report.phase4_continuous_learning && report.phase4_continuous_learning.learning_metrics) {
        updateLearningMetrics(report.phase4_continuous_learning.learning_metrics);
    }
    
    // Phase 4: 更新进化日志
    if (report.phase4_continuous_learning && report.phase4_continuous_learning.evolution_log_summary) {
        updateEvolutionLog(report.phase4_continuous_learning.evolution_log_summary);
    }
    
    // Phase 2 & 3: 更新优化统计
    updateOptimizationStats(report);
    
    // Phase 2: 更新知识库摘要
    if (report.knowledge_base) {
        updateKnowledgeBaseSummary(report.knowledge_base);
    }
}

/**
 * 更新市场状态显示 - 现在重定向到新的增强版函数
 */
function updateMarketRegime(marketRegimeData) {
    console.log('⚠️ updateMarketRegime 被调用，重定向到 updateMarketRegimeEnhanced');
    
    // 如果新函数可用，使用新函数
    if (window.updateMarketRegimeEnhanced) {
        // 转换数据格式
        const enhancedData = {
            regime: marketRegimeData.current_regime || 'sideways',
            confidence: 0.7,
            trend_strength: 0.5,
            volatility: 0.5
        };
        window.updateMarketRegimeEnhanced(enhancedData);
    }
}

/**
 * 🆕 初始化 ADX/ATR 技术指标图表
 */
let adxChartInstance = null;
let atrChartInstance = null;

function initTechnicalIndicatorCharts() {
    // 销毁旧图表（如果存在）
    if (adxChartInstance) {
        adxChartInstance.destroy();
    }
    if (atrChartInstance) {
        atrChartInstance.destroy();
    }
    
    // 生成模拟数据（实际应从后端获取）
    const labels = Array.from({length: 20}, (_, i) => `${i+1}`);
    const adxData = generateSimulatedAdxData();
    const atrData = generateSimulatedAtrData();
    
    // ADX 图表配置
    const adxCtx = document.getElementById('adxChart');
    if (adxCtx) {
        adxChartInstance = new Chart(adxCtx, {
            type: 'line',
            data: {
                labels: labels,
                datasets: [{
                    label: 'ADX',
                    data: adxData,
                    borderColor: '#0ea5e9',
                    backgroundColor: 'rgba(14, 165, 233, 0.1)',
                    borderWidth: 2,
                    fill: true,
                    tension: 0.4,
                    pointRadius: 3,
                    pointBackgroundColor: '#0ea5e9',
                    pointBorderColor: '#fff',
                    pointBorderWidth: 2
                }, {
                    label: '阈值 (25)',
                    data: Array(20).fill(25),
                    borderColor: '#ef4444',
                    borderWidth: 2,
                    borderDash: [5, 5],
                    fill: false,
                    pointRadius: 0
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: true,
                        labels: {
                            color: '#94a3b8',
                            font: { size: 11 }
                        }
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        max: 100,
                        grid: {
                            color: 'rgba(255, 255, 255, 0.05)'
                        },
                        ticks: {
                            color: '#94a3b8',
                            font: { size: 10 }
                        }
                    },
                    x: {
                        grid: {
                            color: 'rgba(255, 255, 255, 0.05)'
                        },
                        ticks: {
                            color: '#94a3b8',
                            font: { size: 10 }
                        }
                    }
                }
            }
        });
        
        // 更新当前 ADX 值
        const currentAdx = adxData[adxData.length - 1];
        document.getElementById('currentAdxValue').textContent = `当前: ${currentAdx.toFixed(1)}`;
    }
    
    // ATR 图表配置
    const atrCtx = document.getElementById('atrChart');
    if (atrCtx) {
        atrChartInstance = new Chart(atrCtx, {
            type: 'line',
            data: {
                labels: labels,
                datasets: [{
                    label: 'ATR%',
                    data: atrData,
                    borderColor: '#f59e0b',
                    backgroundColor: 'rgba(245, 158, 11, 0.1)',
                    borderWidth: 2,
                    fill: true,
                    tension: 0.4,
                    pointRadius: 3,
                    pointBackgroundColor: '#f59e0b',
                    pointBorderColor: '#fff',
                    pointBorderWidth: 2
                }, {
                    label: '阈值 (1.0%)',
                    data: Array(20).fill(1.0),
                    borderColor: '#ef4444',
                    borderWidth: 2,
                    borderDash: [5, 5],
                    fill: false,
                    pointRadius: 0
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: true,
                        labels: {
                            color: '#94a3b8',
                            font: { size: 11 }
                        }
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        grid: {
                            color: 'rgba(255, 255, 255, 0.05)'
                        },
                        ticks: {
                            color: '#94a3b8',
                            font: { size: 10 },
                            callback: function(value) {
                                return value.toFixed(1) + '%';
                            }
                        }
                    },
                    x: {
                        grid: {
                            color: 'rgba(255, 255, 255, 0.05)'
                        },
                        ticks: {
                            color: '#94a3b8',
                            font: { size: 10 }
                        }
                    }
                }
            }
        });
        
        // 更新当前 ATR 值
        const currentAtr = atrData[atrData.length - 1];
        document.getElementById('currentAtrValue').textContent = `当前: ${currentAtr.toFixed(2)}%`;
    }
}

/**
 * 生成模拟 ADX 数据
 */
function generateSimulatedAdxData() {
    const data = [];
    let value = 20;
    for (let i = 0; i < 20; i++) {
        value += (Math.random() - 0.5) * 10;
        value = Math.max(5, Math.min(60, value));  // 限制范围 5-60
        data.push(value);
    }
    return data;
}

/**
 * 生成模拟 ATR 数据
 */
function generateSimulatedAtrData() {
    const data = [];
    let value = 0.8;
    for (let i = 0; i < 20; i++) {
        value += (Math.random() - 0.5) * 0.4;
        value = Math.max(0.2, Math.min(2.5, value));  // 限制范围 0.2%-2.5%
        data.push(value);
    }
    return data;
}

/**
 * 🆕 更新技术指标图表（从后端获取真实数据）
 */
function updateTechnicalIndicatorCharts(technicalData) {
    if (!technicalData) {
        console.warn('⚠️ 无技术指标数据，使用模拟数据');
        initTechnicalIndicatorCharts();
        return;
    }
    
    console.log('📊 更新真实技术指标:', technicalData);
    
    // 更新 ADX 图表
    if (adxChartInstance && technicalData.adx !== undefined) {
        const adxValue = technicalData.adx;
        // 生成历史数据（这里简化为单点，实际应从后端获取历史序列）
        const adxHistory = Array(19).fill(adxValue * 0.9).concat([adxValue]);
        adxChartInstance.data.datasets[0].data = adxHistory;
        adxChartInstance.update();
        document.getElementById('currentAdxValue').textContent = `当前: ${adxValue.toFixed(1)}`;
        console.log(`✅ ADX 图表已更新: ${adxValue.toFixed(1)}`);
    }
    
    // 更新 ATR 图表
    if (atrChartInstance && technicalData.atr_pct !== undefined) {
        const atrValue = technicalData.atr_pct;
        // 生成历史数据
        const atrHistory = Array(19).fill(atrValue * 0.95).concat([atrValue]);
        atrChartInstance.data.datasets[0].data = atrHistory;
        atrChartInstance.update();
        document.getElementById('currentAtrValue').textContent = `当前: ${atrValue.toFixed(2)}%`;
        console.log(`✅ ATR 图表已更新: ${atrValue.toFixed(2)}%`);
    }
    
    console.log('📊 技术指标图表已更新完成');
}

/**
 * 更新策略库显示
 */
function updateStrategyLibrary(strategyLibraryData) {
    const container = document.getElementById('strategyLibraryContainer');
    const strategyElement = document.getElementById('currentActiveStrategy');
    
    if (!container) return;
    
    const strategies = strategyLibraryData.strategies || {};
    const currentStrategy = strategyLibraryData.current_strategy;
    const currentStrategyInfo = strategyLibraryData.current_strategy_info;
    
    // 更新当前使用策略显示（增强版）
    if (strategyElement && currentStrategyInfo) {
        strategyElement.textContent = currentStrategyInfo.name || '未选择';
        strategyElement.title = currentStrategyInfo.description || '';
        
        const strategyColors = {
            'trend_following': '#3b82f6',
            'mean_reversion': '#10b981',
            'breakout': '#f59e0b',
            'momentum': '#8b5cf6',
            'multi_timeframe': '#667eea',
            'grid_trading': '#14b8a6',
            'scalping': '#ec4899',
            'smart_entry': '#06b6d4',
            'contrarian': '#ef4444',
            'swing_trading': '#f97316',
            'hybrid': '#6366f1'
        };
        
        const color = strategyColors[currentStrategy] || '#667eea';
        strategyElement.style.background = `linear-gradient(135deg, ${color} 0%, ${color}dd 100%)`;
        strategyElement.style.webkitBackgroundClip = 'text';
        strategyElement.style.webkitTextFillColor = 'transparent';
        strategyElement.style.backgroundClip = 'text';
        
        console.log(`🎯 当前策略: ${currentStrategyInfo.name}`);
        
        // 🆕 显示策略参数详情
        displayCurrentStrategyDetails(currentStrategyInfo);
    }
    
    let html = '';
    
    for (const [strategyId, strategy] of Object.entries(strategies)) {
        const isActive = strategyId === currentStrategy;
        const perf = strategy.performance || {};
        const winRate = perf.win_rate ? (perf.win_rate * 100).toFixed(1) : 'N/A';
        const totalTrades = perf.total_trades || 0;
        const avgPnl = perf.avg_pnl ? `$${perf.avg_pnl.toFixed(2)}` : 'N/A';
        const bestRegime = strategy.best_regime || 'unknown';
        
        // 市场状态标签 - 与后端保持一致
        const regimeLabels = {
            'strong_uptrend': '🚀 强势上涨',
            'weak_uptrend': '📈 弱势上涨',
            'sideways': '🔄 横盘整理',
            'weak_downtrend': '📉 弱势下跌',
            'strong_downtrend': '💥 强势下跌',
            'high_volatility': '⚡ 高波动',
            'low_volatility': '🌊 低波动',
            'unknown': '❓ 未知'
        };
        
        html += `
            <div class="strategy-card" style="
                background: ${isActive ? 'linear-gradient(135deg, rgba(102, 126, 234, 0.2) 0%, rgba(118, 75, 162, 0.2) 100%)' : 'rgba(255, 255, 255, 0.05)'};
                border: ${isActive ? '2px solid #667eea' : '1px solid rgba(255, 255, 255, 0.1)'};
                border-radius: 12px;
                padding: 20px;
                transition: all 0.3s ease;
            ">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px;">
                    <h5 style="margin: 0; color: ${isActive ? '#667eea' : '#ccc'}; font-size: 1.1rem;">
                        ${isActive ? '<i class="fas fa-check-circle"></i> ' : ''}${strategy.name}
                    </h5>
                    ${isActive ? '<span style="background: #667eea; color: white; padding: 4px 10px; border-radius: 12px; font-size: 0.8rem;">当前使用</span>' : ''}
                </div>
                <p style="color: #999; font-size: 0.9rem; margin: 0 0 15px 0; min-height: 40px;">${strategy.description || '无描述'}</p>
                
                <!-- 市场状态标签 -->
                <div style="margin-bottom: 15px;">
                    <span style="
                        display: inline-block;
                        background: rgba(139, 92, 246, 0.2);
                        color: #8b5cf6;
                        padding: 4px 12px;
                        border-radius: 12px;
                        font-size: 0.85rem;
                        border: 1px solid rgba(139, 92, 246, 0.3);
                    ">
                        ${regimeLabels[bestRegime] || bestRegime}
                    </span>
                </div>
                
                <div style="display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; margin-bottom: 15px;">
                    <div style="background: rgba(0, 0, 0, 0.2); padding: 10px; border-radius: 8px; text-align: center;">
                        <div style="font-size: 0.8rem; color: #999;">总交易</div>
                        <div style="font-size: 1.3rem; font-weight: bold; color: #3498db;">${totalTrades}</div>
                    </div>
                    <div style="background: rgba(0, 0, 0, 0.2); padding: 10px; border-radius: 8px; text-align: center;">
                        <div style="font-size: 0.8rem; color: #999;">胜率</div>
                        <div style="font-size: 1.3rem; font-weight: bold; color: ${parseFloat(winRate) > 50 ? '#2ecc71' : '#e74c3c'};">${winRate}%</div>
                    </div>
                    <div style="background: rgba(0, 0, 0, 0.2); padding: 10px; border-radius: 8px; text-align: center;">
                        <div style="font-size: 0.8rem; color: #999;">平均盈亏</div>
                        <div style="font-size: 1.3rem; font-weight: bold; color: ${parseFloat(avgPnl.replace('$', '')) > 0 ? '#2ecc71' : '#e74c3c'};">${avgPnl}</div>
                    </div>
                    <div style="background: rgba(0, 0, 0, 0.2); padding: 10px; border-radius: 8px; text-align: center;">
                        <div style="font-size: 0.8rem; color: #999;">激活次数</div>
                        <div style="font-size: 1.3rem; font-weight: bold; color: #f39c12;">${strategy.activation_count || 0}</div>
                    </div>
                </div>
                
                ${!isActive ? `
                <button class="btn btn-sm" onclick="switchStrategy('${strategyId}')" 
                    style="width: 100%; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; border: none; padding: 10px; border-radius: 8px; cursor: pointer; font-weight: bold;">
                    <i class="fas fa-exchange-alt"></i> 切换到此策略
                </button>
                ` : `
                <div style="text-align: center; padding: 10px; background: rgba(102, 126, 234, 0.1); border-radius: 8px; color: #667eea;">
                    <i class="fas fa-star"></i> 正在使用此策略
                </div>
                `}
            </div>
        `;
    }
    
    container.innerHTML = html;
}

/**
 * 🆕 显示当前激活策略的详细信息（横向4板块布局）
 */
function displayCurrentStrategyDetails(strategyInfo) {
    // 查找或创建策略详情容器
    let detailsContainer = document.getElementById('currentStrategyDetails');
    
    if (!detailsContainer) {
        console.error('❌ currentStrategyDetails 容器不存在');
        return;
    }
    
    const params = strategyInfo.params || {};
    
    // 构建横向4板块 HTML
    let html = `
        <!-- 板块1: 止损点数 -->
        <div style="background: rgba(0, 0, 0, 0.2); padding: 10px; border-radius: 8px; text-align: center; border: 1px solid rgba(239, 68, 68, 0.3);">
            <div style="font-size: 0.7rem; color: #999; margin-bottom: 5px; font-weight: 500;">止损点数</div>
            <div style="font-size: 1.1rem; font-weight: bold; color: #ef4444;">${params.stop_loss_points || 'N/A'}</div>
        </div>
        
        <!-- 板块2: 止盈点数 -->
        <div style="background: rgba(0, 0, 0, 0.2); padding: 10px; border-radius: 8px; text-align: center; border: 1px solid rgba(16, 185, 129, 0.3);">
            <div style="font-size: 0.7rem; color: #999; margin-bottom: 5px; font-weight: 500;">止盈点数</div>
            <div style="font-size: 1.1rem; font-weight: bold; color: #10b981;">${params.take_profit_points || 'N/A'}</div>
        </div>
        
        <!-- 板块3: 仓位大小 -->
        <div style="background: rgba(0, 0, 0, 0.2); padding: 10px; border-radius: 8px; text-align: center; border: 1px solid rgba(59, 130, 246, 0.3);">
            <div style="font-size: 0.7rem; color: #999; margin-bottom: 5px; font-weight: 500;">仓位大小</div>
            <div style="font-size: 1.1rem; font-weight: bold; color: #3b82f6;">${params.position_size || 'N/A'}</div>
        </div>
        
        <!-- 板块4: 移动止损 -->
        <div style="background: rgba(0, 0, 0, 0.2); padding: 10px; border-radius: 8px; text-align: center; border: 1px solid ${params.trailing_stop ? 'rgba(16, 185, 129, 0.3)' : 'rgba(107, 114, 128, 0.3)'};">
            <div style="font-size: 0.7rem; color: #999; margin-bottom: 5px; font-weight: 500;">移动止损</div>
            <div style="font-size: 1.1rem; font-weight: bold; color: ${params.trailing_stop ? '#10b981' : '#6b7280'};">
                ${params.trailing_stop ? '✅ 启用' : '❌ 禁用'}
            </div>
        </div>
    `;
    
    // 如果有特殊参数，添加额外信息行
    const specialParams = [];
    if (params.partial_tp_1_points) {
        specialParams.push(`分批止盈1: ${params.partial_tp_1_points}点 (${(params.partial_tp_1_ratio * 100).toFixed(0)}%)`);
    }
    if (params.partial_tp_2_points) {
        specialParams.push(`分批止盈2: ${params.partial_tp_2_points}点 (${(params.partial_tp_2_ratio * 100).toFixed(0)}%)`);
    }
    if (params.grid_levels) {
        specialParams.push(`网格层数: ${params.grid_levels}, 间距: ${params.grid_spacing}点`);
    }
    if (params.momentum_weight) {
        specialParams.push(`多因子权重: 动量${(params.momentum_weight * 100).toFixed(0)}% + 趋势${(params.trend_weight * 100).toFixed(0)}%`);
    }
    if (params.max_hold_time_minutes) {
        specialParams.push(`最大持仓: ${params.max_hold_time_minutes}分钟`);
    }
    if (params.min_hold_hours) {
        specialParams.push(`最小持仓: ${params.min_hold_hours}小时`);
    }
    
    if (specialParams.length > 0) {
        html += `
            <div style="grid-column: 1 / -1; margin-top: 8px; padding: 8px; background: rgba(139, 92, 246, 0.1); border-radius: 6px; border-left: 3px solid #8b5cf6;">
                <div style="font-size: 0.75rem; color: #e2e8f0; line-height: 1.5;">
                    <i class="fas fa-cog" style="color: #8b5cf6;"></i> ${specialParams.join(' | ')}
                </div>
            </div>
        `;
    }
    
    detailsContainer.innerHTML = html;
}

/**
 * 切换策略
 */
async function switchStrategy(strategyId) {
    if (!confirm(`确定要切换到该策略吗？`)) return;
    
    try {
        showToast('🔄 正在切换策略...', 'info', 2000);
        
        const response = await fetch('/api/self-improving/switch-strategy', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ strategy_id: strategyId })
        });
        
        const data = await response.json();
        
        if (data.success) {
            showToast('✅ 策略切换成功', 'success', 3000);
            // 重新加载报告
            setTimeout(() => loadSelfImprovingReport(), 1000);
        } else {
            showToast('❌ 切换失败: ' + (data.error || '未知错误'), 'error', 3000);
        }
    } catch (error) {
        console.error('❌ 切换策略失败:', error);
        showToast('❌ 网络错误: ' + error.message, 'error', 3000);
    }
}

/**
 * 刷新策略库
 */
function refreshStrategyLibrary() {
    loadSelfImprovingReport();
}

/**
 * 更新学习指标
 */
function updateLearningMetrics(metrics) {
    document.getElementById('totalLearningCycles').textContent = metrics.total_learning_cycles || 0;
    document.getElementById('successfulAdaptations').textContent = metrics.successful_adaptations || 0;
    document.getElementById('failedAdaptations').textContent = metrics.failed_adaptations || 0;
    document.getElementById('avgAdaptationTime').textContent = (metrics.avg_adaptation_time || 0).toFixed(1) + 's';
}

/**
 * 更新进化日志
 */
function updateEvolutionLog(logSummary) {
    const container = document.getElementById('evolutionLogContainer');
    if (!container) return;
    
    const events = logSummary.recent_events || [];
    
    if (events.length === 0) {
        container.innerHTML = `
            <div class="empty-state" style="padding: 40px; text-align: center; color: #999;">
                <i class="fas fa-inbox" style="font-size: 2rem; margin-bottom: 10px;"></i>
                <p>暂无进化日志</p>
            </div>
        `;
        return;
    }
    
    let html = '<div style="display: flex; flex-direction: column; gap: 12px;">';
    
    events.forEach((event, index) => {
        const time = new Date(event.timestamp).toLocaleString('zh-CN');
        const eventType = event.event_type || 'unknown';
        
        let icon = 'fa-info-circle';
        let color = '#3498db';
        
        if (eventType === 'strategy_switch') {
            icon = 'fa-exchange-alt';
            color = '#667eea';
        } else if (eventType === 'optimization') {
            icon = 'fa-cogs';
            color = '#2ecc71';
        } else if (eventType === 'rollback') {
            icon = 'fa-undo';
            color = '#e74c3c';
        }
        
        html += `
            <div style="
                background: rgba(255, 255, 255, 0.05);
                border-left: 3px solid ${color};
                padding: 15px;
                border-radius: 8px;
                transition: all 0.3s ease;
            " onmouseover="this.style.background='rgba(255, 255, 255, 0.1)'" onmouseout="this.style.background='rgba(255, 255, 255, 0.05)'">
                <div style="display: flex; align-items: center; gap: 10px; margin-bottom: 8px;">
                    <i class="fas ${icon}" style="color: ${color}; font-size: 1.2rem;"></i>
                    <strong style="color: ${color};">${getEventTypeName(eventType)}</strong>
                    <span style="color: #999; font-size: 0.85rem; margin-left: auto;">${time}</span>
                </div>
                <div style="color: #ccc; font-size: 0.9rem; line-height: 1.5;">
                    ${formatEventDetails(event)}
                </div>
            </div>
        `;
    });
    
    html += '</div>';
    container.innerHTML = html;
}

/**
 * 🆕 格式化事件详情（增强版）
 */
function formatEventDetails(event) {
    const eventType = event.event_type || 'unknown';
    
    if (eventType === 'strategy_switch') {
        // 策略切换事件
        const fromStrategy = event.from_strategy || '无';
        const toStrategy = event.to_strategy || '未知';
        const reason = event.reason || '自动选择';
        const marketRegime = event.market_regime || '未知';
        
        return `
            <div style="margin-top: 5px;">
                <div><strong>从:</strong> ${fromStrategy} → <strong>到:</strong> ${toStrategy}</div>
                <div style="margin-top: 5px;"><strong>原因:</strong> ${reason}</div>
                <div style="margin-top: 3px;"><strong>市场状态:</strong> ${marketRegime}</div>
            </div>
        `;
    } else if (eventType === 'optimization') {
        // 优化事件
        const metric = event.metric || 'N/A';
        const oldValue = event.old_value !== undefined ? event.old_value : 'N/A';
        const newValue = event.new_value !== undefined ? event.new_value : 'N/A';
        
        return `
            <div style="margin-top: 5px;">
                <div><strong>指标:</strong> ${metric}</div>
                <div style="margin-top: 3px;"><strong>变化:</strong> ${oldValue} → ${newValue}</div>
            </div>
        `;
    } else if (eventType === 'rollback') {
        // 回滚事件
        const reason = event.reason || '性能下降';
        
        return `
            <div style="margin-top: 5px;">
                <div><strong>原因:</strong> ${reason}</div>
            </div>
        `;
    } else {
        // 默认显示
        return event.reason || event.details || '无详细信息';
    }
}

/**
 * 获取事件类型名称
 */
function getEventTypeName(eventType) {
    const names = {
        'strategy_switch': '策略切换',
        'optimization': '参数优化',
        'rollback': '参数回滚',
        'knowledge_update': '知识更新'
    };
    return names[eventType] || eventType;
}

/**
 * 更新优化统计
 */
function updateOptimizationStats(report) {
    document.getElementById('totalOptimizations').textContent = report.optimizations_applied || 0;
    
    // A/B测试次数
    const abTests = report.ab_tests || {};
    document.getElementById('abTestCount').textContent = Object.keys(abTests).length;
    
    // 回滚次数（从回滚历史计算）
    const rollbackHistory = report.rollback_history || [];
    document.getElementById('rollbackCount').textContent = rollbackHistory.length;
}

/**
 * 更新知识库摘要
 */
function updateKnowledgeBaseSummary(knowledgeBase) {
    const categories = Object.keys(knowledgeBase);
    let totalEntries = 0;
    
    categories.forEach(cat => {
        if (typeof knowledgeBase[cat] === 'object') {
            totalEntries += Object.keys(knowledgeBase[cat]).length;
        }
    });
    
    document.getElementById('knowledgeCategories').textContent = categories.length;
    document.getElementById('knowledgeEntries').textContent = totalEntries;
}

/**
 * 导出知识
 */
async function exportKnowledge() {
    try {
        showToast('📤 正在导出知识...', 'info', 2000);
        
        const response = await fetch('/api/self-improving/export-knowledge');
        const data = await response.json();
        
        if (data.success) {
            // 创建下载链接
            const blob = new Blob([JSON.stringify(data.knowledge, null, 2)], { type: 'application/json' });
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `self_improving_knowledge_${new Date().toISOString().slice(0, 10)}.json`;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            URL.revokeObjectURL(url);
            
            showToast('✅ 知识导出成功', 'success', 3000);
        } else {
            showToast('❌ 导出失败: ' + (data.error || '未知错误'), 'error', 3000);
        }
    } catch (error) {
        console.error('❌ 导出知识失败:', error);
        showToast('❌ 网络错误: ' + error.message, 'error', 3000);
    }
}

/**
 * 导入知识
 */
async function importKnowledge() {
    const input = document.createElement('input');
    input.type = 'file';
    input.accept = '.json';
    
    input.onchange = async (e) => {
        const file = e.target.files[0];
        if (!file) return;
        
        try {
            const content = await file.text();
            const knowledge = JSON.parse(content);
            
            showToast('📥 正在导入知识...', 'info', 2000);
            
            const response = await fetch('/api/self-improving/import-knowledge', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ knowledge: knowledge })
            });
            
            const data = await response.json();
            
            if (data.success) {
                showToast('✅ 知识导入成功，请刷新页面查看', 'success', 3000);
                setTimeout(() => loadSelfImprovingReport(), 1000);
            } else {
                showToast('❌ 导入失败: ' + (data.error || '未知错误'), 'error', 3000);
            }
        } catch (error) {
            console.error('❌ 导入知识失败:', error);
            showToast('❌ 文件格式错误或网络错误', 'error', 3000);
        }
    };
    
    input.click();
}

// 页面加载完成后自动加载一次报告
setTimeout(() => {
    console.log('🔄 自动加载 Self-Improving Agent 报告...');
    loadSelfImprovingReport();
    console.log('🔄 自动加载 Agent 统计数据...');
    refreshAgentStats();
}, 3000);

// ============================================
// 🆕 系统优化监控功能
// ============================================

/**
 * 刷新优化统计数据
 */
async function refreshOptimizationStats() {
    try {
        showToast('🔄 正在刷新优化统计...', 'info', 1500);
        
        // 调用后端 API 获取 DeepSeek 统计信息
        const response = await fetch('/api/deepseek/stats');
        
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }
        
        const data = await response.json();
        
        if (data.success) {
            updateOptimizationDisplay(data.stats);
            showToast('✅ 统计数据已更新', 'success', 2000);
        } else {
            throw new Error(data.error || '获取统计数据失败');
        }
    } catch (error) {
        console.error('❌ 刷新优化统计失败:', error);
        showToast('❌ 刷新失败: ' + error.message, 'error', 3000);
    }
}

/**
 * 更新优化面板显示
 */
function updateOptimizationDisplay(stats) {
    console.log('📊 更新优化面板显示:', stats);
    
    // 1. DeepSeek 集成状态
    if (stats.deepseek_enabled !== undefined) {
        const deepseekStatus = document.getElementById('deepseekStatus');
        if (deepseekStatus) {
            deepseekStatus.textContent = stats.deepseek_enabled ? '✅ 已启用' : '❌ 未启用';
            deepseekStatus.className = `metric-value ${stats.deepseek_enabled ? 'success' : 'danger'}`;
        }
    }
    
    if (stats.analysis_strategy) {
        const analysisStrategy = document.getElementById('analysisStrategy');
        if (analysisStrategy) analysisStrategy.textContent = stats.analysis_strategy;
    }
    
    if (stats.available_templates) {
        const templateCount = document.getElementById('templateCount');
        if (templateCount) templateCount.textContent = `${Object.keys(stats.available_templates).length} 个`;
    }
    
    // 2. 缓存统计
    if (stats.cache_stats) {
        const cache = stats.cache_stats;
        const hitRate = cache.total_requests > 0 
            ? ((cache.hits / cache.total_requests) * 100).toFixed(1)
            : 0;
        
        const cacheHitRate = document.getElementById('cacheHitRate');
        if (cacheHitRate) cacheHitRate.textContent = `${hitRate}%`;
        
        const cacheDetails = document.getElementById('cacheDetails');
        if (cacheDetails) cacheDetails.textContent = `${cache.hits} / ${cache.total_requests} 请求`;
        
        const cacheSize = document.getElementById('cacheSize');
        if (cacheSize) cacheSize.textContent = `${cache.current_size} / ${cache.max_size}`;
        
        const cacheEvictions = document.getElementById('cacheEvictions');
        if (cacheEvictions) cacheEvictions.textContent = cache.evictions || 0;
    }
    
    // 3. 监控指标
    if (stats.monitor_status) {
        const monitor = stats.monitor_status;
        
        // API 成功率
        const successRate = monitor.today_requests > 0
            ? (((monitor.today_requests - monitor.today_failures) / monitor.today_requests) * 100).toFixed(1)
            : 100;
        
        const apiSuccessRate = document.getElementById('apiSuccessRate');
        if (apiSuccessRate) {
            apiSuccessRate.textContent = `${successRate}%`;
            apiSuccessRate.className = `metric-value ${successRate >= 90 ? 'success' : successRate >= 70 ? 'warning' : 'danger'}`;
        }
        
        const apiDetails = document.getElementById('apiDetails');
        if (apiDetails) apiDetails.textContent = `${monitor.today_requests - monitor.today_failures} / ${monitor.today_requests} 请求`;
        
        // 平均响应时间
        const avgTime = monitor.avg_response_time || 0;
        const avgResponseTime = document.getElementById('avgResponseTime');
        if (avgResponseTime) avgResponseTime.textContent = `${avgTime.toFixed(2)}s`;
        
        // 健康状态
        const healthStatus = monitor.health_status || 'HEALTHY';
        const healthStatusEl = document.getElementById('healthStatus');
        if (healthStatusEl) {
            healthStatusEl.textContent = healthStatus;
            healthStatusEl.className = `metric-value ${healthStatus === 'HEALTHY' ? 'success' : healthStatus === 'WARNING' ? 'warning' : 'danger'}`;
        }
    }
    
    // 4. 成本使用情况
    if (stats.cost_controller_status) {
        const cost = stats.cost_controller_status;
        
        // 今日成本
        const todayCost = document.getElementById('todayCost');
        if (todayCost) todayCost.textContent = `¥${cost.today_cost.toFixed(2)}`;
        
        const todayPercent = (cost.today_cost / cost.daily_budget * 100).toFixed(1);
        const todayCostProgress = document.getElementById('todayCostProgress');
        if (todayCostProgress) todayCostProgress.style.width = `${Math.min(todayPercent, 100)}%`;
        
        const todayCostPercent = document.getElementById('todayCostPercent');
        if (todayCostPercent) todayCostPercent.textContent = `${todayPercent}%`;
        
        // 本月成本
        const monthCost = document.getElementById('monthCost');
        if (monthCost) monthCost.textContent = `¥${cost.monthly_cost.toFixed(2)}`;
        
        const monthPercent = (cost.monthly_cost / cost.monthly_budget * 100).toFixed(1);
        const monthCostProgress = document.getElementById('monthCostProgress');
        if (monthCostProgress) monthCostProgress.style.width = `${Math.min(monthPercent, 100)}%`;
        
        const monthCostPercent = document.getElementById('monthCostPercent');
        if (monthCostPercent) monthCostPercent.textContent = `${monthPercent}%`;
        
        // 成本节省
        const savings = cost.estimated_monthly_savings || 0;
        const costSavings = document.getElementById('costSavings');
        if (costSavings) costSavings.textContent = `¥${savings.toFixed(2)}`;
        
        const estimatedMonthly = document.getElementById('estimatedMonthly');
        if (estimatedMonthly) estimatedMonthly.textContent = `¥${cost.estimated_monthly_cost.toFixed(2)}`;
        
        const actualUsage = cost.monthly_cost > 0 
            ? ((cost.monthly_cost / cost.estimated_monthly_cost) * 100).toFixed(1)
            : 0;
        const actualUsageEl = document.getElementById('actualUsage');
        if (actualUsageEl) actualUsageEl.textContent = `${actualUsage}%`;
    }
}

/**
 * 清空缓存
 */
async function clearCache() {
    if (!confirm('⚠️ 确定要清空所有缓存吗？')) {
        return;
    }
    
    try {
        const response = await fetch('/api/deepseek/cache/clear', {
            method: 'POST'
        });
        
        const data = await response.json();
        
        if (data.success) {
            showToast('✅ 缓存已清空', 'success', 2000);
            // 刷新统计
            setTimeout(refreshOptimizationStats, 500);
        } else {
            throw new Error(data.error || '清空缓存失败');
        }
    } catch (error) {
        console.error('❌ 清空缓存失败:', error);
        showToast('❌ 清空失败: ' + error.message, 'error', 3000);
    }
}

/**
 * 重置成本统计
 */
async function resetCostStats() {
    if (!confirm('⚠️ 确定要重置成本统计吗？\n（今日和本月成本将归零）')) {
        return;
    }
    
    try {
        const response = await fetch('/api/deepseek/cost/reset', {
            method: 'POST'
        });
        
        const data = await response.json();
        
        if (data.success) {
            showToast('✅ 成本统计已重置', 'success', 2000);
            // 刷新统计
            setTimeout(refreshOptimizationStats, 500);
        } else {
            throw new Error(data.error || '重置成本失败');
        }
    } catch (error) {
        console.error('❌ 重置成本失败:', error);
        showToast('❌ 重置失败: ' + error.message, 'error', 3000);
    }
}

/**
 * 查看详细报告
 */
async function viewDetailedReport() {
    try {
        showToast('📄 正在生成详细报告...', 'info', 2000);
        
        const response = await fetch('/api/deepseek/report');
        const data = await response.json();
        
        if (data.success && data.report) {
            // 在新窗口中显示报告
            const reportWindow = window.open('', '_blank', 'width=800,height=600');
            reportWindow.document.write(`
                <html>
                <head>
                    <title>DeepSeek 优化详细报告</title>
                    <style>
                        body { font-family: Arial, sans-serif; padding: 20px; background: #f5f5f5; }
                        .report-container { max-width: 800px; margin: 0 auto; background: white; padding: 30px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
                        h1 { color: #0ea5e9; border-bottom: 2px solid #0ea5e9; padding-bottom: 10px; }
                        h2 { color: #333; margin-top: 30px; }
                        pre { background: #f8f8f8; padding: 15px; border-radius: 5px; overflow-x: auto; }
                        .timestamp { color: #999; font-size: 0.9em; }
                    </style>
                </head>
                <body>
                    <div class="report-container">
                        <h1>🤖 DeepSeek 优化详细报告</h1>
                        <p class="timestamp">生成时间: ${new Date().toLocaleString('zh-CN')}</p>
                        <pre>${JSON.stringify(data.report, null, 2)}</pre>
                    </div>
                </body>
                </html>
            `);
            reportWindow.document.close();
            showToast('✅ 报告已生成', 'success', 2000);
        } else {
            throw new Error(data.error || '生成报告失败');
        }
    } catch (error) {
        console.error('❌ 生成报告失败:', error);
        showToast('❌ 生成失败: ' + error.message, 'error', 3000);
    }
}

// 页面加载时自动刷新一次优化统计
setTimeout(function() {
    console.log('🔄 自动加载系统优化统计...');
    refreshOptimizationStats();
}, 5000);


