from transport import Transport,IndexParser,clean
import concurrent.futures,json,pathlib,re,urllib.parse
sites={"icc":"https://instituteofcatholicculture.org/","catholicroute":"https://catholicroute.com/","churchfathers":"https://www.churchfathers.org/"}
def inspect(pair):
 k,u=pair
 t=Transport(timeout=25,delay=3)
 try:
  p,txt=t.fetch(u,index=True)
  parser=IndexParser();parser.feed(txt);parser.finish()
  print(k, "OK",p,len(txt),len(parser.links),flush=True)
  a=[{"url":x.href,"title":x.title} for x in parser.links if x.title]
  pathlib.Path(k+"-probe.json").write_text(json.dumps({"url":p,"links":a,"logs":t.logs,"title":re.findall(r"<title[^>]*>(.*?)</title>",txt,re.I|re.S)[:1]},ensure_ascii=False,indent=2))
 except Exception as e:
  print(k,"ERROR",str(e),flush=True)
  pathlib.Path(k+"-probe.json").write_text(json.dumps({"url":u,"error":str(e),"logs":t.logs},ensure_ascii=False,indent=2))
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:list(ex.map(inspect,sites.items()))
