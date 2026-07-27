"""项目运行时路径约定。

历史目录 ``.venv`` 实际是一个依赖包集合，并不包含可执行的虚拟环境。
它只能作为系统 site-packages 的后备路径，不能插到 sys.path 最前面，
否则会用不完整的二进制包覆盖当前 Python 环境。
"""

from __future__ import annotations

import os
import sys


PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
LOCAL_DEPENDENCIES = os.path.join(PROJECT_ROOT, ".venv")


def configure_local_dependencies() -> None:
    """把项目根目录设为首选源码路径，把本地依赖设为最后后备。"""
    if PROJECT_ROOT not in sys.path:
        sys.path.insert(0, PROJECT_ROOT)
    if os.path.isdir(LOCAL_DEPENDENCIES) and LOCAL_DEPENDENCIES not in sys.path:
        sys.path.append(LOCAL_DEPENDENCIES)
