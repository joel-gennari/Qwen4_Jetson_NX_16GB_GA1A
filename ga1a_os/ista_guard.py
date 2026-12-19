"""Run the pinned one-second monitor with bounded, volatile telemetry."""
from contextlib import contextmanager
import runpy
import sys


@contextmanager
def telemetry(path, mode, newline):
    # Keep one hour per file. Never log model output, keys or command lines.
    class Rows:
        def __init__(self):
            self.file = open(path, mode, newline=newline)
            self.count = 0

        def write(self, row):
            if self.count == 3601:
                self.file.seek(0)
                self.file.truncate()
                self.file.write(self.header)
                self.count = 1
            if not self.count:
                self.header = row
            self.count += 1
            return self.file.write(row)

        def flush(self):
            self.file.flush()

    rows = Rows()
    try:
        yield rows
    finally:
        rows.file.close()


if __name__ == '__main__':
    sys.argv.pop(0)
    runpy.run_path(sys.argv[0], init_globals={'open': telemetry}, run_name='__main__')
