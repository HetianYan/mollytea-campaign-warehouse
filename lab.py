"""Synthetic campaign lab. No credentials or internet needed."""
import csv
import json
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCHEMA = {
    'mapping': 'video TEXT PRIMARY KEY,code TEXT UNIQUE,campaign TEXT',
    'snapshots': 'video TEXT,day TEXT,views INTEGER CHECK(views>=0),PRIMARY KEY(video,day)',
    'lines': 'line_id TEXT PRIMARY KEY,order_id TEXT,day TEXT,code TEXT,sku TEXT,cents INTEGER CHECK(cents>0)',
    'answers': 'response_id TEXT PRIMARY KEY,day TEXT,campaign TEXT,answer TEXT',
    'refunds': 'refund_id TEXT PRIMARY KEY,order_id TEXT,cents INTEGER CHECK(cents>0)'
}
SPECS = [('cloud','C1'),('pair','P1'),('pair','P2')]
BAD = """SELECT SUM(new_views),COUNT(order_id),SUM(cents)
FROM increments JOIN mapping USING(video) JOIN lines USING(day,code)
JOIN answers USING(day,campaign) WHERE day='2026-06-02' AND campaign='pair'"""
GOOD = "SELECT * FROM report WHERE day='2026-06-02' AND campaign='pair'"


def write(path, rows):
    with path.open('w', newline='', encoding='utf8') as out:
        csv.writer(out).writerows(rows)


def generate(folder):
    folder.mkdir(exist_ok=True)
    lines, surveys, mapping, snapshots = [], [], [], []
    for campaign, code in SPECS:
        video = 'video_'+code
        mapping.append((video, code, campaign))
        views = 0
        for i in range(8):
            day = f'2026-06-{i+1:02}'
            if i:
                views += (1000 if code=='P1' else 2000)*i
            snapshots.append(dict(video=video, day=day, views=views))
            if not i:
                continue
            for j in range(100):
                order = f'{code}-{i}-{j}'
                items = ['cloud'] if j<90 else ['tea']
                if j < (50 if campaign=='pair' else 20):
                    items.append('matcha')
                for sku in items:
                    lines.append((order+'-'+sku,order,day,code,sku,600))
            if code!='P2':
                for j in range(20):
                    surveys.append((f'{campaign}-{i}-{j}',day,campaign,
                                    'pair' if j < (12 if campaign=='pair' else 6) else 'single'))
                if code=='C1':
                    lines.append((f'walk{i}',f'walk{i}',day,'','cloud',600))
    for name, rows in [('mapping',mapping),('lines',lines),('answers',surveys),
                       ('refunds',[('r1','P1-1-0',300),('r2','P1-1-0',300)])]:
        write(folder/(name+'.csv'),[columns(name),*rows])
    with (folder/'snapshots.jsonl').open('w') as out:
        for row in reversed(snapshots):
            print(json.dumps(row),file=out)
    print('Generated',len(lines),'POS lines,',len(snapshots),'snapshots,',len(surveys),'responses')


def columns(name):
    fields = SCHEMA[name].split(',PRIMARY KEY')[0]
    return [c.strip().split()[0] for c in fields.split(',')]


def check(value,msg):
    if not value:
        raise ValueError(msg)


def load(db,folder,name):
    cols = columns(name)
    if name=='snapshots':
        rows = [[obj[c] for c in cols] for obj in map(json.loads,(folder/'snapshots.jsonl').read_text().splitlines())]
    else:
        with (folder/(name+'.csv')).open(newline='') as file:
            reader = csv.reader(file)
            check(next(reader)==cols, 'Unexpected header: '+name)
            rows = list(reader)
    check(rows,'Empty export')
    db.execute('DELETE FROM '+name)
    db.executemany('INSERT INTO '+name+' VALUES('+','.join('?' for _ in cols)+')',rows)


def validate(db):
    rules = {
        'missing snapshots': 'SELECT video FROM mapping LEFT JOIN snapshots USING(video) GROUP BY video HAVING count(day)!=8 OR min(day)!="2026-06-01" OR max(day)!="2026-06-08"',
        'counter reset or date gap': 'SELECT * FROM increments WHERE new_views<0 OR date(prev_day,"+1 day") IS NOT day',
        'unknown video': 'SELECT video FROM snapshots EXCEPT SELECT video FROM mapping',
        'unknown code': "SELECT code FROM lines WHERE code!='' EXCEPT SELECT code FROM mapping",
        'split order': 'SELECT order_id FROM lines GROUP BY order_id HAVING count(distinct day)>1 OR count(distinct code)>1',
        'unknown survey campaign': 'SELECT campaign FROM answers EXCEPT SELECT campaign FROM mapping',
        'orphan refund': 'SELECT order_id FROM refunds EXCEPT SELECT order_id FROM lines',
        'excess refund': 'SELECT order_id FROM baskets WHERE net<0',
        'sales mismatch': "SELECT 1 WHERE (SELECT sum(net_cents) FROM report) IS NOT (SELECT sum(net) FROM baskets WHERE code!='')"
    }
    for msg,q in rules.items():
        check(db.execute(q).fetchone() is None,msg)


def publish(db,folder):
    rows = db.execute('SELECT * FROM report ORDER BY day,campaign')
    temp = folder/'report.tmp'
    write(temp,[[x[0] for x in rows.description],*rows])
    temp.replace(folder/'report.csv')
    show(db,GOOD)
    print('Saved',folder/'report.csv')


def show(db,q):
    r = db.execute(q)
    print(' | '.join(x[0] for x in r.description))
    for row in r.fetchmany(20):
        print(' | '.join(map(str,row)))


def main(step,folder):
    if step=='1':
        return generate(folder)
    if step=='7':
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            generate(Path(tmp))
            main('test',Path(tmp))
        return
    check(folder.exists(),'Run 1 first')
    db = sqlite3.connect(folder/'lab.db')
    try:
        for name,schema in SCHEMA.items():
            db.execute(f'CREATE TABLE IF NOT EXISTS {name}({schema})')
        db.executescript((ROOT/'model.sql').read_text(encoding='utf8'))
        if step in ('2','test'):
            with db:
                db.execute('DELETE FROM refunds')
                for name in list(SCHEMA)[:-1]:
                    load(db,folder,name)
                validate(db)
            print('Baseline loaded. Refunds reset. Run 4 to refresh report.csv.')
        check(db.execute('SELECT 1 FROM mapping').fetchone(),'Run 2 first')
        if step in ('3','test'):
            print(BAD)
            show(db,BAD)
            show(db,GOOD)
        if step in ('4','test'):
            validate(db)
            publish(db,folder)
        if step=='test':
            check(db.execute(BAD).fetchone()==(9000000,6000,3600000),'Join demo')
            check(db.execute(GOOD).fetchone()[2:]==(3000,200,180000,0,180000,100,180,55.56,20,60.0),'Baseline')
            check(db.execute('SELECT count(*) FROM report').fetchone()==(14,),'Grain')
            check(db.execute("SELECT views FROM report WHERE day='2026-06-03' AND campaign='pair'").fetchone()==(6000,), 'Snapshot delta')
            try:
                with db:
                    db.execute("UPDATE snapshots SET views=1 WHERE day='2026-06-03'")
                    validate(db)
            except ValueError as err:
                check(str(err)=='counter reset or date gap','Wrong guard')
                print('PASS: detected falling counter and rolled back')
            else:
                raise AssertionError('Reset not detected')
            validate(db)
        if step in ('5','test'):
            for i in range(2):
                with db:
                    load(db,folder,'refunds')
                    validate(db)
                now = db.execute('SELECT * FROM report ORDER BY day,campaign').fetchall()
                if i:
                    check(now==previous,'Replay changed report')
                previous = now
            publish(db,folder)
            print('PASS: full refund export replayed twice, identical report')
            if step=='test':
                check(db.execute(GOOD).fetchone()[5:7]==(600,179400),'Refund')
                print('ALL TESTS PASSED')
        if step=='6':
            db.execute('PRAGMA query_only=ON')
            while True:
                q=input('SQL (single line, Enter to exit)> ').strip()
                if not q:
                    break
                try:
                    check(q.lower().startswith(('select ','with ')),'Use SELECT or WITH')
                    show(db,q)
                except (ValueError,sqlite3.Error) as e:
                    print(e)
    finally:
        db.close()


if __name__=='__main__':
    main(sys.argv[1] if len(sys.argv)>1 else '7', ROOT/'data')
