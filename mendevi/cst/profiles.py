# Copyright (C) 2026 Robin Richard and Thomas Maugey and Anne-Cecile Orgerie
# SPDX-License-Identifier: GPL-3.0-or-later

"""Defines the different video profiles used.

They are derived from various standards:

    * https://trac.ffmpeg.org/wiki/Encode/YouTube
    * https://gist.github.com/mikoim/27e4e0dc64e384adbcb91ff10a2d3678
    * https://developer.apple.com/streaming/hls-authoring-specification-for-apple-devices.html
"""

from fractions import Fraction

PROFILES = {
    "sd": {
        "fps": Fraction(24000, 1001),
        "pix_fmt": "yuv420p",
        "primaries": "smpte170m",
        "range": "tv",
        "resolution": (480, 720),
        "transfer": "smpte170m",
    },
    "hd": {
        "fps": Fraction(25000, 1001),
        "pix_fmt": "yuv420p",
        "primaries": "bt709",  # sRGB
        "range": "tv",
        "resolution": (720, 1280),
        "transfer": "iec61966-2-1, iec61966_2_1",  # sRGB
    },
    "fhd": {
        "fps": Fraction(30000, 1001),
        "pix_fmt": "yuv420p10le",
        "primaries": "bt709",
        "range": "tv",
        "resolution": (1080, 1920),
        "transfer": "bt709",
    },
    "uhd4k": {  # partialy given by https://trac.ffmpeg.org/wiki/Encode/AV1
        "fps": Fraction(60000, 1001),
        "pix_fmt": "yuv420p10le",
        "primaries": "bt2020",
        "range": "pc",
        "resolution": (2160, 3840),
        "transfer": "smpte2084",
    },
}
