"""把 safety 包根加入 sys.path，使同目录平铺的 test_*.py 可在包根 discover 下运行。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
