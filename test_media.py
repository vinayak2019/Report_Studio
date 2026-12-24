import unittest,tempfile,base64,json
from pathlib import Path
from io import BytesIO
from PIL import Image,ImageDraw
import storage as s
from pdf_export import make_pdf
from media import image_bytes
class MediaTests(unittest.TestCase):
 def test_media_submission_and_retrieval(self):
    with tempfile.TemporaryDirectory() as tmp:
      e=s.engine("sqlite:///"+str(Path(tmp)/"test.db"))
      code=s.create_assignment(e,"Calorimetry lab report","CHEM 121","", [{"title":"Results","prompt":""},{"title":"Discussion","prompt":""}])
      a=s.assignment(e,code); rid,token=s.start_report(e,a,"Example Student")
      buf=BytesIO(); im=Image.new("RGB",(600,360),"white");draw=ImageDraw.Draw(im)
      draw.line([(60,310),(60,30),(60,310),(550,310)],fill="#162339",width=3)
      draw.line([(60,260),(160,240),(260,150),(360,110),(460,90),(550,85)],fill="#5b45c8",width=6)
      im.save(buf,format="PNG")
      src="data:image/png;base64,"+base64.b64encode(buf.getvalue()).decode()
      fig=f'<figure><img src="{src}" onerror="alert(1)"><figcaption>Temperature versus time.</figcaption></figure>'
      table='<figure><figcaption>Measured temperatures.</figcaption><table><thead><tr><th>Time (s)</th><th>Temperature (°C)</th></tr></thead><tbody>'+''.join(f'<tr><td>{i*10}</td><td>{21+i/10:.1f}</td></tr>' for i in range(39))+'</tbody></table></figure>'
      p={"session":"test_media_session","seq":1,"revision":0,"content":["<p>Recorded measurements:</p>"+table+fig,"<p>Results show a rise in temperature.</p>"+fig],"events":[],"visible":1,"hidden":0}
      f=lambda r,a:make_pdf(r,a,"https://example.streamlit.app")
      ack=s.save(e,rid,p,f);self.assertEqual(ack["revision"],1)
      draft=s.resume(e,token);self.assertIn(src,draft["content"]);self.assertNotIn("onerror",draft["content"])
      bad=s.save(e,rid,dict(p,seq=2,revision=1,content=["<figure><img src='https://evil.test/image.png'><figcaption>Bad</figcaption></figure>","Text"]),f);self.assertFalse(bad["saved"])
      blank=s.save(e,rid,dict(p,seq=3,revision=1,content=[p["content"][0].replace("Measured temperatures.",""),p["content"][1]],submit=True),f);self.assertIn("caption",blank["error"])
      final=s.save(e,rid,dict(p,seq=4,revision=2,submit=True),f);self.assertTrue(final["submitted"])
      r=s.report(e,rid);self.assertTrue(r["pdf"].startswith(b"%PDF"))
      self.assertEqual(r["pdf"],s.verify(e,r["verify_token"])["pdf"])
      Path("/tmp/report_media_test.pdf").write_bytes(r["pdf"])
if __name__=="__main__":unittest.main()
