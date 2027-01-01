import os
import tempfile

os.environ["ACCESS_CODE"] = "test-code"
os.environ["ANTHROPIC_API_KEY"] = "fake-key"
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")
