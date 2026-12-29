import json,glob,sys
cd=__import__("os").path.dirname(__import__("os").path.abspath(__file__))
tot=ok=0
for f in sorted(glob.glob(cd+'/game_4??.json')):
    g=json.load(open(f)); raw=json.load(open(f.replace('.json','.rawlog.json')))
    rs=set((e['cardId'],e.get('from'),e['to']) for e in raw['events'] if 'cardId' in e)
    mine=set((e['card_engine_id'],e.get('from'),e['to']) for e in g['events'] if e['type'] in('zone_move','token_created') and 'card_engine_id' in e)
    t=len(rs&mine); tot+=len(rs); ok+=t
    print(g['seed'],'raw moves with card id',len(rs),'also in recorder',t,'missing examples',list(rs-mine)[:3])
print('TOTAL',tot,ok)
