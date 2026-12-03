"""
模型集成模块
将深度学习模型（LSTM、CNN、RL）与多智能体系统融合

功能:
- 多模型投票机制
- 置信度加权融合
- AI 增强型 Agent
- 在线学习更新
"""

import os
import numpy as np
from typing import Dict, List, Optional, Tuple
from datetime import datetime
import logging

try:
    from loguru import logger
except ImportError:
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    logger = logging.getLogger(__name__)


class ModelEnsemble:
    """
    模型集成器
    融合 LSTM、CNN、RL 和规则系统的预测
    """
    
    def __init__(self, config: Dict = None):
        self.config = config or {}
        
        # 【优化】权重配置 - 根据真实数据测试结果调整
        # ⚠️ CNN 权重默认置 0：当前 CNN checkpoint 在真实特征输入下恒定输出同一类别
        #    （Outside Bar, conf=1.000），对融合无信息量，待特征标准化/重训后再启用
        self.weights = {
            'LSTM': self.config.get('lstm_weight', 0.45),      # 趋势预测（略降，因为置信度较低）
            'CNN': self.config.get('cnn_weight', 0.0),         # 形态识别（当前退化，已禁用）
            'RL': self.config.get('rl_weight', 0.15),          # 仓位优化（保持）
            'Rule_Technical': self.config.get('rule_technical_weight', 0.10)  # ✅ P0-2: 启用规则技术分析
        }
        
        # ✅ 输入特征是否做 z-score 标准化（模型训练时使用标准化输入）
        self.normalize_features = self.config.get('normalize_features', True)
        
        # 置信度阈值（✅ 降低到 0.45，提高信号灵敏度）
        self.min_confidence = self.config.get('min_confidence', 0.45)
        self.consensus_threshold = self.config.get('consensus_threshold', 0.25)  # ✅ 降低到 25%，允许少数派决策
        
        # ✅ P1 新增：动态权重配置
        self.use_dynamic_weights = self.config.get('use_dynamic_weights', True)
        self.weight_update_window = self.config.get('weight_update_window', 50)  # 每 N 次预测更新一次权重
        self.weight_smoothing = self.config.get('weight_smoothing', 0.7)  # 平滑因子（0-1，越大越稳定）
        
        # 模型实例（延迟加载）
        self.lstm_model = None
        self.cnn_model = None
        self.rl_optimizer = None
        
        # 历史记录
        self.prediction_history = []
        self.performance_stats = {
            'total_predictions': 0,
            'accurate_predictions': 0,
            'accuracy_rate': 0.0
        }
        
        # ✅ P1 新增：各模型的近期表现记录
        self.model_recent_performance = {
            'LSTM': {'correct': 0, 'total': 0, 'window': []},
            'CNN': {'correct': 0, 'total': 0, 'window': []},
            'RL': {'rewards': [], 'avg_reward': 0}
        }
        
        # 基础权重（用于平滑）
        self.base_weights = self.weights.copy()
        
        logger.info("🔮 ModelEnsemble 初始化完成")
        if self.use_dynamic_weights:
            logger.info(f"✅ 动态权重已启用 (窗口={self.weight_update_window}, 平滑={self.weight_smoothing})")
    
    def load_models(self, lstm_path: str = None, cnn_path: str = None, rl_path: str = None):
        """
        加载训练好的模型
        
        Args:
            lstm_path: LSTM 模型文件路径
            cnn_path: CNN 模型文件路径
            rl_path: RL 优化器文件路径
        """
        # 独立加载每个模型，避免一个失败影响其他
        if lstm_path:
            try:
                from src.ai_models.lstm_trend_predictor import LSTMTrendPredictor
                self.lstm_model = LSTMTrendPredictor.load(lstm_path)
                logger.info(f"✅ LSTM 模型已加载：{lstm_path}")
            except Exception as e:
                logger.error(f"❌ LSTM 加载失败：{e}")
        
        if cnn_path:
            # cnn_path 可以是单个路径，也可以是按优先级排好的候选列表
            cnn_candidates = cnn_path if isinstance(cnn_path, (list, tuple)) else [cnn_path]
            try:
                from src.ai_models.cnn_pattern_recognizer import CNNPatternRecognizer
            except Exception as e:
                logger.error(f"❌ CNN 模块导入失败：{e}")
                CNNPatternRecognizer = None

            if CNNPatternRecognizer is not None:
                errors = []
                for candidate in cnn_candidates:
                    if not candidate:
                        continue
                    try:
                        self.cnn_model = CNNPatternRecognizer.load(candidate)
                        logger.info(f"✅ CNN 模型已加载：{candidate}")
                        break
                    except Exception as e:
                        first_line = str(e).splitlines()[0] if str(e) else type(e).__name__
                        errors.append(f"{os.path.basename(candidate)} -> {first_line}")
                        logger.warning(f"⚠️  CNN 候选不兼容，尝试下一个：{os.path.basename(candidate)}")

                if self.cnn_model is None:
                    logger.warning("⚠️  CNN 加载失败：所有候选 checkpoint 均与当前网络结构不兼容")
                    for err in errors:
                        logger.warning(f"   - {err}")
        
        if rl_path:
            try:
                from src.ai_models.reinforcement_learning import PositionOptimizer
                self.rl_optimizer = PositionOptimizer()
                self.rl_optimizer.agent.load(rl_path)
                logger.info(f"✅ RL 优化器已加载：{rl_path}")
            except Exception as e:
                logger.error(f"❌ RL 加载失败：{e}")
        
        if not any([lstm_path, cnn_path, rl_path]):
            logger.warning("⚠️ 未加载任何模型，使用默认配置")
    
    def _normalize_features(self, features_array: np.ndarray) -> np.ndarray:
        """
        按列做 z-score 标准化（在传入窗口内统计）
        
        背景：特征原始量级跨度极大（价格 ~4000、成交量、指标倍数等），
        直接输入 LSTM/CNN 会让网络激活值饱和、softmax 退化为恒定输出。
        
        Args:
            features_array: [时间步, 特征数] 的原始特征
        
        Returns:
            标准化后的特征，裁剪到 ±10 防止极端值
        """
        mu = np.nanmean(features_array, axis=0)
        sd = np.nanstd(features_array, axis=0)
        
        # ✅ 剔除时间戳/序列号等非特征列：epoch 时间戳量级 ~1.7e9，与任何真实指标都不在同一量级
        valid = np.abs(mu) < 1e8
        if not np.all(valid):
            dropped = int((~valid).sum())
            logger.info(f"🔧 特征标准化：剔除 {dropped} 个非特征列（疑似时间戳/序列号）")
            features_array = features_array[:, valid]
            mu = mu[valid]
            sd = sd[valid]
        
        # 常数列（std=0）或非有限值不参与缩放
        mu = np.where(np.isfinite(mu), mu, 0.0)
        sd = np.where(np.isfinite(sd) & (sd > 0), sd, 1.0)
        
        normalized = (features_array - mu) / sd
        return np.clip(normalized, -10.0, 10.0).astype(np.float32)
    
    def predict(self, market_data: Dict, features: np.ndarray, 
                ohlc_data: np.ndarray = None, account_info: Dict = None) -> Dict:
        """
        综合预测
        
        Args:
            market_data: 市场数据（多周期 K 线）
            features: 提取的特征
            ohlc_data: OHLC 数据（用于 CNN）
            account_info: 账户信息（用于 RL）
        
        Returns:
            {
                'direction': int (-1/0/1),
                'confidence': float,
                'position_size': float,
                'model_votes': dict,
                'reasoning': str
            }
        """
        votes = {}
        confidences = {}
        
        # 统一准备特征数据数组（供 LSTM 和 CNN 共用）
        features_array = None
        if features is not None:
            if hasattr(features, 'select_dtypes'):
                numeric_cols = features.select_dtypes(include=[np.number]).columns
                features_array = features[numeric_cols].values
            elif hasattr(features, 'values'):
                features_array = features.values
            else:
                features_array = np.asarray(features)
            
            features_array = np.asarray(features_array, dtype=np.float32)
            
            if np.any(np.isnan(features_array)) or np.any(np.isinf(features_array)):
                logger.warning("⚠️ 特征数据包含 NaN/Inf，已替换为 0")
                features_array = np.nan_to_num(features_array, nan=0.0, posinf=0.0, neginf=0.0)
            
            # ✅ 特征标准化：模型训练时使用标准化输入，直接喂原始量级会使 softmax 饱和
            if self.normalize_features and features_array.size > 0:
                features_array = self._normalize_features(features_array)
        
        # 1. LSTM 趋势预测
        if self.lstm_model is not None and features_array is not None:
            try:
                import torch
                
                # 准备序列数据 - 适配 LSTM 模型期望的 60 特征维度
                lstm_input_size = getattr(self.lstm_model, 'input_size', 60)
                seq_data = features_array[-20:, :lstm_input_size]  # 最近 20 个时间步, 60 个特征
                
                # 如果特征不足，用0填充
                if seq_data.shape[1] < lstm_input_size:
                    padding = np.zeros((seq_data.shape[0], lstm_input_size - seq_data.shape[1]), dtype=np.float32)
                    seq_data = np.hstack([seq_data, padding])
                
                # 转换为 torch tensor
                if not isinstance(seq_data, torch.Tensor):
                    seq_tensor = torch.FloatTensor(seq_data)
                else:
                    seq_tensor = seq_data.float()
                
                # 直接使用 LSTMTrendPredictor 的 predict 方法
                direction, confidence = self.lstm_model.predict(seq_tensor)
                
                votes['LSTM'] = direction
                confidences['LSTM'] = confidence
                
                logger.debug(f"LSTM 预测：direction={direction}, conf={confidence:.2f}")
            except Exception as e:
                logger.warning(f"LSTM 预测失败：{e}")
                import traceback
                logger.debug(traceback.format_exc())
                votes['LSTM'] = 0
                confidences['LSTM'] = 0.5
        
        # 2. CNN 形态识别 - 使用特征数据适配 20 通道输入
        if self.cnn_model is not None and features_array is not None:
            try:
                import torch
                # 准备 CNN 输入: 50 时间步 × 20 特征通道
                cnn_input_channels = self.cnn_model.conv1.in_channels if hasattr(self.cnn_model, 'conv1') else 20
                cnn_seq_len = 50
                
                # 使用特征数据的最近 50 行 × 前 20 列
                if features_array.shape[0] >= cnn_seq_len:
                    cnn_data = features_array[-cnn_seq_len:, :cnn_input_channels].copy()
                else:
                    # 不足则填充
                    cnn_data = np.zeros((cnn_seq_len, cnn_input_channels), dtype=np.float32)
                    avail_rows = features_array.shape[0]
                    avail_cols = min(features_array.shape[1], cnn_input_channels)
                    cnn_data[-avail_rows:, :avail_cols] = features_array[-avail_rows:, :avail_cols]
                
                pattern_name, confidence = self.cnn_model.predict_pattern(cnn_data)
                
                # 将形态转换为信号
                pattern_signal = self._pattern_to_signal(pattern_name)
                votes['CNN'] = pattern_signal
                confidences['CNN'] = confidence
                
                logger.debug(f"CNN 识别：{pattern_name} (conf={confidence:.2f})")
            except Exception as e:
                logger.warning(f"CNN 识别失败：{e}")
                votes['CNN'] = 0
                confidences['CNN'] = 0.5
        
        # 3. RL 仓位优化
        if self.rl_optimizer is not None and account_info is not None:
            try:
                market_info = {'volatility': 0.01}  # 可以从 market_data 计算
                rl_result = self.rl_optimizer.optimize_position(account_info, market_info)
                
                # RL 不直接预测方向，但提供仓位建议
                # 处理 numpy 类型转换问题
                rl_confidence = float(rl_result.get('confidence', 0.5))
                rl_position_size = float(rl_result.get('position_size', 0.0))
                
                # 确保是 Python float 类型
                if hasattr(rl_confidence, 'item'):  # numpy 类型
                    rl_confidence = rl_confidence.item()
                if hasattr(rl_position_size, 'item'):
                    rl_position_size = rl_position_size.item()
                
                # 四舍五入到 2 位小数
                rl_confidence = round(float(rl_confidence), 2)
                rl_position_size = round(float(rl_position_size), 2)
                
                # ✅ 改进：根据仓位大小转换为方向信号
                # position_size > 0.1 表示看多，< -0.1 表示看空，否则观望
                if rl_position_size > 0.1:
                    rl_vote = 1  # 看多
                elif rl_position_size < -0.1:
                    rl_vote = -1  # 看空
                else:
                    rl_vote = 0  # 观望
                
                votes['RL'] = rl_vote
                confidences['RL'] = rl_confidence
                
                logger.debug(f"RL 仓位：{rl_position_size}手 (vote={rl_vote}, conf={rl_confidence:.2f})")
            except Exception as e:
                logger.warning(f"RL 优化失败：{e}")
                votes['RL'] = 0
                confidences['RL'] = 0.5
        
        # 4. 规则技术分析（简化版，实际应该调用 TechnicalAgent）
        rule_signal = self._rule_based_signal(market_data)
        votes['Rule_Technical'] = rule_signal
        confidences['Rule_Technical'] = 0.6  # 规则系统默认置信度
        
        # 保存历史
        self.prediction_history.append({
            'timestamp': datetime.now(),
            'votes': votes,
            'confidences': confidences
        })
        
        # ✅ P1 新增：定期更新动态权重
        if self.use_dynamic_weights and len(self.prediction_history) % self.weight_update_window == 0:
            self.calculate_dynamic_weights()
        
        # 融合所有预测
        final_decision = self._fuse_predictions(votes, confidences)
        
        return final_decision
    
    def _pattern_to_signal(self, pattern: str) -> int:
        """
        将 K 线形态转换为交易信号
        
        Returns:
            1 (看涨), -1 (看跌), 0 (中性)
        """
        bullish_patterns = ['Hammer', 'Bull Engulfing', 'Morning Star']
        bearish_patterns = ['Shooting Star', 'Bear Engulfing', 'Evening Star']
        
        for bp in bullish_patterns:
            if bp.lower() in pattern.lower():
                return 1
        
        for bp in bearish_patterns:
            if bp.lower() in pattern.lower():
                return -1
        
        return 0
    
    def _rule_based_signal(self, market_data: Dict) -> int:
        """
        基于多技术指标生成信号（增强版）
        
        使用 RSI、MACD、EMA、布林带等多个指标综合判断
        """
        # 尝试从市场数据中获取 K 线数据
        df = None
        if '4H' in market_data:
            df = market_data['4H']
        elif 'H1' in market_data:
            df = market_data['H1']
        else:
            return 0
        
        if df is None or len(df) < 50:
            return 0
        
        close = df['close'].iloc[-1]
        
        # 1. EMA20 趋势判断
        ema20 = df['close'].rolling(20).mean().iloc[-1]
        ema_signal = 1 if close > ema20 else (-1 if close < ema20 else 0)
        
        # 2. RSI 超买超卖判断
        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs)).iloc[-1]
        
        if rsi < 30:
            rsi_signal = 1  # 超卖，看涨
        elif rsi > 70:
            rsi_signal = -1  # 超买，看跌
        else:
            rsi_signal = 0  # 中性
        
        # 3. MACD 判断
        ema12 = df['close'].ewm(span=12, adjust=False).mean()
        ema26 = df['close'].ewm(span=26, adjust=False).mean()
        macd_line = ema12 - ema26
        signal_line = macd_line.ewm(span=9, adjust=False).mean()
        macd_histogram = macd_line - signal_line
        
        if macd_histogram.iloc[-1] > 0 and macd_histogram.iloc[-2] <= 0:
            macd_signal = 1  # MACD 金叉，看涨
        elif macd_histogram.iloc[-1] < 0 and macd_histogram.iloc[-2] >= 0:
            macd_signal = -1  # MACD 死叉，看跌
        else:
            macd_signal = 0  # 无信号
        
        # 4. 布林带判断
        bb_middle = df['close'].rolling(20).mean()
        bb_std = df['close'].rolling(20).std()
        bb_upper = bb_middle + 2 * bb_std
        bb_lower = bb_middle - 2 * bb_std
        
        if close < bb_lower.iloc[-1]:
            bb_signal = 1  # 触及下轨，看涨反弹
        elif close > bb_upper.iloc[-1]:
            bb_signal = -1  # 触及上轨，看跌回调
        else:
            bb_signal = 0  # 在中轨附近，中性
        
        # 综合多个指标投票（多数决）
        signals = [ema_signal, rsi_signal, macd_signal, bb_signal]
        buy_count = sum(1 for s in signals if s > 0)
        sell_count = sum(1 for s in signals if s < 0)
        
        logger.debug(f"规则系统: EMA={ema_signal}, RSI={rsi_signal}({rsi:.1f}), MACD={macd_signal}, BB={bb_signal}")
        
        if buy_count >= 2:
            return 1  # 至少 2 个指标看涨
        elif sell_count >= 2:
            return -1  # 至少 2 个指标看跌
        else:
            return 0  # 观望
    
    def _fuse_predictions(self, votes: Dict[int, int], confidences: Dict[str, float]) -> Dict:
        """
        融合所有预测
        
        使用加权投票 + Dempster-Shafer 风格融合
        """
        # 计算加权投票
        weighted_buy = 0.0
        weighted_sell = 0.0
        weighted_hold = 0.0
        
        for model, vote in votes.items():
            weight = self.weights.get(model, 0.25)
            confidence = confidences.get(model, 0.5)
            
            if vote > 0:  # 看涨
                weighted_buy += weight * confidence
            elif vote < 0:  # 看跌
                weighted_sell += weight * confidence
            else:  # 中性
                weighted_hold += weight * confidence
        
        # 归一化
        total = weighted_buy + weighted_sell + weighted_hold + 1e-8
        buy_prob = weighted_buy / total
        sell_prob = weighted_sell / total
        hold_prob = weighted_hold / total
        
        logger.debug(f"融合概率: buy={buy_prob:.3f}, sell={sell_prob:.3f}, hold={hold_prob:.3f}")
        
        # 确定最终方向
        max_prob = max(buy_prob, sell_prob, hold_prob)
        
        if buy_prob == max_prob and buy_prob > self.min_confidence:
            direction = 1
            reasoning = f"加权投票：buy={buy_prob:.2f}"
        elif sell_prob == max_prob and sell_prob > self.min_confidence:
            direction = -1
            reasoning = f"加权投票：sell={sell_prob:.2f}"
        else:
            direction = 0
            reasoning = f"置信度不足 (max={max_prob:.2f} < {self.min_confidence})"
        
        # 计算总体置信度
        overall_confidence = max_prob
        
        # 检查共识（改进版：观望不算反对）
        if direction != 0:
            # 只统计与决策方向一致的模型（观望不算反对）
            agreement_count = sum(1 for v in votes.values() 
                                  if (v > 0 and direction > 0) or (v < 0 and direction < 0))
            # 计算有效投票数（排除观望）
            active_votes = sum(1 for v in votes.values() if v != 0)
            total_votes = len(votes)
            
            # 如果有活跃投票，检查共识；如果都观望，则降低置信度
            if active_votes > 0:
                consensus_ratio = agreement_count / active_votes
            else:
                consensus_ratio = 0.0
            
            disagreement_count = total_votes - agreement_count
        else:
            agreement_count = 0
            disagreement_count = len(votes)
            consensus_ratio = 0.0
        
        # 如果共识不足，降低置信度
        if consensus_ratio < self.consensus_threshold:
            reasoning += f" | Consensus insufficient (agree={agreement_count}/{len(votes)}, ratio={consensus_ratio:.2f})"
            overall_confidence *= 0.8  # 降低置信度
        
        result = {
            'direction': direction,
            'confidence': round(overall_confidence, 3),
            'position_size': 0.0,  # 将由 Risk Agent 决定
            'model_votes': votes,
            'model_confidences': confidences,
            'probabilities': {
                'buy': round(buy_prob, 3),
                'sell': round(sell_prob, 3),
                'hold': round(hold_prob, 3)
            },
            'reasoning': reasoning,
            'agreement_count': agreement_count,
            'disagreement_count': disagreement_count
        }
        
        logger.info(f"🎯 集成决策：direction={direction}, confidence={overall_confidence:.3f}")
        
        return result
    
    def update_performance(self, actual_outcome: int):
        """
        更新性能统计
        
        Args:
            actual_outcome: 实际结果 (1=上涨，-1=下跌，0=震荡)
        """
        if not self.prediction_history:
            return
        
        last_pred = self.prediction_history[-1]
        predicted_direction = 1 if last_pred['votes'].get('LSTM', 0) > 0 else (-1 if last_pred['votes'].get('LSTM', 0) < 0 else 0)
        
        self.performance_stats['total_predictions'] += 1
        
        if (predicted_direction > 0 and actual_outcome > 0) or \
           (predicted_direction < 0 and actual_outcome < 0) or \
           (predicted_direction == 0 and abs(actual_outcome) < 0.01):
            self.performance_stats['accurate_predictions'] += 1
        
        # 更新准确率
        self.performance_stats['accuracy_rate'] = \
            self.performance_stats['accurate_predictions'] / self.performance_stats['total_predictions']
        
        logger.debug(f"性能更新：准确率={self.performance_stats['accuracy_rate']:.2%}")
    
    def _update_model_performance(self, model_name: str, is_correct: bool, reward: float = None):
        """
        ✅ P1 新增：更新单个模型的性能记录
        
        Args:
            model_name: 模型名称
            is_correct: 预测是否正确
            reward: 奖励值（仅用于 RL）
        """
        if model_name not in self.model_recent_performance:
            return
        
        perf = self.model_recent_performance[model_name]
        
        if model_name == 'RL' and reward is not None:
            # RL 使用奖励值
            perf['rewards'].append(reward)
            if len(perf['rewards']) > self.weight_update_window:
                perf['rewards'].pop(0)
            perf['avg_reward'] = np.mean(perf['rewards']) if perf['rewards'] else 0
        else:
            # LSTM/CNN 使用准确率
            perf['total'] += 1
            if is_correct:
                perf['correct'] += 1
            
            perf['window'].append(is_correct)
            if len(perf['window']) > self.weight_update_window:
                perf['window'].pop(0)
    
    def calculate_dynamic_weights(self) -> Dict[str, float]:
        """
        ✅ P1 新增：根据近期表现动态计算权重
        
        Returns:
            更新后的权重的字典
        """
        if not self.use_dynamic_weights:
            return self.weights
        
        # ✅ P1-3 优化：自适应温度系数
        num_predictions = len(self.prediction_history)
        if num_predictions < 20:
            temperature = 1.0  # 早期：温和调整
        elif num_predictions < 100:
            temperature = 3.0  # 中期：正常调整
        else:
            temperature = 5.0  # 后期：激进调整
        
        logger.debug(f"⚖️  动态权重计算: predictions={num_predictions}, temperature={temperature}")
        
        # 计算各模型的近期表现分数
        scores = {}
        
        # LSTM 和 CNN：基于准确率
        for model in ['LSTM', 'CNN']:
            perf = self.model_recent_performance[model]
            if perf['total'] >= 10:  # 至少有 10 次预测
                recent_accuracy = sum(perf['window'][-min(50, len(perf['window'])):]) / min(50, len(perf['window']))
                scores[model] = recent_accuracy
            else:
                scores[model] = 0.5  # 默认值
        
        # RL：基于平均奖励（归一化到 0-1）
        rl_perf = self.model_recent_performance['RL']
        if rl_perf['rewards']:
            # 将奖励映射到 0-1 范围（假设奖励范围 -2 到 2）
            normalized_reward = (rl_perf['avg_reward'] + 2) / 4
            scores['RL'] = max(0, min(1, normalized_reward))
        else:
            scores['RL'] = 0.5
        
        # Rule_Technical：固定权重
        scores['Rule_Technical'] = 0.6
        
        # 应用 Softmax 归一化
        import math
        exp_scores = {model: math.exp(score * temperature) for model, score in scores.items()}
        total_exp = sum(exp_scores.values())
        dynamic_weights = {model: exp_score / total_exp for model, exp_score in exp_scores.items()}
        
        # ✅ 基础权重为 0 的模型视为显式禁用，不参与动态权重调整
        disabled_models = {model for model, weight in self.base_weights.items() if weight <= 0}
        
        # ✅ P1-3 优化：平滑处理（避免权重剧烈波动）
        smoothed_weights = {}
        for model in self.weights.keys():
            if model in disabled_models:
                smoothed_weights[model] = 0.0
                continue
            smoothed_weights[model] = (
                self.weight_smoothing * self.base_weights[model] +
                (1 - self.weight_smoothing) * dynamic_weights.get(model, 0.25)
            )
        
        # ✅ P1-3 优化：添加最小权重限制
        min_weight = 0.05  # 每个模型至少 5%
        for model in smoothed_weights:
            if model in disabled_models:
                continue
            smoothed_weights[model] = max(min_weight, smoothed_weights[model])
        
        # 重新归一化
        total_weight = sum(smoothed_weights.values())
        final_weights = {model: w / total_weight for model, w in smoothed_weights.items()}
        
        # 更新当前权重
        old_weights = self.weights.copy()
        self.weights = final_weights
        
        # 记录权重变化
        if old_weights != final_weights:
            logger.info(f"⚖️  权重更新 (predictions={num_predictions}):")
            for model in ['LSTM', 'CNN', 'RL', 'Rule_Technical']:
                change = final_weights[model] - old_weights[model]
                arrow = "↑" if change > 0 else "↓" if change < 0 else "→"
                logger.info(f"   {model}: {old_weights[model]:.2%} {arrow} {final_weights[model]:.2%} ({change:+.2%})")
        
        return final_weights
    
    def get_status(self) -> Dict:
        """获取集成器状态"""
        return {
            'models_loaded': {
                'LSTM': self.lstm_model is not None,
                'CNN': self.cnn_model is not None,
                'RL': self.rl_optimizer is not None
            },
            'weights': self.weights,
            'performance': self.performance_stats,
            'recent_predictions': len(self.prediction_history)
        }


# 便利函数
def create_ensemble(config: Dict = None) -> ModelEnsemble:
    """快速创建 ModelEnsemble 实例"""
    return ModelEnsemble(config)


if __name__ == "__main__":
    print("Model Ensemble 模块")
    print("请参考文档进行使用")
