# Copyright (C) 2027 Robin Richard and Thomas Maugey and Anne-Cecile Orgerie
# SPDX-License-Identifier: GPL-3.0-or-later

"""Compress a video with an estimated ffmpeg cmd based on a predictive model."""

import pathlib

import click
lazy import requests
lazy from context_verbose import Printer

from mendevi.cst.labels import LABELS
from mendevi.cst.urls import URLS
from mendevi.database.meta import extract_names, get_extractor
from mendevi.models.nn import DNN
from mendevi.utils import to_jsonisable

from .parse import parse_expr, parse_videos_database

DEFAULT_LOSS = "(psnr-40)**2"
DEFAULT_MODEL = "compress"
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
model : str, default={DEFAULT_MODEL!r}
    The name of the model used.
urls : tuple[str], default={URLS}
    These are the URLs of the various servers that collect the results of this process
    to build a large collaborative dataset.
"""


def _parse_args(prt: Printer, kwargs: dict) -> None:
    """Verification of the arguments."""
    # loss
    assert "loss" in kwargs, sorted(kwargs)
    assert isinstance(kwargs["loss"], str), kwargs["y"].__class__.__name__
    assert kwargs["loss"], "you must provide the -loss option"
    parse_expr(kwargs["loss"], prt, "loss      ")

    # model
    assert "model" in kwargs, sorted(kwargs)
    assert isinstance(kwargs["model"], str), kwargs["model"].__class__.__name__
    assert kwargs["model"], "you must provide the -model option"
    prt.print(f"model     : {kwargs['model']!r}")

    # url
    assert isinstance(kwargs["url"], tuple), kwargs["url"].__class__.__name__
    assert all(isinstance(u, str) for u in kwargs["url"]), kwargs["url"]
    prt.print(f"urls      : {', '.join(kwargs['url'])}")


@click.command(help=DOCSTRING)
@click.argument("videos", nargs=-1, type=click.Path())
@click.option("-d", "--database", type=click.Path(), help="The database path.")
@click.option(
    "-l", "--loss",
    type=str,
    default=DEFAULT_LOSS,
    help="The discriminating criterion for color.",
)
@click.option(
    "-m", "--model",
    type=str,
    default=DEFAULT_MODEL,
    help="The name of the model used."
)
@click.option(
    "-u", "--url",
    type=str,
    default=[URLS],
    multiple=True,
    help="The url of the server to send the data.",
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
            weights=kwargs["model"],
        )
        if not model.is_fit():
            model.fit(database, table="t_enc_encode")

    # perform all reencoding
    for i, video in enumerate(sorted(videos)):
        with Printer(f"Compress {i+1}/{len(videos)}...", color="cyan") as prt:
            # 1 step, probe the video to be reencoded
            vid_kwargs, raw_sql = model.extract_video_props(video, database, return_raw=True)
            for param, value in vid_kwargs.items():
                prt.print(f"{param:<{max(map(len, vid_kwargs))}}: {value}")
            prt.print_time()
            # send collected data to servers
            for url in kwargs["url"]:
                with Printer(f"Send data to {url}...", color="pink"):
                    try:
                        response: requests.Response = requests.post(
                            url, json={"table": "t_vid_video", "line": to_jsonisable(raw_sql)},
                        )
                    except requests.exceptions.ConnectionError:
                        prt.print("failed to establish a connection to the server")
                    else:
                        prt.print_time()
                        prt.print(f"receved code: {response.status_code}")
                        reply = response.json()
                        prt.print(
                            "the server just created a new row"
                            if reply["is_new"] else
                            "the server just updated an existing row",
                        )
                        prt.print(
                            f"the updated fields are: {', '.join(reply['fields'])}"
                            if reply["fields"] else
                            "the submitted values are identical to those already in the server",
                        )

            # 2 step, predict the cmd
            from mendevi.models import Solver
            import ipdb; ipdb.set_trace()
            solver = Solver(
                model,
                loss=kwargs["loss"],
                grid={k: [v] for k, v in vid_kwargs.items()}
            )
            tested_combinations, loss, cmd = solver.solve(
                video,
                encoder=["libx264", "libsvtav1"],
                return_cmd=True,
            )

