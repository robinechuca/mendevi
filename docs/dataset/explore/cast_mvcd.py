#!/usr/bin/env python

"""Inject the original MVCD athena into a sqlite3 mendevi dataset."""

import csv
import hashlib
import json
import pathlib
import sqlite3
import time

import tqdm

from mendevi.database.create import create_database
from mendevi.database.serialize import binary_to_list, list_to_binary
from mendevi.download.decapsulation import retrive_file

DATABASE = pathlib.Path("athena_mvcd.db")


def fill_t_env_environment(cursor: sqlite3.Cursor) -> None:
    """Fill the table 't_env_environment'."""
    FFMPEG_VERSION = "ffmpeg version 6.1.1 2024-01-08 (compiled from source with libx264, libx265, libsvtav1, vvenc)"
    # deduced from latest stable releases of each library on 2024-01-08
    LIBRAV1E_VERSION = "0.7.0"  # released 2023-12-30 (0.7.1 only in Feb 2024)
    LIBSVTAV1_VERSION = "v1.8.0"  # released 2023-12-11 (v2.0.0 only in Mar 2024)
    LIBVPX_VP9_VERSION = "v1.13.1"  # released 2023-10 (v1.14.0 only after mid-Jan 2024)
    LIBVVDEC_VERSION = "2.1.3"  # released 2023-11-09 (2.2.0 on 2024-01-25)
    LIBVVENC_VERSION = "1.10.0"  # released 2023-12 (1.11.0 on 2024-02-20)
    LIBX265_VERSION = "3.5"  # released 2021-03-16 (3.6 only on 2024-04-04)
    MACHINES = [
        {   # encode + decode
            "env_ffmpeg_version": FFMPEG_VERSION,
            "env_hostname": "lenovo-thinkpad-p1-gen2",
            "env_librav1e_version": LIBRAV1E_VERSION,
            "env_libsvtav1_version": LIBSVTAV1_VERSION,
            "env_libvpx_vp9_version": LIBVPX_VP9_VERSION,
            "env_libvvdec_version": LIBVVDEC_VERSION,
            "env_libvvenc_version": LIBVVENC_VERSION,
            "env_libx265_version": LIBX265_VERSION,
            "env_logical_cores": 12,  # deduced Hyper-Threading
            "env_lshw": json.dumps({
                "children": [
                    {"class": "processor", "configuration": {"cores": "6", "threads": "12"},
                     "product": "Intel(R) Core(TM) i7-9750H CPU @ 2.60GHz", "size": 2600000000},
                    {"class": "memory", "description": "System Memory", "size": 16 * 1024**3},
                ],
                "class": "system",
                "description": "Laptop",
                "product": "ThinkPad P1 Gen 2",
                "vendor": "LENOVO",
            }, sort_keys=True),
            "env_physical_cores": 6,  # deduced from Intel Core i7-9750H
            "env_processor": "x86_64",
            "env_ram": 16 * 1024**3,
            "env_system_version": "Ubuntu 22.04.3 LTS",
        },
        {   # decode only
            "env_ffmpeg_version": FFMPEG_VERSION,
            "env_hostname": "mac-mini-m1",
            "env_kernel_version": "macOS-13.3.1-arm64-arm-64bit",
            "env_librav1e_version": LIBRAV1E_VERSION,
            "env_libsvtav1_version": LIBSVTAV1_VERSION,
            "env_libvpx_vp9_version": LIBVPX_VP9_VERSION,
            "env_libvvdec_version": LIBVVDEC_VERSION,
            "env_libvvenc_version": LIBVVENC_VERSION,
            "env_libx265_version": LIBX265_VERSION,
            "env_logical_cores": 8,  # deduced not SMT on Apple silicon
            "env_lshw": json.dumps({
                "children": [
                    {"class": "processor", "configuration": {"cores": "8"},
                     "product": "Apple M1"},
                    {"class": "memory", "description": "Unified Memory", "size": 16 * 1024**3},
                ],
                "class": "system",
                "description": "Desktop Computer",
                "product": "Mac mini (M1)",
                "vendor": "Apple",
            }, sort_keys=True),
            "env_physical_cores": 8,  # deduced Apple M1 octa-core (4P + 4E)
            "env_processor": "arm",
            "env_ram": 16 * 1024**3,
            "env_system_version": "macOS Ventura 13.3.1",
        },
        {   # decode only
            "env_ffmpeg_version": FFMPEG_VERSION,
            "env_hostname": "mac-studio-m1-ultra",
            "env_kernel_version": "macOS-13.5-arm64-arm-64bit",
            "env_librav1e_version": LIBRAV1E_VERSION,
            "env_libsvtav1_version": LIBSVTAV1_VERSION,
            "env_libvpx_vp9_version": LIBVPX_VP9_VERSION,
            "env_libvvdec_version": LIBVVDEC_VERSION,
            "env_libvvenc_version": LIBVVENC_VERSION,
            "env_libx265_version": LIBX265_VERSION,
            "env_logical_cores": 20,
            "env_lshw": json.dumps({
                "children": [
                    {"class": "processor", "configuration": {"cores": "20"},
                     "product": "Apple M1 Ultra"},
                    {"class": "memory", "description": "Unified Memory", "size": 64 * 1024**3},
                ],
                "class": "system",
                "description": "Desktop Computer",
                "product": "Mac Studio (M1 Ultra)",
                "vendor": "Apple",
            }, sort_keys=True),
            "env_physical_cores": 20,  # deduced Apple M1 Ultra 20 cores (16P + 4E)
            "env_processor": "arm",
            "env_ram": 64 * 1024**3,
            "env_system_version": "macOS Ventura 13.5",
        },
    ]
    for machine in MACHINES:
        cursor.execute(
            (
                f"INSERT INTO t_env_environment ({', '.join(machine)}) "
                f"VALUES ({', '.join('?'*len(machine))})"
            ),
            list(machine.values()),
        )


def fill_t_vid_video(cursor: sqlite3.Cursor) -> dict:
    """Fill the video properties."""
    database = retrive_file("src_videos.db.xz.torrent")  # dowload and decompress
    idx_to_vid_id = {}
    with (
        (pathlib.Path("Video complexity") / "complexity.csv").open("r") as csvfile,
        sqlite3.connect(f"file:{database}?mode=ro&immutable=1", uri=True) as ref_conn,
    ):
        ref_conn.row_factory = sqlite3.Row
        cursor_ref = ref_conn.cursor()
        for mvcd_row in csv.DictReader(csvfile):
            if mvcd_row["video"] == "0310":  # to solve a bug in inter4k dataset
                continue
            mendevi_row = dict(cursor_ref.execute(
                "SELECT * FROM t_vid_video WHERE vid_name=?",
                (f"{int(mvcd_row['video'])}.mp4",),
            ).fetchone())
            del mendevi_row["vid_frames"]
            mendevi_row["vid_rms_sobel"] = list_to_binary([float(mvcd_row["SI"])/255.0])
            mendevi_row["vid_rms_time_diff"] = list_to_binary([float(mvcd_row["TI"])/255.0])
            mendevi_row["vid_spatial_dct"] = list_to_binary([float(mvcd_row["SC"])/255.0])  # or "E"
            mendevi_row["vid_tc_dct"] = list_to_binary([float(mvcd_row["TC"])/255.0])
            mendevi_row["vid_temporal_dct"] = list_to_binary([float(mvcd_row["h"])/255.0])
            del mendevi_row["vid_uvq"]
            cursor.execute(
                (
                    f"INSERT INTO t_vid_video ({', '.join(mendevi_row)}) "
                    f"VALUES ({', '.join('?'*len(mendevi_row))})"
                ),
                list(mendevi_row.values()),
            )
            idx_to_vid_id[int(mvcd_row['video'])] = mendevi_row["vid_id"]
    idx_to_vid_id[310] = idx_to_vid_id[849]  # fix inter4k mistake
    return idx_to_vid_id


def fill_encode(cursor: sqlite3.Cursor, idx_to_vid_id: dict) -> None:
    """Fill the encoding table."""
    with (pathlib.Path("Encoding") / "encoding.csv").open("r") as csvfile:
        reader = csv.DictReader(csvfile)
        for row in tqdm.tqdm(csv.DictReader(csvfile)):
            # activity
            duration = float(row["runtime"])
            power = float(row["total_energy"]) / duration
            activity = {
                "act_start": time.time(),  # not in mvcd
                "act_duration": duration,  # not usertime
                "act_rapl_dt": list_to_binary([duration]),
                "act_rapl_power": list_to_binary([power]),
            }
            (act_id,) = cursor.execute(
                (
                    f"INSERT INTO t_act_activity ({', '.join(activity)}) "
                    f"VALUES ({', '.join('?'*len(activity))}) RETURNING act_id"
                ),
                list(activity.values()),
            ).fetchone()
            # encode
            height = int(row['resolution'][:-1])
            width = {540: 960, 720: 1280, 1080: 1920, 2160: 3840}[height]
            enc_filter = f"\"select='not(mod(n,{60//int(row['framerate'])})),scale={width}x{height}'\""
            enc_cmd = (  # according to https://github.com/cd-athena/MVCD/blob/main/run_encoding.py
                "ffmpeg -i src.mp4 "
                f"-frames {32 if row['framerate'] == '30' else 64} -g 32 "
                f"-vf {enc_filter} "
                f"-preset {row['preset']} -c:v {row['codec']} -qp {row['qp']} "
                "/tmp/dst.mp4"
            )
            mendevi_row = {  # no enc_log, enc_threads
                "enc_src_vid_id": idx_to_vid_id[int(row["video"])],
                "enc_dst_vid_id": hashlib.md5(enc_cmd.encode()).hexdigest(),
                "enc_env_id": 1,  # lenovo
                "enc_act_id": act_id,
                "enc_cmd": enc_cmd,
                "enc_effort": "fast",  # preset = vvenc:faster, libsvtav1:13 libx264:ultrafast, libx265:ultrafast
                "enc_encoder": {"vvenc": "libvvenc"}.get(row["codec"], row["codec"]),
                "enc_filter": enc_filter,
                "enc_fps": int(row["framerate"]),
                "enc_height": height,
                "enc_mode": "qp",
                "enc_pix_fmt": "yuv420p",  # same as source
                "enc_quality": float(row["qp"]) / {  # matching in file encoder.py
                    "libsvtav1": 63.0, "libvpx-vp9": 63.0, "vvenc": 63.0, "libx264": 51.0, "libx265": 51.0,
                }[row["codec"]],
                "enc_width": width,
            }
            cursor.execute(
                (
                    f"INSERT INTO t_enc_encode ({', '.join(mendevi_row)}) "
                    f"VALUES ({', '.join('?'*len(mendevi_row))})"
                ),
                list(mendevi_row.values()),
            )


if __name__ == "__main__":
    sql_dataset = create_database(DATABASE)
    with sqlite3.connect(DATABASE) as conn:
        # conn.executescript(
        #     "PRAGMA synchronous=OFF;"  # avoid os flush
        #     "PRAGMA temp_store=MEMORY;"  # keep some file in ram rather hard disk
        #     "PRAGMA cache_size=-1000000;",  # keep more thinks in ram, approx 1 Go
        # )
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        print("t_env_environment")
        fill_t_env_environment(cursor)
        print("t_vid_video")
        idx_to_vid_id = fill_t_vid_video(cursor)
        print("t_encode")
        fill_encode(cursor, idx_to_vid_id)
