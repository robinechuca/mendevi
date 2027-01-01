# Copyright (C) 2027 Robin Richard and Thomas Maugey and Anne-Cecile Orgerie
# SPDX-License-Identifier: GPL-3.0-or-later

"""Perform the video properties measures."""

import pathlib
import random

import click
lazy from context_verbose import Printer

from mendevi.probe import probe_and_store
from mendevi.utils import compute_video_hash

from .parse import parse_videos_database


def _parse_args(prt: Printer, kwargs: dict) -> None:
    """Verification of the arguments."""
    kwargs["ref"] = kwargs.get("ref", ())
    assert isinstance(kwargs["ref"], tuple), kwargs["ref"]
    assert all(isinstance(r, str) for r in kwargs["ref"]), kwargs["ref"]
    kwargs["ref"] = [pathlib.Path(r).expanduser() for r in kwargs["ref"]]
    assert all(r.is_file() for r in kwargs["ref"]), kwargs["ref"]
    if kwargs["ref"]:
        prt.print(f"ref       : {', '.join(r.name for r in kwargs['ref'])}")
    for met in [
        "brisque",
        "lpips_alex",
        "lpips_vgg",
        "msssim",
        "psnr",
        "rms_sobel",
        "rms_time_diff",
        "spatial_dct",
        "ssim",
        "tc_dct",
        "temporal_dct",
        "uvq",
        "vif",
        "vmaf",
    ]:
        assert met in kwargs, f"{met} not in {sorted(kwargs)}"
        assert isinstance(kwargs[met], bool), kwargs[met].__class__.__name__
        prt.print(f"{met:<10}: {'yes' if kwargs[met] else 'no'}")


@click.command()
@click.argument("videos", nargs=-1, type=click.Path())
@click.option("-d", "--database", type=click.Path(), help="The database path.")
@click.option(
    "-r", "--ref",
    type=click.Path(),
    multiple=True,
    help="The reference video for comparative metrics.",
)
@click.option(
    "--brisque/--no-brisque",
    default=False,
    help="Compute the BRISQUE complexity or not.",
)
@click.option(
    "--lpips-alex/--no-lpips-alex",
    default=False,
    help="Compute the LPIPS-ALEX metric or not.",
)
@click.option(
    "--lpips-vgg/--no-lpips-vgg",
    default=False,
    help="Compute the LPIPS-VGG metric or not.",
)
@click.option(
    "--msssim/--no-msssim",
    default=False,
    help="Compute the Multi-Scaled SSIM (5 resize of factor 2^n, apply to classical ssim) or not.",
)
@click.option(
    "--psnr/--no-psnr",
    default=True,
    help="Compute the 611 yuv PSNR or not.",
)
@click.option(
    "--rms-sobel/--no-rms-sobel",
    default=True,
    help="Compute the spatial information (SI) ITU-T P.910 or not.",
)
@click.option(
    "--rms-time-diff/--no-rms-time-diff",
    default=True,
    help="Compute the temporal information (TI) ITU-T P.910 or not.",
)
@click.option(
    "--spatial-dct/--no-spatial-dct",
    default=True,
    help="Compute the dct based complexity matching E of VCA or SC of EVCA, or not.",
)
@click.option(
    "--ssim/--no-ssim",
    default=True,
    help="Compute the 611 yuv SSIM gauss win 11x11 sigma 1.5 or not.",
)
@click.option(
    "--tc-dct/--no-tc-dct",
    default=True,
    help="Compute the TC of EVCA temporal complexity, or not.",
)
@click.option(
    "--temporal-dct/--no-temporal-dct",
    default=False,
    help="Compute the h of VCA temporal complexity, or not.",
)
@click.option("--uvq/--no-uvq", default=False, help="Compute the UVQ or not.")
@click.option("--vif/--no-vif", default=False, help="Compute the VIF or not.")
@click.option(
    "--vmaf/--no-vmaf",
    default=False,
    help="Compute the VMAF model vmaf_v1.0.16_3d0h on 1920 x 1080 screen or not.",
)
def main(videos: tuple[str], database: str | None = None, **kwargs: dict) -> None:
    """Measure the video properties and metrics.

    \b
    Parameters
    ----------
    videos : tuple[pathlike], optional
        All videos to be analysed. It can be a glob expression, a directory or a file path.
    database : pathlike, optional
        The path to the database where all measurements are stored.
        If a folder is provided, the database is created inside this folder.
    \\*\\*kwargs: dict
        Please refer to the detailed arguments below.
    ref : tuple(pathlike), optional
        If provided, in addition to the original video ``o``,
        which has been transcoded to produce video ``x``,
        the metrics will also be calculated in relation to these reference videos ``ref``.
        Finaly comparatives metrics will be between ``o`` and ``x``, and also ``ref`` and ``x``.
    lpips_alex, lpips_vgg, psnr, ssim, vif, vmaf : boolean
        If True, compute the comparative video metric, otherwise, skip it.
        By default, only psnr and ssim are activated.
    brisque, rms_sobel, rms_time_diff, spatial_dct, tc_dct, temporal_dct, uvq : boolean
        If True, compute the absolute no reference metric, otherwise, skip it.
        By default, only brisque and uvq are disable.

    """
    with Printer("Parse configuration...") as prt:
        videos, database = parse_videos_database(prt, videos, database)
        _parse_args(prt, kwargs)

    kwargs["ref"]: dict[pathlib.Path, bytes] = compute_video_hash(kwargs["ref"])

    # do the job
    random.shuffle(videos)  # heuristic to improve efficiency of multiple acces
    lock_conn = None  # to avoid to many open/close connections (keep alive)
    for i, video in enumerate(sorted(kwargs["ref"]) + videos):
        with Printer(f"Probe {i+1}/{len(videos)+len(kwargs['ref'])}...", color="cyan") as prt:
            lock_conn = probe_and_store(database, video, lock_conn=lock_conn, **kwargs)
            prt.print_time()
