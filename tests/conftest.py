import os
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# Never touch the real user data folder during tests.
os.environ["PYOBEST_DATA_DIR"] = tempfile.mkdtemp(prefix="pyobest-test-")
