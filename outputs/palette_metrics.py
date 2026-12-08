"""Measure contrast and pair separation for Embla’s palette examples."""

from itertools import combinations
from math import dist


def contrast_ratios(sequence, background):
    """Measure the WCAG contrast ratio of each series against the plot surface."""
    plot = _luminance(background)
    values = [_luminance(color) for color in sequence]
    return [(max(plot, value) + .05) / (min(plot, value) + .05) for value in values]


def nearest_color_distances(sequence):
    """Return the nearest pair distance in Oklab × 100 for each vision condition."""
    direct = [_linear_rgb(color) for color in sequence]
    samples = {"Normal": direct}
    for vision, matrix in _VISION_SIMULATIONS.items():
        samples[vision] = [_simulate(color, matrix) for color in direct]
    return {
        vision: 100 * min(dist(a, b) for a, b in combinations(map(_oklab, colors), 2))
        for vision, colors in samples.items()
    }


def _linear_rgb(hex_color):
    rgb = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in rgb)


def _luminance(hex_color):
    return sum(value * weight for value, weight in zip(_linear_rgb(hex_color), (.2126, .7152, .0722)))


# Machado et al., severity 1.0, applied to linear sRGB before the Oklab conversion.
_VISION_SIMULATIONS = {
    "Deuteranopia": ((.367322, .860646, -.227968), (.280085, .672501, .047413), (-.011820, .042940, .968881)),
    "Protanopia": ((.152286, 1.052583, -.204868), (.114503, .786281, .099216), (-.003882, -.048116, 1.051998)),
}


def _oklab(rgb):
    r, g, b = rgb
    l = (.4122214708 * r + .5363325363 * g + .0514459929 * b) ** (1 / 3)
    m = (.2119034982 * r + .6806995451 * g + .1073969566 * b) ** (1 / 3)
    s = (.0883024619 * r + .2817188376 * g + .6299787005 * b) ** (1 / 3)
    return (
        .2104542553 * l + .7936177850 * m - .0040720468 * s,
        1.9779984951 * l - 2.4285922050 * m + .4505937099 * s,
        .0259040371 * l + .7827717662 * m - .8086757660 * s,
    )


def _simulate(rgb, matrix):
    return tuple(max(0, min(1, sum(c * k for c, k in zip(rgb, row)))) for row in matrix)
