"""Agency Mode: one folder that runs an agency's whole AI search practice.

An agency workspace holds `agency.toml` (the agency, its brand, its budget and its clients), one ordinary Marmalade
project per client under `clients/`, one prospect snapshot per pitch under `pitches/`, and HQ, the agency's own
dashboard (`hq.html`, with `hq.json` for its agent). Every client folder still works on its own with every other
command; Agency Mode only adds what an agency needs on top: bulk setup, branded client reports, prospect snapshots,
spend caps across clients, and one page across the whole book.
"""
from .workspace import AGENCY, Agency, Client, brand_for, find_root, load  # noqa: F401
