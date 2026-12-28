"""Private suggestions and review decisions; never writes public catalogue or archive."""
from __future__ import annotations
import argparse, ipaddress, re, time, uuid
from urllib.parse import urlsplit, urlunsplit

SCHEMA = '''
CREATE TABLE IF NOT EXISTS archivist_roles(
 user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
 role TEXT NOT NULL CHECK(role IN ('curator','publisher'))
);
CREATE TABLE IF NOT EXISTS archivist_candidates(
 id TEXT PRIMARY KEY, title TEXT NOT NULL, edition_key TEXT NOT NULL DEFAULT '',
 rights TEXT NOT NULL DEFAULT '', evidence TEXT NOT NULL DEFAULT '',
 subjects TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'pending'
 CHECK(status IN ('pending','held','duplicate','linked-only','eligible-hosting')),
 merged_into TEXT REFERENCES archivist_candidates(id),
 revision INTEGER NOT NULL DEFAULT 1, updated_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS archivist_suggestions(
 id TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 candidate_id TEXT NOT NULL REFERENCES archivist_candidates(id), title TEXT NOT NULL,
 url TEXT NOT NULL, note TEXT NOT NULL, submitted_at INTEGER NOT NULL,
 UNIQUE(user_id,url)
);
CREATE INDEX IF NOT EXISTS archivist_suggestions_candidate ON archivist_suggestions(candidate_id);
CREATE INDEX IF NOT EXISTS archivist_candidates_status ON archivist_candidates(status,updated_at);
CREATE TABLE IF NOT EXISTS archivist_review_events(
 id INTEGER PRIMARY KEY, candidate_id TEXT NOT NULL REFERENCES archivist_candidates(id),
 actor_id INTEGER NOT NULL REFERENCES users(id), action TEXT NOT NULL,
 revision INTEGER NOT NULL, created_at INTEGER NOT NULL
);
'''
ID=re.compile(r'[0-9a-f]{32}\Z')
ROLE={'curator','publisher'}
STATUS={'pending','held','duplicate','linked-only','eligible-hosting'}
RIGHTS={'','unknown','restricted','public-domain','open-license','permission'}

class ReviewError(Exception):
    def __init__(self,status,message): self.status,self.message=status,message

def field(data,key,limit,required=False):
    v=data.get(key,'')
    if not isinstance(v,str) or len(v)>limit or any(ord(x)<32 and x not in '\n\t' for x in v):
        raise ReviewError(400,'Invalid '+key+'.')
    v=v.strip()
    if required and not v: raise ReviewError(400,key+' is required.')
    return v

def safe_url(raw):
    # Never fetch these URLs from this service. Reject obvious local/unsafe destinations.
    if not isinstance(raw,str) or len(raw)>2048 or not raw or any(c.isspace() or ord(c)<33 or c=='\\' for c in raw):
        raise ReviewError(400,'Enter a public HTTPS source URL.')
    try:
        p=urlsplit(raw); host=p.hostname or ''; port=p.port
        if p.scheme!='https' or p.username is not None or p.password is not None or port not in (None,443): raise ValueError()
        if not re.fullmatch(r'[a-zA-Z0-9.-]{4,253}',host) or '.' not in host or host.endswith('.') or host.endswith(('.local','.internal','.localhost','.test','.invalid')): raise ValueError()
        try: ip=ipaddress.ip_address(host)
        except ValueError: ip=None
        if ip is not None or not re.search(r'[a-zA-Z]',host.split('.')[-1]): raise ValueError()
        if any(not re.fullmatch(r'[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?',x) for x in host.split('.')): raise ValueError()
        return urlunsplit(('https',host.lower(),p.path or '/',p.query,p.fragment))
    except (ValueError,UnicodeError): raise ReviewError(400,'Enter a public HTTPS source URL without credentials or private addresses.')

def role_for(con,uid):
    r=con.execute('SELECT role FROM archivist_roles WHERE user_id=?',(uid,)).fetchone()
    return r['role'] if r else 'contributor'

def only(con,uid,publisher=False):
    role=role_for(con,uid)
    if role not in ({'publisher'} if publisher else ROLE): raise ReviewError(403,'Authorized library reviewer required.')
    return role

def own(con,uid):
    return [dict(r) for r in con.execute('''SELECT s.id,s.title,s.url,s.note,s.submitted_at,c.status
        FROM archivist_suggestions s JOIN archivist_candidates c ON c.id=s.candidate_id
        WHERE s.user_id=? ORDER BY s.submitted_at DESC,s.id LIMIT 100''',(uid,))]

def submit(con,uid,data):
    if set(data)-{'title','url','note'}: raise ReviewError(400,'Unexpected suggestion fields.')
    title=field(data,'title',240,True); url=safe_url(field(data,'url',2048,True)); note=field(data,'note',1200)
    if con.execute('SELECT 1 FROM archivist_suggestions WHERE user_id=? AND url=?',(uid,url)).fetchone(): raise ReviewError(409,'You already suggested this source.')
    if con.execute('SELECT COUNT(*) FROM archivist_suggestions WHERE user_id=?',(uid,)).fetchone()[0]>=100: raise ReviewError(429,'Suggestion limit reached.')
    if con.execute('SELECT COUNT(*) FROM archivist_candidates WHERE status IN (\'pending\',\'held\')').fetchone()[0]>=5000: raise ReviewError(429,'Review queue is temporarily full.')
    cid=uuid.uuid4().hex; sid=uuid.uuid4().hex; now=int(time.time())
    con.execute('INSERT INTO archivist_candidates(id,title,updated_at) VALUES(?,?,?)',(cid,title,now))
    con.execute('INSERT INTO archivist_suggestions VALUES(?,?,?,?,?,?,?)',(sid,uid,cid,title,url,note,now))
    return sid

def review_queue(con,uid,status='pending',offset=0):
    role=only(con,uid)
    if status not in STATUS or not isinstance(offset,int) or not 0<=offset<=10000: raise ReviewError(400,'Invalid review filter.')
    count=con.execute('SELECT COUNT(*) FROM archivist_candidates WHERE status=?',(status,)).fetchone()[0]
    rows=[]
    for r in con.execute('SELECT * FROM archivist_candidates WHERE status=? ORDER BY updated_at DESC,id LIMIT 30 OFFSET ?',(status,offset)):
        item=dict(r); item['sources']=[dict(s) for s in con.execute('SELECT title,url,note,submitted_at FROM archivist_suggestions WHERE candidate_id=? ORDER BY submitted_at,id LIMIT 200',(r['id'],))];rows.append(item)
    return {'role':role,'items':rows,'count':count,'offset':offset}

def candidate(con,cid,rev):
    if not isinstance(cid,str) or not ID.fullmatch(cid) or type(rev) is not int: raise ReviewError(400,'Invalid candidate or revision.')
    r=con.execute('SELECT * FROM archivist_candidates WHERE id=?',(cid,)).fetchone()
    if not r: raise ReviewError(404,'Candidate not found.')
    if r['revision']!=rev: raise ReviewError(409,'Review changed. Refresh before saving.')
    if r['status']=='duplicate': raise ReviewError(409,'Merged candidates cannot be edited.')
    return r

def log(con,cid,uid,action,rev):
    con.execute('INSERT INTO archivist_review_events(candidate_id,actor_id,action,revision,created_at) VALUES(?,?,?,?,?)',(cid,uid,action,rev,int(time.time())))

def edit(con,uid,data):
    only(con,uid)
    if set(data)-{'id','revision','edition_key','rights','evidence','subjects','status'}: raise ReviewError(400,'Unexpected review fields.')
    r=candidate(con,data.get('id'),data.get('revision')); cid=r['id']; rev=r['revision']+1
    if r['status'] not in ('pending','held'): only(con,uid,True)
    key=field(data,'edition_key',240); rights=field(data,'rights',40); evidence=field(data,'evidence',1200); subjects=field(data,'subjects',600)
    if rights not in RIGHTS: raise ReviewError(400,'Choose a recognized rights status.')
    status=data.get('status',r['status'])
    if not isinstance(status,str) or status not in STATUS-{'duplicate'}: raise ReviewError(400,'Invalid decision; use merge for duplicates.')
    if status!=r['status']: only(con,uid,True)
    if status in ('linked-only','eligible-hosting') and not all((key,rights,evidence,subjects)): raise ReviewError(400,'Edition, rights, evidence, and subjects are required for this decision.')
    if status=='eligible-hosting' and rights not in {'public-domain','open-license','permission'}: raise ReviewError(400,'Hosting requires verified reuse rights.')
    con.execute('UPDATE archivist_candidates SET edition_key=?,rights=?,evidence=?,subjects=?,status=?,revision=?,updated_at=? WHERE id=?',(key,rights,evidence,subjects,status,rev,int(time.time()),cid))
    log(con,cid,uid,'review:'+status,rev)

def merge(con,uid,data):
    only(con,uid,True)
    if set(data)!={'id','revision','target_id','target_revision'}: raise ReviewError(400,'Invalid merge fields.')
    src=candidate(con,data['id'],data['revision']); dst=candidate(con,data['target_id'],data['target_revision'])
    if src['id']==dst['id'] or src['status'] not in ('pending','held') or not src['edition_key'] or src['edition_key']!=dst['edition_key']: raise ReviewError(409,'Merge requires two distinct, reviewed candidates with the same exact edition identifier.')
    n=con.execute('SELECT count(*) FROM archivist_suggestions WHERE candidate_id IN (?,?)',(src['id'],dst['id'])).fetchone()[0]
    if n>200: raise ReviewError(409,'Too many source references for one review candidate.')
    con.execute('UPDATE archivist_suggestions SET candidate_id=? WHERE candidate_id=?',(dst['id'],src['id']))
    now=int(time.time())
    con.execute("UPDATE archivist_candidates SET status='duplicate',merged_into=?,revision=revision+1,updated_at=? WHERE id=?",(dst['id'],now,src['id']))
    con.execute('UPDATE archivist_candidates SET revision=revision+1,updated_at=? WHERE id=?',(now,dst['id']))
    log(con,src['id'],uid,'merge-into:'+dst['id'],src['revision']+1);log(con,dst['id'],uid,'merged-source:'+src['id'],dst['revision']+1)

def set_role(con,user_id,username,role):
    # Local trusted operator only. Match immutable id AND exact name, no preregistration grant.
    row=con.execute('SELECT username FROM users WHERE id=?',(user_id,)).fetchone()
    if not row or row['username']!=username: raise ReviewError(404,'Exact existing account ID and username do not match.')
    if role=='contributor': con.execute('DELETE FROM archivist_roles WHERE user_id=?',(user_id,))
    elif role in ROLE: con.execute('INSERT INTO archivist_roles VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET role=excluded.role',(user_id,role))
    else: raise ReviewError(400,'Invalid role.')

if __name__=='__main__':
    from app import app
    p=argparse.ArgumentParser(description='Local trusted operator only; no HTTP role assignment.')
    p.add_argument('user_id',type=int);p.add_argument('exact_username');p.add_argument('role',choices=['contributor','curator','publisher']); a=p.parse_args()
    with app.state.library.db() as c:
        c.execute('BEGIN IMMEDIATE'); set_role(c,a.user_id,a.exact_username,a.role)
    print('Role updated for the exact existing account.')
