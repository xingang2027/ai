"""
批量修复src目录下所有Python文件的导入路径

功能：
1. 扫描src目录下所有.py文件
2. 修复from xxx.yyy import的导入语句
3. 添加sys.path设置
"""

import os
from pathlib import Path

# 项目根目录 (从 scripts/utilities 上两级)
SCRIPT_DIR = Path(__file__).parent
PROJECT_ROOT = SCRIPT_DIR.parent.parent

# src目录
SRC_DIR = PROJECT_ROOT / "src"

# 模块映射关系
MODULE_MAPPING = {
    "from core.": "from src.core.",
    "from agents.": "from src.agents.",
    "from utils.": "from src.utils.",
    "from ai_models.": "from src.ai_models.",
    "from backtest.": "from src.backtest.",
}

def fix_imports_in_file(file_path):
    """修复单个文件中的导入路径"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()

        original_content = content
        lines = content.split('\n')
        modified = False

        for i, line in enumerate(lines):
            for old_prefix, new_prefix in MODULE_MAPPING.items():
                if line.strip().startswith(old_prefix):
                    lines[i] = line.replace(old_prefix, new_prefix, 1)
                    modified = True

        # 添加或修复 sys.path.insert
        if modified:
            # 检查是否已有sys.path设置
            has_sys_path = any('sys.path' in line for line in lines)

            if not has_sys_path:
                # 在import sys之后添加sys.path设置
                new_lines = []
                for line in lines:
                    new_lines.append(line)
                    if line.strip().startswith('import sys') or line.strip().startswith('from pathlib'):
                        # 在这个import之后添加sys.path设置
                        if 'sys' in line and not any('sys.path' in l for l in new_lines):
                            new_lines.append('')
                            new_lines.append('# 添加项目根目录到路径')
                            new_lines.append('import sys')
                            new_lines.append('from pathlib import Path')
                            new_lines.append('sys.path.insert(0, str(Path(__file__).parent.parent))')
                            new_lines.append('')
                            break

                content = '\n'.join(new_lines)

        if modified:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
            return True
        return False

    except Exception as e:
        print(f"Error processing {file_path}: {e}")
        return False

def scan_and_fix(directory):
    """扫描目录并修复所有Python文件"""
    fixed_count = 0
    total_count = 0

    for root, dirs, files in os.walk(directory):
        for file in files:
            if file.endswith('.py'):
                file_path = Path(root) / file
                total_count += 1

                if fix_imports_in_file(file_path):
                    print(f"Fixed: {file_path.relative_to(PROJECT_ROOT)}")
                    fixed_count += 1

    return total_count, fixed_count

if __name__ == "__main__":
    print("=" * 60)
    print("批量修复导入路径")
    print("=" * 60)
    print(f"扫描目录: {SRC_DIR}")
    print()

    total, fixed = scan_and_fix(SRC_DIR)

    print()
    print("=" * 60)
    print(f"扫描完成: 共 {total} 个Python文件，修复 {fixed} 个文件")
    print("=" * 60)
