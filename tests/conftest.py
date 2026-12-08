import os

# Existing workflow tests drive the review in one pass; the interactive pauses have their own test.
os.environ.setdefault("INTERACTIVE_REVIEW", "false")
