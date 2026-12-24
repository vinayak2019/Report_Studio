import json, tempfile, unittest, time
from pathlib import Path
import storage as s
from pdf_export import make_pdf
class CoreTests(unittest.TestCase):
    def test_report_lifecycle(self):
        with tempfile.TemporaryDirectory() as temp:
            e=s.engine("sqlite:///"+str(Path(temp)/"test.db"))
            code=s.create_assignment(e,"Lab report","CHEM 121","Directions",[{"title":"Results","prompt":"Show results"}])
            a=s.assignment(e,code)
            rid,token=s.start_report(e,a,"Student Example")
            self.assertEqual(s.resume(e,token)["id"],rid)
            self.assertIsNone(s.resume(e,"guess"))
            self.assertIsNone(s.verify(e,s.report(e,rid)["verify_token"]))
            p={"session":"sample_session","seq":1,"revision":0,"content":["<p>Water: H<sub>2</sub>O; <b>ΔH</b></p><script>alert(1)</script>"],"events":[{"id":1,"type":"tab_hidden","time":"2026-12-01T00:00:00Z"}],"visible":1,"hidden":1}
            f=lambda r,a:make_pdf(r,a,"https://example.streamlit.app")
            ack=s.save(e,rid,p,f);self.assertEqual(ack["revision"],1)
            self.assertEqual(s.save(e,rid,p,f)["revision"],1)
            self.assertNotIn("<script>",s.report(e,rid)["content"])
            conflict=s.save(e,rid,dict(p,session="other_session",seq=1),f);self.assertIn("error",conflict)
            empty=s.save(e,rid,dict(p,seq=2,revision=1,content=[""],submit=True),f);self.assertIn("error",empty)
            result=s.save(e,rid,dict(p,seq=3,revision=2,submit=True),f);self.assertTrue(result["submitted"])
            r=s.report(e,rid);self.assertTrue(r["pdf"].startswith(b"%PDF"))
            self.assertEqual(s.verify(e,r["verify_token"])["pdf"],r["pdf"])
            self.assertEqual(s.metrics(r)["tab_switches"],1)
            self.assertIn("error",s.save(e,rid,dict(p,seq=4,revision=3),f))
            self.assertIsNone(s.verify(e,"invalid"))
if __name__=="__main__":unittest.main()
