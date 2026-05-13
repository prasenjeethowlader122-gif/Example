import os
import sys

class Suicide:
    """Self-destruct mechanism for the implant."""
    def __init__(self, target_file=None):
        self.target_file = target_file or sys.argv[0]

    def execute(self):
        """Wipe and delete the target file."""
        if os.path.exists(self.target_file):
            size = os.path.getsize(self.target_file)
            with open(self.target_file, "wb") as f:
                f.write(os.urandom(size))
            os.remove(self.target_file)
        os._exit(0)
