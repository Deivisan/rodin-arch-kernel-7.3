import unittest
class T(unittest.TestCase):
 def test_nao_flashable(self): self.assertTrue(open("README.md").read().count("NAO-FLASHABLE"))
if __name__=="__main__": unittest.main()
