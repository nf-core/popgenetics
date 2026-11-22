"""The section model shared by every analysis.

A section has exactly one state, and the four are never merged:
  ran           outputs present and every check passed
  skipped       switched off by its parameter (reason names the parameter)
  missing       enabled, but an expected output did not reach the report
  failed_check  outputs present but inconsistent; no figures are drawn from that data
"""
from dataclasses import dataclass, field

RAN = "ran"
SKIPPED = "skipped"
MISSING = "missing"
FAILED_CHECK = "failed_check"
STATES = (RAN, SKIPPED, MISSING, FAILED_CHECK)


class CheckFailed(Exception):
    """Raised by a section when its inputs are inconsistent."""


@dataclass
class Figure:
    name: str          # file stem, e.g. "qc_filtering_steps"
    figure: object     # matplotlib Figure
    caption: str


@dataclass
class Table:
    title: str
    columns: list
    rows: list         # list of lists, already formatted for display
    note: str = ""


@dataclass
class Section:
    key: str
    title: str
    state: str = RAN
    reason: str = ""                                # why skipped / missing / failed
    paragraphs: list = field(default_factory=list)  # plain sentences, already qualified
    numbers: dict = field(default_factory=dict)     # every value shown, for report_data.json
    sources: dict = field(default_factory=dict)     # role -> input file name
    figures: list = field(default_factory=list)
    tables: list = field(default_factory=list)
    warnings: list = field(default_factory=list)    # shown in the section and in the summary
    alerts: list = field(default_factory=list)      # serious problems, shown as a red notice at the top

    def set_state(self, state, reason=""):
        assert state in STATES, state
        self.state = state
        self.reason = reason

    def to_json(self):
        return {
            "title": self.title,
            "state": self.state,
            "reason": self.reason,
            "numbers": self.numbers,
            "sources": self.sources,
            "warnings": self.warnings,
            "alerts": self.alerts,
            "figures": [f.name for f in self.figures],
        }
