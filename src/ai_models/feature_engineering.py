"""
特征工程模块
为 AI 模型提取和预处理特征

功能:
- 数据清洗和预处理
- 技术指标计算
- 统计特征提取
- 特征标准化
- 数据集构建
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple
from datetime import datetime
import logging

try:
    from loguru import logger
except ImportError:
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    logger = logging.getLogger(__name__)


class FeatureExtractor:
    """
    特征提取器
    从原始 OHLCV 数据中提取各类特征
    """
    
    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
        
        # 特征配置
        self.use_technical = self.config.get('use_technical', True)
        self.use_statistical = self.config.get('use_statistical', True)
        self.use_market_structure = self.config.get('use_market_structure', True)
        
        # ✅ P1 新增特征开关
        self.use_sentiment = self.config.get('use_sentiment', False)  # 市场情绪（需要外部数据）
        self.use_multi_timeframe = self.config.get('use_multi_timeframe', True)  # 多时间周期
        self.use_order_flow = self.config.get('use_order_flow', False)  # 订单流（需要 Level 2 数据）
        self.use_correlation = self.config.get('use_correlation', False)  # 相关性特征
        
        # 缓存
        self.feature_names: List[str] = []
        self.scalers: Dict = {}
        
        logger.info("🔧 FeatureExtractor 初始化完成")
    
    def extract_all_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        提取所有特征
        
        Args:
            df: OHLCV 数据 DataFrame
        
        Returns:
            DataFrame with all features
        """
        try:
            features_df = df.copy()
            
            # 1. 基础特征
            logger.debug("提取基础特征...")
            base_features = self._extract_base_features(features_df)
            features_df = pd.concat([features_df, base_features], axis=1)
            
            # 2. 技术指标特征
            if self.use_technical:
                logger.debug("提取技术指标特征...")
                tech_features = self._extract_technical_features(features_df)
                features_df = pd.concat([features_df, tech_features], axis=1)
            
            # 3. 统计特征
            if self.use_statistical:
                logger.debug("提取统计特征...")
                stat_features = self._extract_statistical_features(features_df)
                features_df = pd.concat([features_df, stat_features], axis=1)
            
            # 4. 市场结构特征
            if self.use_market_structure:
                logger.debug("提取市场结构特征...")
                market_features = self._extract_market_structure_features(features_df)
                features_df = pd.concat([features_df, market_features], axis=1)
            
            # ✅ P1 新增：5. 多时间周期特征
            if self.use_multi_timeframe:
                logger.debug("提取多时间周期特征...")
                mtf_features = self._extract_multi_timeframe_features(features_df)
                features_df = pd.concat([features_df, mtf_features], axis=1)
            
            # ✅ P1 新增：6. 市场情绪特征（如果有外部数据）
            if self.use_sentiment:
                logger.debug("提取市场情绪特征...")
                sentiment_features = self._extract_sentiment_features(features_df)
                features_df = pd.concat([features_df, sentiment_features], axis=1)
            
            # ✅ P1 新增：7. 订单流特征（如果有 Level 2 数据）
            if self.use_order_flow:
                logger.debug("提取订单流特征...")
                orderflow_features = self._extract_order_flow_features(features_df)
                features_df = pd.concat([features_df, orderflow_features], axis=1)
            
            # ✅ P1 新增：8. 相关性特征
            if self.use_correlation:
                logger.debug("提取相关性特征...")
                corr_features = self._extract_correlation_features(features_df)
                features_df = pd.concat([features_df, corr_features], axis=1)
            
            # 🆕 优先级 2 新增：9. 高级技术指标衍生特征
            logger.debug("提取高级技术指标特征...")
            advanced_tech_features = self._extract_advanced_technical_features(features_df)
            features_df = pd.concat([features_df, advanced_tech_features], axis=1)
            
            # 🆕 优先级 2 新增：10. 宏观经济领先指标
            logger.debug("提取宏观经济领先指标...")
            macro_leading_features = self._extract_macro_leading_indicators(features_df)
            features_df = pd.concat([features_df, macro_leading_features], axis=1)
            
            # 9. 处理缺失值
            features_df = self._handle_missing_values(features_df)
            
            # 6. 记录特征名称
            self.feature_names = [col for col in features_df.columns if col not in ['timestamp', 'open', 'high', 'low', 'close', 'volume']]
            
            logger.info(f"✅ 特征提取完成，共 {len(self.feature_names)} 个特征")
            
            return features_df
            
        except Exception as e:
            logger.error(f"特征提取失败：{e}", exc_info=True)
            return df
    
    def _extract_base_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """提取基础特征"""
        features = pd.DataFrame(index=df.index)
        
        close = df['close']
        high = df['high']
        low = df['low']
        open_price = df['open']
        # 处理 volume 可能不存在的情况
        volume = df.get('volume', pd.Series([0] * len(df), index=df.index))
        
        # 收益率
        features['returns'] = close.pct_change()
        features['log_returns'] = np.log(close / close.shift(1))
        
        # 振幅
        features['price_range'] = (high - low) / close
        
        # 实体大小
        features['body_size'] = abs(close - open_price) / close
        
        # 上下影线
        upper_wick = high - np.maximum(open_price, close)
        lower_wick = np.minimum(open_price, close) - low
        features['upper_wick_ratio'] = upper_wick / (high - low + 1e-8)
        features['lower_wick_ratio'] = lower_wick / (high - low + 1e-8)
        
        # 成交量变化（仅当 volume 存在且不为 0 时）
        if 'volume' in df.columns and volume.iloc[0] != 0:
            features['volume_change'] = volume.pct_change()
            features['volume_ma_ratio'] = volume / volume.rolling(20).mean()
        else:
            features['volume_change'] = 0
            features['volume_ma_ratio'] = 1
        
        # 价格位置
        features['high_low_position'] = (close - low.rolling(20).min()) / (high.rolling(20).max() - low.rolling(20).min() + 1e-8)
        
        return features
    
    def _extract_technical_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """提取技术指标特征"""
        features = pd.DataFrame(index=df.index)
        close = df['close']
        high = df['high']
        low = df['low']
        volume = df['volume']  # ✅ 添加 volume 变量定义
        
        try:
            # 尝试使用 ta 库
            from ta.trend import EMAIndicator, MACD, ADXIndicator, SMAIndicator
            from ta.momentum import RSIIndicator, StochasticOscillator
            from ta.volatility import BollingerBands, AverageTrueRange
            from ta.volume import OnBalanceVolumeIndicator
            
            # 趋势指标
            features['ema_20'] = EMAIndicator(close, window=20).ema_indicator()
            features['ema_50'] = EMAIndicator(close, window=50).ema_indicator()
            features['sma_20'] = SMAIndicator(close, window=20).sma_indicator()
            
            # MACD
            macd = MACD(close)
            features['macd'] = macd.macd()
            features['macd_signal'] = macd.macd_signal()
            features['macd_hist'] = macd.macd_diff()
            
            # ADX
            features['adx'] = ADXIndicator(high, low, close, window=14).adx()
            
            # 动量指标
            features['rsi'] = RSIIndicator(close, window=14).rsi()
            stoch = StochasticOscillator(high, low, close, window=14)
            features['stoch_k'] = stoch.stoch()
            features['stoch_d'] = stoch.stoch_signal()
            
            # 波动率指标
            bb = BollingerBands(close, window=20)
            features['bb_upper'] = bb.bollinger_hband()
            features['bb_lower'] = bb.bollinger_lband()
            features['bb_width'] = (bb.bollinger_hband() - bb.bollinger_lband()) / close
            
            features['atr'] = AverageTrueRange(high, low, close, window=14).average_true_range()
            
            # 成交量指标
            features['obv'] = OnBalanceVolumeIndicator(close, volume).on_balance_volume()
            
        except ImportError:
            logger.warning("ta 库未安装，使用简化技术指标")
            # Fallback: 简单计算
            features['ema_20'] = close.ewm(span=20, adjust=False).mean()
            features['ema_50'] = close.ewm(span=50, adjust=False).mean()
            features['rsi'] = self._simple_rsi(close, 14)
        
        return features
    
    def _extract_statistical_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """提取统计特征"""
        features = pd.DataFrame(index=df.index)
        close = df['close']
        returns = close.pct_change()
        
        # 滚动统计
        for window in [5, 10, 20]:
            # 均值和标准差
            features[f'rolling_mean_{window}'] = returns.rolling(window).mean()
            features[f'rolling_std_{window}'] = returns.rolling(window).std()
            
            # 偏度和峰度
            features[f'skewness_{window}'] = returns.rolling(window).skew()
            features[f'kurtosis_{window}'] = returns.rolling(window).kurt()
        
        # 自相关
        features['autocorr_1'] = returns.rolling(20).apply(lambda x: x.autocorr(lag=1) if len(x) > 2 else 0)
        
        # 波动率聚集
        features['volatility_clustering'] = (returns.rolling(5).std() > returns.rolling(20).std()).astype(int)
        
        return features
    
    def _extract_market_structure_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """提取市场结构特征"""
        features = pd.DataFrame(index=df.index)
        high = df['high']
        low = df['low']
        close = df['close']
        
        # 高低点序列
        features['higher_high'] = (high > high.shift(2)).astype(int)
        features['lower_low'] = (low < low.shift(2)).astype(int)
        
        # 支撑阻力位（简化版）
        rolling_high = high.rolling(20).max()
        rolling_low = low.rolling(20).min()
        features['distance_to_high'] = (rolling_high - close) / close
        features['distance_to_low'] = (close - rolling_low) / close
        
        # 突破信号
        features['breakout_signal'] = ((close > rolling_high.shift(1)) | (close < rolling_low.shift(1))).astype(int)
        
        # 价格区间
        features['price_range_position'] = (close - rolling_low) / (rolling_high - rolling_low + 1e-8)
        
        return features
    
    def _extract_multi_timeframe_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        ✅ P1 新增：多时间周期特征
        通过不同周期的 EMA、RSI 等指标捕捉长短周期趋势
        """
        features = pd.DataFrame(index=df.index)
        close = df['close']
        
        # 多周期 EMA（短、中、长）
        for period in [5, 10, 30, 60]:
            features[f'ema_{period}'] = close.ewm(span=period, adjust=False).mean()
        
        # EMA 斜率（趋势强度）
        for period in [10, 20, 50]:
            ema = close.ewm(span=period, adjust=False).mean()
            features[f'ema_slope_{period}'] = ema.diff() / (ema + 1e-8)
        
        # 多周期 RSI
        for period in [7, 14, 21]:
            delta = close.diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
            rs = gain / (loss + 1e-8)
            features[f'rsi_{period}'] = 100 - (100 / (1 + rs))
        
        # 周期共振（短期和长期趋势是否一致）
        ema_short = close.ewm(span=5, adjust=False).mean()
        ema_long = close.ewm(span=50, adjust=False).mean()
        features['trend_alignment'] = ((ema_short > ema_long) & (ema_short.diff() > 0)).astype(int)
        
        # 价格相对不同周期均线的位置
        for period in [20, 50, 100]:
            sma = close.rolling(period).mean()
            features[f'price_vs_sma_{period}'] = (close - sma) / (sma + 1e-8)
        
        return features
    
    def _extract_sentiment_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        ✅ P1 新增：市场情绪特征
        注：需要外部数据源（新闻、社交媒体等）
        当前使用价格衍生指标作为代理
        """
        features = pd.DataFrame(index=df.index)
        close = df['close']
        volume = df.get('volume', pd.Series(index=df.index))
        
        # 价格动量（短期情绪）
        features['momentum_5'] = close.pct_change(5)
        features['momentum_10'] = close.pct_change(10)
        
        # 成交量变化（情绪强度）
        if not volume.empty:
            vol_ma = volume.rolling(20).mean()
            features['volume_ratio'] = volume / (vol_ma + 1e-8)
            features['volume_acceleration'] = volume.diff().diff()
        
        # 波动率指数代理（VIX 类似指标）
        returns = close.pct_change()
        features['realized_volatility'] = returns.rolling(20).std() * np.sqrt(252)
        
        # 恐慌/贪婪指标（基于价格和成交量）
        price_change = close.pct_change(5)
        vol_change = volume.pct_change(5) if not volume.empty else pd.Series(0, index=df.index)
        features['fear_greed_index'] = (price_change * 0.6 + vol_change * 0.4).rolling(10).mean()
        
        return features
    
    def _extract_order_flow_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        ✅ P1 新增：订单流特征
        注：需要 Level 2 数据（买卖盘深度）
        当前使用 OHLC 衍生的代理指标
        """
        features = pd.DataFrame(index=df.index)
        high = df['high']
        low = df['low']
        close = df['close']
        open_price = df['open']
        volume = df.get('volume', pd.Series(index=df.index))
        
        # 买卖压力（基于 K 线形态）
        body = close - open_price
        upper_shadow = high - close.where(close > open_price, open_price)
        lower_shadow = close.where(close < open_price, open_price) - low
        
        features['buying_pressure'] = body / (high - low + 1e-8)
        features['selling_pressure'] = -body / (high - low + 1e-8)
        features['upper_shadow_ratio'] = upper_shadow / (high - low + 1e-8)
        features['lower_shadow_ratio'] = lower_shadow / (high - low + 1e-8)
        
        # 成交量分布（简化版）
        if not volume.empty:
            # VWAP 偏离
            typical_price = (high + low + close) / 3
            vwap = (typical_price * volume).rolling(20).sum() / volume.rolling(20).sum()
            features['vwap_deviation'] = (close - vwap) / (vwap + 1e-8)
            
            # 成交量不平衡
            features['volume_imbalance'] = volume.diff() / (volume + 1e-8)
        
        return features
    
    def _extract_correlation_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        ✅ P1 新增：相关性特征
        注：需要其他品种的数据
        当前使用单一品种的自相关和交叉相关
        """
        features = pd.DataFrame(index=df.index)
        close = df['close']
        returns = close.pct_change()
        
        # 自相关性
        for lag in [1, 2, 5, 10]:
            features[f'autocorr_lag{lag}'] = returns.rolling(20).apply(
                lambda x: x.autocorr(lag=lag) if len(x.dropna()) > lag else 0,
                raw=False
            )
        
        # 收益率偏度和峰度（分布特征）
        for window in [10, 20, 50]:
            features[f'skewness_{window}'] = returns.rolling(window).skew()
            features[f'kurtosis_{window}'] = returns.rolling(window).kurt()
        
        # 高低点相关性
        high = df['high']
        low = df['low']
        features['high_low_correlation'] = high.rolling(20).corr(low)
        
        return features
    
    def _extract_advanced_technical_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        🆕 优先级 2 新增：高级技术指标衍生特征
        包含 RSI 背离、MACD 变化率、BB 宽度、波动率制度等
        """
        features = pd.DataFrame(index=df.index)
        close = df['close']
        high = df['high']
        low = df['low']
        volume = df.get('volume', pd.Series(index=df.index))
        
        # 1. RSI 背离信号
        try:
            from ta.momentum import RSIIndicator
            rsi = RSIIndicator(close, window=14).rsi()
            
            # 价格创新高但 RSI 未创新高（看跌背离）
            price_high = close.rolling(20).max()
            rsi_high = rsi.rolling(20).max()
            features['rsi_bearish_divergence'] = ((close >= price_high.shift(1)) & (rsi < rsi_high.shift(1))).astype(int)
            
            # 价格创新低但 RSI 未创新低（看涨背离）
            price_low = close.rolling(20).min()
            rsi_low = rsi.rolling(20).min()
            features['rsi_bullish_divergence'] = ((close <= price_low.shift(1)) & (rsi > rsi_low.shift(1))).astype(int)
            
            # 综合背离信号
            features['rsi_divergence_signal'] = features['rsi_bullish_divergence'] - features['rsi_bearish_divergence']
        except ImportError:
            features['rsi_divergence_signal'] = 0
        
        # 2. MACD 柱状图变化率
        try:
            from ta.trend import MACD
            macd = MACD(close)
            macd_hist = macd.macd_diff()
            
            # MACD 柱状图的变化率（加速度）
            features['macd_hist_change'] = macd_hist.diff()
            features['macd_hist_acceleration'] = macd_hist.diff().diff()
            
            # MACD 柱状图的斜率
            features['macd_hist_slope'] = macd_hist.rolling(5).apply(
                lambda x: np.polyfit(range(len(x)), x, 1)[0] if len(x.dropna()) > 2 else 0,
                raw=False
            )
        except ImportError:
            features['macd_hist_change'] = 0
            features['macd_hist_acceleration'] = 0
            features['macd_hist_slope'] = 0
        
        # 3. Bollinger Bands 宽度（波动率指标）
        try:
            from ta.volatility import BollingerBands
            bb = BollingerBands(close, window=20)
            bb_width = (bb.bollinger_hband() - bb.bollinger_lband()) / close
            
            # BB 宽度的百分位（相对历史波动率）
            features['bb_width_percentile'] = bb_width.rolling(50).rank(pct=True)
            
            # BB 宽度的变化率
            features['bb_width_change'] = bb_width.diff()
            
            # 波动率扩张/收缩
            features['volatility_expansion'] = (bb_width > bb_width.rolling(20).mean()).astype(int)
        except ImportError:
            features['bb_width_percentile'] = 0
            features['bb_width_change'] = 0
            features['volatility_expansion'] = 0
        
        # 4. 波动率制度识别（高/中/低）
        returns = close.pct_change()
        realized_vol = returns.rolling(20).std() * np.sqrt(252)
        
        # 波动率分位数
        features['volatility_regime'] = realized_vol.rolling(100).rank(pct=True)
        
        # 波动率状态（0=低, 1=中, 2=高）
        vol_low = realized_vol.quantile(0.33)
        vol_high = realized_vol.quantile(0.67)
        features['volatility_state'] = pd.cut(
            realized_vol,
            bins=[-np.inf, vol_low, vol_high, np.inf],
            labels=[0, 1, 2]
        ).astype(float)
        
        # 波动率转换信号
        features['volatility_regime_change'] = (features['volatility_state'].diff() != 0).astype(int)
        
        return features
    
    def _extract_macro_leading_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        🆕 优先级 2 新增：宏观经济领先指标
        注：真实数据需要外部 API，当前使用模拟/代理指标
        """
        features = pd.DataFrame(index=df.index)
        close = df['close']
        
        # 1. PMI 制造业指数代理（基于价格动量）
        # PMI > 50 表示扩张，< 50 表示收缩
        price_momentum = close.pct_change(20) * 100 + 50  # 映射到 0-100 范围
        features['pmi_manufacturing_proxy'] = price_momentum.clip(30, 70)
        
        # 2. 初请失业金人数代理（基于波动率）
        # 高波动率通常对应经济不确定性增加
        returns = close.pct_change()
        volatility = returns.rolling(20).std() * np.sqrt(252) * 100
        features['initial_claims_proxy'] = volatility.clip(10, 50)
        
        # 3. 消费者信心指数代理（基于趋势强度）
        ema_short = close.ewm(span=10, adjust=False).mean()
        ema_long = close.ewm(span=50, adjust=False).mean()
        trend_strength = (ema_short - ema_long) / ema_long * 100 + 100  # 映射到 0-200
        features['consumer_confidence_proxy'] = trend_strength.clip(50, 150)
        
        return features
    
    def _simple_rsi(self, series: pd.Series, period: int = 14) -> pd.Series:
        """简单 RSI 计算（fallback）"""
        delta = series.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / (loss + 1e-8)
        return 100 - (100 / (1 + rs))
    
    def _handle_missing_values(self, df: pd.DataFrame) -> pd.DataFrame:
        """处理缺失值"""
        # 向前填充（新版 pandas 语法）
        df = df.ffill()
        # 向后填充（处理开头的 NaN）
        df = df.bfill()
        # 最后用 0 填充
        df = df.fillna(0)
        
        # 处理无穷大
        df = df.replace([np.inf, -np.inf], 0)
        
        return df
    
    def normalize_features(self, df: pd.DataFrame, method: str = 'zscore') -> pd.DataFrame:
        """
        特征标准化
        
        Args:
            df: 特征 DataFrame
            method: 'zscore', 'minmax', 'robust'
        
        Returns:
            标准化后的 DataFrame
        """
        normalized = df.copy()
        feature_cols = self.feature_names
        
        for col in feature_cols:
            if col not in normalized.columns:
                continue
            
            if method == 'zscore':
                # Z-Score 标准化
                mean = normalized[col].mean()
                std = normalized[col].std()
                normalized[col] = (normalized[col] - mean) / (std + 1e-8)
                
            elif method == 'minmax':
                # Min-Max 归一化
                min_val = normalized[col].min()
                max_val = normalized[col].max()
                normalized[col] = (normalized[col] - min_val) / (max_val - min_val + 1e-8)
                
            elif method == 'robust':
                # Robust 标准化（对异常值鲁棒）
                median = normalized[col].median()
                iqr = normalized[col].quantile(0.75) - normalized[col].quantile(0.25)
                normalized[col] = (normalized[col] - median) / (iqr + 1e-8)
        
        logger.info(f"✅ 特征标准化完成 (method={method})")
        return normalized
    
    def get_feature_importance(self, df: pd.DataFrame, target: pd.Series) -> pd.DataFrame:
        """
        计算特征重要性（基于相关性）
        
        Args:
            df: 特征 DataFrame
            target: 目标变量（如未来收益率）
        
        Returns:
            特征重要性排序 DataFrame
        """
        importance_data = []
        
        for col in self.feature_names:
            if col not in df.columns:
                continue
            
            # 计算与目标的相关性
            corr = df[col].corr(target)
            importance_data.append({
                'feature': col,
                'correlation': abs(corr),
                'direction': 1 if corr > 0 else -1
            })
        
        importance_df = pd.DataFrame(importance_data)
        importance_df = importance_df.sort_values('correlation', ascending=False)
        
        return importance_df


class DatasetBuilder:
    """
    数据集构建器
    用于创建训练/测试数据集
    """
    
    def __init__(self, feature_extractor: FeatureExtractor):
        self.feature_extractor = feature_extractor
    
    def build_dataset(
        self,
        df: pd.DataFrame,
        target_col: str = 'future_return',
        lookback: int = 20,
        train_ratio: float = 0.8
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """
        构建训练和测试数据集
        
        Args:
            df: 原始 OHLCV 数据
            target_col: 目标列名
            lookback: 回看窗口长度
            train_ratio: 训练集比例
        
        Returns:
            (X_train, X_test, y_train, y_test)
        """
        # 1. 提取特征
        features_df = self.feature_extractor.extract_all_features(df)
        
        # 2. 创建目标变量（未来 N 期收益率）
        if target_col == 'future_return':
            features_df['target'] = features_df['close'].shift(-lookback).pct_change(lookback)
        
        # 3. 删除包含目标的行
        features_df = features_df.dropna()
        
        # 4. 准备特征矩阵
        feature_cols = self.feature_extractor.feature_names
        X = features_df[feature_cols].values
        y = features_df['target'].values
        
        # 5. 分割训练测试集
        split_idx = int(len(X) * train_ratio)
        
        X_train, X_test = X[:split_idx], X[split_idx:]
        y_train, y_test = y[:split_idx], y[split_idx:]
        
        logger.info(f"✅ 数据集构建完成")
        logger.info(f"   训练集：{X_train.shape}, 测试集：{X_test.shape}")
        logger.info(f"   特征数：{len(feature_cols)}")
        
        return X_train, X_test, y_train, y_test
    
    def create_sequences(
        self,
        X: np.ndarray,
        y: np.ndarray,
        seq_length: int = 20
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        创建序列数据（用于 LSTM）
        
        Args:
            X: 特征矩阵
            y: 目标向量
            seq_length: 序列长度
        
        Returns:
            (X_sequences, y_sequences)
        """
        X_seq, y_seq = [], []
        
        for i in range(len(X) - seq_length):
            X_seq.append(X[i:i + seq_length])
            y_seq.append(y[i + seq_length])
        
        return np.array(X_seq), np.array(y_seq)


# 便利函数
def extract_features(df: pd.DataFrame, config: Dict = None) -> pd.DataFrame:
    """快速提取特征的便利函数"""
    extractor = FeatureExtractor(config)
    return extractor.extract_all_features(df)


def get_feature_dimension(config: Dict = None) -> int:
    """
    获取特征维度 - 统一计算方法

    通过模拟数据提取特征，计算实际的特征数量。
    用于校验模型 input_dim 配置与特征工程输出维度是否匹配。

    Args:
        config: FeatureExtractor 配置字典

    Returns:
        特征维度数量
    """
    extractor = FeatureExtractor(config or {})
    # 创建模拟 OHLCV 数据（至少 120 行以满足所有指标计算）
    n_rows = 150
    np.random.seed(42)
    df_sample = pd.DataFrame({
        'timestamp': pd.date_range('2020-01-01', periods=n_rows, freq='H'),
        'open': np.random.randn(n_rows) * 0.1 + 100,
        'high': np.random.randn(n_rows) * 0.1 + 101,
        'low': np.random.randn(n_rows) * 0.1 + 99,
        'close': np.random.randn(n_rows) * 0.1 + 100,
    })
    # 添加随机成交量
    df_sample['volume'] = np.random.randint(1000, 10000, n_rows)

    try:
        features_df = extractor.extract_all_features(df_sample)
        n_features = len(extractor.feature_names)
        logger.info(f"📐 特征维度计算结果: {n_features} (配置: {config})")
        return n_features
    except Exception as e:
        logger.warning(f"⚠️ 特征维度计算失败: {e}，返回默认值 60")
        return 60


def validate_feature_dimension(actual_n_features: int, configured_input_dim: int, model_name: str = "") -> bool:
    """
    验证实际特征维度与模型配置维度是否匹配

    Args:
        actual_n_features: 实际输入数据的特征数
        configured_input_dim: 模型配置的 input_dim
        model_name: 模型名称（用于日志）

    Returns:
        True 如果匹配，否则 False
    """
    if actual_n_features != configured_input_dim:
        logger.warning(
            f"⚠️ {model_name} 特征维度不匹配！"
            f"实际={actual_n_features}, 配置={configured_input_dim}"
        )
        return False
    return True
