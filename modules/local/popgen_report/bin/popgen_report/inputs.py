"""Manifest and table readers. Nothing here interprets the science."""
import json
import os

import pandas as pd

from .model import CheckFailed


class Manifest:
    """manifest.json written by the POPGEN_REPORT process.

    {"dataset": str, "pipeline": {...}, "params": {...},
     "sections": {key: {"enabled": bool, "skip_param": str|null,
                        "files": {role: file name or null}}}}
    A null file name for an enabled section means the expected output never arrived.
    """

    def __init__(self, path, input_dir):
        with open(path) as handle:
            self.data = json.load(handle)
        self.input_dir = input_dir
        self.dataset = self.data["dataset"]
        self.params = self.data.get("params", {})
        self.pipeline = self.data.get("pipeline", {})
        self.sections = self.data.get("sections", {})
        self.validation = self.data.get("validation", "lenient")
        if self.validation not in ("lenient", "strict"):
            raise ValueError(f"manifest: validation must be lenient or strict, got {self.validation!r}")

    def section(self, key):
        return self.sections.get(key, {"enabled": False, "skip_param": None, "files": {}})

    def path(self, key, role):
        name = self.section(key).get("files", {}).get(role)
        if not name:
            return None
        full = os.path.join(self.input_dir, name)
        return full if os.path.exists(full) else None

    def file_name(self, key, role):
        return self.section(key).get("files", {}).get(role)


def read_plink_table(path):
    """A PLINK 2 report (.smiss, .vmiss, .afreq): tab-separated, header line starts with '#'."""
    with open(path) as handle:
        header = handle.readline()
    if not header.startswith("#"):
        raise CheckFailed(f"{os.path.basename(path)}: expected a header line starting with '#'")
    names = header[1:].rstrip("\n").split("\t")
    table = pd.read_csv(path, sep="\t", skiprows=1, header=None, names=names, dtype=str,
                        keep_default_na=False)
    return table


def read_commented_tsv(path):
    """TSV with leading '# key<TAB>value' comment lines, then a header line.

    Returns (comments dict, DataFrame of strings)."""
    comments = {}
    skip = 0
    with open(path) as handle:
        for line in handle:
            if not line.startswith("#"):
                break
            skip += 1
            parts = line[1:].strip().split("\t", 1)
            if len(parts) == 2:
                comments[parts[0].strip()] = parts[1].strip()
    table = pd.read_csv(path, sep="\t", skiprows=skip, dtype=str, keep_default_na=False)
    return comments, table


def read_tsv(path):
    return pd.read_csv(path, sep="\t", dtype=str, keep_default_na=False)


def to_int(value, what):
    try:
        return int(value)
    except (TypeError, ValueError):
        raise CheckFailed(f"{what}: '{value}' is not a whole number")


def to_float_column(series, what):
    values = pd.to_numeric(series.replace({".": None, "NA": None, "nan": None}), errors="coerce")
    bad = series[values.isna() & ~series.isin([".", "NA", "nan", ""])]
    if len(bad):
        raise CheckFailed(f"{what}: non-numeric value '{bad.iloc[0]}'")
    return values
