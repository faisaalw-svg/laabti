from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import json,secrets,threading,os
from urllib.parse import urlparse
import hashlib
import random,time
games={}
def mafia(a,d):
 def advance(g):
  p=g['players']; live=[k for k,v in p.items() if v['alive']]
  phase=g['phase']; votes=g['votes']
  def winner():
   m=sum(p[k]['role']=='mafia' for k in live)
   return 'المواطنون' if not m else 'المافيا' if m>=len(live)-m else ''
  if phase=='mafia':
   g['target']=max(set(votes.values()),key=lambda x:list(votes.values()).count(x)) if votes else None
  if phase=='doctor': g['protected']=next(iter(votes.values()),None)
  if phase=='elder':
   target=g.get('target')
   if target and target!=g.get('protected') and target in p:
    p[target]['alive']=False; live.remove(target); g['news']='خرج '+p[target]['name']
   else: g['news']='لم يخرج أحد'
  if phase=='vote' and votes:
   counts={x:list(votes.values()).count(x) for x in set(votes.values())}
   top=[x for x in counts if counts[x]==max(counts.values())]
   if len(top)==1:
    p[top[0]]['alive']=False; live.remove(top[0]); g['news']='خرج '+p[top[0]]['name']
   else: g['news']='تعادل التصويت'
  nxt={'mafia':'doctor','doctor':'elder','elder':'talk','talk':'vote','vote':'mafia'}[phase]
  win=winner()
  g.update(phase='end' if win else nxt,winner=win,votes={},until=time.time()+ (180 if nxt=='talk' else 60),seq=g['seq']+1)
 if a=='/m/create':
  name=d['name'].strip(); assert 0<len(name)<=40
  r=secrets.token_urlsafe(6); t=secrets.token_urlsafe(24)
  games[r]={'spectator':not d.get('play',True),'host':t,'players':{t:{'name':name,'alive':True,'role':''}},'phase':'lobby','seq':0,'votes':{},'news':'','paused':False,'until':0,'winner':''}
  if games[r]['spectator']: games[r]['players'][t]['alive']=False
  return {'room':r,'token':t}
 g=games[d['room']]; p=g['players']; t=d.get('token')
 if a=='/m/join':
  assert g['phase']=='lobby','بدأت اللعبة'
  name=d['name'].strip(); assert 0<len(name)<=40 and len(p)<30 and all(v['name']!=name for v in p.values())
  t=secrets.token_urlsafe(24); p[t]={'name':name,'alive':True,'role':''}; return {'token':t}
 assert t in p
 host=t==g['host']
 if a=='/m/start':
  assert host and g['phase'] in ('lobby','end') and len(p)-int(g['spectator'])>=4
  active=[v for k,v in p.items() if not (g['spectator'] and k==g['host'])]; roles=['mafia']*(2 if len(active)>6 else 1)+['doctor','elder']; roles+=['citizen']*(len(active)-len(roles)); random.shuffle(roles)
  for v,role in zip(active,roles): v.update(role=role,alive=True,clue='')
  if g['spectator']: p[g['host']].update(role='',alive=False,clue='')
  g.update(phase='mafia',votes={},paused=False,until=time.time()+60,news='',winner='',seq=g['seq']+1)
 if a=='/m/control':
  assert host
  cmd=d['cmd']
  if cmd=='pause' and not g['paused']: g['remaining']=max(0,g['until']-time.time()); g['paused']=True
  if cmd=='resume' and g['paused']: g['until']=time.time()+g['remaining']; g['paused']=False
  if cmd=='extend': 
   if g['paused']: g['remaining']+=30
   else: g['until']+=30
  if cmd=='skip' and g['phase'] in ('mafia','doctor','elder','talk','vote'): advance(g)
  if cmd=='reset': g.update(phase='lobby',paused=False,votes={},news='',winner='',seq=g['seq']+1)
 phase=g['phase']
 eligible=lambda k:p[k]['alive'] and (phase=='vote' or p[k]['role']==phase) and phase in ('mafia','doctor','elder','vote')
 ids={hashlib.sha256(k.encode()).hexdigest()[:20]:k for k in p}
 if a=='/m/pick':
  assert not g['paused'] and eligible(t) and t not in g['votes']
  target=ids[d['target']]; assert p[target]['alive']
  assert phase=='doctor' or target!=t
  assert phase!='mafia' or p[target]['role']!='mafia'
  g['votes'][t]=target
  if phase=='elder': p[t]['clue']=p[target]['name']+(' مافيا' if p[target]['role']=='mafia' else ' ليس مافيا')
 if not g['paused'] and phase in ('mafia','doctor','elder','talk','vote'):
  if time.time()>=g['until'] or (phase=='vote' and all(k in g['votes'] for k in p if eligible(k))): advance(g)
 phase=g['phase']
 return {'phase':phase,'seq':g['seq'],'host':host,'role':p[t]['role'] if phase!='lobby' else '', 'alive':p[t]['alive'],'clue':p[t].get('clue',''),'news':g['news'],'winner':g['winner'],'paused':g['paused'],'seconds':max(0,int(g['remaining'] if g['paused'] else g['until']-time.time())),'can':not g['paused'] and eligible(t) and t not in g['votes'],'players':[{'id':i,'name':p[k]['name'],'alive':p[k]['alive'],'mate':p[t]['role']=='mafia' and p[k]['role']=='mafia','self':k==t} for i,k in ids.items()]}

rooms={}; lock=threading.Lock()
class Handler(BaseHTTPRequestHandler):
 def reply(self,data,status=200):
  b=json.dumps(data,ensure_ascii=False).encode(); self.send_response(status); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Cache-Control','no-store'); self.end_headers(); self.wfile.write(b)
 def do_GET(self):
  if urlparse(self.path).path not in ('/','/mafia'): return self.reply({'error':'غير موجود'},404)
  b=open(os.path.join(os.path.dirname(__file__),('mafia.html' if urlparse(self.path).path=='/mafia' else 'index.html')),'rb').read(); self.send_response(200); self.send_header('Content-Type','text/html; charset=utf-8'); self.end_headers(); self.wfile.write(b)
 def do_POST(self):
  try:
   n=int(self.headers.get('Content-Length',0)); assert 0<n<20000; d=json.loads(self.rfile.read(n)); a=self.path
   with lock:
    if a.startswith('/m/'): return self.reply(mafia(a,d))
    if a=='/create':
     r=secrets.token_urlsafe(6); t=secrets.token_urlsafe(24); rooms[r]={'host':t,'players':{},'round':0}; return self.reply({'room':r,'token':t})
    r=rooms.get(d.get('room')); assert r is not None,'الغرفة غير موجودة'; t=d.get('token'); host=t==r['host']; p=r['players'].get(t)
    if a=='/join':
     name=d['name'].strip(); assert 0<len(name)<=40,'اسم غير صالح'; assert all(x['name'].casefold()!=name.casefold() for x in r['players'].values()),'الاسم مستخدم'; t=secrets.token_urlsafe(24); r['players'][t]={'name':name,'message':None,'id':secrets.token_hex(8)}; return self.reply({'token':t})
    assert host or p is not None,'غير مصرح'
    if a=='/send':
     assert host,'غير مصرح'; msg=d['message']; unknown=d['unknown']; assert isinstance(msg,str) and isinstance(unknown,str) and 0<len(msg)<=4000 and 0<len(unknown)<=4000,'رسالة غير صالحة'; selected=set(d['selected']); r['round']+=1
     for x in r['players'].values(): x['message']=unknown if x['id'] in selected else msg
    elif a=='/reset':
     assert host,'غير مصرح'; r['round']+=1
     for x in r['players'].values(): x['message']=None
    elif a!='/state': return self.reply({'error':'غير موجود'},404)
    return self.reply({'round':r['round'],'players':[{'name':x['name'],'id':x['id']} for x in r['players'].values()]} if host else {'round':r['round'],'message':p['message'],'name':p['name']})
  except Exception as e: self.reply({'error':str(e) or 'طلب غير صالح'},400)
if __name__=='__main__': ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('PORT',8000))),Handler).serve_forever()
