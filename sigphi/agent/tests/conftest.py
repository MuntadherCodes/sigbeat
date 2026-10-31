"""Test paths: the agent package, ktlib (reference comparisons) and the original collector under killtest/node."""
import importlib.util
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
AGENT_DIR = os.path.join(ROOT, "sigphi", "agent")
sys.path.insert(0, AGENT_DIR)
sys.path.insert(0, os.path.join(ROOT, "killtest"))

CONFIRM = os.path.join(ROOT, "killtest", "results", "confirm")
JAR = os.path.join(ROOT, "sigphi", "core", "target", "sigphi-core-0.1.0.jar")


def load_original_collector():
    """killtest/node/kt_collector.py as its own module (the agent imports the verbatim copy beside it)."""
    p = os.path.join(ROOT, "killtest", "node", "kt_collector.py")
    spec = importlib.util.spec_from_file_location("kt_collector_orig", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m
