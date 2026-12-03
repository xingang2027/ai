# -*- coding: utf-8 -*-
"""
AI 黄金交易系统 - Web API 服务（真实 MT5 集成版）
连接真实的 MetaTrader 5 终端
"""

# 🔧 DeepSeek API Key 从环境变量读取（生产环境必须设置环境变量）
import os
if not os.getenv('DEEPSEEK_API_KEY'):
    print("❌ 警告: DEEPSEEK_API_KEY 未设置！AI 分析功能将不可用")
    print("   请在 .env 文件中添加 DEEPSEEK_API_KEY=your_key_here")

# 设置标准输出编码为 UTF-8（解决 Windows 控制台中文和 Emoji 显示问题）
import sys
import io
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')
    
# 立即测试输出
print("="*60, flush=True)
print("Testing UTF-8 output: ✅ MT5 Test", flush=True)
print("="*60, flush=True)

from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import sys
import json
import yaml
from pathlib import Path
from datetime import datetime, timedelta
import threading
import time

# JWT 认证
import jwt
import hashlib
from functools import wraps

# 导入 MetaTrader5
try:
    import MetaTrader5 as mt5
    MT5_AVAILABLE = True
except ImportError:
    MT5_AVAILABLE = False

# 日志处理（兼容 loguru 和标准 logging）
try:
    from loguru import logger
except ImportError:
    import logging
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    logger = logging.getLogger(__name__)

# 添加项目根目录到路径
API_FILE_PATH = Path(__file__).resolve()
# api_real_mt5.py 在 src/api/ 下
# parent = src/api
# parent.parent = src
# parent.parent.parent = 项目根目录
PROJECT_ROOT = API_FILE_PATH.parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
print(f"[DEBUG] 项目根目录: {PROJECT_ROOT}", flush=True)

# 导入 MT5 连接器
try:
    from src.core.mt5_connector import MT5Connector
    from src.core.order_executor import OrderExecutor, OrderType
    from src.core.risk_controller import DailyRiskController
    from src.core.position_manager import initialize_partial_tp_manager, get_partial_tp_manager
    from src.core.smart_pending_order import SmartPendingOrderSystem, create_smart_pending_system
    
    # 🆕 导入新优化模块
    from src.core.strategy_library import get_strategy_library
    from src.core.market_regime_classifier import get_market_regime_classifier
    from src.core.dynamic_position_sizer import get_position_sizer
    from src.core.entry_point_optimizer import get_entry_optimizer
    
    # 导入多智能体系统
    from src.agents.multi_agent_system import MultiAgentSystem
    from src.agents.signal_types import SignalType
    
    MT5_AVAILABLE = True
    print("✅ MT5 模块导入成功 - MT5_AVAILABLE = True", flush=True)
except Exception as e:
    error_msg = f"MT5模块导入失败：{e}"
    print(error_msg, flush=True)
    import traceback
    traceback.print_exc()
    MT5_AVAILABLE = False
    print(f"❌ MT5_AVAILABLE = False", flush=True)

# 🆕 AI模型改为可选导入
HAS_AI_MODELS = False
if MT5_AVAILABLE:
    try:
        from src.ai_models import ModelEnsemble
        HAS_AI_MODELS = True
        print("✅ AI模型导入成功 - HAS_AI_MODELS = True", flush=True)
    except Exception as e:
        print(f"⚠️ AI模型导入失败（将禁用AI功能）：{e}", flush=True)
        HAS_AI_MODELS = False

# 🆕 导入新的实盘预测器 (Multi-Scale 2-Class Weighted + V2.0)
try:
    from src.ai_models.live_predictor_v2 import LiveTradingPredictor
    live_predictor = LiveTradingPredictor()
    print("✅ Live Trading Predictor (V2.0) initialized successfully", flush=True)
except Exception as e:
    print(f"⚠️ Live Trading Predictor failed to load: {e}", flush=True)
    import traceback
    traceback.print_exc()
    live_predictor = None

# 🆕 导入 CNN 信号集成器
try:
    from src.cnn_signal_integrator import CNNSignalIntegrator
    cnn_integrator = CNNSignalIntegrator()
    print("✅ CNN Signal Integrator initialized successfully", flush=True)
except ImportError as e:
    print(f"⚠️ CNN Signal Integrator not available: {e}", flush=True)
    cnn_integrator = None
except Exception as e:
    print(f"⚠️ CNN Signal Integrator failed to load: {e}", flush=True)
    import traceback
    traceback.print_exc()
    cnn_integrator = None

print(f"DEBUG: MT5_AVAILABLE={MT5_AVAILABLE}, HAS_AI_MODELS={HAS_AI_MODELS}", flush=True)

# 🔧 禁用静态文件缓存，确保前端更新立即生效
from pathlib import Path

# 获取项目根目录 (api_real_mt5.py 在 src/api/ 下)
API_FILE_PATH = Path(__file__).resolve()
# api_file_path = D:\AI交易\src\api\api_real_mt5.py
# parent = D:\AI交易\src\api
# parent.parent = D:\AI交易\src
# parent.parent.parent = D:\AI交易 (项目根目录)
PROJECT_ROOT = API_FILE_PATH.parent.parent.parent
FRONTEND_PATH = PROJECT_ROOT / 'frontend'

print(f"[INFO] API文件路径: {API_FILE_PATH}")
print(f"[INFO] 项目根目录: {PROJECT_ROOT}")
print(f"[INFO] 前端路径: {FRONTEND_PATH}")
print(f"[INFO] 前端目录存在: {FRONTEND_PATH.exists()}")

app = Flask(__name__, static_folder=str(FRONTEND_PATH), static_url_path='')
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0  # 禁用缓存
CORS(app)

# 全局变量
mt5_connector = None
order_executor = None
risk_controller = None
multi_agent_system = None  # 多智能体系统
partial_tp_manager = None  # 分批止盈管理器
smart_pending_system = None  # 🎯 专业智能挂单系统
system_running = False
auto_trading_enabled = True  # 自动交易开关（默认启用）

# ⏰ 自动分析间隔配置（可动态修改）
analysis_interval_minutes = 5  # 自动分析间隔（分钟），默认5分钟
last_analysis_time = None  # 上次分析时间
next_analysis_time = None  # 下次预计分析时间

# 🆕 新优化模块全局变量
strategy_library = None
market_regime_classifier = None
position_sizer = None
entry_optimizer = None
trade_log = []  # 交易日志
config_cache = {}

# 🚀 AI预测缓存（避免重复计算）
ai_prediction_cache = {
    'last_prediction': None,
    'last_update_time': None,
    'cache_duration_seconds': 300  # 5分钟缓存
}


def get_cached_ai_prediction(market_data, force_refresh=False):
    """
    获取AI预测（带缓存优化）
    
    Args:
        market_data: 市场数据
        force_refresh: 是否强制刷新（忽略缓存）
    
    Returns:
        AI预测结果或None
    """
    import time
    from datetime import datetime
    
    now = datetime.now()
    
    # 检查缓存是否有效
    if not force_refresh and ai_prediction_cache['last_prediction'] is not None:
        if ai_prediction_cache['last_update_time'] is not None:
            cache_age = (now - ai_prediction_cache['last_update_time']).total_seconds()
            if cache_age < ai_prediction_cache['cache_duration_seconds']:
                logger.debug(f"⚡ 使用缓存的AI预测（{cache_age:.0f}秒前）")
                return ai_prediction_cache['last_prediction']
            else:
                logger.debug(f"🔄 缓存过期（{cache_age:.0f}秒），重新预测")
    
    # 执行新的预测
    ai_prediction = None
    
    # 🆕 优先使用 Multi-Scale 2-Class Weighted + V2.0 实盘预测器
    if live_predictor:
        try:
            import pandas as pd
            df = pd.DataFrame(market_data.get('4H', []))
            if len(df) > 0:
                signal, confidence, details = live_predictor.get_signal(df)
                
                # 转换为标准格式
                direction_map = {'BUY': 'long', 'SELL': 'short', 'HOLD': 'neutral'}
                ai_prediction = {
                    'direction': direction_map.get(signal, 'neutral'),
                    'confidence': float(confidence),
                    'details': details,
                    'model': 'Multi-Scale 2-Class Weighted (V2.0)',
                    'backtest_return': '+250.34%',
                    'max_drawdown': '19.69%',
                    'sharpe_ratio': 2.33
                }
                logger.info(f"🤖 Live Predictor (V2.0): {signal} (conf={confidence:.2f})")
        except Exception as e:
            logger.error(f"Live predictor failed: {e}", exc_info=True)
    
    # 备用方案：原有的集成模型
    elif hasattr(multi_agent_system, 'model_ensemble') and multi_agent_system.model_ensemble:
        try:
            import pandas as pd
            from src.ai_models import FeatureExtractor
            
            # 提取特征
            extractor = FeatureExtractor()
            df = pd.DataFrame(market_data.get('4H', []))
            
            if len(df) > 0:
                features_df = extractor.extract_all_features(df)
                features = features_df[extractor.feature_names].tail(20).values
                
                ohlc_data = df[['open', 'high', 'low', 'close']].tail(50).values
                
                # 账户信息（使用真实数据）
                account_info_obj = mt5_connector.get_account_info() if mt5_connector else None
                account_info = {
                    'balance': account_info_obj['balance'] if account_info_obj else 10000,
                    'equity': account_info_obj['equity'] if account_info_obj else 10000,
                    'daily_pnl': 0,
                    'drawdown': 0.01,
                    'win_rate': 0.55,
                    'profit_ratio': 1.5
                }
                
                # AI 预测
                ai_prediction = multi_agent_system.model_ensemble.predict(
                    market_data=market_data,
                    features=features,
                    ohlc_data=ohlc_data,
                    account_info=account_info
                )
                
                logger.info(f"AI Prediction: {ai_prediction['direction']} (conf={ai_prediction['confidence']:.2f})")
                
        except Exception as e:
            logger.error(f"AI prediction failed: {e}", exc_info=True)
    
    # 更新缓存
    if ai_prediction:
        ai_prediction_cache['last_prediction'] = ai_prediction
        ai_prediction_cache['last_update_time'] = now
        logger.debug(f"💾 AI预测已缓存")
    
    return ai_prediction
analysis_thread = None  # 后台分析线程


def load_config():
    """加载配置文件"""
    global config_cache
    
    config_dir = PROJECT_ROOT / 'config'
    
    # 加载 MT5 配置
    mt5_file = config_dir / 'mt5_config.yaml'
    if mt5_file.exists():
        with open(mt5_file, 'r', encoding='utf-8') as f:
            config_cache['mt5'] = yaml.safe_load(f) or {}
    
    # 加载风控配置
    risk_file = config_dir / 'risk_config.yaml'
    if risk_file.exists():
        with open(risk_file, 'r', encoding='utf-8') as f:
            config_cache['risk'] = yaml.safe_load(f) or {}
    
    # 🎯 V2.0: 加载交易策略配置（包含订单类型、精确入场等）
    trading_file = config_dir / 'trading_config.yaml'
    if trading_file.exists():
        with open(trading_file, 'r', encoding='utf-8') as f:
            trading_config = yaml.safe_load(f) or {}
            # 将 trading 配置合并到 strategy 键下（保持兼容性）
            config_cache['strategy'] = trading_config.get('trading', {})
            logger.info(f"✅ 交易策略配置已加载 - 订单类型: {config_cache['strategy'].get('order_type', 'market')}")
    else:
        logger.warning("⚠️ trading_config.yaml 不存在，使用默认市价单模式")
        config_cache['strategy'] = {}
    
    return config_cache


def initialize_mt5():
    """初始化 MT5 连接"""
    import threading  # 🆕 提前导入，避免作用域问题
    global mt5_connector, order_executor, risk_controller, multi_agent_system, partial_tp_manager
    global strategy_library, market_regime_classifier, position_sizer, entry_optimizer
    
    # 🎯 关键修复：确保配置已加载
    if not config_cache:
        logger.info("🔧 配置缓存为空，开始加载配置...")
        load_config()
    
    # 调试输出
    print(f"\n[DEBUG] initialize_mt5 called", flush=True)
    print(f"[DEBUG] MT5_AVAILABLE = {MT5_AVAILABLE}", flush=True)
    print(f"[DEBUG] HAS_AI_MODELS = {HAS_AI_MODELS}", flush=True)
    print(f"[DEBUG] config_cache strategy order_type = {config_cache.get('strategy', {}).get('order_type', 'NOT_SET')}", flush=True)
    
    if not MT5_AVAILABLE:
        print(f"[ERROR] MT5 module not available!", flush=True)
        return False, "MT5 模块不可用"
    
    try:
        # 🎯 加载配置 - 使用完整的 config_cache（包含 mt5, risk, strategy）
        config = config_cache
        
        # 创建 MT5 连接器（只需要 mt5 部分）
        mt5_config = config.get('mt5', {})
        mt5_connector = MT5Connector(mt5_config)
        
        # 连接 MT5
        # 🎯 V2.2: 使用智能连接（优先自动登录）
        if not mt5_connector.connect_smart():
            return False, f"MT5 连接失败：{mt5_connector.last_error}"
        
        # 🎯 初始化智能挂单管理器
        pending_manager = None
        try:
            from src.core.pending_order_manager import initialize_smart_pending_manager
            # 从配置读取挂单有效期（默认60分钟）
            risk_config = config_cache.get('risk', {})
            lifetime_minutes = risk_config.get('pending_order_lifetime_minutes', 60)
            check_interval = risk_config.get('pending_order_check_interval', 30)
            
            pending_manager = initialize_smart_pending_manager(lifetime_minutes, check_interval)
            pending_manager.start_monitoring()
            logger.info(f"✅ 智能挂单管理器已启动 - 有效期: {lifetime_minutes}分钟, 检查间隔: {check_interval}秒")
        except Exception as e:
            logger.warning(f"⚠️ 智能挂单管理器初始化失败: {e}")
        
        # 🎯 初始化专业智能挂单系统
        local_smart_pending = None
        try:
            smart_pending_config = {
                'atr_multiplier': 1.5,
                'min_offset_points': 10,
                'max_offset_points': 50
            }
            local_smart_pending = create_smart_pending_system(smart_pending_config)
            logger.info("✅ 专业智能挂单系统已初始化")
        except Exception as e:
            logger.warning(f"⚠️ 专业智能挂单系统初始化失败: {e}")
        
        # 创建订单执行器（集成风控 + 智能挂单）
        order_executor = OrderExecutor(mt5_connector, config, pending_manager=pending_manager)
        
        # 创建风控控制器
        account_info = mt5_connector.get_account_info()
        initial_capital = account_info['balance'] if account_info else 10000.0
        
        risk_config = config_cache.get('risk', {})
        risk_controller = DailyRiskController(risk_config, initial_capital)
        
        # 将风控控制器传递给订单执行器
        order_executor.risk_controller = risk_controller
        
        logger.info(f"✅ 风控系统已集成 - 初始资金：${initial_capital:.2f}")
        
        # ⚡ 优化: 初始化完成后自动设置 system_running = True
        global system_running
        system_running = True
        logger.info("✅ 系统状态已设置为 running")
        
        # 初始化自适应止盈策略管理器
        adaptive_tp_manager = None
        try:
            from src.core.adaptive_take_profit import initialize_adaptive_tp_manager
            adaptive_tp_manager = initialize_adaptive_tp_manager('config')
            logger.info("✅ 自适应止盈策略管理器已初始化")
        except Exception as e:
            logger.warning(f"⚠️ 自适应止盈管理器初始化失败: {e}")
        
        # 初始化分批止盈管理器（集成自适应管理）
        try:
            # 🎯 修复: config已经是包含risk键的字典，直接传递
            logger.info(f"🔍 DEBUG: config keys = {list(config.keys()) if isinstance(config, dict) else 'NOT A DICT'}")
            if isinstance(config, dict) and 'risk' in config:
                logger.info(f"🔍 DEBUG: risk found in config, partial_take_profit levels = {len(config['risk'].get('partial_take_profit', {}).get('levels', []))}")
            
            partial_tp_manager = initialize_partial_tp_manager(config, mt5_connector, adaptive_tp_manager)
            if partial_tp_manager:
                partial_tp_manager.start_monitoring()
                logger.info("✅ 分批止盈管理器已启动")
                if adaptive_tp_manager:
                    logger.info("🤖 自适应策略管理: 已启用")
            # 🎯 设置风控控制器引用（用于记录平仓交易结果）
            if partial_tp_manager and risk_controller:
                partial_tp_manager._risk_controller = risk_controller
                logger.info("✅ 分批止盈管理器已关联风控控制器")
        except Exception as e:
            logger.error(f"❌ 分批止盈管理器初始化失败: {e}")
            import traceback
            logger.error(traceback.format_exc())
        
        # 创建并初始化多智能体系统
        # 合并 MT5 配置和风控配置
        full_config = {
            **config_cache.get('mt5', {}),
            'risk': config_cache.get('risk', {})
        }
        logger.info(f"🔍 MultiAgentSystem 使用的配置键: {list(full_config.keys())}")
        
        multi_agent_system = MultiAgentSystem(full_config)
        if multi_agent_system.initialize(risk_controller):
            logger.info("✅ 多智能体系统已集成")
        else:
            logger.warning("⚠️ 多智能体系统初始化失败")
        
        # ⚡ 优化: 创建并异步加载 AI 模型集成器
        logger.info(f"DEBUG: HAS_AI_MODELS = {HAS_AI_MODELS}")
        if HAS_AI_MODELS:
            logger.info("DEBUG: Entering AI models loading block")
            
            # 查找最新的模型文件（优先加载增强版）
            import glob
            models_dir = PROJECT_ROOT / 'models'
            
            # ✅ 优先加载 enhanced 版本；若结构不兼容，按修改时间从新到旧自动回退
            lstm_enhanced_files = glob.glob(str(models_dir / 'lstm_enhanced_*.pth'))
            lstm_files = glob.glob(str(models_dir / 'lstm_model_*.pth'))
            cnn_enhanced_files = glob.glob(str(models_dir / 'cnn_enhanced_augmented_*.pth'))
            cnn_files = glob.glob(str(models_dir / 'cnn_model_*.pth'))
            ppo_files = glob.glob(str(models_dir / 'ppo_model_*.pth'))
            
            # CNN 候选列表：enhanced + 普通，按修改时间倒序，由 load_models 逐个尝试
            cnn_candidates = sorted(
                set(cnn_enhanced_files + cnn_files),
                key=lambda x: __import__('os').path.getmtime(x),
                reverse=True
            )
            
            model_paths = {
                'lstm_path': max(lstm_enhanced_files, key=lambda x: __import__('os').path.getmtime(x)) if lstm_enhanced_files else (max(lstm_files, key=lambda x: __import__('os').path.getmtime(x)) if lstm_files else None),
                'cnn_path': cnn_candidates or None,
                'rl_path': max(ppo_files, key=lambda x: __import__('os').path.getmtime(x)) if ppo_files else None
            }
            
            # ⚡ 异步加载 AI 模型（不阻塞启动）
            logger.info("🔄 启动后台线程加载 AI 模型...")
            
            def load_models_async():
                """异步加载 AI 模型"""
                try:
                    import time
                    start_time = time.time()
                    
                    logger.info("DEBUG: Creating ModelEnsemble...")
                    
                    # ✅ P0-2: 使用配置文件中的权重
                    ai_config = config.get('ai_models', {})
                    weights_config = ai_config.get('weights', {})
                    
                    ensemble = ModelEnsemble({
                        'lstm_weight': weights_config.get('lstm', 0.50),
                        'cnn_weight': weights_config.get('cnn', 0.0),
                        'rl_weight': weights_config.get('rl', 0.15),
                        'rule_technical_weight': weights_config.get('rule_technical', 0.10),
                        'min_confidence': 0.5,
                        'use_dynamic_weights': ai_config.get('use_dynamic_weights', True),
                        'weight_update_window': ai_config.get('weight_update_window', 50),
                        'weight_smoothing': ai_config.get('weight_smoothing', 0.7)
                    })
                    logger.info("DEBUG: ModelEnsemble created successfully")
                    
                    ensemble.load_models(**model_paths)
                    
                    elapsed = time.time() - start_time
                    multi_agent_system.model_ensemble = ensemble
                    app.ensemble = ensemble  # ✅ P1-2: 设置到 app 对象供 API 使用
                    
                    logger.info(f"✅ AI 模型加载完成 ({elapsed:.1f}秒)")
                    logger.info(f"   LSTM={bool(model_paths['lstm_path'])}, "
                               f"CNN={bool(model_paths['cnn_path'])}, "
                               f"PPO={bool(model_paths['rl_path'])}")
                    
                except Exception as e:
                    logger.error(f"❌ AI 模型加载失败: {e}", exc_info=True)
                    multi_agent_system.model_ensemble = None
            
            # 启动后台线程
            import threading
            model_thread = threading.Thread(target=load_models_async, daemon=True)
            model_thread.start()
            
            logger.info("⏭️ AI 模型加载中，系统将继续启动...")
        else:
            logger.warning("⚠️ AI 模型未安装，跳过加载")
        
        # ⚡ 优化: 启动自动分析线程
        global analysis_thread
        if not analysis_thread or not analysis_thread.is_alive():
            analysis_thread = threading.Thread(target=auto_analysis_loop, daemon=True)
            analysis_thread.start()
            interval = config_cache.get('strategy', {}).get('analysis_interval_hours', 5/60)  # 默认5分钟
            interval_minutes = int(interval * 60)
            logger.info(f"✅ 自动分析线程已启动（每 {interval_minutes} 分钟运行一次）")
        
        # 🎯 保存智能挂单系统到全局变量
        global smart_pending_system
        smart_pending_system = local_smart_pending
        
        # 🆕 初始化新优化模块
        try:
            strategy_library = get_strategy_library()
            logger.info("✅ 策略库系统初始化成功")
        except Exception as e:
            logger.warning(f"⚠️ 策略库系统初始化失败: {e}")
        
        try:
            market_regime_classifier = get_market_regime_classifier()
            logger.info("✅ 市场状态识别系统初始化成功")
        except Exception as e:
            logger.warning(f"⚠️ 市场状态识别系统初始化失败: {e}")
        
        try:
            position_sizer = get_position_sizer()
            logger.info("✅ 动态仓位管理系统初始化成功")
        except Exception as e:
            logger.warning(f"⚠️ 动态仓位管理系统初始化失败: {e}")
        
        try:
            entry_optimizer = get_entry_optimizer()
            logger.info("✅ 入场点优化系统初始化成功")
        except Exception as e:
            logger.warning(f"⚠️ 入场点优化系统初始化失败: {e}")
        
        return True, "MT5 初始化成功"
        
    except Exception as e:
        logger.error(f"初始化异常：{str(e)}")
        return False, f"初始化异常：{str(e)}"


# ==================== JWT 认证配置 ====================
JWT_SECRET = os.environ.get('API_JWT_SECRET', hashlib.sha256(os.urandom(32)).hexdigest())
JWT_ALGORITHM = 'HS256'
JWT_EXPIRY_HOURS = 24

def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get('Authorization', '').replace('Bearer ', '')
        if not token:
            return {'error': 'Missing authentication token'}, 401
        try:
            jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        except jwt.ExpiredSignatureError:
            return {'error': 'Token expired'}, 401
        except jwt.InvalidTokenError:
            return {'error': 'Invalid token'}, 401
        return f(*args, **kwargs)
    return decorated

@app.route('/api/auth/login', methods=['POST'])
def api_login():
    """获取API访问令牌"""
    data = request.get_json() or {}
    # 简单的密码验证（从环境变量读取）
    api_password = os.environ.get('API_PASSWORD', '') 
    if not api_password:
        # 默认生成随机密码
        api_password = hashlib.sha256(os.urandom(16)).hexdigest()[:16]
        os.environ['API_PASSWORD'] = api_password
        logger.warning(f"⚠️ API_PASSWORD 未设置，已生成随机密码: {api_password}")
    
    if data.get('password') == api_password:
        token = jwt.encode({
            'iat': datetime.utcnow(),
            'exp': datetime.utcnow() + timedelta(hours=JWT_EXPIRY_HOURS)
        }, JWT_SECRET, algorithm=JWT_ALGORITHM)
        return {'token': token, 'expires_in': JWT_EXPIRY_HOURS * 3600}
    return {'error': 'Invalid password'}, 401


# ============================================
# 页面路由
# ============================================

@app.route('/')
def index():
    """返回主页面"""
    return send_from_directory(app.static_folder, 'index.html')


@app.route('/favicon.ico')
def favicon():
    """返回空图标避免 404"""
    return '', 204


# ============================================
# 配置管理 API
# ============================================

@app.route('/api/config/save', methods=['POST'])
@require_auth
def save_config():
    """保存配置到文件并测试 MT5 连接"""
    global config_cache
    
    config = request.json or {}
    config_cache.update(config)
    
    test_result = None
    
    try:
        import yaml
        
        # 保存到 YAML 文件
        config_dir = PROJECT_ROOT / 'config'
        
        # 确保目录存在
        config_dir.mkdir(exist_ok=True)
        
        if 'mt5' in config:
            mt5_config = config['mt5']
            
            # 处理密码中的特殊字符（中文标点转英文）
            if 'password' in mt5_config:
                password = mt5_config['password']
                # 替换常见中文标点
                password = password.replace('！', '!').replace('＠', '@').replace('＃', '#')
                mt5_config['password'] = password
            
            with open(config_dir / 'mt5_config.yaml', 'w', encoding='utf-8') as f:
                yaml.dump(mt5_config, f, allow_unicode=True, default_flow_style=False)
            
            print(f"\n[INFO] MT5 配置已保存:")
            print(f"  账号：{mt5_config.get('login', 'N/A')}")
            print(f"  服务器：{mt5_config.get('server', 'N/A')}")
            
            # 测试 MT5 连接
            print("[INFO] 正在测试 MT5 连接...")
            test_result = test_mt5_connection(mt5_config)
            
            if test_result['connected']:
                print(f"[SUCCESS] MT5 连接成功！账户：{test_result.get('account_login')}")
            else:
                print(f"[ERROR] MT5 连接失败：{test_result.get('error')}")
        
        if 'risk' in config:
            # 🔧 关键修复：合并更新，而不是完全覆盖
            import yaml
            risk_config_path = config_dir / 'risk_config.yaml'
            
            # 读取现有配置
            existing_risk_config = {}
            if risk_config_path.exists():
                try:
                    with open(risk_config_path, 'r', encoding='utf-8') as f:
                        existing_risk_config = yaml.safe_load(f) or {}
                    logger.info(f"📖 读取到现有风控配置，包含 {len(existing_risk_config)} 个键")
                except Exception as e:
                    logger.warning(f"⚠️ 读取现有风控配置失败: {e}")
            
            # 合并配置
            merged_risk_config = {**existing_risk_config, **config['risk']}
            logger.info(f"🔀 风控配置合并: 原有{len(existing_risk_config)}个键 + 新增{len(config['risk'])}个键 = 总计{len(merged_risk_config)}个键")
            
            # 写入合并后的配置
            with open(risk_config_path, 'w', encoding='utf-8') as f:
                yaml.dump(merged_risk_config, f, allow_unicode=True, default_flow_style=False)
            logger.info("✅ 风控配置已合并保存")
        
        # 如果系统正在运行，重新初始化 MT5
        if system_running and 'mt5' in config:
            initialize_mt5()
        
        # 如果 MT5 连接测试成功但全局连接器未初始化，创建临时连接器
        if test_result and test_result['connected'] and not mt5_connector:
            logger.info("✅ MT5 测试连接成功，创建全局连接器")
            try:
                initialize_mt5()
            except Exception as e:
                logger.warning(f"⚠️ 创建全局连接器失败：{e}，但不影响使用")
        
        response = {
            'success': True, 
            'message': '配置已保存',
            'test_result': test_result
        }
        
        return jsonify(response)
        
    except Exception as e:
        print(f"[ERROR] 保存配置异常：{e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/config/risk', methods=['GET'])
def get_risk_config():
    """获取风险管理配置"""
    try:
        # 读取配置文件
        import yaml
        config_path = Path(__file__).parent / 'config' / 'risk_config.yaml'
        
        if config_path.exists():
            with open(config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f) or {}
            
            return jsonify({
                'success': True,
                'config': config
            })
        else:
            return jsonify({
                'success': False,
                'error': '配置文件不存在'
            }), 404
    
    except Exception as e:
        logger.error(f"❌ 获取风控配置失败: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/config/risk', methods=['POST'])
@require_auth
def save_risk_config():
    """保存风险管理配置（带备份机制 + 合并更新）"""
    try:
        data = request.json
        new_config = data.get('config', {})
        
        if not new_config:
            return jsonify({'success': False, 'error': '配置数据为空'}), 400
        
        # 导入备份管理器
        from utils.config_backup import backup_manager
        
        config_file = 'risk_config.yaml'
        config_path = Path(__file__).parent / 'config' / config_file
        
        # 🔧 关键修复：先读取现有配置，再合并更新
        logger.info("📖 正在读取现有配置...")
        import yaml
        
        existing_config = {}
        if config_path.exists():
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    existing_config = yaml.safe_load(f) or {}
                logger.info(f"✅ 读取到现有配置，包含 {len(existing_config)} 个键")
            except Exception as e:
                logger.warning(f"⚠️ 读取现有配置失败: {e}，将使用空配置")
        
        # 合并配置：新配置覆盖旧配置的同名字段，保留其他字段
        merged_config = {**existing_config, **new_config}
        
        logger.info(f"🔀 配置合并完成: 原有{len(existing_config)}个键 + 新增{len(new_config)}个键 = 总计{len(merged_config)}个键")
        
        # 步骤1: 备份当前配置
        logger.info("📦 正在备份当前配置...")
        backup_path = backup_manager.backup_config(config_file)
        if backup_path:
            logger.info(f"✅ 备份成功: {backup_path}")
        
        # 步骤2: 写入合并后的完整配置
        logger.info("💾 正在保存合并后的配置...")
        with open(config_path, 'w', encoding='utf-8') as f:
            yaml.dump(merged_config, f, allow_unicode=True, default_flow_style=False)
        
        # 步骤3: 验证配置完整性
        logger.info("🔍 正在验证配置完整性...")
        if not backup_manager.verify_config_integrity(config_file):
            logger.error("❌ 配置验证失败，正在恢复备份...")
            if backup_path:
                backup_manager.restore_config(config_file, Path(backup_path).name)
                return jsonify({
                    'success': False,
                    'error': '配置验证失败，已恢复备份',
                    'backup_restored': True
                }), 500
        
        logger.info("✅ 风控配置已保存并验证通过")
        logger.info(f"📊 最终配置包含 {len(merged_config)} 个键: {list(merged_config.keys())}")
        
        return jsonify({
            'success': True,
            'message': '风控配置已保存，重启系统后生效',
            'backup_created': backup_path is not None,
            'keys_count': len(merged_config)
        })
    
    except Exception as e:
        logger.error(f"❌ 保存风控配置失败: {e}", exc_info=True)
        
        # 尝试恢复备份
        try:
            from utils.config_backup import backup_manager
            backup_manager.restore_config('risk_config.yaml')
            logger.info("✅ 已自动恢复备份")
        except:
            pass
        
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/config/backups', methods=['GET'])
def list_config_backups():
    """列出配置备份文件"""
    try:
        from utils.config_backup import backup_manager
        
        config_file = request.args.get('file', 'risk_config.yaml')
        backups = backup_manager.list_backups(config_file)
        
        return jsonify({
            'success': True,
            'backups': backups,
            'count': len(backups)
        })
    
    except Exception as e:
        logger.error(f"❌ 获取备份列表失败: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


# ============================================
# 性能监测 API
# ============================================

@app.route('/api/performance/metrics', methods=['GET'])
def get_performance_metrics():
    """获取绩效指标"""
    try:
        from utils.performance_monitor import PerformanceMonitor
        
        period_days = request.args.get('period', 30, type=int)
        monitor = PerformanceMonitor()
        metrics = monitor.calculate_metrics(period_days)
        
        return jsonify({
            'success': True,
            'metrics': metrics
        })
    
    except Exception as e:
        logger.error(f"❌ 获取绩效指标失败: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/performance/stats', methods=['GET'])
def get_performance_stats():
    """获取实时性能统计数据（供live-trading-monitor前端使用）"""
    try:
        # 获取账户信息
        account_info = {}
        if mt5_connector and system_running:
            try:
                info = mt5_connector.get_account_info()
                if info:
                    account_info = info
            except:
                pass
        
        # 获取风控状态
        risk_data = {}
        if system_running and risk_controller:
            try:
                current_equity = account_info.get('equity', 0)
                risk_status = risk_controller.update_equity(current_equity)
                risk_report = risk_controller.get_risk_report(current_equity)
                risk_data = {
                    'status': risk_status,
                    'report': risk_report,
                    'level': risk_controller.risk_level.value,
                    'trading_allowed': risk_controller.state['trading_allowed'],
                }
                # 🎯 日内最大亏损或强制平仓线触发时强平所有持仓
                if risk_status in ('DAILY_MAX_LOSS_TRIGGERED', 'FORCE_LIQUIDATE'):
                    triggered_reason = ('日内最大亏损保护触发' if risk_status == 'DAILY_MAX_LOSS_TRIGGERED'
                                        else '强制平仓线触发')
                    logger.error(f"🚫 {triggered_reason}，执行强制平仓")
                    # 传入模块内实际存在的执行器，避免引用未定义对象导致静默失败
                    closed = risk_controller.force_close_all_positions(order_executor)
                    if closed:
                        logger.error(f"🚫 强制平仓完成，已平仓 {closed} 个持仓")
            except Exception as e:
                logger.error(f"❌ 风控状态刷新或强平失败: {e}")
        
        # 获取市场状态（如果有）
        market_regime_str = 'unknown'
        current_strategy = 'auto'
        if market_regime_classifier:
            try:
                regime = market_regime_classifier.current_regime
                if regime:
                    market_regime_str = regime.value if hasattr(regime, 'value') else str(regime)
            except:
                pass
        if strategy_library:
            try:
                current_strategy = strategy_library.current_strategy or 'auto'
            except:
                pass
        
        balance = account_info.get('balance', account_info.get('balance', 10000))
        equity = account_info.get('equity', account_info.get('equity', balance))
        
        stats = {
            'current_balance': balance,
            'current_equity': equity,
            'total_pnl': equity - balance,
            'trade_count': len(trade_log) if trade_log else 0,
            'consecutive_losses': risk_data.get('report', {}).get('consecutive_losses', 0),
            'daily_high_watermark': risk_data.get('report', {}).get('daily_high', balance),
            'weekly_high_watermark': risk_data.get('report', {}).get('weekly_high', balance),
            'current_drawdown': risk_data.get('report', {}).get('current_drawdown_pct', 0),
            'sia_state': {
                'market_regime': market_regime_str,
                'current_strategy': current_strategy,
                'strategy_score': 0.85,
                'learning_cycles': len(trade_log) if trade_log else 0
            }
        }
        
        return jsonify({
            'type': 'performance_update',
            'data': stats
        })
    
    except Exception as e:
        logger.error(f"❌ 获取性能统计失败: {e}")
        return jsonify({'type': 'error', 'data': {'error': str(e)}}), 500


@app.route('/api/performance/report', methods=['GET'])
def get_performance_report():
    """生成性能报告"""
    try:
        from utils.performance_monitor import PerformanceMonitor
        
        period_days = request.args.get('period', 30, type=int)
        monitor = PerformanceMonitor()
        report = monitor.get_performance_report(period_days)
        
        return jsonify({
            'success': True,
            'report': report
        })
    
    except Exception as e:
        logger.error(f"❌ 生成性能报告失败: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/performance/suggestions', methods=['GET'])
def get_optimization_suggestions():
    """获取优化建议"""
    try:
        from utils.performance_monitor import PerformanceMonitor
        
        period_days = request.args.get('period', 30, type=int)
        monitor = PerformanceMonitor()
        metrics = monitor.calculate_metrics(period_days)
        suggestions = monitor.generate_optimization_suggestions(metrics)
        
        return jsonify({
            'success': True,
            'suggestions': suggestions
        })
    
    except Exception as e:
        logger.error(f"❌ 获取优化建议失败: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/models/performance', methods=['GET'])
def get_models_performance():
    """
    ✅ P1-2 新增：获取各 AI 模型的性能指标
    
    Returns:
        JSON with LSTM, CNN, RL, and Ensemble performance stats
    """
    try:
        # 检查 ensemble 是否已初始化
        if not hasattr(app, 'ensemble') or app.ensemble is None:
            return jsonify({
                'success': False,
                'error': 'Model ensemble not initialized'
            }), 503
        
        ensemble = app.ensemble
        
        # 获取集成器状态
        status = ensemble.get_status()
        
        # 构建详细的性能报告
        models_perf = {
            'lstm': {
                'loaded': status['models_loaded']['LSTM'],
                'weight': status['weights'].get('LSTM', 0),
                'accuracy': ensemble.model_recent_performance['LSTM']['correct'] / max(1, ensemble.model_recent_performance['LSTM']['total']),
                'recent_predictions': len(ensemble.model_recent_performance['LSTM']['window']),
                'correct_predictions': ensemble.model_recent_performance['LSTM']['correct']
            },
            'cnn': {
                'loaded': status['models_loaded']['CNN'],
                'weight': status['weights'].get('CNN', 0),
                'accuracy': ensemble.model_recent_performance['CNN']['correct'] / max(1, ensemble.model_recent_performance['CNN']['total']),
                'recent_predictions': len(ensemble.model_recent_performance['CNN']['window']),
                'correct_predictions': ensemble.model_recent_performance['CNN']['correct']
            },
            'rl': {
                'loaded': status['models_loaded']['RL'],
                'weight': status['weights'].get('RL', 0),
                'avg_reward': ensemble.model_recent_performance['RL']['avg_reward'],
                'total_episodes': len(ensemble.model_recent_performance['RL']['rewards'])
            },
            'ensemble': {
                'overall_accuracy': status['performance']['accuracy_rate'],
                'total_predictions': status['performance']['total_predictions'],
                'accurate_predictions': status['performance']['accurate_predictions'],
                'recent_predictions_count': len(ensemble.prediction_history),
                'current_weights': status['weights'],
                'use_dynamic_weights': ensemble.use_dynamic_weights
            }
        }
        
        return jsonify({
            'success': True,
            'models_performance': models_perf,
            'timestamp': datetime.now().isoformat()
        })
    
    except Exception as e:
        logger.error(f"❌ 获取模型性能失败: {e}")
        import traceback
        logger.debug(traceback.format_exc())
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/performance/export', methods=['POST'])
@require_auth
def export_performance_data():
    """导出性能数据"""
    try:
        from utils.performance_monitor import PerformanceMonitor
        
        data = request.json
        format_type = data.get('format', 'json')
        
        monitor = PerformanceMonitor()
        export_file = monitor.export_data(format_type)
        
        return jsonify({
            'success': True,
            'file': export_file,
            'message': f'数据已导出到 {export_file}'
        })
    
    except Exception as e:
        logger.error(f"❌ 导出数据失败: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/config/restore', methods=['POST'])
@require_auth
def restore_config_backup():
    """从备份恢复配置"""
    try:
        data = request.json
        config_file = data.get('file', 'risk_config.yaml')
        backup_file = data.get('backup_file')  # 如果为空，使用最新备份
        
        from utils.config_backup import backup_manager
        
        # 先备份当前配置
        backup_manager.backup_config(config_file)
        
        # 恢复备份
        success = backup_manager.restore_config(config_file, backup_file)
        
        if success:
            return jsonify({
                'success': True,
                'message': '配置已恢复，请重启系统'
            })
        else:
            return jsonify({
                'success': False,
                'error': '恢复失败'
            }), 500
    
    except Exception as e:
        logger.error(f"❌ 恢复配置失败: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


def test_mt5_connection(config):
    """测试 MT5 连接"""
    result = {
        'connected': False,
        'account_login': None,
        'account_balance': None,
        'server': None,
        'error': None
    }
    
    if not MT5_AVAILABLE:
        result['error'] = 'MT5 模块不可用'
        return result
    
    try:
        import MetaTrader5 as mt5
        
        # 尝试初始化
        if not mt5.initialize():
            error = mt5.last_error()
            result['error'] = f'MT5 初始化失败：{error}'
            return result
        
        # 检查是否已经在 MT5 终端中登录
        account_info = mt5.account_info()
        
        if account_info and account_info.login == config.get('login'):
            # 已经在 MT5 终端中登录了该账户，直接使用现有连接
            print(f"  [使用现有连接] 账户 {config.get('login')} 已登录")
            login_result = True
        else:
            # 未登录或登录的是其他账户，尝试登录
            # 确保数据类型正确（MT5 login 需要整数）
            login = int(config.get('login', 0))
            password = str(config.get('password', ''))
            server = str(config.get('server', ''))
            
            if not login or not password or not server:
                result['error'] = '缺少必要的配置信息'
                mt5.shutdown()
                return result
            
            print(f"  正在连接到 {server} (账号：{login})...")
            
            login_result = mt5.login(login=login, password=password, server=server)
        
        if login_result:
            # 获取账户信息
            account_info = mt5.account_info()
            if account_info:
                result['connected'] = True
                result['account_login'] = account_info.login
                result['account_balance'] = float(account_info.balance)
                result['server'] = account_info.server
                
                # 测试获取价格
                symbol = config.get('symbol', 'XAUUSD')
                # 🔧 修复: 先选择symbol
                mt5.symbol_select(symbol, True)
                tick = mt5.symbol_info_tick(symbol)
                if tick:
                    print(f"  成功获取 {symbol} 价格：Bid={tick.bid:.5f}, Ask={tick.ask:.5f}")
            else:
                result['error'] = '无法获取账户信息'
        else:
            error = mt5.last_error()
            result['error'] = f'MT5 登录失败：{error}'
        
        # 关闭连接
        mt5.shutdown()
        return result
        
    except Exception as e:
        result['error'] = f'测试异常：{str(e)}'
        print(f"[ERROR] MT5 连接测试异常：{e}")
        return result


@app.route('/api/config/load', methods=['GET'])
def get_config():
    """加载配置"""
    if not config_cache:
        load_config()
    return jsonify(config_cache)


# ============================================
# 系统控制 API
# ============================================

@app.route('/api/system/start', methods=['POST'])
@require_auth
def start_system():
    """启动交易系统"""
    global system_running, analysis_thread
    
    # 调试：检查 MT5_AVAILABLE 的值
    print(f"\n[ROUTE DEBUG] In /api/system/start route", flush=True)
    print(f"[ROUTE DEBUG] MT5_AVAILABLE = {MT5_AVAILABLE}", flush=True)
    print(f"[ROUTE DEBUG] HAS_AI_MODELS = {HAS_AI_MODELS}", flush=True)
    print(f"[ROUTE DEBUG] type(MT5_AVAILABLE) = {type(MT5_AVAILABLE)}", flush=True)
    
    config = request.json or {}
    
    # 更新配置
    if config:
        config_cache.update(config)
    
    print("\n" + "=" * 60)
    print("开始启动交易系统...")
    print("=" * 60)
    mt5_config = config_cache.get('mt5', {})
    print(f"MT5 配置：{mt5_config}")
    # 打印关键信息用于调试
    print(f"  - Login: {mt5_config.get('login')} (类型：{type(mt5_config.get('login')).__name__})")
    print(f"  - Server: {mt5_config.get('server')}")
    print(f"  - Symbol: {mt5_config.get('symbol')}")
    
    # 如果 MT5 已经连接，直接使用
    if mt5_connector and mt5_connector.connected:
        logger.info("✅ MT5 已连接，跳过重新初始化")
        try:
            account_info = mt5_connector.get_account_info()
            if account_info:
                system_running = True
                logger.info("✅ 系统启动成功！")
                print("=" * 60 + "\n")
                
                # 启动后台分析线程
                if not analysis_thread or not analysis_thread.is_alive():
                    analysis_thread = threading.Thread(target=auto_analysis_loop, daemon=True)
                    analysis_thread.start()
                    interval = config_cache.get('strategy', {}).get('analysis_interval_hours', 5/60)  # 默认5分钟
                    interval_minutes = int(interval * 60)
                    logger.info(f"✅ 自动分析线程已启动（每 {interval_minutes} 分钟运行一次）")
                
                return jsonify({
                    'success': True, 
                    'message': '系统已启动 - MT5 已连接',
                    'data': {
                        'mt5_connected': True,
                        'account_login': account_info.get('login'),
                        'account_balance': account_info.get('balance'),
                        'server': account_info.get('server')
                    }
                })
        except Exception as e:
            logger.error(f"获取账户信息失败：{e}")
    
    # 初始化 MT5
    success, msg = initialize_mt5()
    
    if success:
        print(f"[SUCCESS] {msg}")
        
        # 验证 MT5 是否真正连接成功
        try:
            # 尝试获取账户信息
            account_info = mt5_connector.get_account_info()
            if account_info:
                print(f"[INFO] MT5 账户登录号：{account_info.get('login', 'N/A')}")
                print(f"[INFO] MT5 账户余额：${account_info.get('balance', 0):.2f}")
                print(f"[INFO] MT5 服务器：{account_info.get('server', 'N/A')}")
                
                system_running = True
                print("[SUCCESS] 系统启动成功！")
                print("=" * 60 + "\n")
                
                # 启动后台分析线程
                analysis_thread = threading.Thread(target=auto_analysis_loop, daemon=True)
                analysis_thread.start()
                interval = config_cache.get('strategy', {}).get('analysis_interval_hours', 5/60)  # 默认5分钟
                interval_minutes = int(interval * 60)
                logger.info(f"✅ 自动分析线程已启动（每 {interval_minutes} 分钟运行一次）")
                
                return jsonify({
                    'success': True, 
                    'message': '系统已启动 - MT5 连接成功',
                    'data': {
                        'mt5_connected': True,
                        'account_login': account_info.get('login'),
                        'account_balance': account_info.get('balance'),
                        'server': account_info.get('server')
                    }
                })
            else:
                error_msg = "无法获取 MT5 账户信息，请检查 MT5 终端是否运行"
                print(f"[ERROR] {error_msg}")
                print("=" * 60 + "\n")
                return jsonify({'success': False, 'error': error_msg}), 500
                
        except Exception as e:
            error_msg = f"MT5 连接验证失败：{str(e)}"
            print(f"[ERROR] {error_msg}")
            print("=" * 60 + "\n")
            return jsonify({'success': False, 'error': error_msg}), 500
    else:
        print(f"[ERROR] {msg}")
        print("=" * 60 + "\n")
        return jsonify({'success': False, 'error': msg}), 500


@app.route('/api/system/stop', methods=['POST'])
@require_auth
def stop_system():
    """停止交易系统"""
    global system_running
    
    if mt5_connector:
        mt5_connector.disconnect()
    
    system_running = False
    
    return jsonify({'success': True, 'message': '系统已停止'})


@app.route('/api/system/status', methods=['GET'])
def get_status():
    """获取系统状态（包含风控信息）"""
    status = {
        'running': system_running,
        'mt5_connected': mt5_connector is not None and mt5_connector.connected if mt5_connector else False,
        'mt5_available': MT5_AVAILABLE,
        'analysis': {
            'interval_minutes': analysis_interval_minutes,
            'auto_trading_enabled': auto_trading_enabled,
            'last_analysis': last_analysis_time.isoformat() if last_analysis_time else None,
            'next_analysis': next_analysis_time.isoformat() if next_analysis_time else None,
        }
    }
    
    # 如果系统运行且风控已初始化，添加风控状态
    if system_running and risk_controller:
        try:
            account_info = mt5_connector.get_account_info() if mt5_connector else None
            current_equity = account_info['equity'] if account_info else 0
            
            # 更新风控状态
            risk_status = risk_controller.update_equity(current_equity)
            risk_report = risk_controller.get_risk_report(current_equity)
            
            status['risk'] = {
                'status': risk_status,
                'report': risk_report,
                'level': risk_controller.risk_level.value,
                'trading_allowed': risk_controller.state['trading_allowed'],
                'remaining_trades': risk_controller.get_remaining_trade_limit()
            }
        except Exception as e:
            logger.error(f"获取风控状态失败：{e}")
            status['risk'] = {'error': str(e)}
    
    return jsonify(status)


# ============================================
# 账户信息 API
# ============================================

@app.route('/api/account/info', methods=['GET'])
def get_account_info():
    """获取真实账户信息"""
    
    # 默认安全值（当 MT5 未连接或系统未启动时）
    default_response = {
        'balance': 10000.00,
        'equity': 10000.00,
        'profit': 0.00,
        'drawdown': 0.00,
        'daily_pnl_pct': 0.00,
        'trade_count': 0,
        'max_daily_trades': 5,
        'remaining_trades': 5
    }
    
    if not mt5_connector or not system_running:
        # 返回模拟数据
        return jsonify(default_response)
    
    try:
        info = mt5_connector.get_account_info()
        
        # 验证 MT5 返回的数据
        if not info:
            print("[WARNING] MT5 返回空账户信息，使用默认值")
            return jsonify(default_response)
        
        # 确保所有必需字段存在且为有效数字
        balance = float(info.get('balance', 10000.00))
        equity = float(info.get('equity', 10000.00))
        profit = float(info.get('profit', 0.00))
        
        # 验证数据有效性
        if not (isinstance(balance, (int, float)) and balance > 0):
            print(f"[WARNING] 无效的余额数据：{balance}，使用默认值")
            balance = 10000.00
        
        if not (isinstance(equity, (int, float)) and equity > 0):
            print(f"[WARNING] 无效的净值数据：{equity}，使用默认值")
            equity = 10000.00
        
        # 🎯 第二阶段修复: 使用 risk_controller 的计算结果
        if risk_controller:
            # 先更新风控状态
            risk_controller.update_equity(equity)
            
            # 获取准确的风控数据
            daily_pnl = risk_controller.state['daily_pnl']
            daily_pnl_amount = risk_controller.state.get('daily_pnl_amount', 0.0)
            drawdown = risk_controller.state['current_drawdown']
            trade_count = risk_controller.state['trade_count']
            remaining_trades = risk_controller.get_remaining_trade_limit()
            max_daily_trades = risk_controller.max_daily_trades
            today_start_equity = risk_controller.state.get('today_start_equity', balance)
            today_peak_equity = risk_controller.state.get('today_peak_equity', balance)
            
            # 🆕 新增: 计算账户累计盈亏
            # 说明：累计盈亏 = 当前净值 - 系统启动时的初始资金
            # 这反映了从系统启动到现在的盈亏变化
            initial_capital = risk_controller.initial_capital
            cumulative_profit = equity - initial_capital
        else:
            # 降级方案
            initial_capital = 10000.0
            daily_pnl = (equity - initial_capital) / initial_capital
            daily_pnl_amount = equity - initial_capital
            drawdown = abs(min(0, daily_pnl))
            trade_count = 0
            remaining_trades = 5
            max_daily_trades = 5
            today_start_equity = balance
            today_peak_equity = balance
            cumulative_profit = equity - initial_capital
        
        return jsonify({
            'balance': balance,
            'equity': equity,
            'profit': profit,
            'drawdown': drawdown,                    # ✅ 基于今日峰值的真实回撤
            'daily_pnl_pct': daily_pnl,              # ✅ 当日盈亏百分比
            'daily_pnl_amount': daily_pnl_amount,    # 🆕 当日盈亏金额
            'trade_count': trade_count,              # ✅ 新增: 交易次数
            'max_daily_trades': max_daily_trades,
            'remaining_trades': remaining_trades,    # ✅ 新增: 剩余交易次数
            'cumulative_profit': cumulative_profit,  # 🆕 新增: 账户累计盈亏
            'today_start_equity': today_start_equity,# 🆕 今日开盘净值
            'today_peak_equity': today_peak_equity   # 🆕 今日峰值净值
        })
            
    except Exception as e:
        print(f"[ERROR] 获取账户信息异常：{e}")
        # 发生错误时返回安全的默认值
        return jsonify(default_response)


@app.route('/api/risk/reset', methods=['POST'])
@require_auth
def reset_risk_system():
    """🔧 V2.8: 紧急重置风控系统（无需重启）"""
    try:
        if not risk_controller:
            return jsonify({'success': False, 'message': '风控系统未初始化'}), 500
        
        if not mt5_connector:
            return jsonify({'success': False, 'message': 'MT5连接器未初始化'}), 500
        
        # 获取当前账户信息
        account_info = mt5_connector.get_account_info()
        if not account_info:
            return jsonify({'success': False, 'message': '无法获取账户信息'}), 500
        
        current_balance = account_info.get('balance', 10000.0)
        current_equity = account_info.get('equity', 10000.0)
        
        logger.info(f"🔧 手动重置风控系统 - 当前余额: ${current_balance:.2f}, 净值: ${current_equity:.2f}")
        
        # 重置所有风控状态
        risk_controller.state['today_start_equity'] = current_equity  # ✅ 使用净值而非余额
        risk_controller.state['today_peak_equity'] = current_equity
        risk_controller.state['daily_pnl'] = 0.0
        risk_controller.state['daily_pnl_amount'] = 0.0
        risk_controller.state['current_drawdown'] = 0.0
        risk_controller.state['trade_count'] = 0
        risk_controller.state['trading_allowed'] = True
        risk_controller.state['peak_equity'] = current_equity
        risk_controller.state['last_reset_date'] = datetime.now()
        
        logger.info(f"✅ 风控系统已重置 - 今日开盘净值: ${current_balance:.2f}")
        
        return jsonify({
            'success': True,
            'message': '风控系统已重置',
            'today_start_equity': current_balance,
            'today_peak_equity': current_equity
        })
        
    except Exception as e:
        logger.error(f"❌ 重置风控系统异常: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/account/equity-history', methods=['GET'])
def get_equity_history():
    """获取账户权益历史数据（用于绘制权益曲线）
    
    ✅ 修复：直接使用MT5实时净值，按日聚合
    """
    
    try:
        from datetime import datetime, timedelta
        from collections import defaultdict
        
        # 🎯 方案1: 如果有风控系统，使用其记录的历史净值
        if risk_controller and hasattr(risk_controller, 'equity_history'):
            history = risk_controller.equity_history
            if history and len(history) > 0:
                # 按日期聚合
                equity_by_date = defaultdict(list)
                for record in history:
                    date_key = record['date']  # 格式: 'YYYY-MM-DD'
                    equity_by_date[date_key].append(record['equity'])
                
                # 计算每日平均净值
                labels = []
                data = []
                for date_key in sorted(equity_by_date.keys()):
                    labels.append(date_key[5:])  # 只显示 MM-DD
                    daily_avg = sum(equity_by_date[date_key]) / len(equity_by_date[date_key])
                    data.append(round(daily_avg, 2))
                
                return jsonify({
                    'success': True,
                    'labels': labels,
                    'data': data,
                    'count': len(labels),
                    'source': 'risk_controller_history'
                })
        
        # 🎯 方案2: 从 MT5 获取实时净值（当前方案）
        if mt5_connector and system_running:
            import MetaTrader5 as mt5
            
            # 获取当前账户信息
            account_info = mt5.account_info()
            if account_info:
                current_equity = float(account_info.equity)
                current_balance = float(account_info.balance)
                
                # 使用当前净值作为唯一点
                labels = ['当前']
                data = [round(current_equity, 2)]
                
                logger.info(f"✅ 权益曲线使用MT5实时净值: ${current_equity:.2f}")
                
                return jsonify({
                    'success': True,
                    'labels': labels,
                    'data': data,
                    'count': len(labels),
                    'source': 'mt5_realtime_equity',
                    'current_equity': current_equity,
                    'current_balance': current_balance
                })
        
        # 🎯 方案3: 降级方案 - 从 /api/account/info 获取
        if mt5_connector:
            info = mt5_connector.get_account_info()
            if info and 'equity' in info:
                current_equity = float(info['equity'])
                
                labels = ['当前']
                data = [round(current_equity, 2)]
                
                return jsonify({
                    'success': True,
                    'labels': labels,
                    'data': data,
                    'count': len(labels),
                    'source': 'account_info_api'
                })
        
        # ❌ 所有方案都失败，返回错误
        logger.warning("⚠️ 无法获取权益数据")
        return jsonify({
            'success': False,
            'error': '无法获取MT5账户信息',
            'labels': [],
            'data': []
        }), 503
        
    except Exception as e:
        logger.error(f"❌ 获取权益历史失败: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


# ============================================
# 持仓管理 API
# ============================================

@app.route('/api/positions', methods=['GET'])
def get_positions():
    """获取所有持仓"""
    
    if not mt5_connector or not system_running:
        return jsonify([])
    
    try:
        positions = mt5_connector.get_all_positions()
        return jsonify(positions)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/position/close', methods=['POST'])
@require_auth
def close_position():
    """平仓指定持仓"""
    
    if not order_executor:
        return jsonify({'success': False, 'error': '系统未启动'}), 500
    
    ticket = request.json.get('ticket')
    
    if not ticket:
        return jsonify({'success': False, 'error': '缺少票号'}), 400
    
    try:
        result = order_executor.close_position(ticket)
        
        if result and result.get('success'):
            return jsonify({'success': True, 'message': f'持仓 #{ticket} 已平仓', 'data': result})
        else:
            return jsonify({'success': False, 'error': result.get('error', '平仓失败')}), 500
            
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/position/close-all', methods=['POST'])
@require_auth
def close_all_positions():
    """平掉所有持仓"""
    
    if not order_executor:
        return jsonify({'success': False, 'error': '系统未启动'}), 500
    
    try:
        results = order_executor.close_all_positions()
        return jsonify({
            'success': True, 
            'message': f'已平仓 {len(results)} 个持仓',
            'data': results
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# ============================================
# 多智能体分析 API
# ============================================

@app.route('/api/analysis/run', methods=['GET', 'POST'])
# 分析端点为只读/计算操作，前端大量页面依赖，无需认证
def run_multi_agent_analysis():
    """运行多智能体分析（包含 AI 模型预测）"""
    # 🔧 修复: 如果系统未初始化，自动初始化
    if not system_running or not multi_agent_system:
        logger.warning("⚠️ 系统未初始化，尝试自动初始化...")
        try:
            success, msg = initialize_mt5()
            if success:
                logger.info(f"✅ 自动初始化成功: {msg}")
            else:
                logger.error(f"❌ 自动初始化失败: {msg}")
                return jsonify({'error': f'System initialization failed: {msg}'}), 500
        except Exception as e:
            logger.error(f"❌ 自动初始化异常: {e}", exc_info=True)
            return jsonify({'error': f'System initialization error: {str(e)}'}), 500
    
    # 再次检查
    if not multi_agent_system:
        return jsonify({'error': 'Multi-agent system not available'}), 500
    
    try:
        # 🚀 记录分析开始时间
        import time
        analysis_start_time = time.time()
        logger.info("🚀 开始多智能体分析...")
        
        # 获取最新市场数据
        market_data = fetch_latest_market_data()
        
        if not market_data:
            return jsonify({'error': '无法获取市场数据'}), 500
        
        data_fetch_time = time.time() - analysis_start_time
        logger.debug(f"⏱️ 数据获取耗时: {data_fetch_time:.2f}秒")
        
        # 添加账户信息到 market_data（供 RiskAgent 使用）
        account_info_obj = mt5_connector.get_account_info() if mt5_connector else None
        print(f"\n{'='*60}")
        print(f"DEBUG: account_info_obj = {account_info_obj}")
        print(f"{'='*60}\n")
        
        if account_info_obj:
            market_data['account_info'] = account_info_obj
            print(f"✅ 已添加 account_info 到 market_data")
            print(f"   balance={account_info_obj.get('balance')}, equity={account_info_obj.get('equity')}")
            logger.info(f"✅ 添加账户信息到 market_data: balance={account_info_obj.get('balance')}, equity={account_info_obj.get('equity')}")
        else:
            print(f"⚠️ account_info_obj 为 None，无法添加账户信息")
            logger.warning("⚠️ 无法获取账户信息，market_data 将不包含 account_info")
        
        # 🆕 运行新优化模块分析
        optimization_results = {}
        
        # 1. 市场状态识别
        if market_regime_classifier:
            try:
                regime_analysis = market_regime_classifier.classify(market_data)
                optimization_results['market_regime'] = {
                    'regime': regime_analysis.regime.value,
                    'confidence': regime_analysis.confidence,
                    'trend_strength': regime_analysis.trend_strength,
                    'volatility': regime_analysis.volatility,
                    'indicators': regime_analysis.indicators,
                    'summary': regime_analysis.summary
                }
                logger.info(f"🎯 市场状态识别: {regime_analysis.regime.value} (conf={regime_analysis.confidence:.2f})")
            except Exception as e:
                logger.warning(f"⚠️ 市场状态识别失败: {e}")
                optimization_results['market_regime'] = {'error': str(e)}
        else:
            optimization_results['market_regime'] = {'status': 'not_initialized'}
        
        # 2. 策略库选择
        if strategy_library and 'market_regime' in optimization_results and 'regime' in optimization_results['market_regime']:
            try:
                from src.core.strategy_library import MarketRegime
                regime_enum = MarketRegime(optimization_results['market_regime']['regime'])
                optimal_strategy = strategy_library.select_optimal_strategy(
                    regime_enum, 
                    optimization_results['market_regime']['confidence']
                )
                
                available_strategies = strategy_library.get_available_strategies(regime_enum)
                
                optimization_results['strategy_library'] = {
                    'current_strategy': optimal_strategy,
                    'available_strategies': available_strategies
                }
                logger.info(f"🎯 策略选择: {optimal_strategy}")
            except Exception as e:
                logger.warning(f"⚠️ 策略选择失败: {e}")
                optimization_results['strategy_library'] = {'error': str(e)}
        else:
            optimization_results['strategy_library'] = {'status': 'not_initialized'}
        
        # 运行多智能体分析 - 🚀 手动分析启用fast_mode（跳过耗时Agent）
        multi_agent_start = time.time()
        decision = multi_agent_system.run_analysis_cycle(market_data, fast_mode=True)
        multi_agent_time = time.time() - multi_agent_start
        logger.info(f"⏱️ 多智能体分析耗时: {multi_agent_time:.2f}秒 (fast_mode=True)")
        
        # 🎯 调用分析师团队进行AI深度分析（使用真实MT5价格）
        analyst_team_results = {}
        analyst_team_price_source = 'simulated'
        analyst_price = 2345.67
        
        try:
            import asyncio
            from src.agents.analyst_team import run_analysis
            
            logger.info(f"🔍 DEBUG: market_data keys = {list(market_data.keys())}")
            logger.info(f"🔍 DEBUG: market_data.get('current_bid') = {market_data.get('current_bid')}")
            logger.info(f"🔍 DEBUG: market_data.get('current_ask') = {market_data.get('current_ask')}")
            logger.info(f"🔍 DEBUG: market_data.get('price_source') = {market_data.get('price_source')}")
            
            analyst_price = market_data.get('current_bid') or market_data.get('current_ask')
            if not analyst_price and '4H' in market_data and market_data['4H'] is not None and len(market_data['4H']) > 0:
                analyst_price = market_data['4H']['close'].iloc[-1]
                logger.info(f"🔍 DEBUG: 从4H数据获取价格: {analyst_price}")
            
            if analyst_price:
                analyst_team_price_source = market_data.get('price_source', 'mt5_real')
                logger.info(f"🎯 使用真实MT5价格进行分析师团队分析: {analyst_price}, 来源: {analyst_team_price_source}")
                
                analyst_start = time.time()
                analyst_team_results = asyncio.run(run_analysis('XAUUSD', analyst_price))
                analyst_time = time.time() - analyst_start
                logger.info(f"⏱️ 分析师团队AI分析耗时: {analyst_time:.2f}秒")
                logger.info(f"🔍 DEBUG: analyst_team_results type = {type(analyst_team_results)}")
                
                # 🎯 转换 AnalysisResult 对象为字典（解决JSON序列化问题）
                def convert_to_dict(obj):
                    if hasattr(obj, 'to_dict'):
                        return obj.to_dict()
                    elif isinstance(obj, list):
                        return [convert_to_dict(item) for item in obj]
                    elif isinstance(obj, dict):
                        return {k: convert_to_dict(v) for k, v in obj.items()}
                    else:
                        return obj
                
                if isinstance(analyst_team_results, dict):
                    analyst_team_results = convert_to_dict(analyst_team_results)
                logger.info(f"🔍 DEBUG: analyst_team_results keys = {list(analyst_team_results.keys()) if analyst_team_results else 'empty'}")
            else:
                logger.warning("⚠️ 无法获取真实价格，跳过分析师团队AI分析")
        except Exception as e:
            logger.warning(f"⚠️ 分析师团队AI分析失败: {e}")
            import traceback
            logger.warning(f"⚠️ 分析师团队AI分析失败详情: {traceback.format_exc()}")
        
        # 🚀 添加 AI 模型预测（使用缓存优化）
        ai_start = time.time()
        ai_prediction = get_cached_ai_prediction(market_data, force_refresh=False)
        ai_time = time.time() - ai_start
        logger.info(f"⏱️ AI预测耗时: {ai_time:.2f}秒")
        
        if decision:
            result = decision.to_dict()
            
            # 🆕 添加入场点优化和动态仓位管理
            current_price = market_data.get('close', [None])[-1]
            signal_type = 'buy' if decision.decision.name == 'BUY' else 'sell' if decision.decision.name == 'SELL' else None
            
            # 3. 入场点优化
            if entry_optimizer and current_price and signal_type:
                try:
                    trend_direction = optimization_results.get('market_regime', {}).get('regime')
                    entry_analysis = entry_optimizer.find_optimal_entry(
                        signal_type=signal_type,
                        market_data=market_data,
                        current_price=current_price,
                        trend_direction=trend_direction
                    )
                    
                    optimization_results['entry_optimizer'] = {
                        'optimal_price': entry_analysis.price,
                        'zone': entry_analysis.zone.value,
                        'score': entry_analysis.score,
                        'reasons': entry_analysis.reasons,
                        'confluence_factors': entry_analysis.confluence_factors
                    }
                    logger.info(f"🎯 入场点优化: {entry_analysis.price:.2f} (zone={entry_analysis.zone.value}, score={entry_analysis.score:.2f})")
                except Exception as e:
                    logger.warning(f"⚠️ 入场点优化失败: {e}")
                    optimization_results['entry_optimizer'] = {'error': str(e)}
            else:
                optimization_results['entry_optimizer'] = {'status': 'not_applicable'}
            
            # 4. 动态仓位管理
            if position_sizer and current_price and account_info_obj:
                try:
                    # 估算止损价（简化版）
                    stop_loss = current_price * 0.998 if signal_type == 'buy' else current_price * 1.002
                    
                    position_analysis = position_sizer.calculate_position_size(
                        confidence=decision.confidence,
                        market_data=market_data,
                        entry_price=current_price,
                        stop_loss=stop_loss,
                        account_balance=account_info_obj.get('balance', 10000),
                        market_regime=optimization_results.get('market_regime', {}).get('regime'),
                        signal_strength=decision.confidence
                    )
                    
                    optimization_results['position_sizer'] = {
                        'recommended_lot': position_analysis.lot_size,
                        'risk_amount': position_analysis.risk_amount,
                        'risk_percentage': position_analysis.risk_percentage,
                        'final_confidence': position_analysis.final_confidence,
                        'reason': position_analysis.reason,
                        'adjustment_factors': position_analysis.adjustment_factors
                    }
                    logger.info(f"🎯 动态仓位: {position_analysis.lot_size:.2f}手 (risk={position_analysis.risk_percentage:.2%})")
                    
                    # 🚀 使用优化后的仓位覆盖原有的
                    result['position_size'] = position_analysis.lot_size
                    result['optimized_position'] = True
                except Exception as e:
                    logger.warning(f"⚠️ 动态仓位计算失败: {e}")
                    optimization_results['position_sizer'] = {'error': str(e)}
            else:
                optimization_results['position_sizer'] = {'status': 'not_initialized'}
            
            # 🆕 将优化结果添加到返回数据
            result['optimization'] = optimization_results
            
            # 🎯 添加分析师团队AI分析结果
            if analyst_team_results:
                result['analyst_team'] = analyst_team_results
                result['price_source'] = analyst_team_price_source
                logger.info(f"✅ 分析师团队AI分析已完成，价格来源: {analyst_team_price_source}")
                
                # 🎯 使用分析师团队的最终建议作为主决策
                final_summary = analyst_team_results.get('results', {}).get('final_summary', {})
                if isinstance(final_summary, dict) and 'recommendation' in final_summary:
                    analyst_recommendation = final_summary.get('recommendation', 'HOLD')
                    analyst_confidence = final_summary.get('confidence', 0.0)
                    analyst_reasoning = final_summary.get('content', '')
                    
                    logger.info(f"🎯 使用分析师团队决策: {analyst_recommendation} (置信度: {analyst_confidence:.2%})")
                    
                    # 覆盖主决策字段
                    result['decision'] = analyst_recommendation
                    result['confidence'] = analyst_confidence
                    result['reasoning'] = analyst_reasoning
                    result['decision_source'] = 'analyst_team'
                    result['original_decision'] = decision.decision.name
                    result['original_confidence'] = decision.confidence
                
                # 🎯 提取分析师团队详细信息
                results = analyst_team_results.get('results', {})
                
                # 从phase3提取入场策略和目标价位
                phase3 = results.get('phase3', {})
                if isinstance(phase3, dict):
                    result['entry_strategy'] = {
                        'entry_range': phase3.get('supporting_data', {}).get('entry_range', '分析中'),
                        'stop_loss': phase3.get('supporting_data', {}).get('stop_loss', 0),
                        'targets': phase3.get('supporting_data', {}).get('targets', '分析中'),
                        'entry_description': '理想入场区间' if phase3.get('supporting_data', {}).get('entry_range') else '分析中'
                    }
                
                # 从phase4提取交易执行方案
                phase4 = results.get('phase4', {})
                if isinstance(phase4, dict):
                    result['execution_plan'] = {
                        'entry_strategy': phase4.get('supporting_data', {}).get('entry_strategy', '分析中'),
                        'initial_position': phase4.get('supporting_data', {}).get('initial_position', 0),
                        'target_position': phase4.get('supporting_data', {}).get('target_position', 0),
                        'risk_per_trade': phase4.get('supporting_data', {}).get('risk_per_trade', 0),
                        'stop_loss': phase4.get('supporting_data', {}).get('stop_loss', 0),
                        'expected_holding_days': phase4.get('supporting_data', {}).get('expected_holding_days', 0)
                    }
                
                # 从phase5提取风险审批和仓位信息
                phase5 = results.get('phase5', {})
                if isinstance(phase5, dict):
                    approved_position = phase5.get('supporting_data', {}).get('approved_position', 0)
                    result['risk_approval'] = {
                        'approval_status': phase5.get('supporting_data', {}).get('approval_status', 'pending'),
                        'approved_position': approved_position,
                        'risk_limit_per_trade': phase5.get('supporting_data', {}).get('risk_limit_per_trade', 0),
                        'stop_loss': phase5.get('supporting_data', {}).get('stop_loss', 0),
                        'targets': phase5.get('supporting_data', {}).get('targets', '分析中')
                    }
                    
                    # 更新仓位手数（基于账户余额计算）
                    account_balance = account_info_obj.get('balance', 10000) if account_info_obj else 10000
                    if approved_position > 0 and account_balance > 0:
                        # 计算建议仓位手数（每手约100盎司黄金，按当前价格计算价值）
                        current_price = market_data.get('current_bid', 4174.9)
                        risk_amount = account_balance * (phase5.get('supporting_data', {}).get('risk_limit_per_trade', 0.015) or 0.015)
                        position_value = account_balance * approved_position
                        position_size = position_value / (current_price * 100)  # 标准手：1手=100盎司
                        result['position_size'] = round(position_size, 2)
                        logger.info(f"🎯 计算仓位: account_balance={account_balance}, approved_position={approved_position}, position_size={result['position_size']:.2f}手")
                
                # 🎯 提取投票统计（从phase3的supporting_data）
                if isinstance(phase3, dict):
                    supporting_data = phase3.get('supporting_data', {})
                    if isinstance(supporting_data, dict):
                        result['agreement_count'] = supporting_data.get('buy_count', 0)
                        result['disagreement_count'] = supporting_data.get('sell_count', 0)
                        result['hold_count'] = supporting_data.get('hold_count', 0)
                        result['avg_confidence'] = supporting_data.get('avg_confidence', 0)
                    else:
                        # 如果supporting_data不是字典，尝试解析字符串
                        try:
                            import ast
                            supporting_dict = ast.literal_eval(str(supporting_data))
                            if isinstance(supporting_dict, dict):
                                result['agreement_count'] = supporting_dict.get('buy_count', 0)
                                result['disagreement_count'] = supporting_dict.get('sell_count', 0)
                                result['hold_count'] = supporting_dict.get('hold_count', 0)
                                result['avg_confidence'] = supporting_dict.get('avg_confidence', 0)
                        except:
                            pass
            else:
                result['price_source'] = 'simulated'
                result['decision_source'] = 'multi_agent_system'
            
            # 添加 AI 预测到结果中
            if ai_prediction:
                result['ai_prediction'] = ai_prediction
                logger.info(f"Decision: {decision.decision.name} | AI: {ai_prediction['direction']} (conf={ai_prediction['confidence']:.2f})")
            else:
                logger.warning("⚠️ AI 预测未生成 - 检查 model_ensemble 状态")
                result['ai_prediction'] = None
            
            # 如果启用了自动交易，执行订单
            logger.info(f"DEBUG: auto_trading_enabled={auto_trading_enabled}, order_executor={'存在' if order_executor else 'None'}")
            if auto_trading_enabled and order_executor:
                # 🎯 如果决策来自分析师团队，使用分析师团队的决策执行交易
                if result.get('decision_source') == 'analyst_team':
                    logger.info(f"🚀 使用分析师团队决策执行自动交易...")
                    logger.info(f"   决策: {result['decision']}, 置信度: {result['confidence']:.2f}")
                    
                    # 更新决策对象为分析师团队的决策
                    from src.agents.signal_types import SignalType
                    signal_type = SignalType.from_string(result['decision'])
                    updated_decision = type('UpdatedDecision', (), {
                        'decision': signal_type,
                        'confidence': result['confidence'],
                        'position_size': result.get('position_size', decision.position_size),
                        'reasoning': result.get('reasoning', '')
                    })
                    trade_result = execute_auto_trade(updated_decision)
                else:
                    logger.info("🚀 开始执行自动交易...")
                    logger.info(f"   决策: {decision.decision.name}, 仓位: {decision.position_size}手, 置信度: {decision.confidence:.2f}")
                    trade_result = execute_auto_trade(decision)
                
                logger.info(f"📊 execute_auto_trade 返回值: {trade_result}")
                
                # 如果有交易执行结果，添加到返回数据中
                if trade_result:
                    # 🎯 确保 trade_executed 包含所有必要字段
                    trade_result = {
                        'executed': trade_result.get('executed', False),
                        'reason': trade_result.get('reason', '交易执行完成' if trade_result.get('executed') else '未知原因'),
                        'suggestion': trade_result.get('suggestion', ''),
                        'entry_price': trade_result.get('entry_price'),
                        'sl': trade_result.get('sl'),
                        'tp': trade_result.get('tp'),
                        'volume': trade_result.get('volume'),
                        'ticket': trade_result.get('ticket')
                    }
                    result['trade_executed'] = trade_result
                    logger.info(f"✅ 交易执行结果已添加到响应: executed={trade_result.get('executed')}")
                else:
                    logger.warning("⚠️ execute_auto_trade 返回 None - 交易未执行")
                    # 即使返回 None，也要添加 trade_executed 字段
                    result['trade_executed'] = {
                        'executed': False,
                        'reason': '订单执行器返回空结果',
                        'suggestion': '请检查自动交易配置和MT5连接状态'
                    }
            else:
                logger.warning(f"⚠️ 跳过自动交易: auto_trading_enabled={auto_trading_enabled}, order_executor={'存在' if order_executor else 'None'}")
                # 自动交易未启用时，也要返回 trade_executed 字段
                current_decision = result.get('decision', 'HOLD')
                current_confidence = result.get('confidence', 0.0)
                
                if not auto_trading_enabled:
                    result['trade_executed'] = {
                        'executed': False,
                        'decision': current_decision,
                        'confidence': current_confidence,
                        'position_size': result.get('position_size', 0.0),
                        'reason': '自动交易未启用',
                        'suggestion': '请点击页面上的“自动交易”按钮开启自动交易功能'
                    }
                elif not order_executor:
                    result['trade_executed'] = {
                        'executed': False,
                        'decision': current_decision,
                        'confidence': current_confidence,
                        'position_size': result.get('position_size', 0.0),
                        'reason': '订单执行器未初始化',
                        'suggestion': '请检查 MT5 连接状态并重启服务'
                    }
            
            return jsonify(result)
        else:
            # 🔧 修复: 即使没有决策，也返回完整的 HOLD 结构
            logger.warning("⚠️ 多智能体系统未生成决策，返回默认 HOLD")
            
            # 构建默认的 HOLD 决策
            default_result = {
                'status': 'no_decision',
                'decision': 'HOLD',
                'confidence': 0.0,
                'position_size': 0.0,
                'agreement_count': 0,
                'disagreement_count': 0,
                'veto_used': False,
                'reasoning': '多智能体系统未检测到明确的交易机会。可能原因：市场数据不足、技术指标冲突、或置信度过低。',
                'message': '无明确交易信号',
                'agent_signals': {},
                'ai_prediction': None,
                'optimization': optimization_results,  # 🆕 添加优化结果
                'trade_executed': {
                    'executed': False,
                    'reason': 'HOLD - 保持观望',
                    'suggestion': '建议等待更明确的市场信号'
                }
            }
            
            return jsonify(default_result)
            
    except Exception as e:
        logger.error(f"多智能体分析失败：{e}", exc_info=True)
        return jsonify({'error': str(e)}), 500
    finally:
        # 🚀 记录总耗时
        total_time = time.time() - analysis_start_time
        logger.info(f"✅ 分析完成，总耗时: {total_time:.2f}秒")


@app.route('/api/analysis/stats', methods=['GET'])
def get_agent_stats():
    """获取 Agent 统计信息"""
    if not multi_agent_system:
        return jsonify({'error': 'Not initialized'}), 500
    
    try:
        stats = multi_agent_system.get_system_status()
        
        # 添加 AI 模型状态
        if hasattr(multi_agent_system, 'model_ensemble'):
            if multi_agent_system.model_ensemble:
                stats['ai_models_loaded'] = True
                model_status = multi_agent_system.model_ensemble.get_status()
                stats['ai_model_status'] = model_status['models_loaded']
            else:
                stats['ai_models_loaded'] = False
                stats['ai_model_error'] = 'model_ensemble is None'
        else:
            stats['ai_models_loaded'] = False
            stats['ai_model_error'] = 'No model_ensemble attribute'
        
        return jsonify(stats)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/debug/technical_agent', methods=['GET'])
def debug_technical_agent():
    """调试 TechnicalAgent - 直接调用并返回详细结果"""
    if not multi_agent_system or not multi_agent_system.technical_agent:
        return jsonify({'error': 'TechnicalAgent not available'}), 500
    
    try:
        # 🔍 首先测试 MT5 数据获取
        import MetaTrader5 as mt5_lib
        symbol = config_cache.get('mt5', {}).get('symbol', 'XAUUSD.s')  # 🎯 默认使用带.s后缀的品种名
        
        logger.info(f"🔍 当前使用的品种: {symbol}")
        logger.info(f"🔍 config_cache['mt5']: {config_cache.get('mt5', {})}")
        
        mt5_test = {
            'symbol': symbol,
            'config_symbol': config_cache.get('mt5', {}).get('symbol', 'NOT_SET'),
            'mt5_connected': mt5_connector.connected if mt5_connector else False,
        }
        
        if mt5_connector and mt5_connector.connected:
            # 🔍 首先尝试选择品种
            import MetaTrader5 as mt5_lib
            select_result = mt5_lib.symbol_select(symbol, True)
            mt5_test['symbol_select_result'] = select_result
            
            if not select_result:
                last_error = mt5_lib.last_error()
                mt5_test['symbol_select_error'] = last_error
            
            # 测试获取 4H 数据
            test_data_4h = mt5_connector.get_historical_data(symbol, mt5_lib.TIMEFRAME_H4, 10)
            mt5_test['test_4h_data'] = {
                'is_none': test_data_4h is None,
                'length': len(test_data_4h) if test_data_4h is not None else 0,
                'type': str(type(test_data_4h)),
            }
            
            # 测试获取 1H 数据
            test_data_1h = mt5_connector.get_historical_data(symbol, mt5_lib.TIMEFRAME_H1, 10)
            mt5_test['test_1h_data'] = {
                'is_none': test_data_1h is None,
                'length': len(test_data_1h) if test_data_1h is not None else 0,
                'type': str(type(test_data_1h)),
            }
            
            # 测试获取 5M 数据
            test_data_5m = mt5_connector.get_historical_data(symbol, mt5_lib.TIMEFRAME_M5, 20)
            mt5_test['test_5m_data'] = {
                'is_none': test_data_5m is None,
                'length': len(test_data_5m) if test_data_5m is not None else 0,
                'type': str(type(test_data_5m)),
            }
            
            # 获取账户信息
            account_info = mt5_lib.account_info()
            mt5_test['account_login'] = account_info.login if account_info else None
            mt5_test['account_server'] = account_info.server if account_info else None
            mt5_test['trade_allowed'] = account_info.trade_allowed if account_info else None
        
        # 获取市场数据
        market_data = fetch_latest_market_data()
        
        if not market_data:
            return jsonify({
                'error': '无法获取市场数据',
                'mt5_test': mt5_test
            }), 500
        
        # 直接调用 TechnicalAgent
        agent = multi_agent_system.technical_agent
        logger.info("🔍 开始调试 TechnicalAgent...")
        
        signal = agent.analyze(market_data)
        
        result = {
            'success': True,
            'signal_generated': signal is not None,
            'mt5_test': mt5_test,
        }
        
        if signal:
            result['signal'] = {
                'signal_type': signal.signal_type.name if hasattr(signal, 'signal_type') else 'UNKNOWN',
                'confidence': signal.confidence if hasattr(signal, 'confidence') else 0,
                'reasoning': signal.reasoning[:200] if hasattr(signal, 'reasoning') else '',
            }
            logger.info(f"✅ TechnicalAgent生成信号: {result['signal']}")
        else:
            result['signal'] = None
            logger.warning("⚠️ TechnicalAgent返回None")
        
        # 添加market_data结构信息
        result['market_data_info'] = {
            'keys': list(market_data.keys()),
            '4H_type': str(type(market_data.get('4H'))),
            '1H_type': str(type(market_data.get('1H'))),
            '5M_type': str(type(market_data.get('5M'))),
            '4H_length': len(market_data['4H']) if isinstance(market_data.get('4H'), (list, type(None))) and market_data.get('4H') is not None else (len(market_data['4H']) if hasattr(market_data.get('4H'), '__len__') else 0),
            '4H_is_none': market_data.get('4H') is None,
            '1H_is_none': market_data.get('1H') is None,
            '5M_is_none': market_data.get('5M') is None,
        }
        
        return jsonify(result)
        
    except Exception as e:
        logger.error(f"❌ TechnicalAgent调试失败: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'error': str(e),
            'error_type': type(e).__name__
        }), 500


@app.route('/api/debug/list_symbols', methods=['GET'])
def debug_list_symbols():
    """列出所有MT5可用品种"""
    if not mt5_connector or not mt5_connector.connected:
        return jsonify({'error': 'MT5 not connected'}), 500
    
    try:
        import MetaTrader5 as mt5_lib
        symbols = mt5_lib.symbols_get()
        
        if symbols is None:
            return jsonify({'error': 'Failed to get symbols'}), 500
        
        # 转换为字典列表
        symbols_list = []
        for s in symbols:
            symbols_list.append({
                'name': s.name,
                'description': s.description,
                'path': s.path,
            })
        
        return jsonify({'symbols': symbols_list})
        
    except Exception as e:
        logger.error(f"❌ 获取品种列表失败: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500


@app.route('/api/analysis/enhanced_fundamental', methods=['GET'])
def run_enhanced_fundamental_analysis():
    """运行 EnhancedFundamentalAgent 增强版基本面分析"""
    if not multi_agent_system:
        return jsonify({'error': '多智能体系统未初始化'}), 500
    
    try:
        symbol = request.args.get('symbol', 'XAUUSD')
        
        # 确保 EnhancedFundamentalAgent 已初始化
        enhanced_agent = multi_agent_system._ensure_enhanced_fundamental_agent()
        
        if not enhanced_agent:
            return jsonify({'error': 'EnhancedFundamentalAgent 未初始化'}), 500
        
        if not enhanced_agent.search_tool:
            return jsonify({'error': 'Tavily API 未配置，请设置 TAVILY_API_KEY 环境变量'}), 500
        
        # 执行增强版基本面分析
        logger.info(f"🔍 开始 API 调用 EnhancedFundamentalAgent 分析: {symbol}")
        result = enhanced_agent.analyze_with_news(symbol)
        
        if 'error' in result:
            return jsonify({'error': result['error']}), 500
        
        logger.info(f"✅ EnhancedFundamentalAgent 分析完成: 置信度={result['confidence']:.2f}")
        
        return jsonify({
            'success': True,
            'symbol': symbol,
            'analysis': result
        })
        
    except Exception as e:
        logger.error(f"EnhancedFundamentalAgent 分析失败: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500


# ============================================
# 新优化模块 API
# ============================================

@app.route('/api/optimization/strategy_library', methods=['GET'])
def get_strategy_library():
    """获取策略库信息"""
    if not strategy_library:
        return jsonify({'error': '策略库系统未初始化'}), 500
    
    try:
        regime = request.args.get('regime')
        if regime:
            from src.core.strategy_library import MarketRegime
            try:
                regime_enum = MarketRegime(regime)
                strategies = strategy_library.get_available_strategies(regime_enum)
            except:
                strategies = strategy_library.get_available_strategies()
        else:
            strategies = strategy_library.get_available_strategies()
        
        # 获取当前策略详细信息
        current_strategy_info = None
        current_strategy = strategy_library.current_strategy_id
        if current_strategy in strategies:
            strategy_config = strategies[current_strategy]
            current_strategy_info = {
                'id': current_strategy,
                'name': strategy_config.get('name'),
                'description': strategy_config.get('description'),
                'type': strategy_config.get('strategy_type'),
                'best_regimes': strategy_config.get('best_regimes'),
                'parameters': strategy_config.get('parameters')
            }
        
        return jsonify({
            'success': True,
            'current_strategy': strategy_library.current_strategy_id,
            'current_strategy_info': current_strategy_info,
            'strategies': strategies,
            'comparison': strategy_library.get_strategy_comparison()
        })
    except Exception as e:
        logger.error(f"获取策略库失败: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500


@app.route('/api/optimization/strategy_select', methods=['POST'])
@require_auth
def select_strategy():
    """手动选择策略"""
    if not strategy_library:
        return jsonify({'error': '策略库系统未初始化'}), 500
    
    try:
        data = request.json or {}
        strategy_id = data.get('strategy_id')
        
        if not strategy_id:
            return jsonify({'error': 'strategy_id 是必需的'}), 400
        
        success = strategy_library.set_current_strategy(strategy_id)
        
        if success:
            return jsonify({
                'success': True,
                'selected_strategy': strategy_id
            })
        else:
            return jsonify({'error': f'策略 {strategy_id} 不存在'}), 404
    except Exception as e:
        logger.error(f"选择策略失败: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500


@app.route('/api/optimization/market_regime', methods=['GET'])
def get_market_regime():
    """获取当前市场状态"""
    if not market_regime_classifier:
        return jsonify({
            'regime': 'sideways',
            'confidence': 0.5,
            'trend_strength': 0.5,
            'volatility': 0.5,
            'indicators': {},
            'summary': '默认状态 - 数据不足',
            'message': '市场状态识别系统未初始化，使用默认值'
        })
    
    try:
        market_data = fetch_latest_market_data()
        if not market_data:
            return jsonify({'error': '无法获取市场数据'}), 500
        
        analysis = market_regime_classifier.classify(market_data)
        recommended_strategy = market_regime_classifier.get_recommended_strategy(analysis.regime)
        hints = market_regime_classifier.get_trading_hints(analysis.regime, analysis.indicators)
        
        # 获取当前策略信息
        current_strategy = None
        current_strategy_name = None
        strategy_switched = False
        old_strategy = None
        if strategy_library:
            current_strategy = strategy_library.current_strategy_id
            
            # 🔥 核心逻辑：市场状态识别有优先级，自动切换策略！
            # 使用策略库的 select_optimal_strategy 自动选择适合当前市场状态的策略
            try:
                optimal_strategy = strategy_library.select_optimal_strategy(
                    market_regime=analysis.regime,
                    regime_confidence=analysis.confidence
                )
                
                # 检查是否需要切换策略
                if optimal_strategy != current_strategy:
                    old_strategy = current_strategy
                    strategy_library.set_current_strategy(optimal_strategy)
                    strategy_switched = True
                    logger.info(f"🔄 自动策略切换: {old_strategy} -> {optimal_strategy} (市场状态: {analysis.regime.value})")
                    current_strategy = optimal_strategy
            except Exception as e:
                logger.error(f"❌ 策略选择失败: {e}")
            
            strategies = strategy_library.get_available_strategies()
            if current_strategy in strategies:
                current_strategy_name = strategies[current_strategy].get('name', None)
        
        return jsonify({
            'success': True,
            'regime': analysis.regime.value,
            'regime_name': market_regime_classifier.regime_names.get(analysis.regime, analysis.regime.value),
            'confidence': analysis.confidence,
            'trend_strength': analysis.trend_strength,
            'volatility': analysis.volatility,
            'indicators': analysis.indicators,
            'recommended_strategy': recommended_strategy,
            'current_strategy': current_strategy,
            'current_strategy_name': current_strategy_name,
            'strategy_switched': strategy_switched,
            'old_strategy': old_strategy,
            'trading_hints': hints,
            'summary': analysis.summary
        })
    except Exception as e:
        logger.error(f"市场状态识别失败: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500


@app.route('/api/optimization/position_calculator', methods=['POST'])
@require_auth
def calculate_position():
    """计算最优仓位"""
    if not position_sizer:
        return jsonify({'error': '动态仓位管理系统未初始化'}), 500
    
    try:
        data = request.json or {}
        confidence = data.get('confidence', 0.5)
        entry_price = data.get('entry_price')
        stop_loss = data.get('stop_loss')
        account_balance = data.get('account_balance', 10000)
        market_regime = data.get('market_regime')
        signal_strength = data.get('signal_strength', confidence)
        
        if not entry_price or not stop_loss:
            return jsonify({'error': 'entry_price 和 stop_loss 是必需的'}), 400
        
        market_data = fetch_latest_market_data()
        
        result = position_sizer.calculate_position_size(
            confidence=confidence,
            market_data=market_data,
            entry_price=entry_price,
            stop_loss=stop_loss,
            account_balance=account_balance,
            market_regime=market_regime,
            signal_strength=signal_strength
        )
        
        return jsonify({
            'success': True,
            'lot_size': result.lot_size,
            'risk_amount': result.risk_amount,
            'risk_percentage': result.risk_percentage,
            'final_confidence': result.final_confidence,
            'adjustment_factors': result.adjustment_factors,
            'reason': result.reason
        })
    except Exception as e:
        logger.error(f"仓位计算失败: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500


@app.route('/api/optimization/entry_point', methods=['POST'])
@require_auth
def find_entry_point():
    """查找最优入场点"""
    if not entry_optimizer:
        return jsonify({'error': '入场点优化系统未初始化'}), 500
    
    try:
        data = request.json or {}
        signal_type = data.get('signal_type', 'buy')
        current_price = data.get('current_price')
        trend_direction = data.get('trend_direction')
        
        if not current_price:
            market_data = fetch_latest_market_data()
            if not market_data:
                return jsonify({'error': '无法获取市场数据'}), 500
            current_price = market_data.get('close', [None])[-1]
        
        if not current_price:
            return jsonify({'error': '无法确定当前价格'}), 400
        
        market_data = fetch_latest_market_data()
        
        entry_analysis = entry_optimizer.find_optimal_entry(
            signal_type=signal_type,
            market_data=market_data,
            current_price=current_price,
            trend_direction=trend_direction
        )
        
        return jsonify({
            'success': True,
            'optimal_price': entry_analysis.price,
            'zone': entry_analysis.zone.value,
            'score': entry_analysis.score,
            'entry_type': entry_analysis.entry_type,
            'reasons': entry_analysis.reasons,
            'confluence_factors': entry_analysis.confluence_factors
        })
    except Exception as e:
        logger.error(f"入场点分析失败: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500


@app.route('/api/optimization/summary', methods=['GET'])
def get_optimization_summary():
    """获取优化模块综合摘要"""
    try:
        summary = {
            'strategy_library': {
                'available': strategy_library is not None,
                'current_strategy': strategy_library.current_strategy_id if strategy_library else None
            },
            'market_regime': {
                'available': market_regime_classifier is not None
            },
            'position_sizer': {
                'available': position_sizer is not None
            },
            'entry_optimizer': {
                'available': entry_optimizer is not None
            },
            'version': '3.0.0',
            'message': '白龙马AI交易系统 - 优化模块已集成'
        }
        
        return jsonify({
            'success': True,
            'summary': summary
        })
    except Exception as e:
        logger.error(f"获取优化摘要失败: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500


def fetch_latest_market_data():
    """获取最新市场数据"""
    if not mt5_connector:
        logger.info("🔌 MT5未连接，使用 Demo 模式数据")
        return generate_full_demo_market_data()
    
    try:
        symbol = config_cache.get('mt5', {}).get('symbol', 'XAUUSD.s')  # 🎯 默认使用带.s后缀的品种名
        
        # 🚀 增强：重试机制，最多3次
        max_retries = 3
        data = None
        
        for attempt in range(max_retries):
            # 获取多周期数据 - 使用正确的 MT5 时间框架常量
            import MetaTrader5 as mt5
            data = {
                '4H': mt5_connector.get_historical_data(symbol, mt5.TIMEFRAME_H4, 100),
                '1H': mt5_connector.get_historical_data(symbol, mt5.TIMEFRAME_H1, 100),
                '5M': mt5_connector.get_historical_data(symbol, mt5.TIMEFRAME_M5, 200)  # 🚀 增加到200根确保足够
            }
            
            # 检查是否有至少一个周期的数据
            has_data = any(df is not None and len(df) > 0 for df in data.values())
            
            if has_data:
                if attempt > 0:
                    logger.info(f"✅ 第{attempt+1}次尝试成功获取数据")
                break
            else:
                if attempt < max_retries - 1:
                    logger.warning(f"⚠️ 第{attempt+1}次尝试未获取到数据，2秒后重试...")
                    import time
                    time.sleep(2)
                else:
                    logger.error(f"❌ 经过{max_retries}次尝试仍未获取到数据，切换到 Demo 模式")
                    return generate_full_demo_market_data()
        
        # 🔍 调试: 记录各周期数据量
        for tf, df in data.items():
            if df is not None:
                logger.info(f"📊 {tf} 数据量: {len(df)} 根K线")
            else:
                logger.warning(f"⚠️ {tf} 数据为 None")
        
        # 为 TechnicalAgent 计算技术指标
        try:
            import pandas as pd
            import numpy as np
            
            for timeframe in ['4H', '1H', '5M']:
                df = data.get(timeframe)
                if df is not None and len(df) > 0:
                    # 计算 EMA
                    df['ema20'] = df['close'].ewm(span=20, adjust=False).mean()
                    df['ema50'] = df['close'].ewm(span=50, adjust=False).mean()
                    
                    # 计算 MACD
                    exp1 = df['close'].ewm(span=12, adjust=False).mean()
                    exp2 = df['close'].ewm(span=26, adjust=False).mean()
                    df['macd'] = exp1 - exp2
                    df['macd_signal'] = df['macd'].ewm(span=9, adjust=False).mean()
                    df['macd_hist'] = df['macd'] - df['macd_signal']
                    
                    # 计算 RSI (14 周期)
                    delta = df['close'].diff()
                    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
                    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
                    rs = gain / loss
                    df['rsi'] = 100 - (100 / (1 + rs))
                    
                    # 🎯 V2.0: 计算 ATR（平均真实波幅）用于动态止损
                    high_low = df['high'] - df['low']
                    high_close = np.abs(df['high'] - df['close'].shift())
                    low_close = np.abs(df['low'] - df['close'].shift())
                    true_range = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
                    df['atr'] = true_range.rolling(window=14).mean()
                    
                    # 计算 ADX（趋势强度指标）
                    plus_dm = df['high'].diff()
                    minus_dm = df['low'].diff()
                    plus_dm[plus_dm < 0] = 0
                    minus_dm[minus_dm > 0] = 0
                    tr1 = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
                    atr_smooth = tr1.rolling(window=14).mean()
                    plus_di = 100 * (plus_dm.rolling(window=14).mean() / atr_smooth)
                    minus_di = 100 * (minus_dm.rolling(window=14).mean() / atr_smooth)
                    dx = 100 * np.abs(plus_di - minus_di) / (plus_di + minus_di)
                    df['adx'] = dx.rolling(window=14).mean()
                    
                    # 🎯 V2.0: 计算支撑阻力位（仅 5M）
                    if timeframe == '5M':
                        support_levels, resistance_levels = calculate_support_resistance(df)
                        
                        # 🎯 V3.0: 将支撑阻力位添加到 DataFrame columns（供智能挂单系统使用）
                        # 创建一个Series，最后一行为支撑/阻力位列表
                        df['support'] = pd.Series([None] * len(df))
                        df['resistance'] = pd.Series([None] * len(df))
                        
                        # 在最后一行存储支撑阻力位列表
                        if support_levels:
                            df.iloc[-1, df.columns.get_loc('support')] = support_levels
                        if resistance_levels:
                            df.iloc[-1, df.columns.get_loc('resistance')] = resistance_levels
                        
                        # 同时保留在 data 字典中（向后兼容）
                        data['support_levels'] = support_levels
                        data['resistance_levels'] = resistance_levels
                        
                        logger.debug(f"✅ {timeframe} 支撑阻力位: {len(support_levels)}个支撑, {len(resistance_levels)}个阻力")
                        logger.debug(f"   支撑位: {[f'{s:.2f}' for s in support_levels]}")
                        logger.debug(f"   阻力位: {[f'{r:.2f}' for r in resistance_levels]}")
                    
                    logger.debug(f"✅ {timeframe} 技术指标计算完成")
        except Exception as e:
            logger.warning(f"⚠️ 技术指标计算失败：{e}")
        
        # 添加新闻标题（简化版，可以后续扩展）
        data['headlines'] = [
            "Gold market update",
            "Dollar index weakens",
            "Fed policy outlook"
        ]
        
        # 为 FundamentalAgent 添加经济数据（简化版）
        data['economic_data'] = {
            'news_sentiment': 0.0,  # 中性
            'economic_calendar': [],
            'central_bank_policy': 'neutral'
        }
        
        try:
            import MetaTrader5 as mt5
            tick = mt5.symbol_info_tick(symbol)
            if tick is not None:
                data['current_bid'] = tick.bid
                data['current_ask'] = tick.ask
                data['current_spread'] = tick.ask - tick.bid
                data['price_source'] = 'mt5_real'
                logger.info(f"✅ 添加实时报价: bid={tick.bid}, ask={tick.ask}, spread={data['current_spread']:.2f}")
            else:
                if '4H' in data and data['4H'] is not None and len(data['4H']) > 0:
                    last_close = data['4H']['close'].iloc[-1]
                    data['current_bid'] = last_close - 0.1
                    data['current_ask'] = last_close + 0.1
                    data['current_spread'] = 0.2
                    data['price_source'] = 'mt5_historical'
                    logger.info(f"✅ 从历史数据获取最新价格: {last_close}")
        except Exception as e:
            logger.warning(f"⚠️ 获取实时报价失败: {e}")
        
        logger.debug(f"获取到 {symbol} 市场数据")
        return data
        
    except Exception as e:
        logger.error(f"获取市场数据失败: {e}，切换到 Demo 模式")
        return generate_full_demo_market_data()


def auto_analysis_loop():
    """自动分析循环（使用全局可配置周期）"""
    global analysis_interval_minutes, last_analysis_time, next_analysis_time
    
    # 检查窗口：在周期块开始的 X 分钟内执行
    check_window_minutes = 1
    
    logger.info(f"⏰ 自动分析循环启动，间隔: {analysis_interval_minutes}分钟, 检查窗口: {check_window_minutes}分钟")
    
    # 计算下次分析时间
    now = datetime.now()
    current_minutes = now.hour * 60 + now.minute
    next_block = (current_minutes // analysis_interval_minutes + 1) * analysis_interval_minutes
    next_analysis_time = now.replace(hour=next_block // 60, minute=next_block % 60, second=0, microsecond=0)
    
    last_analysis_block = -1
    
    while system_running:
        try:
            now = datetime.now()
            current_minutes = now.hour * 60 + now.minute
            
            # 读取全局间隔（可能被运行时修改）
            current_interval = analysis_interval_minutes
            current_block = current_minutes // current_interval
            
            # 首次运行 或 块号变化且在检查窗口内
            if last_analysis_block == -1 or (current_block != last_analysis_block and now.minute % current_interval < check_window_minutes):
                if last_analysis_block == -1:
                    logger.info(f"⏰ 服务启动，首次执行多智能体分析...")
                else:
                    logger.info(f"⏰ 自动分析触发 (间隔: {current_interval}分钟)...")
                
                if multi_agent_system and system_running:
                    market_data = fetch_latest_market_data()
                    
                    if market_data:
                        # 添加账户信息
                        account_info_obj = mt5_connector.get_account_info() if mt5_connector else None
                        if account_info_obj:
                            market_data['account_info'] = account_info_obj
                        
                        decision = multi_agent_system.run_analysis_cycle(market_data)
                        
                        if decision and decision.decision != SignalType.HOLD:
                            logger.info(f"🚨 交易信号: {decision.decision.name} (conf={decision.confidence:.2f})")
                            
                            # CNN信号融合（省略保持相同逻辑）
                            cnn_signal_info = None
                            if cnn_integrator:
                                try:
                                    import pandas as pd
                                    if 'candles' in market_data and len(market_data['candles']) > 0:
                                        candles_df = pd.DataFrame(market_data['candles'])
                                        if 'time' in candles_df.columns:
                                            candles_df.set_index('time', inplace=True)
                                        main_signal_name = decision.decision.name
                                        cnn_result = cnn_integrator.generate_trading_signal(candles_df, main_signal=main_signal_name)
                                        cnn_signal_info = cnn_result
                                        
                                        if cnn_result['action'] == 'HOLD' and cnn_result.get('bias') in ['volatile', 'neutral']:
                                            decision.confidence *= 0.7
                                        elif cnn_result['action'] == decision.decision.name:
                                            decision.confidence = min(decision.confidence * 1.15, 0.95)
                                        elif cnn_result['action'] != 'HOLD':
                                            decision.confidence *= 0.5
                                            if decision.confidence < 0.5:
                                                logger.warning("⚠️ CNN冲突，置信度过低，取消交易")
                                                last_analysis_block = current_block
                                                last_analysis_time = now
                                                next_analysis_time = _calc_next_analysis_time(now, current_interval)
                                                continue
                                except Exception as cnn_error:
                                    logger.error(f"⚠️ CNN融合失败: {cnn_error}")
                            
                            # 自动执行订单
                            if auto_trading_enabled:
                                execution_result = execute_auto_trade(decision)
                                if execution_result and execution_result.get('executed'):
                                    logger.info(f"✅ 自动下单成功: Ticket {execution_result.get('ticket')}")
                                else:
                                    reason = execution_result.get('reason', '未知') if execution_result else '执行失败'
                                    logger.warning(f"⚠️ 自动下单未执行: {reason}")
                            else:
                                logger.info("ℹ️ 自动交易已禁用，仅记录信号")
                        else:
                            logger.debug("ℹ️ 无明确交易信号")
                
                # 更新时间记录
                last_analysis_block = current_block
                last_analysis_time = now
                next_analysis_time = _calc_next_analysis_time(now, current_interval)
                logger.info(f"✅ 分析完成，下次执行: {next_analysis_time.strftime('%H:%M')} (间隔{current_interval}分钟)")
            
            time.sleep(60)  # 每分钟检查一次
            
        except Exception as e:
            logger.error(f"自动分析循环失败：{e}")
            import traceback
            traceback.print_exc()
            time.sleep(300)


def _calc_next_analysis_time(now, interval_minutes):
    """计算下次分析时间（正确处理跨天）"""
    current_minutes = now.hour * 60 + now.minute
    next_block = ((current_minutes // interval_minutes) + 1) * interval_minutes
    next_hour = next_block // 60
    next_min = next_block % 60
    
    # 跨天处理：如果小时 >= 24，说明到了第二天
    if next_hour >= 24:
        next_hour -= 24
        # 使用 timedelta 正确计算明天的日期
        from datetime import timedelta
        return (now + timedelta(days=1)).replace(hour=next_hour, minute=next_min, second=0, microsecond=0)
    
    return now.replace(hour=next_hour, minute=next_min, second=0, microsecond=0)


# ============================================
# 自动分析设置 API
# ============================================

@app.route('/api/config/analysis-settings', methods=['GET', 'POST'])
def analysis_settings():
    """获取/修改自动分析设置"""
    global analysis_interval_minutes, auto_trading_enabled
    
    if request.method == 'GET':
        return jsonify({
            'interval_minutes': analysis_interval_minutes,
            'auto_trading_enabled': auto_trading_enabled,
            'last_analysis_time': last_analysis_time.isoformat() if last_analysis_time else None,
            'next_analysis_time': next_analysis_time.isoformat() if next_analysis_time else None,
        })
    
    # POST - 修改设置
    data = request.get_json() or {}
    
    if 'interval_minutes' in data:
        new_interval = int(data['interval_minutes'])
        if new_interval < 1:
            return jsonify({'error': '间隔不能小于1分钟'}), 400
        if new_interval > 1440:
            return jsonify({'error': '间隔不能大于1440分钟(24小时)'}), 400
        analysis_interval_minutes = new_interval
        logger.info(f"⏰ 自动分析间隔已修改: {new_interval}分钟")
    
    if 'auto_trading_enabled' in data:
        auto_trading_enabled = bool(data['auto_trading_enabled'])
        logger.info(f"🚀 自动交易已{'启用' if auto_trading_enabled else '禁用'}")
    
    return jsonify({
        'success': True,
        'interval_minutes': analysis_interval_minutes,
        'auto_trading_enabled': auto_trading_enabled
    })


# ============================================
# 市场数据 API
# ============================================

@app.route('/api/market/price', methods=['GET'])
def get_market_price():
    """获取实时价格"""
    
    symbol = request.args.get('symbol', 'XAUUSD')
    
    if not mt5_connector or not system_running:
        logger.warning("⚠️ MT5未连接或系统未运行")
        return jsonify({'error': 'MT5 not connected'}, 503)
    
    try:
        symbol_to_use = symbol
        
        if mt5_connector.symbol and '.' in mt5_connector.symbol:
            symbol_to_use = mt5_connector.symbol
            logger.debug(f"🔍 使用连接器中的品种名: {symbol_to_use}")
        
        prices = mt5_connector.get_current_prices([symbol_to_use])
        
        if prices and symbol_to_use in prices:
            data = prices[symbol_to_use]
            return jsonify({
                'symbol': symbol,
                'bid': data['bid'],
                'ask': data['ask'],
                'last': data['last'],
                'spread': data['spread'],
                'time': data['time'].isoformat() if isinstance(data['time'], datetime) else data['time'],
                'price_source': 'mt5_real'
            })
        
        logger.warning(f"⚠️ MT5中未找到品种: {symbol_to_use}，尝试查找正确的品种名")
        
        import MetaTrader5 as mt5
        symbols = mt5.symbols_get()
        gold_symbols = [s.name for s in symbols if 'XAU' in s.name or 'GOLD' in s.name.upper()]
        logger.debug(f"🔍 MT5中可用的黄金品种: {gold_symbols}")
        
        if gold_symbols:
            for gold_sym in gold_symbols:
                prices = mt5_connector.get_current_prices([gold_sym])
                if prices and gold_sym in prices:
                    data = prices[gold_sym]
                    logger.info(f"✅ 使用替代品种 {gold_sym} 获取价格")
                    return jsonify({
                        'symbol': symbol,
                        'bid': data['bid'],
                        'ask': data['ask'],
                        'last': data['last'],
                        'spread': data['spread'],
                        'time': data['time'].isoformat() if isinstance(data['time'], datetime) else data['time'],
                        'price_source': 'mt5_real',
                        'actual_symbol': gold_sym
                    })
    
    except Exception as e:
        logger.warning(f"⚠️ 无法获取真实价格: {e}，尝试从历史数据获取最新价格")
        
        try:
            import MetaTrader5 as mt5
            symbol_to_use = mt5_connector.symbol if mt5_connector.symbol else 'XAUUSD.s'
            rates = mt5.copy_rates_from_pos(symbol_to_use, mt5.TIMEFRAME_H4, 0, 1)
            if rates is not None and len(rates) > 0:
                last_close = rates[-1]['close']
                logger.info(f"✅ 从历史数据获取最新价格: {last_close}")
                return jsonify({
                    'symbol': symbol,
                    'bid': last_close - 0.1,
                    'ask': last_close + 0.1,
                    'last': last_close,
                    'spread': 0.2,
                    'time': datetime.now().isoformat(),
                    'price_source': 'mt5_historical'
                })
        except Exception as e2:
            logger.error(f"❌ 从历史数据获取价格也失败: {e2}")
    
    logger.error("❌ 无法获取真实价格，返回错误")
    return jsonify({'error': '无法获取真实价格，请检查MT5连接', 'price_source': 'none'}, 503)


@app.route('/api/market/history', methods=['GET'])
def get_market_history():
    """获取历史 K 线数据"""
    
    symbol = request.args.get('symbol', 'XAUUSD')
    timeframe = request.args.get('timeframe', 'H4')
    bars = int(request.args.get('bars', 100))
    
    try:
        # Try real MT5 data first
        if mt5_connector and system_running:
            # 🎯 自动检测品种后缀（如果还未检测）
            if mt5_connector.symbol and '.' not in mt5_connector.symbol:
                detected = mt5_connector.auto_detect_symbol_suffix(mt5_connector.symbol)
                if detected != mt5_connector.symbol:
                    logger.info(f"✅ 品种名称已更新: {mt5_connector.symbol} → {detected}")
                    mt5_connector.symbol = detected
            
            # 🎯 使用连接器中的品种名称（已包含后缀）
            symbol_to_use = mt5_connector.symbol if mt5_connector.symbol else symbol
            logger.debug(f"🔍 请求品种: {symbol}, 使用品种: {symbol_to_use}")
            
            # 转换时间周期字符串为 MT5 常量
            import MetaTrader5 as mt5
            timeframe_map = {
                'M1': mt5.TIMEFRAME_M1,
                'M5': mt5.TIMEFRAME_M5,
                'M15': mt5.TIMEFRAME_M15,
                'M30': mt5.TIMEFRAME_M30,
                'H1': mt5.TIMEFRAME_H1,
                'H4': mt5.TIMEFRAME_H4,
                'D1': mt5.TIMEFRAME_D1
            }
            
            tf = timeframe_map.get(timeframe, mt5.TIMEFRAME_H4)
            
            df = mt5_connector.get_historical_data(symbol_to_use, tf, bars)
            
            if df is not None and len(df) > 0:
                # 转换为字典列表
                data = []
                for index, row in df.iterrows():
                    data.append({
                        'time': index.timestamp(),
                        'open': row['open'],
                        'high': row['high'],
                        'low': row['low'],
                        'close': row['close'],
                        'volume': row['volume']
                    })
                
                return jsonify(data)
    except Exception as e:
        logger.warning(f"⚠️ 无法获取真实市场数据: {e}，使用模拟数据")
    
    # 🎯 Fallback to simulated data if real data fails
    logger.info("📊 使用模拟市场数据")
    import pandas as pd
    import numpy as np
    
    np.random.seed(42)
    
    # Base price around 4570
    base_price = 4570.00
    
    # Generate random walk
    prices = [base_price]
    for i in range(bars):
        # Random volatility around 15 points per bar
        change = np.random.normal(0, 15)
        new_price = max(prices[-1] + change, base_price * 0.9)
        prices.append(new_price)
    
    close_prices = np.array(prices[1:])
    open_prices = close_prices[:-1]
    close_prices = close_prices[1:]
    
    high_prices = np.maximum(open_prices, close_prices) + np.abs(np.random.normal(0, 10, len(close_prices)))
    low_prices = np.minimum(open_prices, close_prices) - np.abs(np.random.normal(0, 10, len(close_prices)))
    volumes = np.random.randint(1000, 5000, len(close_prices))
    
    # Generate timestamps
    now = datetime.now()
    timestamps = []
    
    if timeframe == 'H1':
        delta = pd.Timedelta(hours=1)
    elif timeframe == 'H4':
        delta = pd.Timedelta(hours=4)
    elif timeframe == 'D1':
        delta = pd.Timedelta(days=1)
    elif timeframe == 'M5':
        delta = pd.Timedelta(minutes=5)
    elif timeframe == 'M15':
        delta = pd.Timedelta(minutes=15)
    elif timeframe == 'M30':
        delta = pd.Timedelta(minutes=30)
    else:
        delta = pd.Timedelta(hours=4)
    
    for i in range(len(close_prices)):
        timestamps.append((now - delta * (len(close_prices) - 1 - i)).timestamp())
    
    # Build data
    data = []
    for i in range(len(close_prices)):
        data.append({
            'time': timestamps[i],
            'open': open_prices[i],
            'high': high_prices[i],
            'low': low_prices[i],
            'close': close_prices[i],
            'volume': int(volumes[i])
        })
    
    return jsonify(data)


# ============================================
# 自动交易 API
# ============================================

@app.route('/api/trading/auto', methods=['GET'])
def get_auto_trading_status():
    """获取自动交易状态"""
    return jsonify({
        'enabled': auto_trading_enabled,
        'trade_count': len(trade_log),
        'recent_trades': trade_log[-10:] if trade_log else []
    })


@app.route('/api/trading/auto', methods=['POST'])
@require_auth
def set_auto_trading_status():
    """设置自动交易开关"""
    global auto_trading_enabled
    
    data = request.json or {}
    enabled = data.get('enabled', False)
    
    auto_trading_enabled = enabled
    
    status = "启用" if enabled else "禁用"
    logger.info(f"🔄 自动交易已{status}")
    
    return jsonify({
        'success': True,
        'enabled': auto_trading_enabled,
        'message': f'自动交易已{status}'
    })


@app.route('/api/trading/log', methods=['GET'])
def get_trade_log():
    """获取交易日志"""
    limit = int(request.args.get('limit', 50))
    return jsonify({
        'total': len(trade_log),
        'trades': trade_log[-limit:]
    })


def calculate_smart_entry(market_data, direction, tick, point, order_type_config='market'):
    """
    计算智能入场点
    
    Args:
        market_data: 市场数据（包含支撑阻力位）
        direction: 'BUY' or 'SELL'
        tick: 当前价格 tick
        point: 点值
        order_type_config: 订单类型 ('market' or 'limit')
    
    Returns:
        entry_price: 入场价格
        confidence: 置信度 (0-1)
        entry_type: 入场类型描述
    """
    current_price = tick.ask if direction == 'BUY' else tick.bid
    
    # 🎯 市价单：直接返回当前价格，不计算支撑阻力
    if order_type_config == 'market':
        return current_price, 0.7, "市价入场"
    
    # 🎯 限价单：基于支撑阻力位智能计算
    if direction == 'BUY':
        # 🎯 V2.0: 从 market_data 字典直接获取支撑阻力位
        support_levels = market_data.get('support_levels', []) if market_data else []
        
        # 🎯 V2.0: 添加调试日志
        logger.debug(f"🔍 calculate_smart_entry 接收到支撑位: {len(support_levels) if isinstance(support_levels, list) else 'N/A'}个")
        if isinstance(support_levels, list) and len(support_levels) > 0:
            logger.debug(f"   支撑位列表: {[f'{s:.2f}' for s in support_levels]}")
            logger.debug(f"   当前价格: {current_price:.2f}")
        
        # 确保 support_levels 是列表
        import pandas as pd
        if not isinstance(support_levels, (list, tuple)):
            if support_levels is not None and not pd.isna(support_levels):
                support_levels = [support_levels]
            else:
                support_levels = []
        
        if support_levels and len(support_levels) > 0:
            # 找到低于当前价格的最近支撑位
            valid_supports = [s for s in support_levels if s < current_price]
            if valid_supports:
                nearest_support = max(valid_supports)
                # 在支撑位上方 10-20 点挂单
                entry_price = nearest_support + 15 * point
                confidence = 0.85
                entry_type = f"支撑位挂单 (支撑:{nearest_support:.2f})"
                logger.info(f"🎯 智能入场: BUY 挂在支撑位上方 15点 @ {entry_price:.2f}")
                return entry_price, confidence, entry_type
        
        # 没有支撑位，使用小幅回调
        entry_price = current_price - 20 * point
        confidence = 0.6
        entry_type = "回调挂单 (-20点)"
        logger.info(f"🎯 智能入场: BUY 回调挂单 @ {entry_price:.2f}")
        return entry_price, confidence, entry_type
    
    else:  # SELL
        # 🎯 V2.0: 从 market_data 字典直接获取阻力位
        resistance_levels = market_data.get('resistance_levels', []) if market_data else []
        
        # 🎯 V2.0: 添加调试日志
        logger.debug(f"🔍 calculate_smart_entry 接收到阻力位: {len(resistance_levels) if isinstance(resistance_levels, list) else 'N/A'}个")
        if isinstance(resistance_levels, list) and len(resistance_levels) > 0:
            logger.debug(f"   阻力位列表: {[f'{r:.2f}' for r in resistance_levels]}")
            logger.debug(f"   当前价格: {current_price:.2f}")
        
        # 确保 resistance_levels 是列表
        import pandas as pd
        if not isinstance(resistance_levels, (list, tuple)):
            if resistance_levels is not None and not pd.isna(resistance_levels):
                resistance_levels = [resistance_levels]
            else:
                resistance_levels = []
        
        if resistance_levels and len(resistance_levels) > 0:
            # 找到高于当前价格的最近阻力位
            valid_resistances = [r for r in resistance_levels if r > current_price]
            if valid_resistances:
                nearest_resistance = min(valid_resistances)
                # 在阻力位下方 10-20 点挂单
                entry_price = nearest_resistance - 15 * point
                confidence = 0.85
                entry_type = f"阻力位挂单 (阻力:{nearest_resistance:.2f})"
                logger.info(f"🎯 智能入场: SELL 挂在阻力位下方 15点 @ {entry_price:.2f}")
                return entry_price, confidence, entry_type
        
        # 没有阻力位，使用小幅反弹
        entry_price = current_price + 20 * point
        confidence = 0.6
        entry_type = "反弹挂单 (+20点)"
        logger.info(f"🎯 智能入场: SELL 反弹挂单 @ {entry_price:.2f}")
        return entry_price, confidence, entry_type


def get_current_strategy_params():
    """
    🎯 获取当前策略的参数配置
    
    Returns:
        dict: 包含策略参数的字典，包含 stop_loss_points, take_profit_points, position_size 等
    """
    default_params = {
        'stop_loss_points': 600,
        'take_profit_points': 1200,
        'position_size': 0.05,
        'trailing_stop': True,
        'strategy_name': '默认策略'
    }
    
    try:
        # 首先尝试使用 src/core/strategy_library.py 中的策略库
        if strategy_library:
            current_strategy_id = strategy_library.current_strategy_id
            strategy_config = strategy_library.get_strategy(current_strategy_id)
            
            if strategy_config:
                params = strategy_config.parameters
                strategy_params = {
                    'stop_loss_points': params.get('stop_loss_points', 600),
                    'take_profit_points': params.get('take_profit_points', 1200),
                    'position_size': params.get('position_size', 0.05),
                    'trailing_stop': params.get('trailing_stop', True),
                    'strategy_name': strategy_config.name
                }
                logger.info(f"🎯 使用策略库策略: {strategy_params['strategy_name']}")
                logger.info(f"   策略参数: SL={strategy_params['stop_loss_points']}点, TP={strategy_params['take_profit_points']}点, 仓位={strategy_params['position_size']}手")
                return strategy_params
        
        # 如果策略库不可用，检查是否有 self_improving_agent
        if multi_agent_system and hasattr(multi_agent_system, 'self_improving_agent') and multi_agent_system.self_improving_agent:
            agent = multi_agent_system.self_improving_agent
            if hasattr(agent, 'strategy_library') and agent.strategy_library:
                # 尝试获取 agent 中的策略库
                if hasattr(agent, 'current_strategy_id') and agent.current_strategy_id in agent.strategy_library:
                    strategy_data = agent.strategy_library[agent.current_strategy_id]
                    params = strategy_data.get('params', {})
                    strategy_params = {
                        'stop_loss_points': params.get('stop_loss_points', 600),
                        'take_profit_points': params.get('take_profit_points', 1200),
                        'position_size': params.get('position_size', 0.05),
                        'trailing_stop': params.get('trailing_stop', True),
                        'strategy_name': strategy_data.get('name', 'SelfImproving策略')
                    }
                    logger.info(f"🎯 使用SelfImprovingAgent策略: {strategy_params['strategy_name']}")
                    logger.info(f"   策略参数: SL={strategy_params['stop_loss_points']}点, TP={strategy_params['take_profit_points']}点, 仓位={strategy_params['position_size']}手")
                    return strategy_params
    
    except Exception as e:
        logger.warning(f"⚠️ 获取策略参数失败: {e}, 使用默认参数")
    
    logger.info(f"⚪ 使用默认策略参数")
    return default_params


def apply_strategy_params_to_trade(strategy_params, base_entry_price, direction, point):
    """
    🎯 应用策略参数计算具体的止损止盈价格
    
    Args:
        strategy_params: 策略参数字典
        base_entry_price: 基础入场价格
        direction: 'BUY' or 'SELL'
        point: 品种点值
    
    Returns:
        tuple: (stop_loss_price, take_profit_price)
    """
    sl_points = strategy_params.get('stop_loss_points', 600)
    tp_points = strategy_params.get('take_profit_points', 1200)
    
    if direction == 'BUY':
        sl_price = base_entry_price - sl_points * point
        tp_price = base_entry_price + tp_points * point
    else:
        sl_price = base_entry_price + sl_points * point
        tp_price = base_entry_price - tp_points * point
    
    return sl_price, tp_price


def generate_demo_ohlcv(num_candles=200, base_price=2350.00, volatility=15.0):
    """
    🎯 Demo 模式模拟 OHLCV 数据生成器
    
    Args:
        num_candles: K 线数量
        base_price: 基准价格
        volatility: 波动幅度
    """
    import pandas as pd
    import numpy as np
    
    np.random.seed(42)
    prices = [base_price]
    
    for i in range(num_candles):
        change = np.random.normal(0, volatility / 10)
        new_price = max(prices[-1] + change, base_price * 0.9)
        prices.append(new_price)
    
    close_prices = np.array(prices[1:])
    
    open_prices = close_prices[:-1]
    close_prices = close_prices[1:]
    
    high_prices = np.maximum(open_prices, close_prices) + np.abs(np.random.normal(0, volatility/20, len(close_prices)))
    low_prices = np.minimum(open_prices, close_prices) - np.abs(np.random.normal(0, volatility/20, len(close_prices)))
    volumes = np.random.randint(1000, 5000, len(close_prices))
    
    df = pd.DataFrame({
        'open': open_prices,
        'high': high_prices,
        'low': low_prices,
        'close': close_prices,
        'volume': volumes
    })
    
    return df


def generate_full_demo_market_data():
    """
    生成完整的 Demo 市场数据（多周期）
    """
    import pandas as pd
    import numpy as np
    
    logger.info("🎯 生成 Demo 模式市场数据...")
    
    data = {}
    
    # 生成 5M 数据（200根）
    df_5m = generate_demo_ohlcv(200, 2350.00, 15.0)
    # 计算技术指标
    df_5m['ema20'] = df_5m['close'].ewm(span=20, adjust=False).mean()
    df_5m['ema50'] = df_5m['close'].ewm(span=50, adjust=False).mean()
    exp1 = df_5m['close'].ewm(span=12, adjust=False).mean()
    exp2 = df_5m['close'].ewm(span=26, adjust=False).mean()
    df_5m['macd'] = exp1 - exp2
    df_5m['macd_signal'] = df_5m['macd'].ewm(span=9, adjust=False).mean()
    df_5m['macd_hist'] = df_5m['macd'] - df_5m['macd_signal']
    delta = df_5m['close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss
    df_5m['rsi'] = 100 - (100 / (1 + rs))
    high_low = df_5m['high'] - df_5m['low']
    high_close = np.abs(df_5m['high'] - df_5m['close'].shift())
    low_close = np.abs(df_5m['low'] - df_5m['close'].shift())
    true_range = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    df_5m['atr'] = true_range.rolling(window=14).mean()
    plus_dm = df_5m['high'].diff()
    minus_dm = df_5m['low'].diff()
    plus_dm[plus_dm < 0] = 0
    minus_dm[minus_dm > 0] = 0
    tr1 = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    atr_smooth = tr1.rolling(window=14).mean()
    plus_di = 100 * (plus_dm.rolling(window=14).mean() / atr_smooth)
    minus_di = 100 * (minus_dm.rolling(window=14).mean() / atr_smooth)
    dx = 100 * np.abs(plus_di - minus_di) / (plus_di + minus_di)
    df_5m['adx'] = dx.rolling(window=14).mean()
    
    # 计算支撑阻力位
    support_levels, resistance_levels = calculate_support_resistance(df_5m)
    df_5m['support'] = pd.Series([None] * len(df_5m))
    df_5m['resistance'] = pd.Series([None] * len(df_5m))
    if support_levels:
        df_5m.iloc[-1, df_5m.columns.get_loc('support')] = support_levels
    if resistance_levels:
        df_5m.iloc[-1, df_5m.columns.get_loc('resistance')] = resistance_levels
    
    data['5M'] = df_5m
    data['support_levels'] = support_levels
    data['resistance_levels'] = resistance_levels
    logger.info(f"   5M: {len(df_5m)} 根K线，支撑位: {len(support_levels)}，阻力位: {len(resistance_levels)}")
    
    # 生成 1H 数据（100根）
    df_1h = generate_demo_ohlcv(100, 2350.00, 20.0)
    df_1h['ema20'] = df_1h['close'].ewm(span=20, adjust=False).mean()
    df_1h['ema50'] = df_1h['close'].ewm(span=50, adjust=False).mean()
    exp1 = df_1h['close'].ewm(span=12, adjust=False).mean()
    exp2 = df_1h['close'].ewm(span=26, adjust=False).mean()
    df_1h['macd'] = exp1 - exp2
    df_1h['macd_signal'] = df_1h['macd'].ewm(span=9, adjust=False).mean()
    df_1h['macd_hist'] = df_1h['macd'] - df_1h['macd_signal']
    delta = df_1h['close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss
    df_1h['rsi'] = 100 - (100 / (1 + rs))
    data['1H'] = df_1h
    logger.info(f"   1H: {len(df_1h)} 根K线")
    
    # 生成 4H 数据（100根）
    df_4h = generate_demo_ohlcv(100, 2350.00, 30.0)
    df_4h['ema20'] = df_4h['close'].ewm(span=20, adjust=False).mean()
    df_4h['ema50'] = df_4h['close'].ewm(span=50, adjust=False).mean()
    exp1 = df_4h['close'].ewm(span=12, adjust=False).mean()
    exp2 = df_4h['close'].ewm(span=26, adjust=False).mean()
    df_4h['macd'] = exp1 - exp2
    df_4h['macd_signal'] = df_4h['macd'].ewm(span=9, adjust=False).mean()
    df_4h['macd_hist'] = df_4h['macd'] - df_4h['macd_signal']
    delta = df_4h['close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss
    df_4h['rsi'] = 100 - (100 / (1 + rs))
    data['4H'] = df_4h
    logger.info(f"   4H: {len(df_4h)} 根K线")
    
    # 添加新闻和经济数据
    data['headlines'] = [
        "Gold market update",
        "Dollar index weakens",
        "Fed policy outlook"
    ]
    data['economic_data'] = {
        'news_sentiment': 0.0,
        'economic_calendar': [],
        'central_bank_policy': 'neutral'
    }
    
    logger.info("✅ Demo 数据生成完成!")
    return data


def calculate_support_resistance(df, window=20):

    """
    🎯 V2.0: 计算支撑位和阻力位
    
    Args:
        df: DataFrame with OHLCV data
        window: 回溯窗口（柱数）
    
    Returns:
        support_levels: 支撑位列表
        resistance_levels: 阻力位列表
    """
    try:
        import numpy as np
        
        # 获取最近的 K 线数据
        recent_data = df.tail(window)
        
        # 方法 1: 局部极值法
        highs = recent_data['high'].values
        lows = recent_data['low'].values
        
        # 找出局部高点（阻力位）
        resistance_levels = []
        for i in range(1, len(highs) - 1):
            if highs[i] > highs[i-1] and highs[i] > highs[i+1]:
                resistance_levels.append(highs[i])
        
        # 找出局部低点（支撑位）
        support_levels = []
        for i in range(1, len(lows) - 1):
            if lows[i] < lows[i-1] and lows[i] < lows[i+1]:
                support_levels.append(lows[i])
        
        # 方法 2: 添加近期最高/最低点
        if len(recent_data) > 0:
            max_high = recent_data['high'].max()
            min_low = recent_data['low'].min()
            
            if max_high not in resistance_levels:
                resistance_levels.append(max_high)
            if min_low not in support_levels:
                support_levels.append(min_low)
        
        # 去重并排序
        support_levels = sorted(list(set(support_levels)))
        resistance_levels = sorted(list(set(resistance_levels)))
        
        # 限制数量（最多 5 个）
        support_levels = support_levels[-5:] if len(support_levels) > 5 else support_levels
        resistance_levels = resistance_levels[:5] if len(resistance_levels) > 5 else resistance_levels
        
        return support_levels, resistance_levels
        
    except Exception as e:
        logger.warning(f"⚠️ 支撑阻力位计算失败: {e}")
        return [], []


def execute_auto_trade(decision):
    """
    执行自动交易
    
    Args:
        decision: MultiAgentDecision 对象
    
    Returns:
        dict: 订单执行结果，包含入场价格等信息
    """
    global trade_log
    
    logger.info(f"\n{'='*60}")
    logger.info(f"🚀 execute_auto_trade 被调用")
    logger.info(f"   auto_trading_enabled: {auto_trading_enabled}")
    logger.info(f"   order_executor: {'存在' if order_executor else 'None'}")
    logger.info(f"   decision: {decision.decision.name if decision else 'None'}")
    logger.info(f"{'='*60}\n")
    
    if not auto_trading_enabled:
        logger.warning("⚠️ 自动交易未启用，跳过执行")
        return None
    
    if not order_executor:
        logger.error("❌ 订单执行器未初始化")
        return None
    
    # 🔧 修复: 如果决策是 HOLD，不执行交易
    if decision.decision.name == 'HOLD':
        logger.info("⚪ 决策为 HOLD，不执行交易")
        return {
            'executed': False,
            'reason': '决策为 HOLD，保持观望',
            'decision': decision.decision.name,
            'confidence': decision.confidence,
            'position_size': 0.0
        }
    
    try:
        symbol = config_cache.get('mt5', {}).get('symbol', 'XAUUSD.s')  # 🎯 默认使用带.s后缀的品种名
        
        # 🎯 获取配置的最大持仓数和最大持仓手数（从 risk_config.yaml 读取）
        max_positions = int(config_cache.get('risk', {}).get('max_positions', 1))
        max_position_volume = float(config_cache.get('risk', {}).get('max_position_volume', 0))
        logger.info(f"📊 持仓限制配置: max_positions={max_positions}, max_position_volume={max_position_volume}手")
        
        # 🔧 修复 1: 检查是否已有同方向持仓（防止重复下单）
        import MetaTrader5 as mt5_module
        existing_positions = mt5_module.positions_get(symbol=symbol)
        
        # 统计当前同方向持仓数量和总手数
        same_direction_position_count = 0
        same_direction_total_volume = 0.0
        if existing_positions:
            for pos in existing_positions:
                # 0 = BUY, 1 = SELL
                if (decision.decision.name == 'BUY' and pos.type == 0) or \
                   (decision.decision.name == 'SELL' and pos.type == 1):
                    same_direction_position_count += 1
                    same_direction_total_volume += pos.volume
        
        logger.info(f"📊 当前{decision.decision.name}方向: {same_direction_position_count}个持仓, 总计{same_direction_total_volume:.2f}手")
        
        # 🎯 优先级1: 检查是否超过最大持仓手数限制（最高优先级）
        if max_position_volume > 0 and same_direction_total_volume >= max_position_volume:
            logger.warning(f"⚠️ 同方向持仓手数已达上限 ({same_direction_total_volume:.2f}/{max_position_volume}手)")
            logger.info(f"   当前{decision.decision.name}总手数: {same_direction_total_volume:.2f}手")
            logger.info(f"   配置的最大持仓手数: {max_position_volume}手")
            logger.info(f"   ⚡ 此限制优先级高于订单数量限制")
            return {
                'executed': False,
                'reason': f'同方向持仓手数已达上限 ({same_direction_total_volume:.2f}/{max_position_volume}手)',
                'current_volume': same_direction_total_volume,
                'max_allowed_volume': max_position_volume,
                'limit_type': 'volume'
            }
        
        # 🎯 优先级2: 检查是否超过最大持仓数量限制（次要优先级）
        if same_direction_position_count >= max_positions:
            logger.warning(f"⚠️ 同方向持仓数量已达上限 ({same_direction_position_count}/{max_positions})")
            logger.info(f"   当前{decision.decision.name}持仓数: {same_direction_position_count}")
            logger.info(f"   配置的最大持仓数: {max_positions}")
            return {
                'executed': False,
                'reason': f'同方向持仓数量已达上限 ({same_direction_position_count}/{max_positions})',
                'current_count': same_direction_position_count,
                'max_allowed': max_positions,
                'limit_type': 'count'
            }
        
        # 如果已有同方向持仓但未达上限，记录日志
        if same_direction_position_count > 0:
            logger.info(f"✅ 持仓检查通过: {same_direction_position_count}/{max_positions}个订单, {same_direction_total_volume:.2f}/{max_position_volume}手")
        
        # 🎯 新增: 检查是否已有同方向挂单（防止重复挂单）
        existing_orders = mt5_module.orders_get(symbol=symbol)
        
        # 统计当前同方向挂单数量
        same_direction_order_count = 0
        if existing_orders:
            for order in existing_orders:
                # 6 = BUY_LIMIT, 7 = SELL_LIMIT
                if (decision.decision.name == 'BUY' and order.type == 6) or \
                   (decision.decision.name == 'SELL' and order.type == 7):
                    same_direction_order_count += 1
        
        # 检查是否超过最大挂单限制（与持仓共用 max_positions 配置）
        if same_direction_order_count >= max_positions:
            logger.warning(f"⚠️ 同方向挂单已达上限 ({same_direction_order_count}/{max_positions})")
            logger.info(f"   当前{decision.decision.name}挂单数: {same_direction_order_count}")
            logger.info(f"   配置的最大挂单数: {max_positions}")
            return {
                'executed': False,
                'reason': f'同方向挂单已达上限 ({same_direction_order_count}/{max_positions})',
                'current_count': same_direction_order_count,
                'max_allowed': max_positions
            }
        
        # 如果已有同方向挂单但未达上限，记录日志
        if same_direction_order_count > 0:
            logger.info(f"📊 当前已有 {same_direction_order_count}/{max_positions} 个{decision.decision.name}挂单")
        
        position_size = decision.position_size
        entry_price = None
        sl_price = None
        tp_price = None
        ticket = None
        
        # 🎯 关键修复：确保配置已加载
        if not config_cache:
            logger.warning("⚠️ config_cache 为空，重新加载配置")
            load_config()
        
        # 🎯 V4.0: 获取策略参数配置
        strategy_params = get_current_strategy_params()
        
        # 获取订单类型配置
        order_type_config = config_cache.get('strategy', {}).get('order_type', 'market')
        
        # 🎯 新增: 详细记录订单类型配置
        logger.info(f"🔧 订单类型配置检查:")
        logger.info(f"   config_cache是否为空: {config_cache == {}}")
        logger.info(f"   config_cache中的strategy: {config_cache.get('strategy', {})}")
        logger.info(f"   order_type配置值: '{order_type_config}'")
        logger.info(f"   将使用: {'限价单' if order_type_config == 'limit' else '市价单'} 模式")
        limit_offset_points = int(config_cache.get('strategy', {}).get('limit_offset', 5))
        
        logger.info(f"📋 订单类型: {order_type_config}, 挂单偏移: {limit_offset_points}点")
        
        # 🎯 调试: 检查智能挂单系统状态
        logger.info(f"🔍 智能挂单系统状态:")
        logger.info(f"   smart_pending_system: {'已初始化' if smart_pending_system else '未初始化'}")
        
        # 🔧 修复: 先选择交易品种，再获取价格
        import MetaTrader5 as mt5_module
        if not mt5_module.symbol_select(symbol, True):
            logger.error(f"❌ 无法选择交易品种: {symbol}")
            return None
        
        # 获取当前价格
        tick = mt5_module.symbol_info_tick(symbol)
        if not tick:
            logger.error(f"❌ 无法获取市场价格 - symbol: {symbol}")
            logger.error(f"   MT5连接状态: {mt5_module.terminal_info()}")
            logger.error(f"   Symbol信息: {mt5_module.symbol_info(symbol)}")
            return None
        
        point = mt5_module.symbol_info(symbol).point
        
        # 🎯 使用智能入场点计算
        market_data = decision.market_data if hasattr(decision, 'market_data') else None
        direction = decision.decision.name  # 'BUY' or 'SELL'
        
        smart_entry_price, entry_confidence, entry_type = calculate_smart_entry(
            market_data=market_data,
            direction=direction,
            tick=tick,
            point=point,
            order_type_config=order_type_config
        )
        
        logger.info(f"🎯 入场策略: {entry_type}, 置信度: {entry_confidence:.0%}")
        
        # 调试：检查 RiskAgent 是否存在及其参数
        if multi_agent_system and hasattr(multi_agent_system, 'risk_agent') and multi_agent_system.risk_agent:
            risk_agent = multi_agent_system.risk_agent
            logger.info(f"🔍 RiskAgent 存在 - min_stop_loss_points={risk_agent.min_stop_loss_points}, "
                       f"risk_reward_ratio={risk_agent.risk_reward_ratio}")
        else:
            logger.warning("⚠️ RiskAgent 不存在或未初始化")
        
        # 获取 ATR 值用于动态止损
        atr_value = None
        try:
            # 🎯 V2.0: 从 market_data 的 5M 数据中获取 ATR
            if market_data and '5M' in market_data:
                df_5m = market_data['5M']
                if hasattr(df_5m, 'columns') and 'atr' in df_5m.columns:
                    # DataFrame 中有 atr 列
                    atr_series = df_5m['atr'].dropna()
                    if len(atr_series) > 0:
                        atr_value = float(atr_series.iloc[-1])
                        logger.debug(f"📊 从 5M 数据获取 ATR: {atr_value:.4f}")
                elif isinstance(df_5m, dict) and 'atr' in df_5m:
                    # 如果是字典格式
                    atr_value = float(df_5m['atr'])
                    logger.debug(f"📊 从字典获取 ATR: {atr_value:.4f}")
        except Exception as e:
            logger.warning(f"⚠️ 获取 ATR 失败: {e}")
        
        # 使用 RiskAgent 计算动态止损止盈
        sl_tp_config = None
        if multi_agent_system and hasattr(multi_agent_system, 'risk_agent') and multi_agent_system.risk_agent:
            risk_agent = multi_agent_system.risk_agent
            direction = decision.decision.name  # 'BUY' or 'SELL'
            
            # 对于市价单，使用当前价格
            price_for_calculation = tick.ask if direction == 'BUY' else tick.bid
            
            # 🎯 获取账户信息和连续亏损状态
            account_balance = None
            consecutive_losses = 0
            try:
                account_info = mt5.account_info()
                if account_info:
                    account_balance = account_info.balance
                    
                # 🎯 V2.0: 从 risk_controller 获取真实的连续亏损次数
                if risk_controller and hasattr(risk_controller, 'state'):
                    consecutive_losses = risk_controller.state.get('consecutive_losses', 0)
                    if consecutive_losses > 0:
                        logger.info(f"🔍 当前连续亏损次数: {consecutive_losses}次")
                        
            except Exception as e:
                logger.warning(f"⚠️ 获取账户信息失败: {e}")
            
            sl_tp_config = risk_agent.calculate_dynamic_stop_loss(
                current_price=price_for_calculation,
                direction=direction,
                atr_value=atr_value,
                point=point,
                account_balance=account_balance,
                consecutive_losses=consecutive_losses
            )
            
            logger.info(f"📊 动态风控: SL={sl_tp_config['sl_points']}点, TP={sl_tp_config['tp_points']}点")
            if sl_tp_config.get('position_size'):
                logger.info(f"💰 建议仓位: {sl_tp_config['position_size']}手 (风险: ${sl_tp_config.get('risk_amount', 0):.2f})")
        
        # 根据决策类型执行订单
        if decision.decision.name == 'BUY':
            # 使用智能计算的入场价格
            entry_price = smart_entry_price
            
            # 🎯 使用 RiskAgent 计算的建议仓位（如果有）
            if sl_tp_config and sl_tp_config.get('position_size'):
                suggested_size = sl_tp_config['position_size']
                
                # 🔧 修复 2: 验证仓位是否在合理范围内
                min_lot = 0.01  # MT5 XAUUSD 最小手数
                max_lot = 10.0  # 最大手数
                
                if suggested_size < min_lot:
                    logger.warning(f"⚠️ 建议仓位 {suggested_size:.3f} 小于最小值 {min_lot}，调整为 {min_lot}")
                    position_size = min_lot
                elif suggested_size > max_lot:
                    logger.warning(f"⚠️ 建议仓位 {suggested_size:.3f} 超过最大值 {max_lot}，调整为 {max_lot}")
                    position_size = max_lot
                else:
                    position_size = round(suggested_size, 2)  # 保留两位小数
                
                logger.info(f"✅ 使用动态仓位: {position_size}手 (原始建议: {suggested_size:.3f})")
            else:
                # Fallback: 使用决策中的仓位
                position_size = decision.position_size
                logger.warning(f"⚠️ RiskAgent 未提供仓位建议，使用决策仓位: {position_size}手")
            
            # 🎯 V2.0: 如果 DecisionFusion 计算的仓位更小，使用更保守的值
            if hasattr(decision, 'position_size') and decision.position_size > 0:
                fusion_position = decision.position_size
                if fusion_position < position_size:
                    logger.info(f"🎯 V2.0: 使用更保守的 Fusion 仓位: {fusion_position:.2f}手 (原 RiskAgent: {position_size:.2f}手)")
                    position_size = fusion_position
            
            # 🎯 V4.0: 使用策略参数计算仓位
            strategy_position_size = strategy_params.get('position_size', 0.05)
            # 如果策略仓位比当前计算的仓位保守，使用策略仓位
            if strategy_position_size < position_size:
                logger.info(f"🎯 使用策略仓位: {strategy_position_size}手 (比动态仓位 {position_size}手更保守)")
                position_size = strategy_position_size
            
            # 🔧 记录最终下单参数
            logger.info(f"📋 最终下单参数:")
            logger.info(f"   品种: {symbol}")
            logger.info(f"   方向: {decision.decision.name}")
            logger.info(f"   仓位: {position_size}手")
            logger.info(f"   入场: {entry_price}")
            logger.info(f"   策略: {strategy_params.get('strategy_name', '默认策略')}")
            
            # 🎯 V4.0: 优先使用策略参数计算止损和止盈
            strategy_sl_points = strategy_params.get('stop_loss_points', 600)
            strategy_tp_points = strategy_params.get('take_profit_points', 1200)
            
            # 如果有 RiskAgent 的动态配置，与策略参数比较使用更保守的值
            if sl_tp_config:
                # 获取配置的参数
                risk_agent = multi_agent_system.risk_agent
                max_sl_points = risk_agent.max_stop_loss_points  # 1000点
                
                # 🔧 比较策略参数和动态参数，取更保守的值（更大的止损）
                dynamic_sl_points = sl_tp_config['sl_points']
                # 取更大的止损点（更保守）
                actual_sl_points = max(dynamic_sl_points, strategy_sl_points)
                
                if actual_sl_points > max_sl_points:
                    logger.warning(f"⚠️ 止损点数 {actual_sl_points} 超过最大值 {max_sl_points}，调整为 {max_sl_points}")
                    actual_sl_points = max_sl_points
                
                # 使用策略的止盈点数，或者动态计算的止盈点数
                # 计算止盈点数：优先使用策略参数
                actual_tp_points = strategy_tp_points
                
                logger.info(f"🎯 策略融合: 策略SL={strategy_sl_points}, 动态SL={dynamic_sl_points}, 最终SL={actual_sl_points}")
                logger.info(f"   策略TP={strategy_tp_points}, 最终TP={actual_tp_points}")
                
                # 基于入场价格计算止损止盈价格
                sl_price = entry_price - actual_sl_points * point
                tp_price = entry_price + actual_tp_points * point
                sl_points = actual_sl_points
                tp_points = actual_tp_points
            else:
                # Fallback: 优先使用策略参数，否则使用 RiskAgent 的配置或系统默认值
                sl_points = strategy_sl_points
                tp_points = strategy_tp_points
                
                logger.info(f"🎯 使用策略默认参数: SL={sl_points}点, TP={tp_points}点")
                
                sl_price = entry_price - sl_points * point
                tp_price = entry_price + tp_points * point
            
            logger.info(f"🟢 买入订单: {position_size}手 @ {entry_price:.2f}")
            logger.info(f"   入场策略: {entry_type}")
            logger.info(f"   止损: {sl_price:.2f} (距离{sl_points}点) | 止盈: {tp_price:.2f} (距离{tp_points}点)")
            
            # 根据配置选择订单类型
            if order_type_config == 'limit':
                # 🎯 V3.0: 使用智能挂单系统生成专业挂单
                logger.info(f"🎯 [BUY] 启用智能挂单系统...")
                
                # 检查是否有支撑阻力位数据
                support_levels = []
                resistance_levels = []
                atr_value_for_pending = None
                
                # 🎯 关键修复：从 market_data 字典获取完整的支撑阻力位列表
                if market_data:
                    # 优先从 market_data 字典获取完整列表
                    support_levels = market_data.get('support_levels', [])
                    resistance_levels = market_data.get('resistance_levels', [])
                    
                    logger.info(f"📊 从market_data获取支撑阻力位:")
                    logger.info(f"   support_levels: {len(support_levels)}个 - {[f'{s:.2f}' for s in support_levels] if support_levels else '空'}")
                    logger.info(f"   resistance_levels: {len(resistance_levels)}个 - {[f'{r:.2f}' for r in resistance_levels] if resistance_levels else '空'}")
                
                # 获取ATR值
                if market_data and '5M' in market_data:
                    df_5m = market_data['5M']
                    if hasattr(df_5m, 'columns') and 'atr' in df_5m.columns:
                        atr_series = df_5m['atr'].dropna()
                        if len(atr_series) > 0:
                            atr_value_for_pending = float(atr_series.iloc[-1])
                            logger.info(f"📊 ATR值: {atr_value_for_pending:.4f}")
                
                # 如果智能挂单系统可用且有支撑阻力位数据
                if smart_pending_system and (support_levels or resistance_levels) and atr_value_for_pending:
                    logger.info(f"🧠 使用智能挂单系统分析支撑阻力位")
                    logger.info(f"   支撑位: {support_levels}")
                    logger.info(f"   阻力位: {resistance_levels}")
                    logger.info(f"   ATR: {atr_value_for_pending:.4f}")
                    
                    try:
                        # 分析支撑阻力位强度
                        analyzed_support, analyzed_resistance = smart_pending_system.analyze_support_resistance(
                            support_levels=support_levels,
                            resistance_levels=resistance_levels,
                            current_price=tick.ask,
                            atr=atr_value_for_pending,
                            point=point
                        )
                        
                        # 生成智能挂单列表
                        pending_orders = smart_pending_system.generate_pending_orders(
                            symbol=symbol,
                            direction='BUY',
                            current_price=tick.ask,
                            analyzed_levels=analyzed_support,  # BUY使用支撑位
                            atr=atr_value_for_pending,
                            point=point,
                            base_volume=position_size,
                            market_data=market_data
                        )
                        
                        if pending_orders:
                            # 取优先级最高的挂单执行
                            best_order = pending_orders[0]
                            logger.info(f"✅ 智能挂单生成成功:")
                            logger.info(f"   挂单价格: {best_order.entry_price:.2f}")
                            logger.info(f"   止损: {best_order.sl_price:.2f}")
                            logger.info(f"   止盈: {best_order.tp_price:.2f}")
                            logger.info(f"   仓位: {best_order.volume}手")
                            logger.info(f"   优先级: {best_order.priority.value}")
                            logger.info(f"   理由: {best_order.reasoning}")
                            
                            # 使用智能挂单的价格和参数
                            entry_price = best_order.entry_price
                            sl_price = best_order.sl_price
                            tp_price = best_order.tp_price
                            position_size = best_order.volume
                            
                            # 执行挂单
                            result = order_executor.send_pending_order(
                                symbol=symbol,
                                order_type=OrderType.BUY_LIMIT,
                                volume=position_size,
                                price=entry_price,
                                sl=sl_price,
                                tp=tp_price,
                                comment=f"AI_Smart_{datetime.now().strftime('%H%M%S')}"
                            )
                        else:
                            logger.warning("⚠️ 智能挂单未生成任何订单，回退到简单限价单模式")
                            # 回退到原来的简单限价单逻辑
                            entry_price = smart_entry_price
                            result = order_executor.send_pending_order(
                                symbol=symbol,
                                order_type=OrderType.BUY_LIMIT,
                                volume=position_size,
                                price=entry_price,
                                sl=sl_price,
                                tp=tp_price,
                                comment=f"AI_Bot_Limit_{datetime.now().strftime('%H%M%S')}"
                            )
                    except Exception as e:
                        logger.error(f"❌ 智能挂单系统执行失败: {e}", exc_info=True)
                        logger.info("🔄 回退到简单限价单模式")
                        # 回退到原来的简单限价单逻辑
                        entry_price = smart_entry_price
                        result = order_executor.send_pending_order(
                            symbol=symbol,
                            order_type=OrderType.BUY_LIMIT,
                            volume=position_size,
                            price=entry_price,
                            sl=sl_price,
                            tp=tp_price,
                            comment=f"AI_Bot_Limit_{datetime.now().strftime('%H%M%S')}"
                        )
                else:
                    # 没有智能挂单系统或数据不足，使用简单限价单
                    logger.info(f"📊 使用简单限价单模式 - 挂单价格: {entry_price:.2f}")
                    logger.info(f"   (原因: smart_pending_system={smart_pending_system is not None}, "
                               f"support_levels={len(support_levels)}, resistance_levels={len(resistance_levels)}, "
                               f"atr={atr_value_for_pending})")
                    result = order_executor.send_pending_order(
                        symbol=symbol,
                        order_type=OrderType.BUY_LIMIT,
                        volume=position_size,
                        price=entry_price,
                        sl=sl_price,
                        tp=tp_price,
                        comment=f"AI_Bot_Limit_{datetime.now().strftime('%H%M%S')}"
                    )
                
                if result and result.get('success'):
                    ticket = result.get('order_id')
                    logger.info(f"✅ 限价买单挂单成功: Ticket {ticket}")
                    
                    # 🎯 新增: 记录交易日志（限价单）
                    trade_entry = {
                        'time': datetime.now().isoformat(),
                        'action': 'BUY_LIMIT',
                        'symbol': symbol,
                        'volume': position_size,
                        'price': entry_price,
                        'sl': sl_price,
                        'tp': tp_price,
                        'ticket': ticket,
                        'confidence': decision.confidence,
                        'reasoning': decision.reasoning[:100],
                        'order_type': 'limit'
                    }
                    
                    # 🆕 添加 CNN 信号信息
                    if cnn_signal_info:
                        trade_entry['cnn_pattern'] = cnn_signal_info.get('cnn_pattern', 'N/A')
                        trade_entry['cnn_confidence'] = cnn_signal_info.get('cnn_confidence', 0.0)
                        trade_entry['cnn_action'] = cnn_signal_info.get('action', 'N/A')
                    
                    trade_log.append(trade_entry)
                    
                    # 🎯 第一阶段修复: 递增交易次数
                    if risk_controller:
                        risk_controller.increment_trade_count()
                        logger.info(f"📊 交易次数 +1 = {risk_controller.state['trade_count']}/{risk_controller.max_daily_trades}")
                else:
                    logger.error(f"❌ 限价买单挂单失败: {result}")
                    return {
                        'executed': False,
                        'reason': '限价单挂单失败',
                        'suggestion': '请检查MT5连接状态和账户资金',
                        'entry_price': entry_price,
                        'sl': sl_price,
                        'tp': tp_price,
                        'volume': position_size
                    }
            else:
                # 市价单：立即执行
                logger.info(f"⚡ 使用市价单模式 - 立即执行 @ {entry_price:.2f}")
                result = order_executor.send_market_order(
                    symbol=symbol,
                    order_type=OrderType.BUY,
                    volume=position_size,
                    sl=sl_price,
                    tp=tp_price,
                    comment=f"AI_Bot_{datetime.now().strftime('%H%M%S')}"
                )
                
                if result and result.get('success'):
                    ticket = result.get('order_id')
                    
                    # 🎯 新增: 记录交易日志（市价单）
                    trade_entry = {
                        'time': datetime.now().isoformat(),
                        'action': 'BUY',
                        'symbol': symbol,
                        'volume': position_size,
                        'price': entry_price,
                        'sl': sl_price,
                        'tp': tp_price,
                        'ticket': ticket,
                        'confidence': decision.confidence,
                        'reasoning': decision.reasoning[:100]
                    }
                    
                    # 🆕 添加 CNN 信号信息
                    if cnn_signal_info:
                        trade_entry['cnn_pattern'] = cnn_signal_info.get('cnn_pattern', 'N/A')
                        trade_entry['cnn_confidence'] = cnn_signal_info.get('cnn_confidence', 0.0)
                        trade_entry['cnn_action'] = cnn_signal_info.get('action', 'N/A')
                    
                    trade_log.append(trade_entry)
                    logger.info(f"✅ 买入订单执行成功: Ticket {ticket}")
                    
                    # ✅ 记录到 Self-Improving Agent
                    if multi_agent_system and multi_agent_system.self_improving_agent:
                        try:
                            multi_agent_system.self_improving_agent.record_trade({
                                'symbol': symbol,
                                'direction': 1,  # BUY
                                'entry_price': entry_price,
                                'volume': position_size,
                                'stop_loss': sl_price,
                                'take_profit': tp_price,
                                'market_conditions': {
                                    'confidence': decision.confidence,
                                    'ai_prediction': ai_prediction
                                },
                                'agent_signals': {k: v.to_dict() if hasattr(v, 'to_dict') else v for k, v in decision.agent_signals.items()} if hasattr(decision, 'agent_signals') else {}
                            })
                            logger.info("✅ 交易已记录到 SelfImprovingAgent")
                            
                            # 🎯 更新各Agent权重
                            if multi_agent_system.fusion_engine:
                                agent_accuracies = multi_agent_system.self_improving_agent.calculate_agent_accuracies()
                                if agent_accuracies:
                                    multi_agent_system.fusion_engine.ds_fusion.update_weights(agent_accuracies)
                                    logger.info(f"✅ 已更新Agent权重: {agent_accuracies}")
                        except Exception as e:
                            logger.warning(f"⚠️ 记录交易到 SelfImprovingAgent 失败: {e}")
                    
                    # 🎯 第一阶段修复: 递增交易次数
                    if risk_controller:
                        risk_controller.increment_trade_count()
                        logger.info(f"📊 交易次数 +1 = {risk_controller.state['trade_count']}/{risk_controller.max_daily_trades}")
                    
                    # 添加到分批止盈跟踪
                    try:
                        tp_manager = get_partial_tp_manager()
                        if tp_manager:
                            tp_manager.add_position(
                                ticket=ticket,
                                symbol=symbol,
                                volume=position_size,
                                entry_price=entry_price,
                                direction='BUY',
                                sl=sl_price,
                                tp=tp_price
                            )
                    except Exception as e:
                        logger.warning(f"⚠️ 添加持仓跟踪失败: {e}")
                else:
                    logger.error(f"❌ 买入订单执行失败: {result}")
                    error_reason = result.get('error') or '市价单执行失败'
                    suggestion = '请检查MT5连接状态和账户资金'
                    if 'AutoTrading disabled' in error_reason:
                        suggestion = '请在MT5客户端中启用自动交易功能（按Ctrl+T或点击自动交易按钮）'
                    elif 'insufficient funds' in error_reason:
                        suggestion = '账户资金不足，请检查可用保证金'
                    elif 'invalid price' in error_reason:
                        suggestion = '价格无效，可能是市场已关闭或价格超出范围'
                    return {
                        'executed': False,
                        'reason': error_reason,
                        'suggestion': suggestion,
                        'entry_price': entry_price,
                        'sl': sl_price,
                        'tp': tp_price,
                        'volume': position_size
                    }
        
        elif decision.decision.name == 'SELL':
            # 使用智能计算的入场价格
            entry_price = smart_entry_price
            
            # 🎯 使用 RiskAgent 计算的建议仓位（如果有）
            if sl_tp_config and sl_tp_config.get('position_size'):
                suggested_size = sl_tp_config['position_size']
                
                # 🔧 修复 2: 验证仓位是否在合理范围内
                min_lot = 0.01
                max_lot = 10.0
                
                if suggested_size < min_lot:
                    logger.warning(f"⚠️ 建议仓位 {suggested_size:.3f} 小于最小值 {min_lot}，调整为 {min_lot}")
                    position_size = min_lot
                elif suggested_size > max_lot:
                    logger.warning(f"⚠️ 建议仓位 {suggested_size:.3f} 超过最大值 {max_lot}，调整为 {max_lot}")
                    position_size = max_lot
                else:
                    position_size = round(suggested_size, 2)
                
                logger.info(f"✅ 使用动态仓位: {position_size}手 (原始建议: {suggested_size:.3f})")
            else:
                position_size = decision.position_size
                logger.warning(f"⚠️ RiskAgent 未提供仓位建议，使用决策仓位: {position_size}手")
            
            # 🎯 V4.0: 使用策略参数计算仓位
            strategy_position_size = strategy_params.get('position_size', 0.05)
            # 如果策略仓位比当前计算的仓位保守，使用策略仓位
            if strategy_position_size < position_size:
                logger.info(f"🎯 使用策略仓位: {strategy_position_size}手 (比动态仓位 {position_size}手更保守)")
                position_size = strategy_position_size
            
            # 🔧 记录最终下单参数
            logger.info(f"📋 最终下单参数:")
            logger.info(f"   品种: {symbol}")
            logger.info(f"   方向: {decision.decision.name}")
            logger.info(f"   仓位: {position_size}手")
            logger.info(f"   入场: {entry_price}")
            logger.info(f"   策略: {strategy_params.get('strategy_name', '默认策略')}")
            
            # 🎯 V4.0: 优先使用策略参数计算止损和止盈
            strategy_sl_points = strategy_params.get('stop_loss_points', 600)
            strategy_tp_points = strategy_params.get('take_profit_points', 1200)
            
            # 如果有 RiskAgent 的动态配置，与策略参数比较使用更保守的值
            if sl_tp_config:
                # 获取配置的参数
                risk_agent = multi_agent_system.risk_agent
                max_sl_points = risk_agent.max_stop_loss_points  # 1000点
                
                # 🔧 比较策略参数和动态参数，取更保守的值（更大的止损）
                dynamic_sl_points = sl_tp_config['sl_points']
                # 取更大的止损点（更保守）
                actual_sl_points = max(dynamic_sl_points, strategy_sl_points)
                
                if actual_sl_points > max_sl_points:
                    logger.warning(f"⚠️ 止损点数 {actual_sl_points} 超过最大值 {max_sl_points}，调整为 {max_sl_points}")
                    actual_sl_points = max_sl_points
                
                # 使用策略的止盈点数，或者动态计算的止盈点数
                # 计算止盈点数：优先使用策略参数
                actual_tp_points = strategy_tp_points
                
                logger.info(f"🎯 策略融合: 策略SL={strategy_sl_points}, 动态SL={dynamic_sl_points}, 最终SL={actual_sl_points}")
                logger.info(f"   策略TP={strategy_tp_points}, 最终TP={actual_tp_points}")
                
                # 基于入场价格计算止损止盈价格
                sl_price = entry_price + actual_sl_points * point
                tp_price = entry_price - actual_tp_points * point
                sl_points = actual_sl_points
                tp_points = actual_tp_points
            else:
                # Fallback: 优先使用策略参数，否则使用 RiskAgent 的配置或系统默认值
                sl_points = strategy_sl_points
                tp_points = strategy_tp_points
                
                logger.info(f"🎯 使用策略默认参数: SL={sl_points}点, TP={tp_points}点")
                
                sl_price = entry_price + sl_points * point
                tp_price = entry_price - tp_points * point
            
            logger.info(f"🔴 卖出订单: {position_size}手 @ {entry_price:.2f}")
            logger.info(f"   入场策略: {entry_type}")
            logger.info(f"   止损: {sl_price:.2f} (距离{sl_points}点) | 止盈: {tp_price:.2f} (距离{tp_points}点)")
            
            # 根据配置选择订单类型
            if order_type_config == 'limit':
                # 🎯 V3.0: 使用智能挂单系统生成专业挂单
                logger.info(f"🎯 [SELL] 启用智能挂单系统...")
                
                # 检查是否有支撑阻力位数据
                support_levels = []
                resistance_levels = []
                atr_value_for_pending = None
                
                # 🎯 关键修复：从 market_data 字典获取完整的支撑阻力位列表
                if market_data:
                    # 优先从 market_data 字典获取完整列表
                    support_levels = market_data.get('support_levels', [])
                    resistance_levels = market_data.get('resistance_levels', [])
                    
                    logger.info(f"📊 从market_data获取支撑阻力位:")
                    logger.info(f"   support_levels: {len(support_levels)}个 - {[f'{s:.2f}' for s in support_levels] if support_levels else '空'}")
                    logger.info(f"   resistance_levels: {len(resistance_levels)}个 - {[f'{r:.2f}' for r in resistance_levels] if resistance_levels else '空'}")
                
                # 获取ATR值
                if market_data and '5M' in market_data:
                    df_5m = market_data['5M']
                    if hasattr(df_5m, 'columns') and 'atr' in df_5m.columns:
                        atr_series = df_5m['atr'].dropna()
                        if len(atr_series) > 0:
                            atr_value_for_pending = float(atr_series.iloc[-1])
                            logger.info(f"📊 ATR值: {atr_value_for_pending:.4f}")
                
                # 如果智能挂单系统可用且有支撑阻力位数据
                if smart_pending_system and (support_levels or resistance_levels) and atr_value_for_pending:
                    logger.info(f"🧠 使用智能挂单系统分析支撑阻力位")
                    logger.info(f"   支撑位: {support_levels}")
                    logger.info(f"   阻力位: {resistance_levels}")
                    logger.info(f"   ATR: {atr_value_for_pending:.4f}")
                    
                    try:
                        # 分析支撑阻力位强度
                        analyzed_support, analyzed_resistance = smart_pending_system.analyze_support_resistance(
                            support_levels=support_levels,
                            resistance_levels=resistance_levels,
                            current_price=tick.bid,
                            atr=atr_value_for_pending,
                            point=point
                        )
                        
                        # 生成智能挂单列表
                        pending_orders = smart_pending_system.generate_pending_orders(
                            symbol=symbol,
                            direction='SELL',
                            current_price=tick.bid,
                            analyzed_levels=analyzed_resistance,  # SELL使用阻力位
                            atr=atr_value_for_pending,
                            point=point,
                            base_volume=position_size,
                            market_data=market_data
                        )
                        
                        if pending_orders:
                            # 取优先级最高的挂单执行
                            best_order = pending_orders[0]
                            logger.info(f"✅ 智能挂单生成成功:")
                            logger.info(f"   挂单价格: {best_order.entry_price:.2f}")
                            logger.info(f"   止损: {best_order.sl_price:.2f}")
                            logger.info(f"   止盈: {best_order.tp_price:.2f}")
                            logger.info(f"   仓位: {best_order.volume}手")
                            logger.info(f"   优先级: {best_order.priority.value}")
                            logger.info(f"   理由: {best_order.reasoning}")
                            
                            # 使用智能挂单的价格和参数
                            entry_price = best_order.entry_price
                            sl_price = best_order.sl_price
                            tp_price = best_order.tp_price
                            position_size = best_order.volume
                            
                            # 执行挂单
                            result = order_executor.send_pending_order(
                                symbol=symbol,
                                order_type=OrderType.SELL_LIMIT,
                                volume=position_size,
                                price=entry_price,
                                sl=sl_price,
                                tp=tp_price,
                                comment=f"AI_Smart_{datetime.now().strftime('%H%M%S')}"
                            )
                        else:
                            logger.warning("⚠️ 智能挂单未生成任何订单，回退到简单限价单模式")
                            # 回退到原来的简单限价单逻辑
                            entry_price = smart_entry_price
                            result = order_executor.send_pending_order(
                                symbol=symbol,
                                order_type=OrderType.SELL_LIMIT,
                                volume=position_size,
                                price=entry_price,
                                sl=sl_price,
                                tp=tp_price,
                                comment=f"AI_Bot_Limit_{datetime.now().strftime('%H%M%S')}"
                            )
                    except Exception as e:
                        logger.error(f"❌ 智能挂单系统执行失败: {e}", exc_info=True)
                        logger.info("🔄 回退到简单限价单模式")
                        # 回退到原来的简单限价单逻辑
                        entry_price = smart_entry_price
                        result = order_executor.send_pending_order(
                            symbol=symbol,
                            order_type=OrderType.SELL_LIMIT,
                            volume=position_size,
                            price=entry_price,
                            sl=sl_price,
                            tp=tp_price,
                            comment=f"AI_Bot_Limit_{datetime.now().strftime('%H%M%S')}"
                        )
                else:
                    # 没有智能挂单系统或数据不足，使用简单限价单
                    logger.info(f"📊 使用简单限价单模式 - 挂单价格: {entry_price:.2f}")
                    logger.info(f"   (原因: smart_pending_system={smart_pending_system is not None}, "
                               f"support_levels={len(support_levels)}, resistance_levels={len(resistance_levels)}, "
                               f"atr={atr_value_for_pending})")
                    result = order_executor.send_pending_order(
                        symbol=symbol,
                        order_type=OrderType.SELL_LIMIT,
                        volume=position_size,
                        price=entry_price,
                        sl=sl_price,
                        tp=tp_price,
                        comment=f"AI_Bot_Limit_{datetime.now().strftime('%H%M%S')}"
                    )
                
                if result and result.get('success'):
                    ticket = result.get('order_id')
                    logger.info(f"✅ 限价卖单挂单成功: Ticket {ticket}")
                    
                    # 🎯 新增: 记录交易日志（限价单）
                    trade_entry = {
                        'time': datetime.now().isoformat(),
                        'action': 'SELL_LIMIT',
                        'symbol': symbol,
                        'volume': position_size,
                        'price': entry_price,
                        'sl': sl_price,
                        'tp': tp_price,
                        'ticket': ticket,
                        'confidence': decision.confidence,
                        'reasoning': decision.reasoning[:100],
                        'order_type': 'limit'
                    }
                    
                    # 🆕 添加 CNN 信号信息
                    if cnn_signal_info:
                        trade_entry['cnn_pattern'] = cnn_signal_info.get('cnn_pattern', 'N/A')
                        trade_entry['cnn_confidence'] = cnn_signal_info.get('cnn_confidence', 0.0)
                        trade_entry['cnn_action'] = cnn_signal_info.get('action', 'N/A')
                    
                    trade_log.append(trade_entry)
                    
                    # 🎯 第一阶段修复: 递增交易次数
                    if risk_controller:
                        risk_controller.increment_trade_count()
                        logger.info(f"📊 交易次数 +1 = {risk_controller.state['trade_count']}/{risk_controller.max_daily_trades}")
                else:
                    logger.error(f"❌ 限价卖单挂单失败: {result}")
                    return {
                        'executed': False,
                        'reason': '限价单挂单失败',
                        'suggestion': '请检查MT5连接状态和账户资金',
                        'entry_price': entry_price,
                        'sl': sl_price,
                        'tp': tp_price,
                        'volume': position_size
                    }
            else:
                # 市价单：立即执行
                logger.info(f"⚡ 使用市价单模式 - 立即执行 @ {entry_price:.2f}")
                result = order_executor.send_market_order(
                    symbol=symbol,
                    order_type=OrderType.SELL,
                    volume=position_size,
                    sl=sl_price,
                    tp=tp_price,
                    comment=f"AI_Bot_{datetime.now().strftime('%H%M%S')}"
                )
                
                if result and result.get('success'):
                    ticket = result.get('order_id')
                    logger.info(f"✅ 市价卖单执行成功: Ticket {ticket}")
                    
                    # 🎯 新增: 记录交易日志
                    trade_entry = {
                        'time': datetime.now().isoformat(),
                        'action': 'SELL',
                        'symbol': symbol,
                        'volume': position_size,
                        'price': entry_price,
                        'sl': sl_price,
                        'tp': tp_price,
                        'ticket': ticket,
                        'confidence': decision.confidence,
                        'reasoning': decision.reasoning[:100]
                    }
                    
                    # 🆕 添加 CNN 信号信息
                    if cnn_signal_info:
                        trade_entry['cnn_pattern'] = cnn_signal_info.get('cnn_pattern', 'N/A')
                        trade_entry['cnn_confidence'] = cnn_signal_info.get('cnn_confidence', 0.0)
                        trade_entry['cnn_action'] = cnn_signal_info.get('action', 'N/A')
                    
                    trade_log.append(trade_entry)
                    
                    # ✅ 记录到 Self-Improving Agent
                    if multi_agent_system and multi_agent_system.self_improving_agent:
                        try:
                            multi_agent_system.self_improving_agent.record_trade({
                                'symbol': symbol,
                                'direction': -1,  # SELL
                                'entry_price': entry_price,
                                'volume': position_size,
                                'stop_loss': sl_price,
                                'take_profit': tp_price,
                                'market_conditions': {
                                    'confidence': decision.confidence,
                                    'ai_prediction': ai_prediction
                                }
                            })
                            logger.info("✅ 交易已记录到 SelfImprovingAgent")
                        except Exception as e:
                            logger.warning(f"⚠️ 记录交易到 SelfImprovingAgent 失败: {e}")
                    
                    # 🎯 第一阶段修复: 递增交易次数
                    if risk_controller:
                        risk_controller.increment_trade_count()
                        logger.info(f"📊 交易次数 +1 = {risk_controller.state['trade_count']}/{risk_controller.max_daily_trades}")
                else:
                    logger.error(f"❌ 市价卖单执行失败: {result}")
                    error_reason = result.get('error') or '市价单执行失败'
                    suggestion = '请检查MT5连接状态和账户资金'
                    if 'AutoTrading disabled' in error_reason:
                        suggestion = '请在MT5客户端中启用自动交易功能（按Ctrl+T或点击自动交易按钮）'
                    elif 'insufficient funds' in error_reason:
                        suggestion = '账户资金不足，请检查可用保证金'
                    elif 'invalid price' in error_reason:
                        suggestion = '价格无效，可能是市场已关闭或价格超出范围'
                    return {
                        'executed': False,
                        'reason': error_reason,
                        'suggestion': suggestion,
                        'entry_price': entry_price,
                        'sl': sl_price,
                        'tp': tp_price,
                        'volume': position_size
                    }
                
                # 🎯 修复: 统一使用 get_partial_tp_manager() 添加持仓跟踪
                try:
                    tp_manager = get_partial_tp_manager()
                    if tp_manager:
                        tp_manager.add_position(
                            ticket=ticket,
                            symbol=symbol,
                            volume=position_size,
                            entry_price=entry_price,
                            direction='SELL',
                            sl=sl_price,
                            tp=tp_price
                        )
                        logger.info(f"✅ SELL持仓 #{ticket} 已添加到分批止盈跟踪")
                    else:
                        logger.warning("⚠️ 分批止盈管理器未初始化")
                except Exception as e:
                    logger.warning(f"⚠️ 添加持仓跟踪失败: {e}")
        
        else:
            logger.info(f"⚪ 决策为 HOLD，不执行交易")
            return {'executed': False, 'reason': 'HOLD'}
        
        # 返回执行结果
        return {
            'executed': ticket is not None,
            'ticket': ticket,
            'entry_price': entry_price,
            'sl': sl_price,
            'tp': tp_price,
            'volume': position_size
        }
    
    except Exception as e:
        logger.error(f"❌ 自动交易执行失败: {e}", exc_info=True)
        return None


# ============================================
# 交易日志 API
# ============================================

@app.route('/api/logs', methods=['GET'])
def get_logs():
    """获取系统日志"""
    
    level = request.args.get('level', 'ALL')
    limit = int(request.args.get('limit', 50))
    
    # TODO: 从日志文件读取真实日志
    logs = [
        {
            'time': datetime.now().isoformat(),
            'level': 'INFO',
            'source': 'SYSTEM',
            'message': '系统运行正常'
        }
    ]
    
    if system_running and mt5_connector:
        logs.append({
            'time': datetime.now().isoformat(),
            'level': 'INFO',
            'source': 'MT5',
            'message': f'MT5 已连接 - {mt5_connector.server}'
        })
    
    return jsonify(logs[-limit:])


# ============================================
# 自适应策略管理 API
# ============================================

@app.route('/api/adaptive-strategy/status', methods=['GET'])
def get_adaptive_strategy_status():
    """获取自适应策略状态"""
    try:
        from src.core.adaptive_take_profit import adaptive_tp_manager
        if not adaptive_tp_manager:
            return jsonify({'enabled': False, 'error': '自适应管理器未初始化'})
        status = adaptive_tp_manager.get_status_report()
        return jsonify(status)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/adaptive-strategy/switch', methods=['POST'])
@require_auth
def switch_adaptive_strategy():
    """手动切换策略"""
    try:
        from src.core.adaptive_take_profit import adaptive_tp_manager
        if not adaptive_tp_manager:
            return jsonify({'success': False, 'error': '自适应管理器未初始化'})
        strategy_name = request.json.get('strategy')
        if not strategy_name:
            return jsonify({'success': False, 'error': '缺少策略名称'})
        success = adaptive_tp_manager.manual_switch(strategy_name)
        if success:
            return jsonify({'success': True, 'message': f'已切换到 {strategy_name} 策略'})
        else:
            return jsonify({'success': False, 'error': '切换失败'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/adaptive-strategy/market-state', methods=['GET'])
def get_market_state():
    """获取当前市场状态分析"""
    try:
        from src.core.adaptive_take_profit import adaptive_tp_manager
        if not adaptive_tp_manager:
            return jsonify({'error': '自适应管理器未初始化'})
        market_state = adaptive_tp_manager.market_analyzer.get_market_state()
        return jsonify(market_state)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/pending-orders/status', methods=['GET'])
def get_pending_orders_status():
    """获取智能挂单状态"""
    try:
        from src.core.pending_order_manager import smart_pending_manager
        if not smart_pending_manager:
            return jsonify({'enabled': False, 'error': '智能挂单管理器未初始化'})
        status = smart_pending_manager.get_status_report()
        return jsonify(status)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/pending-orders/cancel', methods=['POST'])
@require_auth
def cancel_pending_order():
    """手动取消挂单"""
    try:
        from src.core.pending_order_manager import smart_pending_manager
        if not smart_pending_manager:
            return jsonify({'success': False, 'error': '智能挂单管理器未初始化'})
        order_id = request.json.get('order_id')
        if not order_id:
            return jsonify({'success': False, 'error': '缺少订单ID'})
        success = smart_pending_manager.manual_cancel_order(order_id)
        if success:
            return jsonify({'success': True, 'message': f'挂单 #{order_id} 已取消'})
        else:
            return jsonify({'success': False, 'error': '取消失败'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# ============================================
# Self-Improving Agent API
# ============================================

@app.route('/api/self-improving/report', methods=['GET'])
def get_self_improving_report():
    """获取 Self-Improving Agent 综合报告"""
    try:
        if not multi_agent_system or not multi_agent_system.self_improving_agent:
            return jsonify({'success': False, 'error': 'Self-Improving Agent 未激活'})
        agent = multi_agent_system.self_improving_agent
        report = agent.get_comprehensive_report()
        try:
            import MetaTrader5 as mt5
            if mt5_connector.symbol and '.' not in mt5_connector.symbol:
                detected = mt5_connector.auto_detect_symbol_suffix(mt5_connector.symbol)
                if detected != mt5_connector.symbol:
                    mt5_connector.symbol = detected
            symbol_to_use = mt5_connector.symbol if mt5_connector.symbol else 'XAUUSD.s'
            candles_df = mt5_connector.get_historical_data(symbol=symbol_to_use, timeframe=mt5.TIMEFRAME_H1, bars=100)
            if candles_df is not None and len(candles_df) >= 20:
                market_regime = agent._classify_from_technical_indicators(candles_df)
                recommended_strategy_id = agent.select_optimal_strategy(market_regime, auto_switch=False)
                selected_strategy_id = agent.current_strategy_id
                if 'phase4_continuous_learning' in report and 'market_regime' in report['phase4_continuous_learning']:
                    report['phase4_continuous_learning']['market_regime']['current_regime'] = market_regime
                    regime_descriptions = {
                        'trending_market': '趋势市场 - 适合趋势跟踪策略',
                        'ranging_market': '震荡市场 - 适合均值回归策略',
                        'high_volatility': '高波动市场 - 适合突破策略',
                        'low_volatility': '低波动市场 - 适合保守策略',
                        'unknown': '未知状态 - 数据不足'
                    }
                    report['phase4_continuous_learning']['market_regime']['regime_description'] = regime_descriptions.get(market_regime, '未知状态')
                if 'phase4_continuous_learning' in report:
                    report['phase4_continuous_learning']['current_strategy_id'] = selected_strategy_id
                    if 'strategy_library' in report['phase4_continuous_learning']:
                        lib = report['phase4_continuous_learning']['strategy_library']
                        lib['current_strategy'] = selected_strategy_id
                        lib['current_strategy_name'] = agent.strategy_library[selected_strategy_id]['name']
                        lib['current_strategy_best_regime'] = agent.strategy_library[selected_strategy_id].get('best_regime', 'unknown')
                        lib['current_strategy_info'] = {
                            'id': selected_strategy_id,
                            'name': agent.strategy_library[selected_strategy_id]['name'],
                            'description': agent.strategy_library[selected_strategy_id].get('description', ''),
                            'best_regime': agent.strategy_library[selected_strategy_id].get('best_regime', 'unknown')
                        }
        except Exception as e:
            logger.warning(f"获取实时市场状态失败: {e}")
        return jsonify({'success': True, 'report': report})
    except Exception as e:
        logger.error(f"获取自我改进报告失败: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/self-improving/technical-indicators', methods=['GET'])
def get_technical_indicators():
    """获取实时技术指标（ADX, ATR等）"""
    try:
        if not mt5_connector:
            return jsonify({'success': False, 'error': 'MT5连接器未初始化'})
        import MetaTrader5 as mt5
        if mt5_connector.symbol and '.' not in mt5_connector.symbol:
            detected = mt5_connector.auto_detect_symbol_suffix(mt5_connector.symbol)
            if detected != mt5_connector.symbol:
                mt5_connector.symbol = detected
        symbol_to_use = mt5_connector.symbol if mt5_connector.symbol else 'XAUUSD'
        candles_df = mt5_connector.get_historical_data(symbol=symbol_to_use, timeframe=mt5.TIMEFRAME_H1, bars=500)
        if candles_df is None or len(candles_df) < 20:
            return jsonify({'success': False, 'error': '无法获取K线数据'})
        highs, lows, closes = candles_df['high'].values, candles_df['low'].values, candles_df['close'].values
        if multi_agent_system and multi_agent_system.self_improving_agent:
            agent = multi_agent_system.self_improving_agent
            adx = agent._calculate_adx(highs, lows, closes, period=14)
            atr = agent._calculate_atr(highs, lows, closes, period=14)
            atr_pct = (atr / closes[-1]) * 100
            bb_width = agent._calculate_bollinger_band_width(closes, period=20)
            price_change_pct = ((closes[-1] - closes[-20]) / closes[-20]) * 100
            market_regime = agent.classify_market_regime({'candles': candles_df})
        else:
            adx, atr, atr_pct, bb_width, price_change_pct, market_regime = 20.0, 0.0, 0.0, 2.0, 0.0, 'unknown'
        return jsonify({
            'success': True,
            'indicators': {
                'adx': round(adx, 2), 'atr': round(atr, 4), 'atr_pct': round(atr_pct, 2),
                'bb_width': round(bb_width, 2), 'price_change_pct': round(price_change_pct, 2),
                'current_price': round(closes[-1], 2)
            },
            'market_regime': market_regime,
            'timestamp': datetime.now().isoformat()
        })
    except Exception as e:
        logger.error(f"获取技术指标失败: {e}")
        import traceback; traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/self-improving/switch-strategy', methods=['POST'])
@require_auth
def switch_strategy():
    """切换策略"""
    try:
        if not multi_agent_system or not multi_agent_system.self_improving_agent:
            return jsonify({'success': False, 'error': 'Self-Improving Agent 未激活'})
        data = request.json
        strategy_id = data.get('strategy_id')
        if not strategy_id:
            return jsonify({'success': False, 'error': '缺少策略ID'})
        agent = multi_agent_system.self_improving_agent
        params = agent.apply_strategy(strategy_id)
        if params:
            return jsonify({'success': True, 'message': f'策略已切换到: {strategy_id}', 'params': params})
        else:
            return jsonify({'success': False, 'error': '策略切换失败'})
    except Exception as e:
        logger.error(f"切换策略失败: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/self-improving/export-knowledge', methods=['GET'])
@require_auth
def export_knowledge():
    """导出知识"""
    try:
        if not multi_agent_system or not multi_agent_system.self_improving_agent:
            return jsonify({'success': False, 'error': 'Self-Improving Agent 未激活'})
        agent = multi_agent_system.self_improving_agent
        import json
        knowledge_data = {
            'trade_history': agent.trade_history[-100:],
            'knowledge_base': agent.knowledge_base,
            'optimization_history': agent.optimization_history[-20:],
            'strategy_library': agent.strategy_library,
            'current_strategy_id': agent.current_strategy_id,
            'evolution_log': agent.evolution_log[-50:],
            'learning_metrics': agent.learning_metrics,
            'exported_at': datetime.now().isoformat()
        }
        return jsonify({'success': True, 'knowledge': knowledge_data})
    except Exception as e:
        logger.error(f"导出知识失败: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/self-improving/import-knowledge', methods=['POST'])
@require_auth
def import_knowledge():
    """导入知识"""
    try:
        if not multi_agent_system or not multi_agent_system.self_improving_agent:
            return jsonify({'success': False, 'error': 'Self-Improving Agent 未激活'})
        data = request.json
        knowledge = data.get('knowledge')
        if not knowledge:
            return jsonify({'success': False, 'error': '缺少知识数据'})
        agent = multi_agent_system.self_improving_agent
        agent.trade_history = knowledge.get('trade_history', [])
        agent.knowledge_base = knowledge.get('knowledge_base', {})
        agent.optimization_history = knowledge.get('optimization_history', [])
        agent.strategy_library = knowledge.get('strategy_library', {})
        agent.current_strategy_id = knowledge.get('current_strategy_id')
        agent.evolution_log = knowledge.get('evolution_log', [])
        agent.learning_metrics = knowledge.get('learning_metrics', agent.learning_metrics)
        logger.info(f"✅ 知识已导入: 交易历史{len(agent.trade_history)}笔, 知识库{len(agent.knowledge_base)}条")
        return jsonify({'success': True, 'message': '知识导入成功'})
    except Exception as e:
        logger.error(f"导入知识失败: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


# ============================================
# 错误处理
# ============================================

@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'API 不存在'}), 404


@app.errorhandler(500)
def internal_error(error):
    return jsonify({'error': '服务器内部错误'}), 500


# ============================================
# 启动服务
# ============================================

if __name__ == '__main__':
    print("=" * 60)
    print("AI 黄金交易系统 - Web API 服务 (真实 MT5 版)")
    print("=" * 60)
    print()
    print("访问地址：http://localhost:5000")
    print()
    print("MT5 状态:", "可用" if MT5_AVAILABLE else "不可用")
    print()
    print("按 Ctrl+C 停止服务")
    print("=" * 60)
    
    # 预加载配置
    load_config()
    
    # ⚡ 优化: 启动时自动初始化 MT5
    print("\n🔄 正在初始化 MT5 连接...")
    try:
        success, msg = initialize_mt5()
        if success:
            print(f"✅ {msg}")
            print(f"✅ 系统已就绪，可以开始使用")
        else:
            print(f"⚠️ {msg}")
            print(f"⚠️ 系统将启动，但需要手动点击'启动系统'按钮")
    except Exception as e:
        print(f"❌ 初始化失败: {e}")
        print(f"⚠️ 系统将启动，但需要手动点击'启动系统'按钮")
    
    print()
    
    # 🌐 Ngrok 外网访问配置
    try:
        from pyngrok import ngrok
        
        # 检查是否已配置 token
        try:
            tunnels = ngrok.get_tunnels()
            if not tunnels:
                print("\n" + "="*80)
                print("🌐 正在启动 Ngrok 外网访问...")
                print("="*80)
                
                # 创建 HTTP 隧道
                public_url = ngrok.connect(5000, "http")
                print(f"✅ Ngrok 隧道已创建")
                print(f"🌐 外网访问地址: {public_url}")
                print(f"📱 手机访问: 复制上面的地址到手机浏览器")
                print("="*80 + "\n")
            else:
                print(f"\n✅ 检测到现有 Ngrok 隧道:")
                for tunnel in tunnels:
                    print(f"   {tunnel.public_url}")
                print()
        except Exception as e:
            print(f"\n⚠️  Ngrok 启动失败: {e}")
            print("💡 提示: 运行 'python setup_ngrok.py' 配置 Authtoken\n")
    except ImportError:
        print("\n⚠️  Pyngrok 未安装，仅支持局域网访问")
        print("💡 安装命令: pip install pyngrok\n")

# ============================================
# 🆕 DeepSeek 优化监控 API
# ============================================

@app.route('/api/deepseek/stats', methods=['GET'])
def get_deepseek_stats():
    """获取 DeepSeek 优化统计信息"""
    try:
        from src.ai_models.deepseek_analyzer import DeepSeekAnalyzer
        
        # 创建分析器实例
        analyzer = DeepSeekAnalyzer()
        
        # 获取统计数据
        stats = analyzer.get_statistics()
        
        return jsonify({
            'success': True,
            'stats': stats
        })
    except Exception as e:
        logger.error(f"❌ 获取 DeepSeek 统计失败: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/deepseek/cache/clear', methods=['POST'])
@require_auth
def clear_deepseek_cache():
    """清空 DeepSeek 缓存"""
    try:
        from src.ai_models.deepseek_analyzer import DeepSeekAnalyzer
        
        analyzer = DeepSeekAnalyzer()
        analyzer.cache.clear()
        
        logger.info("✅ DeepSeek 缓存已清空")
        
        return jsonify({
            'success': True,
            'message': '缓存已清空'
        })
    except Exception as e:
        logger.error(f"❌ 清空缓存失败: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/deepseek/cost/reset', methods=['POST'])
@require_auth
def reset_deepseek_cost():
    """重置 DeepSeek 成本统计"""
    try:
        from src.ai_models.deepseek_analyzer import DeepSeekAnalyzer
        
        analyzer = DeepSeekAnalyzer()
        analyzer.cost_controller.reset_daily_stats()
        analyzer.cost_controller.reset_monthly_stats()
        
        logger.info("✅ DeepSeek 成本统计已重置")
        
        return jsonify({
            'success': True,
            'message': '成本统计已重置'
        })
    except Exception as e:
        logger.error(f"❌ 重置成本失败: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/deepseek/report', methods=['GET'])
def get_deepseek_report():
    """生成 DeepSeek 详细报告"""
    try:
        from src.ai_models.deepseek_analyzer import DeepSeekAnalyzer
        
        analyzer = DeepSeekAnalyzer()
        
        # 生成综合报告
        report = {
            'timestamp': datetime.now().isoformat(),
            'deepseek_status': analyzer.get_statistics(),
            'cache_details': analyzer.cache.get_stats(),
            'monitor_details': analyzer.monitor.export_report(),
            'cost_details': analyzer.cost_controller.get_usage_summary(),
            'historical_analysis': analyzer.historical_analyzer.get_summary() if analyzer.historical_analyzer else None,
            'templates': list(analyzer.template_manager.templates.keys()) if analyzer.template_manager else []
        }
        
        return jsonify({
            'success': True,
            'report': report
        })
    except Exception as e:
        logger.error(f"❌ 生成报告失败: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


if __name__ == '__main__':
    # 使用 debug=False 避免重载问题
    app.run(host='0.0.0.0', port=5000, debug=False)
