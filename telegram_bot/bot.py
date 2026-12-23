"""Public catalogue bot; no private tickets or tokens are sent to Telegram."""
import os,json,urllib.request,urllib.parse,time
TOKEN=os.environ['TELEGRAM_BOT_TOKEN']; API=os.getenv('TICKET_API','http://backend:8000/api/v1')
def call(method,data):
    req=urllib.request.Request('https://api.telegram.org/bot'+TOKEN+'/'+method,data=json.dumps(data).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=40) as r: return json.load(r)['result']
offset=0
while True:
    try:
        for update in call('getUpdates',{'offset':offset,'timeout':25}):
            offset=update['update_id']+1
            msg=update.get('message',{}); chat=msg.get('chat',{}).get('id')
            if not chat: continue
            text='Ticket3D — /events orqali tadbirlarni ko‘ring.'
            if msg.get('text')=='/events':
                with urllib.request.urlopen(API+'/events/',timeout=10) as r: events=json.load(r)
                text='\n'.join(e['name']+' — '+e['city'] for e in events)[:3500] or 'Tadbirlar yo‘q.'
            call('sendMessage',{'chat_id':chat,'text':text})
    except Exception: time.sleep(5)
