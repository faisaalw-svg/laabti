from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import json,secrets,threading,os
from urllib.parse import urlparse
rooms={}; lock=threading.Lock()
class Handler(BaseHTTPRequestHandler):
 def reply(self,data,status=200):
  b=json.dumps(data,ensure_ascii=False).encode(); self.send_response(status); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Cache-Control','no-store'); self.end_headers(); self.wfile.write(b)
 def do_GET(self):
  if urlparse(self.path).path!='/': return self.reply({'error':'غير موجود'},404)
  b=open(os.path.join(os.path.dirname(__file__),'index.html'),'rb').read(); self.send_response(200); self.send_header('Content-Type','text/html; charset=utf-8'); self.end_headers(); self.wfile.write(b)
 def do_POST(self):
  try:
   n=int(self.headers.get('Content-Length',0)); assert 0<n<20000; d=json.loads(self.rfile.read(n)); a=self.path
   with lock:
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
