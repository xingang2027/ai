"""
系统健康检查脚本
在启动实盘交易前运行此脚本验证所有组件
"""

import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

print("\n" + "="*80)
print("AI黄金交易系统 v3.0.0 - 健康检查")
print("="*80)

checks_passed = 0
checks_total = 0
issues = []

def check(name, condition, details=""):
    """执行检查"""
    global checks_passed, checks_total
    checks_total += 1
    
    if condition:
        print(f"[OK] [{checks_total}] {name}")
        if details:
            print(f"   {details}")
        checks_passed += 1
        return True
    else:
        print(f"[FAIL] [{checks_total}] {name}")
        if details:
            print(f"   {details}")
        issues.append(name)
        return False

print("\n[1/10] 检查Python版本...")
check(
    "Python版本 >= 3.9",
    sys.version_info >= (3, 9),
    f"当前版本: {sys.version}"
)

print("\n[2/10] 检查核心依赖库...")
try:
    import numpy
    check("NumPy", True, f"版本: {numpy.__version__}")
except ImportError:
    check("NumPy", False, "未安装")

try:
    import pandas
    check("Pandas", True, f"版本: {pandas.__version__}")
except ImportError:
    check("Pandas", False, "未安装")

try:
    import scipy
    from scipy.signal import argrelextrema
    check("SciPy", True, f"版本: {scipy.__version__}")
except ImportError:
    check("SciPy", False, "未安装或损坏，运行: pip install scipy")

print("\n[3/10] 检查MetaTrader5库...")
try:
    import MetaTrader5 as mt5
    if mt5.initialize():
        account_info = mt5.account_info()
        if account_info:
            check(
                "MT5连接状态",
                True,
                f"账户: {account_info.login}, 服务器: {account_info.server}, 余额: ${account_info.balance:.2f}"
            )
        else:
            check("MT5连接状态", False, "已初始化但未登录账户")
        mt5.shutdown()
    else:
        check("MT5连接状态", False, "初始化失败，请确保MT5终端已启动")
except ImportError:
    check("MetaTrader5库", False, "未安装，请运行: pip install MetaTrader5")

print("\n[4/10] 检查配置文件...")
try:
    import yaml
    with open('config/mt5_config.yaml', 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    
    mt5_config = config.get('mt5', {})
    auto_login = mt5_config.get('auto_login', {})
    
    login = auto_login.get('login')
    password = auto_login.get('password')
    server = auto_login.get('server')
    
    if login and password and server:
        if login == 'YOUR_DEMO_ACCOUNT':
            check("配置文件", False, "⚠️  账号信息未配置，请编辑 config/mt5_config.yaml")
        else:
            check(
                "配置文件",
                True,
                f"账号: {login}, 服务器: {server}, 品种: {mt5_config.get('symbol', 'N/A')}"
            )
    else:
        check("配置文件", False, "缺少必要的配置项（login/password/server）")
        
except FileNotFoundError:
    check("配置文件", False, "文件不存在: config/mt5_config.yaml")
except Exception as e:
    check("配置文件", False, f"加载失败: {e}")

print("\n[5/10] 检查Self-Improving Agent模块...")
try:
    from src.agents.self_improving_agent import SelfImprovingAgent
    agent = SelfImprovingAgent()
    check("Self-Improving Agent", True, "初始化成功")
except Exception as e:
    check("Self-Improving Agent", False, f"导入失败: {e}")

print("\n[6/10] 检查高级功能模块...")
try:
    from src.agents.advanced_self_improving_features import AdvancedSelfImprovingFeatures
    features = AdvancedSelfImprovingFeatures()
    check("AdvancedSelfImprovingFeatures", True, "初始化成功")
except Exception as e:
    check("AdvancedSelfImprovingFeatures", False, f"导入失败: {e}")

print("\n[7/10] 检查风险控制器...")
try:
    from src.core.risk_controller import DailyRiskController
    risk_config = {'daily': {'profit_target': 2.5, 'max_loss': 2.5}}
    controller = DailyRiskController(risk_config, initial_capital=10000.0)
    check("DailyRiskController", True, "初始化成功")
except Exception as e:
    check("DailyRiskController", False, f"导入失败: {e}")

print("\n[8/10] 检查WebSocket支持...")
try:
    import websockets
    check("WebSockets库", True, f"版本: {websockets.__version__}")
except ImportError:
    check("WebSockets库", False, "未安装，实时监控将不可用")

print("\n[9/10] 检查日志目录...")
try:
    import os
    os.makedirs('data/logs', exist_ok=True)
    os.makedirs('data/performance', exist_ok=True)
    check("日志和数据目录", True, "data/logs/, data/performance/ 已创建")
except Exception as e:
    check("日志和数据目录", False, f"创建失败: {e}")

print("\n[10/10] 检查交易引擎脚本...")
try:
    if Path('src/live_trading_engine.py').exists():
        check("live_trading_engine.py", True, "文件存在: src/live_trading_engine.py")
    else:
        check("live_trading_engine.py", False, "文件不存在")
except Exception as e:
    check("live_trading_engine.py", False, f"检查失败: {e}")

# 总结
print("\n" + "="*80)
print(f"检查结果: {checks_passed}/{checks_total} 通过")
print("="*80)

if checks_passed == checks_total:
    print("\n[SUCCESS] 所有检查通过！系统已准备就绪。")
    print("\n下一步:")
    print("  1. 确保MT5终端已启动并登录到模拟账户")
    print("  2. 运行: start_live_trading.bat")
    print("  3. 或手动运行: python main.py live")
    sys.exit(0)
else:
    print(f"\n[WARNING] 发现 {checks_total - checks_passed} 个问题:")
    for i, issue in enumerate(issues, 1):
        print(f"  {i}. {issue}")
    
    print("\n请先解决上述问题后再启动系统。")
    sys.exit(1)
