"""Scientific report for the popgenetics pipeline.

Layout (each part usable on its own, so later publication-figure steps can reuse it):
  inputs.py     read the manifest and the pipeline's output tables
  model.py      Section: state, numbers, figures, tables, warnings
  sections/     one module per analysis: read files, run checks, compute numbers
  plots/        one module per analysis: pure figure functions (tables in, Figure out)
  render.py     the HTML page and report_data.json
"""
__version__ = "0.1.0"
