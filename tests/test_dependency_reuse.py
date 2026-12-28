import pathlib,tempfile,unittest,sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'deploy'))
from reuse_dependencies import ensure
class TestDependencyReuse(unittest.TestCase):
 def test_exact_requirements_reuse_without_copy(self):
  with tempfile.TemporaryDirectory() as d:
   root=pathlib.Path(d)/'releases';old=root/'old';new=root/'new'
   osrc=old/'catholic-library-old';nsrc=new/'catholic-library-new'
   osrc.mkdir(parents=True);nsrc.mkdir(parents=True)
   (old/'.ready').touch()
   for src in (osrc,nsrc):(src/'requirements.txt').write_text('fastapi==test\n')
   (old/'deps'/'fastapi').mkdir(parents=True);(old/'deps'/'uvicorn').mkdir()
   out=ensure(nsrc,root,'requirements.txt','deps',('fastapi','uvicorn'),installer=lambda p:self.fail('Should reuse exact requirements'))
   self.assertIn('reused',out)
   self.assertTrue((new/'deps').is_symlink())
   self.assertEqual((new/'deps').resolve(),(old/'deps').resolve())
