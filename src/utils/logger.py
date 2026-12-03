"""
日志工具模块
配置统一的日志系统

作者：AI Trading System
创建日期：2026-04-03
"""

from loguru import logger
import sys
import os
from datetime import datetime


def setup_logger(log_dir: str = "logs", level: str = "INFO") -> None:
    """
    配置日志系统
    
    Args:
        log_dir: 日志文件目录
        level: 日志级别 (DEBUG, INFO, WARNING, ERROR)
    """
    # 创建日志目录
    if not os.path.exists(log_dir):
        os.makedirs(log_dir)
    
    # 移除默认的 handler
    logger.remove()
    
    # 添加控制台输出
    logger.add(
        sys.stdout,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
               "<level>{level: <8}</level> | "
               "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
               "<level>{message}</level>",
        level=level,
        colorize=True
    )
    
    # 添加文件输出（所有日志）
    logger.add(
        f"{log_dir}/trading_{{time:YYYY-MM-DD}}.log",
        rotation="00:00",  # 每天轮转
        retention="30 days",  # 保留 30 天
        compression="zip",  # 压缩旧日志
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | {message}",
        level=level,
        encoding="utf-8"
    )
    
    # 添加错误日志单独输出
    logger.add(
        f"{log_dir}/error_{{time:YYYY-MM-DD}}.log",
        rotation="00:00",
        retention="30 days",
        compression="zip",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | {message}",
        level="ERROR",
        encoding="utf-8"
    )
    
    # 添加交易日志（只记录交易相关的重要信息）
    logger.add(
        f"{log_dir}/trades_{{time:YYYY-MM-DD}}.log",
        rotation="00:00",
        retention="90 days",
        compression="zip",
        format="{time:YYYY-MM-DD HH:mm:ss} | {message}",
        level="INFO",
        filter=lambda record: "order" in record["message"].lower() or 
                             "position" in record["message"].lower() or
                             "risk" in record["message"].lower()
    )
    
    logger.info("🚀 日志系统初始化完成")


def get_logger(name: str = None):
    """
    获取日志记录器
    
    Args:
        name: 日志记录器名称（可选）
        
    Returns:
        Logger: loguru logger 实例
    """
    if name:
        return logger.bind(name=name)
    return logger


# 自定义日志级别（只添加TRADE，SUCCESS已存在）
try:
    logger.level("TRADE", no=35, color="<magenta>")
except ValueError:
    pass  # TRADE级别已存在


def log_trade(message: str):
    """记录交易日志"""
    logger.log("TRADE", f"💹 {message}")


def log_risk(message: str):
    """记录风险日志"""
    logger.warning(f"⚠️  {message}")


# 示例使用
if __name__ == "__main__":
    # 初始化日志
    setup_logger()
    
    # 测试日志
    logger.debug("这是一条调试日志")
    logger.info("这是一条信息日志")
    logger.warning("这是一条警告日志")
    logger.error("这是一条错误日志")
    
    log_trade("开仓 XAUUSD 0.1 手 @ 2035.50")
    log_risk("当日回撤达到 1.5%，触发预警线")
