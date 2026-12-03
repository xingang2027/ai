"""
配置文件备份管理工具
自动备份和恢复配置文件
"""

import os
import shutil
from datetime import datetime
from pathlib import Path
import logging

try:
    from loguru import logger
except ImportError:
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)


class ConfigBackupManager:
    """配置文件备份管理器"""
    
    def __init__(self, config_dir: str = "config"):
        self.config_dir = Path(config_dir)
        self.backup_dir = self.config_dir / "backups"
        
        # 创建备份目录
        self.backup_dir.mkdir(exist_ok=True)
        
        logger.info(f"📦 配置备份管理器初始化完成 - 备份目录: {self.backup_dir}")
    
    def backup_config(self, config_file: str) -> str:
        """
        备份配置文件
        
        Args:
            config_file: 配置文件名（如 risk_config.yaml）
            
        Returns:
            str: 备份文件路径
        """
        try:
            source = self.config_dir / config_file
            
            if not source.exists():
                logger.warning(f"⚠️ 配置文件不存在: {source}")
                return None
            
            # 生成备份文件名（带时间戳）
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_name = f"{config_file}.{timestamp}.bak"
            backup_path = self.backup_dir / backup_name
            
            # 复制文件
            shutil.copy2(source, backup_path)
            
            logger.info(f"✅ 配置备份成功: {config_file} → {backup_name}")
            
            # 清理旧备份（保留最近10个）
            self._cleanup_old_backups(config_file)
            
            return str(backup_path)
        
        except Exception as e:
            logger.error(f"❌ 配置备份失败: {e}")
            return None
    
    def restore_config(self, config_file: str, backup_file: str = None) -> bool:
        """
        恢复配置文件
        
        Args:
            config_file: 配置文件名
            backup_file: 备份文件名（如果为None，使用最新的备份）
            
        Returns:
            bool: 是否成功
        """
        try:
            target = self.config_dir / config_file
            
            # 如果没有指定备份文件，使用最新的
            if not backup_file:
                backup_file = self.get_latest_backup(config_file)
                if not backup_file:
                    logger.error(f"❌ 没有找到 {config_file} 的备份")
                    return False
            
            backup_path = self.backup_dir / backup_file
            
            if not backup_path.exists():
                logger.error(f"❌ 备份文件不存在: {backup_path}")
                return False
            
            # 先备份当前文件（以防万一）
            if target.exists():
                self.backup_config(config_file)
            
            # 恢复文件
            shutil.copy2(backup_path, target)
            
            logger.info(f"✅ 配置恢复成功: {backup_file} → {config_file}")
            return True
        
        except Exception as e:
            logger.error(f"❌ 配置恢复失败: {e}")
            return False
    
    def get_latest_backup(self, config_file: str) -> str:
        """
        获取最新的备份文件
        
        Args:
            config_file: 配置文件名
            
        Returns:
            str: 最新备份文件名，如果没有则返回 None
        """
        try:
            pattern = f"{config_file}.*.bak"
            backups = list(self.backup_dir.glob(pattern))
            
            if not backups:
                return None
            
            # 按修改时间排序，返回最新的
            latest = max(backups, key=lambda p: p.stat().st_mtime)
            return latest.name
        
        except Exception as e:
            logger.error(f"❌ 获取最新备份失败: {e}")
            return None
    
    def list_backups(self, config_file: str = None) -> list:
        """
        列出所有备份文件
        
        Args:
            config_file: 可选，只列出特定配置的备份
            
        Returns:
            list: 备份文件列表
        """
        try:
            if config_file:
                pattern = f"{config_file}.*.bak"
            else:
                pattern = "*.bak"
            
            backups = list(self.backup_dir.glob(pattern))
            
            # 按修改时间排序（最新的在前）
            backups.sort(key=lambda p: p.stat().st_mtime, reverse=True)
            
            return [b.name for b in backups]
        
        except Exception as e:
            logger.error(f"❌ 列出备份失败: {e}")
            return []
    
    def _cleanup_old_backups(self, config_file: str, keep_count: int = 10):
        """
        清理旧备份，只保留最近的 N 个
        
        Args:
            config_file: 配置文件名
            keep_count: 保留的备份数量
        """
        try:
            pattern = f"{config_file}.*.bak"
            backups = list(self.backup_dir.glob(pattern))
            
            if len(backups) <= keep_count:
                return
            
            # 按修改时间排序
            backups.sort(key=lambda p: p.stat().st_mtime)
            
            # 删除旧的备份
            to_delete = backups[:-keep_count]
            for backup in to_delete:
                backup.unlink()
                logger.debug(f"🗑️ 删除旧备份: {backup.name}")
        
        except Exception as e:
            logger.error(f"❌ 清理旧备份失败: {e}")
    
    def verify_config_integrity(self, config_file: str) -> bool:
        """
        验证配置文件完整性
        
        Args:
            config_file: 配置文件名
            
        Returns:
            bool: 是否完整
        """
        try:
            config_path = self.config_dir / config_file
            
            if not config_path.exists():
                logger.error(f"❌ 配置文件不存在: {config_path}")
                return False
            
            # 检查文件大小（不能为空）
            if config_path.stat().st_size == 0:
                logger.error(f"❌ 配置文件为空: {config_path}")
                return False
            
            # 尝试读取并解析 YAML
            import yaml
            with open(config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            
            if not config:
                logger.error(f"❌ 配置文件解析失败或为空: {config_path}")
                return False
            
            logger.info(f"✅ 配置文件完整性验证通过: {config_file}")
            return True
        
        except Exception as e:
            logger.error(f"❌ 配置文件完整性验证失败: {e}")
            return False


# 全局实例
backup_manager = ConfigBackupManager()


def backup_before_save(config_file: str) -> str:
    """保存前备份（便捷函数）"""
    return backup_manager.backup_config(config_file)


def restore_from_backup(config_file: str, backup_file: str = None) -> bool:
    """从备份恢复（便捷函数）"""
    return backup_manager.restore_config(config_file, backup_file)


def verify_config(config_file: str) -> bool:
    """验证配置（便捷函数）"""
    return backup_manager.verify_config_integrity(config_file)
