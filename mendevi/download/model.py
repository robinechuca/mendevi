# Copyright (C) 2027 Robin Richard and Thomas Maugey and Anne-Cecile Orgerie
# SPDX-License-Identifier: GPL-3.0-or-later

"""Get model wait."""

import pathlib
import shutil

lazy import requests
lazy from context_verbose import Printer

from mendevi.utils import get_project_root


def try_get_model(name: str) -> pathlib.Path | None:
    """Copy the model to the cache or download it from git."""
    assert isinstance(name, str), name.__class__.__name__

    # look in cachedir
    cachedir = pathlib.Path.home() / ".cache" / "mendevi"
    cachedir.mkdir(mode=0o777, parents=True, exist_ok=True)
    if (file := cachedir / name).exists():
        return file

    # look on the local cloned mendevi git
    local = {p.name: p for p in probe_local_model()}
    if name in local:
        # copy in mendevi cachedir for transparent compatibility with Model.load
        shutil.copy(local[name], cachedir / name)
        return cachedir / name

    # download online
    with Printer(f"Download {name!r}...", color="green") as prt:
        # look avalable list
        prt.print("get url")
        online = probe_online_model()
        if name in online:
            # download torrent file
            prt.print(f"download {online[name]}")
            req = requests.get(online[name], stream=True, timeout=60)
            req.raise_for_status()
            torrent_data = req.raw.data
            prt.print(f"{len(torrent_data)} bytes retrieved")
            assert torrent_data

            # write the file
            with file.open("wb") as raw:
                raw.write(torrent_data)
            return file

    return None


def probe_online_model() -> dict[str, str]:
    """Search on GitLab online for the names of available model weights.

    Returns
    -------
    models : dict
        For each model name name, provide the URL for downloading it.

    Examples
    --------
    >>> from pprint import pprint
    >>> from mendevi.download.model import probe_online_model
    >>> pprint(sorted(probe_online_model()))
    >>>

    """
    url = (
        "https://gitlab.inria.fr/api/v4/projects/rrichard%2Fmendevi/repository/tree"
        "?path=weight&per_page=100"
    )
    req = requests.get(url, timeout=60)
    req.raise_for_status()
    all_files = req.json()
    return {
        f["name"]: f"https://gitlab.inria.fr/rrichard/mendevi/-/raw/main/{f['path']}"
        for f in all_files if f["name"].endswith(".pk.xz")
    }


def probe_local_model() -> set[pathlib.Path]:
    """Search for the names of locally accessible models (if the mendevi repository is cloned).

    Returns
    -------
    models : set[pathlib.Path]
        Provide all the local model files.

    Examples
    --------
    >>> from pprint import pprint
    >>> from mendevi.download.model import probe_local_model
    >>> pprint(sorted(t.name for t in probe_local_model()))
    ['compress.pk.xz']
    >>>

    """
    return set((get_project_root().parent / "weight").glob("*.pk.xz"))
