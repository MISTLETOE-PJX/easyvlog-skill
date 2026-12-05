import importlib.util
import unittest
from pathlib import Path

path=Path(__file__).resolve().parents[1]/'scripts'/'easyvlog.py'
spec=importlib.util.spec_from_file_location('easyvlog',path)
easyvlog=importlib.util.module_from_spec(spec)
spec.loader.exec_module(easyvlog)

class SubtitleTests(unittest.TestCase):
    def test_reflow_retains_all_text_and_has_positive_times(self):
        cues=[(0.2,1.0,'大家好我来自河南省南'),(1.0,2.4,'阳市唐河县。'),(3.0,4.0,'欢迎观看。')]
        out=easyvlog.reflow(cues,max_chars=8)
        self.assertEqual(''.join(c[2] for c in cues),''.join(c[2] for c in out))
        self.assertTrue(all(a<b for a,b,_ in out))
        self.assertEqual(out[0][0],cues[0][0])
        self.assertEqual(out[-1][1],cues[-1][1])

    def test_long_pause_is_not_combined(self):
        cues=[(0,1,'第一段'),(3,4,'第二段')]
        self.assertEqual(easyvlog.reflow(cues),cues)

if __name__=='__main__': unittest.main()
