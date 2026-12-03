"""
报告查看工具
便捷查看生成的各类报告

用法:
    py utils/view_report.py daily          # 查看每日交易总结
    py utils/view_report.py model          # 查看模型性能
    py utils/view_report.py system         # 查看系统状态
    py utils/view_report.py health         # 查看健康检查
    py utils/view_report.py all            # 查看所有报告摘要
"""

import sys
import io
import json
from pathlib import Path
from datetime import datetime

# 设置 UTF-8 编码
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
reports_dir = project_root / 'reports'


def load_json(filename):
    """加载 JSON 文件"""
    filepath = reports_dir / filename
    if not filepath.exists():
        print(f"❌ 文件不存在: {filepath}")
        return None
    
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"❌ 读取失败: {e}")
        return None


def view_daily_summary():
    """查看每日交易总结"""
    print("\n" + "="*80)
    print("📈 每日交易总结")
    print("="*80)
    
    data = load_json('daily_summary.json')
    if not data:
        return
    
    # 打印文本总结
    if 'summary_text' in data:
        print(data['summary_text'])
    
    # 打印详细数据
    print("\n📊 详细数据:")
    print(json.dumps(data, indent=2, ensure_ascii=False))


def view_model_performance():
    """查看模型性能摘要"""
    print("\n" + "="*80)
    print("🤖 模型性能摘要")
    print("="*80)
    
    data = load_json('model_performance.json')
    if not data:
        return
    
    print(f"\n生成时间: {data.get('timestamp', 'N/A')}")
    
    print("\n📊 模型状态:")
    for model_name, stats in data.get('models', {}).items():
        status_icon = "✅" if stats.get('status') == 'active' else "⚠️"
        print(f"\n   {status_icon} {model_name}:")
        for key, value in stats.items():
            if key != 'status':
                print(f"      • {key}: {value}")
    
    # 打印建议
    recommendations = data.get('recommendations', [])
    if recommendations:
        print(f"\n⚠️ 优化建议 ({len(recommendations)} 条):")
        for rec in recommendations:
            print(f"\n   📌 {rec['model']}")
            print(f"      问题: {rec['issue']}")
            print(f"      建议: {rec['action']}")
    
    print("\n📋 完整数据:")
    print(json.dumps(data, indent=2, ensure_ascii=False))


def view_system_status():
    """查看系统状态报告"""
    print("\n" + "="*80)
    print("💻 系统状态报告")
    print("="*80)
    
    data = load_json('system_status.json')
    if not data:
        return
    
    print(f"\n生成时间: {data.get('timestamp', 'N/A')}")
    
    # 系统信息
    sys_info = data.get('system_info', {})
    print(f"\n🖥️  系统信息:")
    print(f"   • 操作系统: {sys_info.get('os', 'N/A')}")
    print(f"   • Python 版本: {sys_info.get('python_version', 'N/A')}")
    print(f"   • 主机名: {sys_info.get('hostname', 'N/A')}")
    
    # 资源使用
    resources = data.get('resource_usage', {})
    print(f"\n💾 资源使用:")
    print(f"   • CPU 使用率: {resources.get('cpu_percent', 0):.1f}%")
    print(f"   • 内存: {resources.get('memory_used_mb', 0):.0f}MB / {resources.get('memory_total_mb', 0):.0f}MB ({resources.get('memory_percent', 0):.1f}%)")
    print(f"   • 磁盘: {resources.get('disk_used_gb', 0):.1f}GB / {resources.get('disk_total_gb', 0):.1f}GB ({resources.get('disk_percent', 0):.1f}%)")
    
    # 组件状态
    components = data.get('components_status', {})
    print(f"\n🔧 组件状态:")
    for comp_name, status in components.items():
        icon = "✅" if status.get('status') == 'active' else "⚠️"
        print(f"   {icon} {comp_name}: {status.get('note', 'N/A')}")
    
    print("\n📋 完整数据:")
    print(json.dumps(data, indent=2, ensure_ascii=False))


def view_health_report():
    """查看健康检查报告"""
    print("\n" + "="*80)
    print("🏥 系统健康检查报告")
    print("="*80)
    
    data = load_json('health_report.json')
    if not data:
        return
    
    # 整体健康状态
    health = data.get('overall_health', 'unknown')
    health_icon = {
        'healthy': '✅',
        'fair': '⚠️',
        'warning': '⚠️',
        'critical': '❌'
    }.get(health, '❓')
    
    print(f"\n{health_icon} 整体健康状态: {health.upper()}")
    
    # 各项检查
    checks = data.get('checks', {})
    print(f"\n🔍 检查项目:")
    for check_name, result in checks.items():
        status = result.get('status', 'unknown')
        icon = "✅" if status == 'ok' else ("⚠️" if status == 'warning' else "❌")
        print(f"   {icon} {check_name}: {status}")
    
    # 问题
    issues = data.get('issues', [])
    if issues:
        print(f"\n❌ 严重问题 ({len(issues)}):")
        for issue in issues:
            print(f"   • {issue}")
    
    # 警告
    warnings = data.get('warnings', [])
    if warnings:
        print(f"\n⚠️  警告 ({len(warnings)}):")
        for warning in warnings:
            print(f"   • {warning}")
    
    # 建议
    recommendations = data.get('recommendations', [])
    if recommendations:
        print(f"\n💡 建议 ({len(recommendations)}):")
        for rec in recommendations:
            print(f"   • {rec}")
    
    if not issues and not warnings:
        print("\n✅ 系统运行正常，未发现问题")
    
    print("\n📋 完整数据:")
    print(json.dumps(data, indent=2, ensure_ascii=False))


def view_all_summaries():
    """查看所有报告摘要"""
    print("\n" + "="*80)
    print("📊 所有报告摘要")
    print("="*80)
    
    report_files = [
        ('daily_summary.json', '每日交易总结'),
        ('model_performance.json', '模型性能摘要'),
        ('system_status.json', '系统状态报告'),
        ('health_report.json', '健康检查报告')
    ]
    
    for filename, title in report_files:
        filepath = reports_dir / filename
        if filepath.exists():
            size_kb = filepath.stat().st_size / 1024
            modified = datetime.fromtimestamp(filepath.stat().st_mtime)
            print(f"\n✅ {title}")
            print(f"   文件: {filename}")
            print(f"   大小: {size_kb:.1f} KB")
            print(f"   更新: {modified.strftime('%Y-%m-%d %H:%M:%S')}")
        else:
            print(f"\n❌ {title} - 文件不存在")
    
    # 列出综合报告
    comprehensive_reports = list(reports_dir.glob('comprehensive_report_*.json'))
    if comprehensive_reports:
        print(f"\n📁 综合报告 ({len(comprehensive_reports)} 个):")
        for report in sorted(comprehensive_reports, reverse=True)[:5]:  # 最近 5 个
            size_kb = report.stat().st_size / 1024
            print(f"   • {report.name} ({size_kb:.1f} KB)")


def main():
    """主函数"""
    if len(sys.argv) < 2:
        print("用法: py utils/view_report.py <report_type>")
        print("\n可用报告类型:")
        print("  daily    - 每日交易总结")
        print("  model    - 模型性能摘要")
        print("  system   - 系统状态报告")
        print("  health   - 健康检查报告")
        print("  all      - 查看所有报告摘要")
        print("\n示例:")
        print("  py utils/view_report.py daily")
        print("  py utils/view_report.py all")
        return
    
    report_type = sys.argv[1].lower()
    
    if report_type == 'daily':
        view_daily_summary()
    elif report_type == 'model':
        view_model_performance()
    elif report_type == 'system':
        view_system_status()
    elif report_type == 'health':
        view_health_report()
    elif report_type == 'all':
        view_all_summaries()
    else:
        print(f"❌ 未知报告类型: {report_type}")
        print("   可用类型: daily, model, system, health, all")


if __name__ == "__main__":
    main()
