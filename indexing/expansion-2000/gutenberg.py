from transport import Transport
import pathlib,csv,io,json,collections,re
URL="https://www.gutenberg.org/cache/epub/feeds/pg_catalog.csv"
t=Transport(timeout=45,delay=8)
p,d=t.rules(URL)
print("robots",d,p.can_fetch(t.agent,URL),flush=True)
if not p.can_fetch(t.agent,URL):raise SystemExit("Publisher robots policy disallows direct feed path.")
final,status,raw,enc,cut,ct=t._get(URL,d,50_000_000,policy=p)
print(status,len(raw),ct,cut,flush=True)
if status!=200 or cut:raise SystemExit("Feed incomplete.")
txt=raw.decode('utf-8-sig',errors='strict')
rows=list(csv.DictReader(io.StringIO(txt)))
print('rows',len(rows),'columns',list(rows[0]),flush=True)
# Save only metadata subset, not ebooks or copyrighted text.
relevant=[]
for r in rows:
  su=r.get("Subjects","")
  if re.search(r'\b(Catholic|Catholicism|Church Fathers|Christian saints|Christian literature, Early|Theology, Doctrinal|Christian ethics|Christianity -- Early church|Scholasticism|Monasticism|Christian spirituality|Mysticism|Mariology|Papacy|Popes|Church history|Church and state)\b',su,re.I):
   relevant.append(r)
print("relevant subjects",len(relevant))
pathlib.Path('gutenberg-metadata-candidates.json').write_text(json.dumps(relevant,ensure_ascii=False,indent=2))
pathlib.Path('gutenberg-transport.json').write_text(json.dumps(t.logs,ensure_ascii=False,indent=2))
