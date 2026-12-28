"""Curate only the indicated records, preserving identifiers and authority."""
import json
from pathlib import Path
P=Path(__file__).resolve().parents[1]
f=P/'public/catalog.json'
rows=json.loads(f.read_text())
evidence={
'r193':'Vatican Latin Pastor Aeternus, chapters I–III: primacy, its perpetuity and jurisdiction.',
'r194':'IARCCUM English Pastor Aeternus, chapters II–III: successors of Peter and jurisdiction.',
'r083':'Lumen Gentium §§18, 22–23: the Petrine office and primacy in relation to episcopal collegiality.',
'r101':'Chalcedon canon 28 and accompanying acts explicitly discuss Old Rome’s primacy and Constantinople’s rank. The tag identifies subject matter, not acceptance of every canon.',
'r103':'Acts include Agatho’s letter to the emperor on Petrine authority and preservation of Roman faith; distinguish the letter from the conciliar definition.',
'ext-dab5ea0bc3b7076e':'Sardica canons 3–5 set out the role of the Roman bishop in appeals; this is a historical local council, not itself an ecumenical definition.',
'ext-91ba3491e08fdbb0':'Ut Unum Sint §§88–96 discusses the Bishop of Rome and the exercise of primacy in Christian unity.',
'ext-2916b2f08309e4f7':'Constantinople IV (869–870), canon 21: papal and patriarchal rank and treatment of Roman see. Council status differs in Catholic and Orthodox traditions.',
'ext-876dbd2e7b6d0088':'Florence session 6 (6 July 1439), decree of union with the Greeks: universal primacy and governance.',
'ext-1dd8e356f6ce2a64':'Contra Errores Graecorum II.32–38 deals directly with primacy and jurisdiction; the medieval treatise’s source attributions need historical scrutiny.',
'ext-75a51635e4dc1529':'CDF reflections §§3–13 exclusively discuss the nature and exercise of the primacy.',
'ext-31b1c7aa344ccb98':'Satis Cognitum §§12–15 discusses Petrine succession and primacy of jurisdiction.',
'ext-9c4a38e907cf3121':'Cathedra Sempiterna discusses the enduring teaching and governing authority of Peter’s chair, not merely papal biography.',
}
notes=[]
for r in rows:
 key=r['id']
 if key in evidence:
  before=list(r['topics'])
  r['topics']=[t for t in before if t not in ('Primacy','Papal primacy')]
  r['topics'].insert(0,'Papal primacy')
  notes.append(dict(id=key,url=r['url'],evidence=evidence[key],before=before,after=r['topics']))
 elif key=='r195':
  before=list(r['topics'])
  r['topics']=[t for t in before if t!='Papal primacy']
  if 'Eucharist' not in r['topics']: r['topics'].append('Eucharist')
  notes.append(dict(id=key,url=r['url'],evidence='Linked Denzinger folio 251 covers Dz 691–693 (Filioque, Eucharistic bread, purgatory); primacy is on another folio. Remove primacy from this specific excerpt.',before=before,after=r['topics']))
assert len(notes)==len(evidence)+1
f.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n')
(P/'indexing/primacy-tag-review.json').write_text(json.dumps(notes,ensure_ascii=False,indent=2)+'\n')
