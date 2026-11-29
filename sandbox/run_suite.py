"""Trusted image entrypoint; ignores submitted pytest configuration and tests."""
import os
import sys
import pytest

if len(sys.argv) != 2 or not sys.argv[1].startswith("tinydb-"):
    raise SystemExit(4)
os.chdir("/tmp")
paths = ["/opt/suite/tests"]
if sys.argv[1] != "tinydb-baseline-v1":
    paths.append("/evaluation/test_evaluation.py")
raise SystemExit(pytest.main([*paths, "-c", "/dev/null", "-p", "no:cacheprovider",
                             "--junitxml=/results/junit.xml", "-q"]))
