import unittest

from jetson.ista123.test_expert import qualify
from jetson.ista124 import bundle, variant


class Gate(unittest.TestCase):
    def test_qualification(self):
        qualify(self,bundle,variant,122)
