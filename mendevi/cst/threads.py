# Copyright (C) 2027 Robin Richard and Thomas Maugey and Anne-Cecile Orgerie
# SPDX-License-Identifier: GPL-3.0-or-later

"""The default number of threads.

according to https://mendevi.readthedocs.io/latest/dataset/explore/multithread.html
"""

import os

THREADS_MAX: int = 8
THREADS = min(THREADS_MAX, os.cpu_count()//2)
