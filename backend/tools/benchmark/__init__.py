"""Measure how often the statistical tests are right and wrong. A developer tool.

Run it from the backend folder. It is not part of the application:

    python -m tools.benchmark fetch FOLDER
    python -m tools.benchmark run FOLDER --set validation --output results.jsonl.gz
    python -m tools.benchmark report results.jsonl.gz
    python -m tools.benchmark cost
"""
