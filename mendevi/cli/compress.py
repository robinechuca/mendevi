# Copyright (C) 2027 Robin Richard and Thomas Maugey and Anne-Cecile Orgerie
# SPDX-License-Identifier: GPL-3.0-or-later

"""Compress a video with an estimated ffmpeg cmd based on a predictive model."""

import pathlib

import click
lazy from context_verbose import Printer

from mendevi.cst.labels import LABELS
from mendevi.database.meta import extract_names, get_extractor
from mendevi.models.nn import DNN

from .parse import parse_expr, parse_videos_database

DEFAULT_LOSS = "(psnr-40)**2"
NAMES_DOC = "        ".join(
    f"* {n}: {get_extractor(n).legend}.\n" for n in LABELS
)
DOCSTRING = f"""Compress a batch of videos.

\b
It uses a pre-trained model to predict the best ffmpeg command.
By best, it means that minimize the criteria you want.

\b
Parameters
----------
videos : tuple[pathlike], optional
    All videos to be reencoded. It can be a glob expression, a directory or a file path.
database : pathlike, default=~/.cache/mendevi/compress.db
    The path to the database where all measurements are stored.
    If a folder is provided, the database is created inside this folder.
loss : str, default={DEFAULT_LOSS!r}
    The Python expression of the loss function, ie the criteria you want to minimize.
    It can involved the following variables:
        {NAMES_DOC}

"""


def _parse_args(prt: Printer, kwargs: dict) -> None:
    """Verification of the arguments."""
    # loss
    assert "loss" in kwargs, sorted(kwargs)
    assert isinstance(kwargs["loss"], str), kwargs["y"].__class__.__name__
    assert kwargs["loss"], "you must provide the -loss option"
    parse_expr(kwargs["loss"], prt, "loss      ")


@click.command(help=DOCSTRING)
@click.argument("videos", nargs=-1, type=click.Path())
@click.option("-d", "--database", type=click.Path(), help="The database path.")
@click.option(
    "-l", "--loss",
    type=str,
    default=DEFAULT_LOSS,
    help="The discriminating criterion for color.",
)
def main(videos: tuple[str], database: str | None = None, **kwargs: dict) -> None:
    """See docstring at DOCSTRING."""
    # parse arguments
    if database is None:
        database = pathlib.Path.home() / ".cache" / "mendevi" / "compress.db"
        database.parent.mkdir(mode=0o777, parents=True, exist_ok=True)
    with Printer("Parse configuration...") as prt:
        videos, database = parse_videos_database(prt, videos, database)
        _parse_args(prt, kwargs)

    # load model
    with Printer("Create a model...") as prt:
        pred_vars = extract_names(kwargs["loss"])
        prt.print(f"predict vars: {', '.join(sorted(pred_vars))}")
        model = DNN(
            input_labels=[
                "rms_sobel", "rms_time_diff", "spatial_dct", "tc_dct",
                "nb_frames", "height", "width", "bitrate",
                "encoder", "effort", "mode", "quality",
            ],
            output_labels=pred_vars,
            aggregation=[],
        )

    # perform all reencoding
    for i, video in enumerate(sorted(videos)):
        with Printer(f"Compress {i+1}/{len(videos)}...", color="cyan") as prt:
            # 1 step, probe the video to be reencoded
            vid_kwargs = model.extract_video_props(video, database)
            for param, value in vid_kwargs.items():
                prt.print(f"{param:<{max(map(len, vid_kwargs))}}: {value}")
            prt.print_time()

            # # 2 step, predict the cmd
            # raise NotImplementedError
