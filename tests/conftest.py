import atexit
import os
from tempfile import TemporaryDirectory

temporary = TemporaryDirectory(prefix="ageessay-tests-")
atexit.register(temporary.cleanup)
os.environ["AGESSAY_HOME"] = temporary.name
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
