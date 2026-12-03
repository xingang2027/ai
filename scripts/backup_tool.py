#!/usr/bin/env python3
"""
白龙马AI交易系统 - 备份工具
命令行接口
"""

import sys
import argparse
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.utils.system_backup import SystemBackupManager, get_backup_manager


def print_header(text):
    """打印标题"""
    print("\n" + "=" * 60)
    print(text.center(60))
    print("=" * 60)


def list_backups_cmd(args):
    """列出所有备份"""
    print_header("系统备份列表")
    
    manager = get_backup_manager()
    backups = manager.list_backups()
    
    if not backups:
        print("\n📭 暂无备份")
        return
    
    print(f"\n📋 共 {len(backups)} 个备份:\n")
    
    for i, backup in enumerate(backups, 1):
        backup_type = "完整" if backup['backup_type'] == 'full' else "增量"
        status_icon = "✅" if backup['status'] == 'completed' else "❌"
        
        print(f"  {i}. {backup['backup_name']}")
        print(f"     类型: {backup_type}备份")
        print(f"     时间: {backup['start_time']}")
        print(f"     状态: {status_icon} {backup['status']}")
        print(f"     文件: {backup['total_files']} 个")
        print(f"     大小: {manager._format_size(backup['total_size'])}")
        
        if backup['backup_type'] == 'incremental':
            print(f"     基于: {backup['base_backup']}")
            print(f"     新增: {backup['new_files']} 个, 修改: {backup['changed_files']} 个")
        
        if backup.get('notes'):
            print(f"     备注: {backup['notes']}")
        
        print()


def create_backup_cmd(args):
    """创建备份"""
    print_header("创建系统备份")
    
    manager = get_backup_manager()
    
    if args.incremental:
        if not args.base:
            print("❌ 增量备份需要指定基础备份名称")
            print("   使用 --list 查看可用备份")
            return
        
        print(f"\n📦 创建增量备份 (基于: {args.base})")
        result = manager.create_incremental_backup(args.base, args.notes or "")
    else:
        print("\n📦 创建完整备份")
        result = manager.create_full_backup(notes=args.notes or "")
    
    if result['status'] == 'completed':
        print("\n✅ 备份创建成功!")
        print(f"   备份名称: {result['backup_name']}")
        print(f"   文件数量: {result['total_files']}")
        print(f"   总大小: {manager._format_size(result['total_size'])}")
        print(f"   耗时: {result['duration_seconds']:.2f}秒")
        
        if args.notes:
            print(f"   备注: {args.notes}")
    else:
        print(f"\n❌ 备份失败: {result.get('error', '未知错误')}")


def restore_backup_cmd(args):
    """恢复备份"""
    print_header("恢复系统备份")
    
    manager = get_backup_manager()
    
    # 验证备份存在
    info = manager.get_backup_info(args.backup_name)
    if not info:
        print(f"❌ 备份不存在: {args.backup_name}")
        return
    
    # 确认操作
    print(f"\n⚠️  即将恢复备份: {args.backup_name}")
    print(f"   类型: {'完整' if info['backup_type'] == 'full' else '增量'}备份")
    print(f"   创建时间: {info['start_time']}")
    print(f"   文件数: {info['total_files']}")
    
    if not args.yes:
        confirm = input("\n⚠️  此操作将覆盖当前系统文件，确定继续吗? (y/N): ")
        if confirm.lower() not in ['y', 'yes']:
            print("❌ 操作已取消")
            return
    
    print("\n🔄 正在恢复备份...")
    success = manager.restore_backup(args.backup_name, args.target)
    
    if success:
        print("\n✅ 备份恢复成功!")
    else:
        print("\n❌ 备份恢复失败")


def delete_backup_cmd(args):
    """删除备份"""
    print_header("删除备份")
    
    manager = get_backup_manager()
    
    # 验证备份存在
    info = manager.get_backup_info(args.backup_name)
    if not info:
        print(f"❌ 备份不存在: {args.backup_name}")
        return
    
    # 确认操作
    print(f"\n⚠️  即将删除备份: {args.backup_name}")
    print(f"   类型: {'完整' if info['backup_type'] == 'full' else '增量'}备份")
    print(f"   创建时间: {info['start_time']}")
    
    if not args.yes:
        confirm = input("\n⚠️  确定要删除此备份吗? (y/N): ")
        if confirm.lower() not in ['y', 'yes']:
            print("❌ 操作已取消")
            return
    
    print("\n🗑️  正在删除备份...")
    success = manager.delete_backup(args.backup_name)
    
    if success:
        print("\n✅ 备份删除成功!")
    else:
        print("\n❌ 备份删除失败")


def show_info_cmd(args):
    """显示备份详细信息"""
    print_header("备份详细信息")
    
    manager = get_backup_manager()
    info = manager.get_backup_info(args.backup_name)
    
    if not info:
        print(f"❌ 备份不存在: {args.backup_name}")
        return
    
    print(f"\n📦 备份名称: {info['backup_name']}")
    print(f"   类型: {'完整备份' if info['backup_type'] == 'full' else '增量备份'}")
    print(f"   状态: {info['status']}")
    print(f"   创建时间: {info['start_time']}")
    print(f"   完成时间: {info.get('end_time', 'N/A')}")
    print(f"   耗时: {info.get('duration_seconds', 0):.2f}秒")
    print(f"   文件数: {info['total_files']}")
    print(f"   总大小: {manager._format_size(info['total_size'])}")
    
    if info['backup_type'] == 'incremental':
        print(f"   基于备份: {info['base_backup']}")
        print(f"   新增文件: {info['new_files']}")
        print(f"   修改文件: {info['changed_files']}")
    
    if info.get('notes'):
        print(f"   备注: {info['notes']}")
    
    print("\n📂 备份内容:")
    for item in info['items']:
        print(f"   - {item['description']}: {len(item['files'])} 个文件, {manager._format_size(item['total_size'])}")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description="白龙马AI交易系统 - 备份工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s list                    # 列出所有备份
  %(prog)s create                  # 创建完整备份
  %(prog)s create -n "系统升级前"  # 创建带备注的备份
  %(prog)s create -i -b FULL_BACKUP_20240101_120000  # 创建增量备份
  %(prog)s restore FULL_BACKUP_20240101_120000  # 恢复备份
  %(prog)s delete FULL_BACKUP_20240101_120000  # 删除备份
  %(prog)s info FULL_BACKUP_20240101_120000    # 查看备份详情
        """
    )
    
    subparsers = parser.add_subparsers(title="命令", dest="command", help="可用命令")
    
    # 列出备份
    list_parser = subparsers.add_parser("list", help="列出所有备份")
    list_parser.set_defaults(func=list_backups_cmd)
    
    # 创建备份
    create_parser = subparsers.add_parser("create", help="创建系统备份")
    create_parser.add_argument("-n", "--notes", help="备份备注说明")
    create_parser.add_argument("-i", "--incremental", action="store_true", help="创建增量备份")
    create_parser.add_argument("-b", "--base", help="增量备份的基础备份名称")
    create_parser.set_defaults(func=create_backup_cmd)
    
    # 恢复备份
    restore_parser = subparsers.add_parser("restore", help="从备份恢复系统")
    restore_parser.add_argument("backup_name", help="备份名称")
    restore_parser.add_argument("-t", "--target", help="恢复目标目录（默认为项目根目录）")
    restore_parser.add_argument("-y", "--yes", action="store_true", help="跳过确认提示")
    restore_parser.set_defaults(func=restore_backup_cmd)
    
    # 删除备份
    delete_parser = subparsers.add_parser("delete", help="删除指定备份")
    delete_parser.add_argument("backup_name", help="备份名称")
    delete_parser.add_argument("-y", "--yes", action="store_true", help="跳过确认提示")
    delete_parser.set_defaults(func=delete_backup_cmd)
    
    # 查看备份详情
    info_parser = subparsers.add_parser("info", help="查看备份详细信息")
    info_parser.add_argument("backup_name", help="备份名称")
    info_parser.set_defaults(func=show_info_cmd)
    
    # 解析参数
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return
    
    # 执行命令
    try:
        args.func(args)
    except KeyboardInterrupt:
        print("\n\n❌ 操作已取消")
    except Exception as e:
        print(f"\n❌ 发生错误: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
