# Copyright (C) 2026 Robin Richard and Thomas Maugey and Anne-Cecile Orgerie
# SPDX-License-Identifier: GPL-3.0-or-later

"""Predicting absolute values using linear regression."""

lazy import torch

from .base import Model


class LR(Model):
    """Biaised linear regression on all parameters.

    It is a full torch implementation. Complexity :math:`O(n)`.
    """

    def __init__(
        self,
        title: str = "Linear Regression for a predictive model",
        sources: str = (
            "A High-Level Feature Model to Predict the Encoding Energy "
            "of a Hardware Video Encoder\n"
            "Diwakara Reddy, Christian Herglotz, and André Kaup\n"
            "2025"
        ),
        *,
        biaised: bool = True,
        **kwargs: dict,
    ) -> None:
        r"""Gaussian process regression predictive model.

        Parameters
        ----------
        title, sources, \*\*kwargs
            Transmitted to :py:class:`mendevi.models.base.Model`.
        biaised : boolean, default=True
            If True, the linear regression includes a bias term, or y-intercept constant.
            If False, the regression is unbiased, and the y-intercept is zero.

        """
        assert isinstance(biaised, bool), biaised.__class__.__name__
        super().__init__(title=title, sources=sources, **kwargs)
        self._biaised = biaised

    def _fit_vect_norm(self, values: dict[str, torch.Tensor]) -> object:
        """Perform a linear regression on the centered and reduced values."""
        if not self.input_labels_aggreg:  # patological case
            return {
                response: values[response].mean(dim=0, keepdim=True)  # close to 0
                for response in self.output_labels
            }
        obs = torch.cat([values[lbl] for lbl in self.input_labels_aggreg], dim=1)
        if self._biaised:
            obs = torch.cat(  # shape (n_vars+1, n_obs)
                [torch.ones((len(obs), 1), dtype=obs.dtype, device=obs.device), obs], dim=1,
            )
        return {  # shape (n_vars, 1)
            response: torch.linalg.pinv(obs.mT @ obs, hermitian=True) @ obs.mT @ values[response]
            for response in self.output_labels
        }

    def _predict_vect_norm(
        self, values: dict[str, torch.Tensor], parameters: object,
    ) -> dict[str, torch.Tensor]:
        if not self.input_labels_aggreg:  # patological case
            return parameters  # only one observation, shape (n_vars, 1)
        obs = torch.cat([values[lbl] for lbl in self.input_labels_aggreg], dim=1)
        if self._biaised:
            obs = torch.cat(
                [torch.ones((len(obs), 1), dtype=obs.dtype, device=obs.device), obs], dim=1,
            )
        return {name: obs @ beta for name, beta in parameters.items()}


class EncodeLinear(LR):
    """Biaised linear regression to predict parameters on encoding.

    Examples
    --------
    >>> import pprint
    >>> import cutcutcodec
    >>> from mendevi.models.lr import EncodeLinear
    >>> model = EncodeLinear().fit("x264_vs_openh264.db", table="t_enc_encode")
    >>> video = cutcutcodec.utils.get_project_root() / "media" / "video" / "intro.webm"
    >>> pred = model.predict_from_video(
    ...     video, effort="medium", encoder="libx264", quality=0.5, threads=8, mode="crf",
    ... )
    >>> pprint.pprint(pred)  # doctest: +ELLIPSIS
    {'log_act_duration_per_frame': [-1.96...],
     'log_energy_per_frame': [0.525...],
     'log_rate': [6.431...],
     'psnr': [38.2...],
     'ssim': [0.878...]}
    >>>

    """

    def __init__(self) -> None:
        """Initialise the model."""
        super().__init__(
            "Linear prediction of video encoding energy and quality.",
            sources="""
            A High-Level Feature Model to Predict the Encoding Energy of a Hardware Video Encoder
            Diwakara Reddy, Christian Herglotz, and André Kaup
            2025
            """,
            input_labels=[
                "effort",
                "encoder",
                "height",
                "mode",
                "quality",
                "rms_sobel",
                "rms_time_diff",
                "threads",
                "width",
            ],
            output_labels=[
                "log_act_duration_per_frame",
                "log_energy_per_frame",
                "log_rate",
                "psnr",
                "ssim",
            ],
        )
