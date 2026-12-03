"""
AI黄金交易系统 - 主入口
版本: 3.0.0
功能: 统一入口点，提供多种启动模式
"""

import sys
import argparse
from pathlib import Path

# 添加src目录到路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root / "src"))


def main():
    parser = argparse.ArgumentParser(
        description="AI黄金交易系统 - Self-Improving Agent高级功能版"
    )
    parser.add_argument(
        "mode",
        choices=["live", "paper", "backtest", "health", "help"],
        default="help",
        nargs="?",
        help="运行模式: live=实盘, paper=模拟, backtest=回测, health=健康检查",
    )
    parser.add_argument(
        "--config",
        type=str,
        default="config/mt5_config.yaml",
        help="配置文件路径",
    )
    args = parser.parse_args()

    if args.mode == "live":
        run_live_trading(args.config)
    elif args.mode == "paper":
        run_paper_trading(args.config)
    elif args.mode == "backtest":
        run_backtest(args.config)
    elif args.mode == "health":
        run_health_check()
    else:
        print_help()


def run_live_trading(config_file):
    """运行实盘交易"""
    print("启动实盘交易模式...")
    from src.live_trading_engine import LiveTradingEngine
    engine = LiveTradingEngine(config_file=config_file)
    engine.start()


def run_paper_trading(config_file):
    """运行模拟交易"""
    print("启动模拟交易模式...")
    from src.api.paper_trading_system import PaperTradingSystem
    system = PaperTradingSystem(config_file=config_file)
    system.run()


def run_backtest(config_file):
    """运行回测"""
    print("启动回测模式...")
    from src.backtest.backtest_engine import BacktestEngine
    engine = BacktestEngine(config_file=config_file)
    engine.run()


def run_health_check():
    """运行健康检查"""
    print("运行系统健康检查...")
    import subprocess
    subprocess.run([sys.executable, "scripts/diagnostics/check_system_health.py"])


def print_help():
    """打印帮助信息"""
    print("=" * 80)
    print("AI黄金交易系统 v3.0.0")
    print("=" * 80)
    print("\n使用方法:")
    print("  python main.py [模式] [选项]")
    print("\n模式:")
    print("  live      - 实盘交易模式 (连接MT5)")
    print("  paper     - 模拟交易模式")
    print("  backtest  - 回测模式")
    print("  health    - 系统健康检查")
    print("  help      - 显示此帮助")
    print("\n选项:")
    print("  --config <文件>  - 指定配置文件路径")
    print("\n示例:")
    print("  python main.py live")
    print("  python main.py health")
    print("  python main.py paper --config config/custom.yaml")
    print("\n快速启动 (Windows):")
    print("  start_live_trading.bat")
    print("\n" + "=" * 80)


if __name__ == "__main__":
    main()
