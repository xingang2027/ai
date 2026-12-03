"""
白龙马AI交易系统 - 完整系统备份管理器
功能：
1. 完整系统备份（包括代码、配置、数据、模型等）
2. 增量备份（只备份变更的文件）
3. 备份内容详细记录
4. 备份恢复功能
5. 备份管理（列出、删除旧备份）
"""

import os
import shutil
import zipfile
import json
import hashlib
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional, Tuple
import logging

try:
    from loguru import logger
except ImportError:
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)


class SystemBackupManager:
    """系统完整备份管理器"""
    
    def __init__(self, project_root: str = None, backup_base_dir: str = "backups"):
        """
        初始化备份管理器
        
        Args:
            project_root: 项目根目录（默认为当前工作目录）
            backup_base_dir: 备份存储基础目录
        """
        if project_root is None:
            self.project_root = Path.cwd()
        else:
            self.project_root = Path(project_root)
        
        self.backup_base_dir = self.project_root / backup_base_dir
        self.backup_base_dir.mkdir(exist_ok=True)
        
        # 定义需要备份的目录和文件
        self.backup_items = self._define_backup_items()
        
        logger.info(f"💾 系统备份管理器初始化完成")
        logger.info(f"   项目根目录: {self.project_root}")
        logger.info(f"   备份存储目录: {self.backup_base_dir}")
    
    def _define_backup_items(self) -> List[Dict]:
        """
        定义需要备份的项目内容
        
        Returns:
            备份项列表，每个项包含路径和描述
        """
        items = [
            # 核心源代码
            {"path": "src", "description": "核心源代码", "required": True},
            {"path": "self_improving_system", "description": "自改进系统代码", "required": True},
            
            # 配置文件
            {"path": "config", "description": "配置文件目录", "required": True},
            {"path": "main.py", "description": "主程序入口", "required": True},
            {"path": "simple_api_server.py", "description": "API服务器", "required": True},
            
            # 前端文件
            {"path": "frontend", "description": "前端界面文件", "required": True},
            
            # 数据文件（排除大型训练数据）
            {"path": "data", "description": "数据目录（排除大型CSV）", "required": False, "exclude": ["*.csv", "*.xlsx"]},
            
            # 模型文件（只保留最新模型）
            {"path": "models", "description": "AI模型文件", "required": False, "keep_latest": 5},
            
            # 文档和报告
            {"path": "docs", "description": "文档目录", "required": False},
            {"path": "reports", "description": "报告目录", "required": False},
            
            # 项目配置
            {"path": "pyproject.toml", "description": "Python项目配置", "required": True},
            {"path": "README.md", "description": "项目说明文档", "required": True},
            
            # 启动脚本
            {"path": "start.bat", "description": "Windows启动脚本", "required": False},
            {"path": "启动系统.bat", "description": "启动脚本", "required": False},
            {"path": "启动系统.ps1", "description": "PowerShell启动脚本", "required": False},
            
            # 记忆和经验数据
            {"path": "memory", "description": "AI记忆目录", "required": False},
        ]
        
        return items
    
    def _calculate_file_hash(self, file_path: Path) -> str:
        """
        计算文件哈希值（用于检测变更）
        
        Args:
            file_path: 文件路径
            
        Returns:
            文件哈希值
        """
        try:
            hash_obj = hashlib.sha256()
            with open(file_path, 'rb') as f:
                for chunk in iter(lambda: f.read(8192), b''):
                    hash_obj.update(chunk)
            return hash_obj.hexdigest()
        except Exception as e:
            logger.warning(f"⚠️ 计算哈希失败 {file_path}: {e}")
            return ""
    
    def _scan_directory(self, dir_path: Path, exclude_patterns: List[str] = None) -> List[Dict]:
        """
        扫描目录获取文件信息
        
        Args:
            dir_path: 目录路径
            exclude_patterns: 排除的文件模式
            
        Returns:
            文件信息列表
        """
        if exclude_patterns is None:
            exclude_patterns = []
        
        files_info = []
        
        try:
            for item in dir_path.rglob('*'):
                if item.is_file():
                    # 检查是否需要排除
                    skip = False
                    for pattern in exclude_patterns:
                        if item.match(pattern):
                            skip = True
                            break
                    if skip:
                        continue
                    
                    files_info.append({
                        "path": str(item.relative_to(self.project_root)),
                        "size": item.stat().st_size,
                        "modified": datetime.fromtimestamp(item.stat().st_mtime).isoformat(),
                        "hash": self._calculate_file_hash(item)
                    })
        except Exception as e:
            logger.error(f"❌ 扫描目录失败 {dir_path}: {e}")
        
        return files_info
    
    def create_full_backup(self, backup_name: str = None, notes: str = "") -> Dict:
        """
        创建完整系统备份
        
        Args:
            backup_name: 备份名称（可选，自动生成时间戳名称）
            notes: 备份备注说明
            
        Returns:
            备份信息字典
        """
        start_time = datetime.now()
        
        # 生成备份名称
        if backup_name is None:
            timestamp = start_time.strftime("%Y%m%d_%H%M%S")
            backup_name = f"FULL_BACKUP_{timestamp}"
        
        backup_dir = self.backup_base_dir / backup_name
        backup_dir.mkdir(exist_ok=True)
        
        logger.info(f"📦 开始创建完整备份: {backup_name}")
        
        backup_summary = {
            "backup_name": backup_name,
            "backup_type": "full",
            "start_time": start_time.isoformat(),
            "notes": notes,
            "items": [],
            "total_files": 0,
            "total_size": 0,
            "status": "in_progress"
        }
        
        try:
            # 备份每个项目
            for item in self.backup_items:
                item_path = self.project_root / item["path"]
                
                if not item_path.exists():
                    if item.get("required", False):
                        logger.warning(f"⚠️ 必需项目不存在: {item['path']}")
                    continue
                
                logger.info(f"   备份: {item['description']} ({item['path']})")
                
                item_backup = {
                    "path": item["path"],
                    "description": item["description"],
                    "files": [],
                    "total_size": 0
                }
                
                if item_path.is_file():
                    # 单个文件备份
                    dest_path = backup_dir / item["path"]
                    dest_path.parent.mkdir(exist_ok=True)
                    shutil.copy2(item_path, dest_path)
                    
                    file_info = {
                        "path": item["path"],
                        "size": item_path.stat().st_size,
                        "modified": datetime.fromtimestamp(item_path.stat().st_mtime).isoformat()
                    }
                    item_backup["files"].append(file_info)
                    item_backup["total_size"] = file_info["size"]
                
                else:
                    # 目录备份
                    exclude_patterns = item.get("exclude", [])
                    dest_dir = backup_dir / item["path"]
                    
                    if item.get("keep_latest"):
                        # 只保留最新的N个文件
                        files = list(item_path.glob("*"))
                        files.sort(key=lambda x: x.stat().st_mtime, reverse=True)
                        files_to_copy = files[:item["keep_latest"]]
                        
                        dest_dir.mkdir(exist_ok=True)
                        for f in files_to_copy:
                            if f.is_file():
                                shutil.copy2(f, dest_dir / f.name)
                                file_info = {
                                    "path": str(f.relative_to(self.project_root)),
                                    "size": f.stat().st_size,
                                    "modified": datetime.fromtimestamp(f.stat().st_mtime).isoformat()
                                }
                                item_backup["files"].append(file_info)
                                item_backup["total_size"] += file_info["size"]
                    else:
                        # 完整目录备份（排除指定文件）
                        dest_dir.mkdir(exist_ok=True)
                        files_info = self._scan_directory(item_path, exclude_patterns)
                        
                        for file_info in files_info:
                            src_file = self.project_root / file_info["path"]
                            dest_file = backup_dir / file_info["path"]
                            dest_file.parent.mkdir(exist_ok=True)
                            shutil.copy2(src_file, dest_file)
                            item_backup["files"].append(file_info)
                            item_backup["total_size"] += file_info["size"]
                
                backup_summary["items"].append(item_backup)
                backup_summary["total_files"] += len(item_backup["files"])
                backup_summary["total_size"] += item_backup["total_size"]
            
            # 生成备份信息文件
            end_time = datetime.now()
            backup_summary.update({
                "end_time": end_time.isoformat(),
                "duration_seconds": (end_time - start_time).total_seconds(),
                "status": "completed"
            })
            
            # 保存备份摘要
            summary_file = backup_dir / "backup_summary.json"
            with open(summary_file, 'w', encoding='utf-8') as f:
                json.dump(backup_summary, f, ensure_ascii=False, indent=2)
            
            # 保存README
            readme_file = backup_dir / "README.md"
            self._create_backup_readme(readme_file, backup_summary)
            
            logger.info(f"✅ 完整备份创建成功!")
            logger.info(f"   备份名称: {backup_name}")
            logger.info(f"   文件数量: {backup_summary['total_files']}")
            logger.info(f"   总大小: {self._format_size(backup_summary['total_size'])}")
            logger.info(f"   耗时: {backup_summary['duration_seconds']:.2f}秒")
            
            return backup_summary
            
        except Exception as e:
            logger.error(f"❌ 完整备份失败: {e}")
            backup_summary["status"] = "failed"
            backup_summary["error"] = str(e)
            return backup_summary
    
    def create_incremental_backup(self, base_backup_name: str, notes: str = "") -> Dict:
        """
        创建增量备份（相对于指定基础备份）
        
        Args:
            base_backup_name: 基础备份名称
            notes: 备份备注
            
        Returns:
            备份信息字典
        """
        start_time = datetime.now()
        timestamp = start_time.strftime("%Y%m%d_%H%M%S")
        backup_name = f"INCREMENTAL_{timestamp}"
        
        backup_dir = self.backup_base_dir / backup_name
        backup_dir.mkdir(exist_ok=True)
        
        logger.info(f"📦 开始创建增量备份: {backup_name} (基于: {base_backup_name})")
        
        # 加载基础备份摘要
        base_summary_file = self.backup_base_dir / base_backup_name / "backup_summary.json"
        if not base_summary_file.exists():
            logger.error(f"❌ 基础备份不存在: {base_backup_name}")
            return {"status": "failed", "error": "基础备份不存在"}
        
        with open(base_summary_file, 'r', encoding='utf-8') as f:
            base_summary = json.load(f)
        
        # 构建基础备份的文件哈希表
        base_file_hashes = {}
        for item in base_summary["items"]:
            for file_info in item["files"]:
                base_file_hashes[file_info["path"]] = file_info.get("hash", "")
        
        backup_summary = {
            "backup_name": backup_name,
            "backup_type": "incremental",
            "base_backup": base_backup_name,
            "start_time": start_time.isoformat(),
            "notes": notes,
            "items": [],
            "total_files": 0,
            "total_size": 0,
            "changed_files": 0,
            "new_files": 0,
            "status": "in_progress"
        }
        
        try:
            for item in self.backup_items:
                item_path = self.project_root / item["path"]
                
                if not item_path.exists():
                    continue
                
                item_backup = {
                    "path": item["path"],
                    "description": item["description"],
                    "files": [],
                    "total_size": 0
                }
                
                exclude_patterns = item.get("exclude", [])
                files_info = self._scan_directory(item_path, exclude_patterns)
                
                for file_info in files_info:
                    file_path = file_info["path"]
                    current_hash = file_info["hash"]
                    base_hash = base_file_hashes.get(file_path, "")
                    
                    if current_hash != base_hash or file_path not in base_file_hashes:
                        # 文件有变化或是新文件
                        if file_path not in base_file_hashes:
                            backup_summary["new_files"] += 1
                        else:
                            backup_summary["changed_files"] += 1
                        
                        # 复制文件
                        src_file = self.project_root / file_path
                        dest_file = backup_dir / file_path
                        dest_file.parent.mkdir(exist_ok=True)
                        shutil.copy2(src_file, dest_file)
                        
                        item_backup["files"].append(file_info)
                        item_backup["total_size"] += file_info["size"]
                
                if item_backup["files"]:
                    backup_summary["items"].append(item_backup)
                    backup_summary["total_files"] += len(item_backup["files"])
                    backup_summary["total_size"] += item_backup["total_size"]
            
            end_time = datetime.now()
            backup_summary.update({
                "end_time": end_time.isoformat(),
                "duration_seconds": (end_time - start_time).total_seconds(),
                "status": "completed"
            })
            
            summary_file = backup_dir / "backup_summary.json"
            with open(summary_file, 'w', encoding='utf-8') as f:
                json.dump(backup_summary, f, ensure_ascii=False, indent=2)
            
            readme_file = backup_dir / "README.md"
            self._create_backup_readme(readme_file, backup_summary)
            
            logger.info(f"✅ 增量备份创建成功!")
            logger.info(f"   新增文件: {backup_summary['new_files']}")
            logger.info(f"   修改文件: {backup_summary['changed_files']}")
            
            return backup_summary
            
        except Exception as e:
            logger.error(f"❌ 增量备份失败: {e}")
            backup_summary["status"] = "failed"
            backup_summary["error"] = str(e)
            return backup_summary
    
    def restore_backup(self, backup_name: str, target_dir: str = None) -> bool:
        """
        从备份恢复系统
        
        Args:
            backup_name: 备份名称
            target_dir: 恢复目标目录（默认为项目根目录）
            
        Returns:
            是否恢复成功
        """
        backup_dir = self.backup_base_dir / backup_name
        summary_file = backup_dir / "backup_summary.json"
        
        if not backup_dir.exists():
            logger.error(f"❌ 备份不存在: {backup_name}")
            return False
        
        if not summary_file.exists():
            logger.error(f"❌ 备份摘要不存在: {backup_name}")
            return False
        
        with open(summary_file, 'r', encoding='utf-8') as f:
            backup_summary = json.load(f)
        
        if target_dir is None:
            restore_dir = self.project_root
        else:
            restore_dir = Path(target_dir)
        
        logger.info(f"🔄 开始恢复备份: {backup_name} → {restore_dir}")
        
        try:
            # 如果是增量备份，先恢复基础备份
            if backup_summary["backup_type"] == "incremental":
                base_backup = backup_summary["base_backup"]
                logger.info(f"   先恢复基础备份: {base_backup}")
                if not self.restore_backup(base_backup, target_dir):
                    return False
            
            # 恢复当前备份的文件
            for item in backup_summary["items"]:
                for file_info in item["files"]:
                    src_file = backup_dir / file_info["path"]
                    dest_file = restore_dir / file_info["path"]
                    
                    if src_file.exists():
                        dest_file.parent.mkdir(exist_ok=True)
                        shutil.copy2(src_file, dest_file)
            
            logger.info(f"✅ 备份恢复成功: {backup_name}")
            return True
            
        except Exception as e:
            logger.error(f"❌ 备份恢复失败: {e}")
            return False
    
    def list_backups(self) -> List[Dict]:
        """
        列出所有备份
        
        Returns:
            备份信息列表
        """
        backups = []
        
        try:
            for backup_dir in self.backup_base_dir.iterdir():
                if backup_dir.is_dir():
                    summary_file = backup_dir / "backup_summary.json"
                    if summary_file.exists():
                        with open(summary_file, 'r', encoding='utf-8') as f:
                            summary = json.load(f)
                        backups.append(summary)
            
            # 按时间排序（最新的在前）
            backups.sort(key=lambda x: x["start_time"], reverse=True)
            
        except Exception as e:
            logger.error(f"❌ 列出备份失败: {e}")
        
        return backups
    
    def get_backup_info(self, backup_name: str) -> Optional[Dict]:
        """
        获取指定备份的详细信息
        
        Args:
            backup_name: 备份名称
            
        Returns:
            备份信息字典
        """
        summary_file = self.backup_base_dir / backup_name / "backup_summary.json"
        
        if summary_file.exists():
            with open(summary_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        
        return None
    
    def delete_backup(self, backup_name: str) -> bool:
        """
        删除指定备份
        
        Args:
            backup_name: 备份名称
            
        Returns:
            是否删除成功
        """
        backup_dir = self.backup_base_dir / backup_name
        
        if not backup_dir.exists():
            logger.error(f"❌ 备份不存在: {backup_name}")
            return False
        
        try:
            # 路径遍历防护
            if not str(backup_dir.resolve()).startswith(str(self.backup_base_dir.resolve())):
                raise ValueError(f"❌ 路径遍历检测: {backup_name} 包含非法路径")
            shutil.rmtree(backup_dir)
            logger.info(f"🗑️ 备份已删除: {backup_name}")
            return True
        except Exception as e:
            logger.error(f"❌ 删除备份失败: {e}")
            return False
    
    def cleanup_old_backups(self, keep_count: int = 10) -> int:
        """
        清理旧备份，保留最近的N个
        
        Args:
            keep_count: 保留的备份数量
            
        Returns:
            删除的备份数量
        """
        backups = self.list_backups()
        
        if len(backups) <= keep_count:
            return 0
        
        to_delete = backups[keep_count:]
        deleted_count = 0
        
        for backup in to_delete:
            if self.delete_backup(backup["backup_name"]):
                deleted_count += 1
        
        logger.info(f"🧹 清理完成，删除了 {deleted_count} 个旧备份")
        return deleted_count
    
    def _create_backup_readme(self, readme_path: Path, summary: Dict):
        """创建备份说明文档"""
        content = f"""# 白龙马AI交易系统 - 备份说明

## 备份信息

- **备份名称**: {summary['backup_name']}
- **备份类型**: {summary['backup_type']}
- **创建时间**: {summary['start_time']}
- **完成时间**: {summary.get('end_time', 'N/A')}
- **耗时**: {summary.get('duration_seconds', 0):.2f}秒
- **状态**: {summary['status']}

## 备份统计

- **文件总数**: {summary['total_files']}
- **总大小**: {self._format_size(summary['total_size'])}
"""
        
        if summary['backup_type'] == 'incremental':
            content += f"""- **基于备份**: {summary['base_backup']}
- **新增文件**: {summary['new_files']}
- **修改文件**: {summary['changed_files']}
"""
        
        content += f"""
## 备注说明

{summary.get('notes', '无备注')}

## 备份内容

"""
        
        for item in summary['items']:
            content += f"""### {item['description']}
- 路径: {item['path']}
- 文件数: {len(item['files'])}
- 大小: {self._format_size(item['total_size'])}

"""
        
        content += """
## 恢复说明

### 方法1: 使用代码恢复
```python
from src.utils.system_backup import SystemBackupManager

backup_manager = SystemBackupManager()
backup_manager.restore_backup('{backup_name}')
```

### 方法2: 手动复制
直接将此目录下的内容复制回项目根目录

## 注意事项

⚠️ 恢复前请确保:
1. 当前系统已停止运行
2. 已备份当前状态（可选）
3. 有足够的磁盘空间
"""
        
        with open(readme_path, 'w', encoding='utf-8') as f:
            f.write(content)
    
    def _format_size(self, size_bytes: int) -> str:
        """格式化文件大小显示"""
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.2f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.2f} TB"


# 全局实例
_backup_manager = None


def get_backup_manager() -> SystemBackupManager:
    """获取备份管理器单例"""
    global _backup_manager
    if _backup_manager is None:
        _backup_manager = SystemBackupManager()
    return _backup_manager


def create_system_backup(notes: str = "", incremental: bool = False, base_backup: str = None) -> Dict:
    """
    便捷函数：创建系统备份
    
    Args:
        notes: 备份备注
        incremental: 是否为增量备份
        base_backup: 增量备份的基础备份名称
        
    Returns:
        备份信息字典
    """
    manager = get_backup_manager()
    
    if incremental and base_backup:
        return manager.create_incremental_backup(base_backup, notes)
    else:
        return manager.create_full_backup(notes=notes)


def restore_system_backup(backup_name: str) -> bool:
    """
    便捷函数：从备份恢复
    
    Args:
        backup_name: 备份名称
        
    Returns:
        是否成功
    """
    manager = get_backup_manager()
    return manager.restore_backup(backup_name)


def list_system_backups() -> List[Dict]:
    """
    便捷函数：列出所有备份
    
    Returns:
        备份列表
    """
    manager = get_backup_manager()
    return manager.list_backups()


if __name__ == "__main__":
    # 测试代码
    print("=" * 60)
    print("白龙马AI交易系统 - 备份工具")
    print("=" * 60)
    
    manager = get_backup_manager()
    
    # 列出现有备份
    print("\n📋 现有备份:")
    backups = manager.list_backups()
    for i, backup in enumerate(backups, 1):
        print(f"  {i}. {backup['backup_name']} ({backup['backup_type']}) - {backup['start_time']}")
    
    # 创建测试备份
    print("\n🚀 创建完整备份...")
    result = manager.create_full_backup(notes="系统自动备份 - 测试")
    
    if result['status'] == 'completed':
        print(f"\n✅ 备份创建成功: {result['backup_name']}")
        print(f"   文件数: {result['total_files']}")
        print(f"   大小: {manager._format_size(result['total_size'])}")
    else:
        print(f"\n❌ 备份失败: {result.get('error', '未知错误')}")
