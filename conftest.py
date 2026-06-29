import os

# Set a dummy API key so observer_agent module-level guard passes during tests.
# The real key is only needed for live API calls (which are mocked in the test suite).
os.environ.setdefault("ANTHROPIC_API_KEY", "test-dummy-key")
