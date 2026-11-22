"""Figure functions: data in, matplotlib Figure out. No file reading, no checks.

The same functions serve the report (PNG) and, later, publication exports (PDF/SVG).
"""


def image(path, title):
    """Place a PNG a pipeline step already drew into the report, unchanged.

    Used for figures the report must not redraw: redrawing risks showing something subtly
    different from the file the pipeline published, which is the file a reader will check.
    """
    from . import style
    import matplotlib.image as mpimg
    import matplotlib.pyplot as plt

    style.apply()
    data = mpimg.imread(path)
    height, width = data.shape[0], data.shape[1]
    scale = 8.5 / max(width, 1)
    fig, ax = plt.subplots(figsize=(8.5, max(2.0, height * scale)))
    ax.imshow(data)
    ax.set_axis_off()
    ax.set_title(title)
    fig.tight_layout()
    return fig
