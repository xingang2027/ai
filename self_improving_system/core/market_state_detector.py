"""
📊 Advanced Market State Detector - 增强版市场状态检测器

基于多维度技术指标识别市场体制：
- trending_up: 上升趋势
- trending_down: 下降趋势  
- ranging_low_vol: 低波动震荡
- ranging_high_vol: 高波动震荡
- volatile: 极端波动

使用ADX、ATR、价格动量等指标进行综合判断
"""

from typing import Dict, Optional
import numpy as np
import pandas as pd
from loguru import logger

try:
    import MetaTrader5 as mt5
except ImportError:
    logger.warning("⚠️ MetaTrader5未安装，使用模拟数据")
    mt5 = None


class AdvancedMarketStateDetector:
    """增强版市场状态检测器"""
    
    def __init__(self, symbol: str = 'XAUUSD'):
        self.symbol = symbol
        self.last_regime = None
        self.regime_history = []
        
        logger.info(f"✅ AdvancedMarketStateDetector初始化完成 - Symbol: {symbol}")
    
    def identify_regime(self, market_data: Optional[Dict] = None) -> Dict:
        """
        识别市场体制
        
        Args:
            market_data: 可选的市场数据字典，如果为None则从MT5获取
            
        Returns:
            {
                'regime': str,              # 市场体制
                'confidence': float,        # 置信度 0-1
                'features': {               # 特征值
                    'adx': float,
                    'atr_normalized': float,
                    'trend_direction': str,
                    'volatility_level': str
                },
                'timestamp': str
            }
        """
        try:
            # 获取市场数据
            if market_data is None:
                market_data = self._fetch_market_data()
            
            # ✅ 修复：处理字典格式的市场数据
            df = None
            if isinstance(market_data, dict):
                # 如果是字典，尝试从'H1'或'5M'键中获取DataFrame
                if 'H1' in market_data and hasattr(market_data['H1'], '__len__'):
                    df = market_data['H1']
                elif '5M' in market_data and hasattr(market_data['5M'], '__len__'):
                    df = market_data['5M']
                elif 'data' in market_data:
                    df = market_data['data']
            elif hasattr(market_data, '__len__'):
                # 如果直接是DataFrame或数组
                df = pd.DataFrame(market_data) if not isinstance(market_data, pd.DataFrame) else market_data
            
            if df is None or len(df) < 50:
                logger.warning(f"⚠️ 市场数据不足 (当前: {len(df) if df is not None else 0}根)，返回unknown状态")
                return self._create_unknown_regime()
            
            # ✅ 已在上文创建df，无需重复转换
            # df = pd.DataFrame(market_data)
            
            # 计算关键指标
            features = self._calculate_features(df)
            
            # 判断市场体制
            regime, confidence = self._classify_regime(features)
            
            # 记录历史
            self.last_regime = regime
            self.regime_history.append({
                'timestamp': pd.Timestamp.now(),
                'regime': regime,
                'confidence': confidence
            })
            
            # 保持最近100条记录
            if len(self.regime_history) > 100:
                self.regime_history = self.regime_history[-100:]
            
            result = {
                'regime': regime,
                'confidence': confidence,
                'features': features,
                'timestamp': pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')
            }
            
            logger.info(
                f"📊 市场状态识别: {regime} (置信度: {confidence:.2f}, "
                f"ADX: {features['adx']:.1f}, ATR: {features['atr_points']:.0f}点)"
            )
            
            return result
            
        except Exception as e:
            logger.error(f"❌ 市场状态识别失败: {e}")
            return self._create_unknown_regime()
    
    def _fetch_market_data(self) -> Optional[pd.DataFrame]:
        """从MT5获取市场数据"""
        if mt5 is None:
            logger.warning("⚠️ MT5不可用")
            return None
        
        try:
            # ✅ 关键修复：重置MT5连接，确保获取K线数据而非tick数据
            logger.info(f"🔄 重置MT5连接以获取{self.symbol}数据...")
            mt5.shutdown()
            import time
            time.sleep(0.5)
            
            if not mt5.initialize():
                logger.error("❌ MT5初始化失败")
                return None
            
            # 重新登录（使用当前账户）
            account_info = mt5.account_info()
            if account_info:
                login = account_info.login
                server = account_info.server
                logger.info(f"🔐 重新登录: {login}@{server}")
                authorized = mt5.login(int(login), password=None, server=server)
                if not authorized:
                    logger.warning(f"⚠️ 登录失败: {mt5.last_error()}")
            
            logger.info("✅ MT5重置完成")
            
            # 确保品种已选择
            if not mt5.symbol_select(self.symbol, True):
                logger.error(f"❌ 无法选择品种{self.symbol}")
                return None
            
            rates = mt5.copy_rates_from_pos(
                self.symbol, 
                mt5.TIMEFRAME_H1, 
                0, 
                100
            )
            
            # ✅ 验证数据类型
            if rates is not None and len(rates) > 0:
                if 'open' not in rates.dtype.names:
                    logger.warning(f"⚠️ 返回的是tick数据而非K线数据: {rates.dtype.names}")
                    return None
                logger.info(f"✅ 成功获取{len(rates)}根K线数据")
            
            if rates is None or len(rates) < 50:
                return None
            
            return pd.DataFrame(rates)
            
        except Exception as e:
            logger.error(f"❌ 获取MT5数据失败: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return None
    
    def _calculate_features(self, df: pd.DataFrame) -> Dict:
        """计算市场特征"""
        
        high = df['high']
        low = df['low']
        close = df['close']
        
        # 1. 计算ADX (14周期)
        adx = self._calculate_adx(df, period=14)
        
        # 2. 计算ATR (14周期)
        atr = self._calculate_atr(df, period=14)
        
        # 3. 归一化ATR (相对于当前价格)
        current_price = close.iloc[-1]
        atr_normalized = atr / current_price if current_price > 0 else 0
        
        # 4. ATR点数
        point = 0.01 if 'XAU' in self.symbol else 0.00001
        atr_points = atr / point
        
        # 5. 趋势方向 (+DI vs -DI)
        plus_di, minus_di = self._calculate_di(df, period=14)
        
        if plus_di > minus_di:
            trend_direction = 'up'
        elif minus_di > plus_di:
            trend_direction = 'down'
        else:
            trend_direction = 'sideways'
        
        # 6. 波动率等级
        if atr_normalized < 0.005:
            volatility_level = 'low'
        elif atr_normalized < 0.015:
            volatility_level = 'medium'
        else:
            volatility_level = 'high'
        
        return {
            'adx': float(adx),
            'atr': float(atr),
            'atr_normalized': float(atr_normalized),
            'atr_points': float(atr_points),
            'trend_direction': trend_direction,
            'volatility_level': volatility_level,
            'plus_di': float(plus_di),
            'minus_di': float(minus_di)
        }
    
    def _calculate_adx(self, df: pd.DataFrame, period: int = 14) -> float:
        """计算ADX指标"""
        try:
            high = df['high']
            low = df['low']
            close = df['close']
            
            # 计算+DM和-DM
            plus_dm = high.diff()
            minus_dm = -low.diff()
            plus_dm[plus_dm < 0] = 0
            minus_dm[minus_dm < 0] = 0
            
            # 当同时为正时设为0
            plus_dm[(plus_dm > 0) & (minus_dm > 0)] = 0
            minus_dm[(plus_dm > 0) & (minus_dm > 0)] = 0
            
            # 计算TR
            tr1 = high - low
            tr2 = abs(high - close.shift(1))
            tr3 = abs(low - close.shift(1))
            tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
            
            # Wilder's smoothing
            atr = tr.ewm(alpha=1/period, min_periods=period).mean()
            plus_di = 100 * (plus_dm.ewm(alpha=1/period).mean() / atr)
            minus_di = 100 * (minus_dm.ewm(alpha=1/period).mean() / atr)
            
            # 计算DX和ADX
            dx = 100 * abs(plus_di - minus_di) / (plus_di + minus_di)
            adx = dx.ewm(alpha=1/period, min_periods=period).mean()
            
            latest_adx = float(adx.iloc[-1])
            
            if pd.isna(latest_adx):
                return 0.0
            
            return latest_adx
            
        except Exception as e:
            logger.error(f"❌ ADX计算失败: {e}")
            return 0.0
    
    def _calculate_atr(self, df: pd.DataFrame, period: int = 14) -> float:
        """计算ATR指标（使用EMA）"""
        try:
            high = df['high']
            low = df['low']
            close = df['close']
            
            # 计算TR
            tr1 = high - low
            tr2 = abs(high - close.shift(1))
            tr3 = abs(low - close.shift(1))
            tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
            
            # 使用EMA计算ATR
            atr = tr.ewm(alpha=1/period, min_periods=period).mean()
            latest_atr = float(atr.iloc[-1])
            
            if pd.isna(latest_atr):
                return 0.0
            
            return latest_atr
            
        except Exception as e:
            logger.error(f"❌ ATR计算失败: {e}")
            return 0.0
    
    def _calculate_di(self, df: pd.DataFrame, period: int = 14) -> tuple:
        """计算+DI和-DI"""
        try:
            high = df['high']
            low = df['low']
            close = df['close']
            
            # 计算+DM和-DM
            plus_dm = high.diff()
            minus_dm = -low.diff()
            plus_dm[plus_dm < 0] = 0
            minus_dm[minus_dm < 0] = 0
            plus_dm[(plus_dm > 0) & (minus_dm > 0)] = 0
            minus_dm[(plus_dm > 0) & (minus_dm > 0)] = 0
            
            # 计算TR
            tr1 = high - low
            tr2 = abs(high - close.shift(1))
            tr3 = abs(low - close.shift(1))
            tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
            
            # Wilder's smoothing
            atr = tr.ewm(alpha=1/period, min_periods=period).mean()
            plus_di = 100 * (plus_dm.ewm(alpha=1/period).mean() / atr)
            minus_di = 100 * (minus_dm.ewm(alpha=1/period).mean() / atr)
            
            latest_plus_di = float(plus_di.iloc[-1])
            latest_minus_di = float(minus_di.iloc[-1])
            
            if pd.isna(latest_plus_di):
                latest_plus_di = 0.0
            if pd.isna(latest_minus_di):
                latest_minus_di = 0.0
            
            return latest_plus_di, latest_minus_di
            
        except Exception as e:
            logger.error(f"❌ DI计算失败: {e}")
            return 0.0, 0.0
    
    def _classify_regime(self, features: Dict) -> tuple:
        """
        分类市场体制
        
        Returns:
            (regime, confidence)
        """
        adx = features['adx']
        trend_dir = features['trend_direction']
        vol_level = features['volatility_level']
        
        # 规则-based分类
        if adx < 20:
            # 无趋势或弱趋势 - 震荡市
            if vol_level == 'low':
                regime = 'ranging_low_vol'
                confidence = 0.75
            else:
                regime = 'ranging_high_vol'
                confidence = 0.70
        
        elif adx >= 25:
            # 明确趋势
            if trend_dir == 'up':
                regime = 'trending_up'
                confidence = min(0.95, 0.60 + (adx - 25) * 0.01)
            elif trend_dir == 'down':
                regime = 'trending_down'
                confidence = min(0.95, 0.60 + (adx - 25) * 0.01)
            else:
                # ADX高但方向不明 - 过渡期
                regime = 'volatile'
                confidence = 0.65
        
        else:
            # ADX在20-25之间 - 过渡期
            regime = 'volatile'
            confidence = 0.55
        
        return regime, confidence
    
    def _create_unknown_regime(self) -> Dict:
        """创建未知状态"""
        return {
            'regime': 'unknown',
            'confidence': 0.0,
            'features': {
                'adx': 0.0,
                'atr_normalized': 0.0,
                'trend_direction': 'unknown',
                'volatility_level': 'unknown'
            },
            'timestamp': pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')
        }
    
    def get_regime_history(self, last_n: int = 10) -> list:
        """获取最近的市场状态历史"""
        return self.regime_history[-last_n:]
