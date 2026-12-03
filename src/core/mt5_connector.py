"""
MT5 连接器模块
负责与 MetaTrader 5 终端建立连接、获取数据和管理连接状态

作者：AI Trading System
创建日期：2026-04-03
"""

import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, List, Tuple
from loguru import logger
import time


class MT5Connector:
    """
    MT5 连接器类
    提供与 MetaTrader 5 的完整交互功能
    """
    
    def __init__(self, config: Dict):
        """
        初始化 MT5 连接器
        
        Args:
            config: MT5 配置字典，包含 login, password, server 等信息
        """
        self.config = config
        self.login = config.get('login')
        self.password = config.get('password')
        self.server = config.get('server')
        self.symbol = config.get('symbol', 'XAUUSD')
        self.timeout = config.get('timeout', 30000)
        self.retry_count = config.get('retry_count', 3)
        self.retry_delay = config.get('retry_delay', 5)
        
        # 🎯 自动登录配置（单账户模式）
        auto_login_config = config.get('auto_login', {})
        self.auto_login_enabled = auto_login_config.get('enabled', False)
        self.auto_login = auto_login_config.get('login')
        self.auto_password = auto_login_config.get('password')
        self.auto_server = auto_login_config.get('server')
        
        self.connected = False
        self.last_error = None
        self.current_account = None  # 当前连接的账户信息
        
        # 记录初始化的配置信息（密码用星号隐藏）
        login_display = str(self.auto_login) if self.auto_login else 'N/A'
        server_display = str(self.auto_server) if self.auto_server else 'N/A'
        logger.info(f"MT5Connector 初始化完成 - 服务器：{server_display}, 品种：{self.symbol}, 账号：{login_display}")
        
        if self.auto_login_enabled:
            logger.info(f"🔐 自动登录已启用 - {self.auto_login}@{self.auto_server}")
    
    def auto_detect_symbol_suffix(self, base_symbol: str = 'XAUUSD') -> str:
        """
        自动检测交易品种的后缀
        
        Args:
            base_symbol: 基础品种名称（如 XAUUSD）
            
        Returns:
            str: 完整的品种名称（带后缀），如果未找到则返回原始名称
        """
        try:
            # 获取所有可用品种
            symbols = mt5.symbols_get()
            
            if symbols is None:
                logger.warning("⚠️ 无法获取品种列表")
                return base_symbol
            
            # 提取所有品种名称
            symbol_names = [s.name for s in symbols]
            
            # 🔍 查找匹配的品种（优先级从高到低）
            # 1. 精确匹配（无后缀）
            if base_symbol in symbol_names:
                logger.info(f"✅ 找到精确匹配品种: {base_symbol}")
                return base_symbol
            
            # 2. 查找以 base_symbol 开头的品种（带后缀）
            matching_symbols = [s for s in symbol_names if s.startswith(base_symbol)]
            
            if matching_symbols:
                # 按长度排序，优先选择最短的（通常是最常用的）
                matching_symbols.sort(key=len)
                detected_symbol = matching_symbols[0]
                
                logger.info(f"✅ 自动检测到品种: {detected_symbol} (从 {len(matching_symbols)} 个匹配项中选择)")
                logger.info(f"   所有匹配项: {', '.join(matching_symbols[:5])}")  # 只显示前5个
                
                return detected_symbol
            
            # 3. 如果仍未找到，尝试常见变体
            common_variants = [
                f"{base_symbol}.s",
                f"{base_symbol}m",
                f"{base_symbol}.i",
                f"{base_symbol}pro",
                f"{base_symbol}ecn",
                "GOLD",
                "XAUUSDc",
            ]
            
            for variant in common_variants:
                if variant in symbol_names:
                    logger.info(f"✅ 找到常见变体: {variant}")
                    return variant
            
            # 4. 最后手段：返回原始名称
            logger.warning(f"⚠️ 未找到 {base_symbol} 的任何变体，使用原始名称")
            logger.info(f"   可用品种示例: {', '.join(symbol_names[:10])}")  # 显示前10个
            
            return base_symbol
            
        except Exception as e:
            logger.error(f"❌ 自动检测品种失败: {e}")
            import traceback
            traceback.print_exc()
            return base_symbol
    
    def connect(self) -> bool:
        """
        连接到 MT5 终端
        
        Returns:
            bool: 连接是否成功
        """
        # ⚡ 优化: 添加总超时控制（最多 10 秒）
        import signal
        
        class TimeoutError(Exception):
            pass
        
        def timeout_handler(signum, frame):
            raise TimeoutError("MT5 连接超时")
        
        start_time = time.time()
        max_total_time = 10  # 最大总时间 10 秒
        
        for attempt in range(self.retry_count):
            try:
                # 检查总时间是否超限
                elapsed = time.time() - start_time
                if elapsed > max_total_time:
                    logger.warning(f"⚠️ MT5 连接总时间超过 {max_total_time}秒，停止重试")
                    break
                
                # 初始化 MT5
                if not mt5.initialize():
                    self.last_error = mt5.last_error()
                    logger.error(f"MT5 初始化失败 (尝试 {attempt + 1}/{self.retry_count}): {self.last_error}")
                    
                    # ⚡ 优化: 减少等待时间，快速失败
                    remaining_time = max_total_time - (time.time() - start_time)
                    if remaining_time > 0:
                        wait_time = min(self.retry_delay, remaining_time / 2)
                        time.sleep(wait_time)
                    continue
                
                # 登录账户（如果需要）
                if self.login and self.password and self.server:
                    # 确保数据类型正确（MT5 login 需要整数）
                    login = int(self.login) if not isinstance(self.login, int) else self.login
                    password = str(self.password)
                    server = str(self.server)
                    
                    logger.debug(f"尝试登录 - Login: {login}, Server: {server}")
                    
                    authorized = mt5.login(
                        login=login,
                        password=password,
                        server=server
                    )
                    
                    if not authorized:
                        self.last_error = mt5.last_error()
                        logger.error(f"MT5 登录失败 (尝试 {attempt + 1}/{self.retry_count}): {self.last_error}")
                        
                        # ⚡ 优化: 减少等待时间
                        remaining_time = max_total_time - (time.time() - start_time)
                        if remaining_time > 0:
                            wait_time = min(self.retry_delay, remaining_time / 2)
                            time.sleep(wait_time)
                        continue
                
                # 获取终端信息
                terminal_info = mt5.terminal_info()
                if terminal_info is None:
                    logger.error("无法获取终端信息")
                    continue
                
                # 🎯 关键验证：检查终端是否真正连接到交易服务器
                if not terminal_info.connected:
                    logger.error(f"⚠️ MT5终端未连接到交易服务器 - 终端名称：{terminal_info.name}")
                    logger.error(f"   请检查：1) MT5终端是否已登录 2) 网络连接是否正常 3) 交易服务器状态")
                    
                    # 尝试获取更多诊断信息
                    account_info = mt5.account_info()
                    if account_info:
                        logger.error(f"   当前账户：{account_info.login}@{account_info.server}")
                    else:
                        logger.error(f"   账户信息：未登录")
                    
                    self.last_error = f"终端未连接到交易服务器: {terminal_info.name}"
                    remaining_time = max_total_time - (time.time() - start_time)
                    if remaining_time > 0:
                        wait_time = min(self.retry_delay, remaining_time / 2)
                        time.sleep(wait_time)
                    continue
                
                # 🎯 验证账户是否已登录
                account_info = mt5.account_info()
                if account_info is None:
                    logger.error("⚠️ MT5终端已连接但账户未登录")
                    self.last_error = "账户未登录"
                    remaining_time = max_total_time - (time.time() - start_time)
                    if remaining_time > 0:
                        wait_time = min(self.retry_delay, remaining_time / 2)
                        time.sleep(wait_time)
                    continue
                
                self.connected = True
                logger.info(f"✅ MT5 连接成功 - 服务器：{terminal_info.name}, 已连接：{terminal_info.connected}")
                logger.info(f"账户信息 - 登录号：{account_info.login}, 服务器：{account_info.server}")
                logger.info(f"账户余额：${account_info.balance:.2f}, 净值：${account_info.equity:.2f}")
                
                return True
                
            except Exception as e:
                self.last_error = str(e)
                logger.error(f"MT5 连接异常 (尝试 {attempt + 1}/{self.retry_count}): {e}")
                
                # ⚡ 优化: 减少等待时间
                remaining_time = max_total_time - (time.time() - start_time)
                if remaining_time > 0:
                    wait_time = min(self.retry_delay, remaining_time / 2)
                    time.sleep(wait_time)
        
        logger.error(f"❌ MT5 连接失败，已尝试{self.retry_count}次")
        return False
    
    def connect_smart(self) -> bool:
        """
        🎯 V2.3: 完全自动化连接 - 程序化启动MT5 + 自动登录
        
        流程:
        1. 检测并关闭已有MT5进程
        2. 启动新的MT5终端实例
        3. 等待终端就绪
        4. 执行自动登录
        5. 验证连接成功
        
        Returns:
            bool: 是否成功连接
        """
        logger.info("🔍 开始智能连接MT5 (V2.3 完全自动化)...")
        
        # 尝试1: 如果启用了自动登录，执行完整自动化流程
        if self.auto_login_enabled and self.auto_login and self.auto_password and self.auto_server:
            logger.info(f"🔐 执行完全自动化登录 - 账号: {self.auto_login}, 服务器: {self.auto_server}")
            
            try:
                import subprocess
                import psutil
                import time
                
                terminal_path = self.config.get('terminal_path', '')
                if not terminal_path:
                    terminal_path = r"C:\Program Files\MetaTrader 5\terminal64.exe"
                
                # 步骤1: 检测并关闭已有MT5进程
                logger.info("📋 步骤1: 检查MT5进程...")
                mt5_processes = []
                for proc in psutil.process_iter(['pid', 'name', 'exe']):
                    try:
                        if proc.info['exe'] and 'terminal64.exe' in proc.info['exe'].lower():
                            mt5_processes.append(proc)
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        continue
                
                if mt5_processes:
                    logger.warning(f"⚠️ 检测到{len(mt5_processes)}个MT5进程，正在关闭...")
                    for proc in mt5_processes:
                        try:
                            logger.info(f"   关闭进程 PID={proc.pid}")
                            proc.terminate()  # 优雅关闭
                        except Exception as e:
                            logger.warning(f"   无法终止进程 {proc.pid}: {e}")
                    
                    # 等待进程完全退出
                    logger.info("   等待进程完全退出...")
                    time.sleep(3)
                    
                    # 强制杀死残留进程
                    for proc in mt5_processes:
                        try:
                            if proc.is_running():
                                logger.warning(f"   强制杀死进程 PID={proc.pid}")
                                proc.kill()
                        except:
                            pass
                    
                    time.sleep(2)
                    logger.info("✅ 所有MT5进程已关闭")
                else:
                    logger.info("✅ 没有运行中的MT5进程")
                
                # 步骤2: 启动新的MT5终端实例
                logger.info(f"📋 步骤2: 启动MT5终端...")
                logger.info(f"   终端路径: {terminal_path}")
                
                try:
                    # 使用subprocess启动MT5（不阻塞）
                    mt5_process = subprocess.Popen(
                        [terminal_path],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
                    )
                    logger.info(f"✅ MT5终端已启动 (PID={mt5_process.pid})")
                except Exception as e:
                    logger.error(f"❌ 启动MT5终端失败: {e}")
                    logger.info("🔄 回退到传统连接方式...")
                    return self.connect()
                
                # 步骤3: 等待MT5终端就绪并自动登录
                logger.info("📋 步骤3: 等待MT5终端就绪并自动登录...")
                
                # 准备目标账户信息
                target_login = int(self.auto_login) if not isinstance(self.auto_login, int) else self.auto_login
                target_server = str(self.auto_server)
                
                max_wait_time = 60  # 最多等待60秒（MT5启动较慢）
                check_interval = 3  # 每3秒检查一次
                elapsed = 0
                
                while elapsed < max_wait_time:
                    time.sleep(check_interval)
                    elapsed += check_interval
                    
                    # 尝试初始化MT5 API
                    try:
                        init_result = mt5.initialize(path=terminal_path)
                        if not init_result:
                            logger.debug(f"   等待MT5启动... ({elapsed}/{max_wait_time}秒)")
                            continue
                        
                        # MT5已启动，检查是否已自动登录
                        account_info = mt5.account_info()
                        if account_info:
                            logger.info(f"✅ MT5终端就绪并已登录 (耗时{elapsed}秒)")
                            logger.info(f"   当前账户: {account_info.login}@{account_info.server}")
                            
                            # 验证是否是目标账户
                            if account_info.login == target_login and account_info.server == target_server:
                                logger.info("✅ 账户匹配，无需重新登录")
                                break
                            else:
                                logger.warning(f"⚠️ 账户不匹配: 期望 {target_login}@{target_server}, 实际 {account_info.login}@{account_info.server}")
                                logger.info("💡 MT5可能登录了其他账户，尝试切换...")
                                
                                # 尝试切换到目标账户
                                authorized = mt5.login(
                                    login=target_login,
                                    password=str(self.auto_password),
                                    server=target_server
                                )
                                
                                if authorized:
                                    logger.info("✅ 账户切换成功")
                                    break
                                else:
                                    error = mt5.last_error()
                                    logger.error(f"❌ 账户切换失败: {error}")
                                    logger.info("🔄 回退到传统连接方式...")
                                    return self.connect()
                        else:
                            logger.debug(f"   等待MT5自动登录... ({elapsed}/{max_wait_time}秒)")
                    except Exception as e:
                        logger.debug(f"   等待中... ({elapsed}/{max_wait_time}秒) - 异常: {e}")
                else:
                    logger.error(f"❌ MT5终端启动或登录超时 ({max_wait_time}秒)")
                    logger.info("🔄 回退到传统连接方式...")
                    return self.connect()
                
                # 步骤4: 验证连接并获取账户信息
                logger.info("📋 步骤4: 验证连接...")
                account_info = mt5.account_info()
                
                if account_info:
                    self.connected = True
                    self.current_account = {
                        'login': account_info.login,
                        'server': account_info.server,
                        'balance': account_info.balance,
                        'equity': account_info.equity,
                        'profit': account_info.profit,
                        'margin': account_info.margin,
                        'margin_free': account_info.margin_free
                    }
                    
                    logger.info("="*60)
                    logger.info("✅✅✅ 完全自动化登录成功！✅✅✅")
                    logger.info("="*60)
                    logger.info(f"📊 账户信息:")
                    logger.info(f"   登录号: {account_info.login}")
                    logger.info(f"   服务器: {account_info.server}")
                    logger.info(f"   余额: ${account_info.balance:.2f}")
                    logger.info(f"   净值: ${account_info.equity:.2f}")
                    logger.info(f"   可用保证金: ${account_info.margin_free:.2f}")
                    logger.info(f"   当前盈亏: ${account_info.profit:.2f}")
                    logger.info("="*60)
                    
                    # 🎯 自动检测品种后缀
                    if self.symbol and '.' not in self.symbol:
                        logger.info(f"\n🔍 开始自动检测品种 '{self.symbol}' 的后缀...")
                        detected_symbol = self.auto_detect_symbol_suffix(self.symbol)
                        if detected_symbol != self.symbol:
                            logger.info(f"✅ 品种名称已更新: {self.symbol} → {detected_symbol}")
                            self.symbol = detected_symbol
                        else:
                            logger.info(f"ℹ️ 使用原始品种名称: {self.symbol}")
                    
                    return True
                else:
                    logger.error("❌ 无法获取账户信息")
                    logger.info("🔄 回退到传统连接方式...")
                    return self.connect()
                    
            except Exception as e:
                logger.error(f"❌ 自动化登录异常: {e}", exc_info=True)
                logger.info("🔄 回退到传统连接方式...")
                return self.connect()
        
        # 尝试2: 回退到原有逻辑（检测已有终端）
        logger.info("🔄 使用传统连接方式...")
        return self.connect()
    
    def switch_account(self, login: int, password: str, server: str) -> bool:
        """
        🎯 V2.2: 切换MT5账户
        
        Args:
            login: MT5账号
            password: 交易密码
            server: 服务器名称
            
        Returns:
            bool: 是否成功切换
        """
        logger.info(f"🔄 切换账户 - 新账号: {login}, 服务器: {server}")
        
        try:
            # 先断开当前连接
            self.disconnect()
            time.sleep(1)  # 等待1秒确保断开
            
            # 重新初始化并登录新账户
            if not mt5.initialize():
                logger.error(f"MT5初始化失败: {mt5.last_error()}")
                return False
            
            login_int = int(login) if not isinstance(login, int) else login
            authorized = mt5.login(
                login=login_int,
                password=str(password),
                server=str(server)
            )
            
            if authorized:
                account_info = mt5.account_info()
                if account_info:
                    self.connected = True
                    self.current_account = {
                        'login': account_info.login,
                        'server': account_info.server,
                        'balance': account_info.balance,
                        'equity': account_info.equity
                    }
                    logger.info(f"✅ 账户切换成功 - 账号: {account_info.login}, "
                              f"服务器: {account_info.server}, "
                              f"余额: ${account_info.balance:.2f}")
                    return True
            else:
                logger.error(f"❌ 账户切换失败: {mt5.last_error()}")
                return False
                
        except Exception as e:
            logger.error(f"❌ 账户切换异常: {e}", exc_info=True)
            return False
    
    def disconnect(self):
        """断开 MT5 连接"""
        try:
            mt5.shutdown()
            self.connected = False
            logger.info("MT5 已断开连接")
        except Exception as e:
            logger.error(f"断开 MT5 连接时出错：{e}")
    
    def check_connection(self) -> bool:
        """
        检查连接状态
        
        Returns:
            bool: 是否已连接
        """
        if not self.connected:
            return False
        
        try:
            terminal_info = mt5.terminal_info()
            if terminal_info is None or not terminal_info.connected:
                self.connected = False
                return False
            return True
        except Exception as e:
            logger.error(f"检查连接状态时出错：{e}")
            self.connected = False
            return False
    
    def reconnect(self) -> bool:
        """重新连接 MT5"""
        logger.info("正在重新连接 MT5...")
        self.disconnect()
        time.sleep(2)
        return self.connect()
    
    # ============================================
    # 市场数据获取方法
    # ============================================
    
    def get_symbol_info(self, symbol: str = None) -> Optional[Dict]:
        """
        获取交易品种信息
        
        Args:
            symbol: 交易品种名称
            
        Returns:
            Dict: 品种信息字典
        """
        symbol = symbol or self.symbol
        
        try:
            symbol_info = mt5.symbol_info(symbol)
            if symbol_info is None:
                logger.error(f"无法获取 {symbol} 的品种信息")
                return None
            
            info_dict = {
                'name': symbol_info.name,
                'description': symbol_info.description,
                'bid': symbol_info.bid,
                'ask': symbol_info.ask,
                'spread': symbol_info.ask - symbol_info.bid,
                'point': symbol_info.point,
                'digits': symbol_info.digits,
                'volume_min': symbol_info.volume_min,
                'volume_max': symbol_info.volume_max,
                'volume_step': symbol_info.volume_step,
                'trade_contract_size': symbol_info.trade_contract_size,
                'trade_tick_value': symbol_info.trade_tick_value,
                'trade_tick_size': symbol_info.trade_tick_size,
                'trade_initial_margin': symbol_info.trade_initial_margin,
            }
            
            logger.debug(f"{symbol} 当前价格 - Bid: {symbol_info.bid:.2f}, Ask: {symbol_info.ask:.2f}, "
                        f"点差：{info_dict['spread']:.2f}点")
            
            return info_dict
            
        except Exception as e:
            logger.error(f"获取品种信息时出错：{e}")
            return None
    
    def get_current_prices(self, symbols: List[str] = None) -> Optional[Dict]:
        """
        获取多个品种的实时报价
        
        Args:
            symbols: 品种列表
            
        Returns:
            Dict: 价格字典
        """
        symbols = symbols or [self.symbol]
        prices = {}
        
        try:
            for symbol in symbols:
                tick = mt5.symbol_info_tick(symbol)
                if tick:
                    prices[symbol] = {
                        'bid': tick.bid,
                        'ask': tick.ask,
                        'last': tick.last,
                        'volume': tick.volume,
                        'time': datetime.fromtimestamp(tick.time),
                        'spread': tick.ask - tick.bid
                    }
            
            return prices
            
        except Exception as e:
            logger.error(f"获取实时价格时出错：{e}")
            return None
    
    def get_historical_data(
        self,
        symbol: str = None,
        timeframe: int = mt5.TIMEFRAME_M1,
        bars: int = 1000,
        start_date: datetime = None,
        end_date: datetime = None
    ) -> Optional[pd.DataFrame]:
        """
        获取历史 K 线数据
        
        Args:
            symbol: 交易品种
            timeframe: 时间周期
            bars: K 线数量
            start_date: 开始日期
            end_date: 结束日期
            
        Returns:
            pd.DataFrame: 包含 OHLCV 数据的 DataFrame
        """
        symbol = symbol or self.symbol
        
        try:
            if start_date is None:
                # 获取最近的 bars 根 K 线
                rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, bars)
            else:
                # 从指定日期开始获取
                if end_date is None:
                    end_date = datetime.now()
                rates = mt5.copy_rates_from(symbol, timeframe, start_date, bars)
            
            if rates is None or len(rates) == 0:
                logger.warning(f"未获取到 {symbol} 的历史数据")
                return None
            
            # 转换为 DataFrame
            df = pd.DataFrame(rates)
            df['time'] = pd.to_datetime(df['time'], unit='s')
            df.set_index('time', inplace=True)
            
            # 重命名列
            df.rename(columns={
                'open': 'open',
                'high': 'high',
                'low': 'low',
                'close': 'close',
                'tick_volume': 'volume'
            }, inplace=True)
            
            logger.info(f"获取到 {symbol} {len(df)} 根 K 线数据，时间范围：{df.index[0]} 至 {df.index[-1]}")
            
            return df
            
        except Exception as e:
            logger.error(f"获取历史数据时出错：{e}")
            return None
    
    def get_multi_timeframe_data(
        self,
        symbol: str = None,
        timeframes: Dict[str, int] = None,
        bars: int = 100
    ) -> Dict[str, pd.DataFrame]:
        """
        获取多周期 K 线数据
        
        Args:
            symbol: 交易品种
            timeframes: 时间周期字典，如 {'M5': mt5.TIMEFRAME_M5, 'H4': mt5.TIMEFRAME_H4}
            bars: 每个周期的 K 线数量
            
        Returns:
            Dict: 各周期的 DataFrame
        """
        symbol = symbol or self.symbol
        timeframes = timeframes or {
            'M5': mt5.TIMEFRAME_M5,
            'H1': mt5.TIMEFRAME_H1,
            'H4': mt5.TIMEFRAME_H4,
            'D1': mt5.TIMEFRAME_D1
        }
        
        data = {}
        for tf_name, tf_value in timeframes.items():
            df = self.get_historical_data(symbol, tf_value, bars)
            if df is not None:
                data[tf_name] = df
        
        logger.info(f"获取到 {len(data)} 个周期的数据：{list(data.keys())}")
        return data
    
    # ============================================
    # 账户信息方法
    # ============================================
    
    def get_account_info(self) -> Optional[Dict]:
        """
        获取账户信息
        
        Returns:
            Dict: 账户信息字典
        """
        try:
            account = mt5.account_info()
            if account is None:
                logger.error("无法获取账户信息")
                return None
            
            info = {
                'login': account.login,
                'server': account.server,
                'balance': account.balance,
                'equity': account.equity,
                'profit': account.profit,
                'margin': account.margin,
                'margin_free': account.margin_free,
                'margin_level': account.margin_level,
                'leverage': account.leverage,
                'currency': account.currency,
            }
            
            logger.debug(f"账户信息 - 余额：${account.balance:.2f}, 净值：${account.equity:.2f}, "
                        f"盈亏：${account.profit:.2f}")
            
            return info
            
        except Exception as e:
            logger.error(f"获取账户信息时出错：{e}")
            return None
    
    def get_today_profit(self) -> float:
        """
        获取当日盈亏
        
        Returns:
            float: 当日盈亏金额
        """
        try:
            account = mt5.account_info()
            if account is None:
                return 0.0
            
            # 计算当日盈亏（简单方法：使用当前 profit）
            # 更精确的方法需要对比今日初的余额
            return account.profit
            
        except Exception as e:
            logger.error(f"获取当日盈亏时出错：{e}")
            return 0.0
    
    # ============================================
    # 持仓管理方法
    # ============================================
    
    def get_all_positions(self, symbol: str = None) -> List[Dict]:
        """
        获取所有持仓
        
        Args:
            symbol: 可选，筛选特定品种
            
        Returns:
            List[Dict]: 持仓列表
        """
        try:
            if symbol:
                positions = mt5.positions_get(symbol=symbol)
            else:
                positions = mt5.positions_get()
            
            if positions is None:
                return []
            
            position_list = []
            for pos in positions:
                pos_dict = {
                    'ticket': pos.ticket,
                    'symbol': pos.symbol,
                    'type': 'BUY' if pos.type == mt5.POSITION_TYPE_BUY else 'SELL',
                    'volume': pos.volume,
                    'price_open': pos.price_open,
                    'price_current': pos.price_current,
                    'sl': pos.sl,
                    'tp': pos.tp,
                    'profit': pos.profit,
                    'swap': pos.swap,
                    'time': datetime.fromtimestamp(pos.time),
                    'comment': pos.comment,
                    'magic': pos.magic
                }
                position_list.append(pos_dict)
            
            if position_list:
                logger.info(f"当前持仓数：{len(position_list)}")
            
            return position_list
            
        except Exception as e:
            logger.error(f"获取持仓时出错：{e}")
            return []
    
    def get_position_by_ticket(self, ticket: int) -> Optional[Dict]:
        """
        根据票号获取持仓
        
        Args:
            ticket: 持仓票号
            
        Returns:
            Dict: 持仓信息
        """
        try:
            positions = mt5.positions_get(ticket=ticket)
            if positions and len(positions) > 0:
                pos = positions[0]
                return {
                    'ticket': pos.ticket,
                    'symbol': pos.symbol,
                    'type': 'BUY' if pos.type == mt5.POSITION_TYPE_BUY else 'SELL',
                    'volume': pos.volume,
                    'price_open': pos.price_open,
                    'price_current': pos.price_current,
                    'sl': pos.sl,
                    'tp': pos.tp,
                    'profit': pos.profit
                }
            return None
            
        except Exception as e:
            logger.error(f"获取持仓信息时出错：{e}")
            return None
    
    def get_net_exposure(self, symbol: str = None) -> Dict:
        """
        计算净敞口
        
        Args:
            symbol: 交易品种
            
        Returns:
            Dict: 敞口信息
        """
        positions = self.get_all_positions(symbol)
        
        buy_volume = sum(p['volume'] for p in positions if p['type'] == 'BUY')
        sell_volume = sum(p['volume'] for p in positions if p['type'] == 'SELL')
        
        return {
            'buy_volume': buy_volume,
            'sell_volume': sell_volume,
            'net_volume': buy_volume - sell_volume,
            'total_positions': len(positions),
            'total_profit': sum(p['profit'] for p in positions)
        }
    
    # ============================================
    # 工具方法
    # ============================================
    
    def get_timeframe_string(self, timeframe: int) -> str:
        """获取时间周期字符串表示"""
        timeframe_map = {
            mt5.TIMEFRAME_M1: 'M1',
            mt5.TIMEFRAME_M5: 'M5',
            mt5.TIMEFRAME_M15: 'M15',
            mt5.TIMEFRAME_M30: 'M30',
            mt5.TIMEFRAME_H1: 'H1',
            mt5.TIMEFRAME_H4: 'H4',
            mt5.TIMEFRAME_D1: 'D1',
            mt5.TIMEFRAME_W1: 'W1',
            mt5.TIMEFRAME_MN1: 'MN1'
        }
        return timeframe_map.get(timeframe, 'UNKNOWN')
    
    def calculate_pip_value(self, symbol: str = None, volume_lots: float = 0.01) -> float:
        """
        计算点值
        
        Args:
            symbol: 交易品种
            volume_lots: 手数
            
        Returns:
            float: 每点价值
        """
        symbol = symbol or self.symbol
        symbol_info = self.get_symbol_info(symbol)
        
        if symbol_info is None:
            return 0.0
        
        tick_value = symbol_info['trade_tick_value']
        tick_size = symbol_info['trade_tick_size']
        
        # 每标准手的点值
        pip_value_per_lot = tick_value / tick_size * 0.0001
        return pip_value_per_lot * volume_lots
    
    def wait_for_new_bar(self, timeframe: int = mt5.TIMEFRAME_M5, timeout: int = 300) -> bool:
        """
        等待新 K 线形成
        
        Args:
            timeframe: 时间周期
            timeout: 超时时间（秒）
            
        Returns:
            bool: 是否等到新 K 线
        """
        logger.info(f"等待新 K 线形成（{self.get_timeframe_string(timeframe)}）...")
        
        last_bar_time = None
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            rates = mt5.copy_rates_from_pos(self.symbol, timeframe, 0, 1)
            if rates is not None and len(rates) > 0:
                current_bar_time = datetime.fromtimestamp(rates[0]['time'])
                
                if last_bar_time is None:
                    last_bar_time = current_bar_time
                elif current_bar_time != last_bar_time:
                    logger.info(f"✅ 新 K 线形成：{current_bar_time}")
                    return True
            
            time.sleep(1)
        
        logger.warning(f"⚠️ 等待新 K 线超时（{timeout}秒）")
        return False
