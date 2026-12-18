"""Yahoo Finance digest. Only --send delivers mail. Python 3.10+."""
import argparse, concurrent.futures, datetime as dt, email.utils, html, json, os, re, smtplib, ssl, time
from email.message import EmailMessage
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import quote, urlsplit
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo

def fetch(url):
    with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0 Daybreak/1.0'}),timeout=12) as res:
        return res.read(4000000)

def get_symbol(symbol):
    key=quote(symbol,safe='')
    data={'symbol':symbol,'news':[],'prices':[]}
    try:
        chart=json.loads(fetch(f'https://query1.finance.yahoo.com/v8/finance/chart/{key}?range=1mo&interval=1d'))['chart']['result'][0]
        prices=[round(v,3) for v in chart['indicators']['quote'][0]['close'] if v is not None]
        if len(prices)>=2 and prices[-2]:
            data.update(prices=prices,currency=chart['meta']['currency'],asof=chart['meta']['regularMarketTime'],change=round((prices[-1]/prices[-2]-1)*100,2))
    except Exception as err:
        print(symbol,'chart unavailable',type(err).__name__)
    try:
        rss=ET.fromstring(fetch(f'https://feeds.finance.yahoo.com/rss/2.0/headline?s={key}&region=US&lang=en-US'))
        for item in rss.findall('.//item'):
            link=item.findtext('link','')
            title=item.findtext('title','').strip()
            if not title or urlsplit(link).scheme!='https':continue
            try: published=int(email.utils.parsedate_to_datetime(item.findtext('pubDate')).timestamp())
            except (TypeError,ValueError,AttributeError):continue
            data['news'].append(dict(title=title,link=link,published=published))
    except Exception as err:
        print(symbol,'news unavailable',type(err).__name__)
    return data

def rank(stocks,now):
    articles={}
    for stock in stocks:
        for item in stock['news']:
            age=(now-item['published'])/3600
            if not 0<=age<=48:continue
            key=re.sub(r'\W','',item['title'].lower())
            record=articles.setdefault(key,{**item,'symbols':[],'move':0})
            if stock['symbol'] not in record['symbols']:record['symbols'].append(stock['symbol'])
            record['move']=max(record['move'],abs(stock.get('change',0)))
    for a in articles.values():
        event=bool(re.search(r'earnings|guidance|revenue|acqui|merger|forecast|recall|antitrust|outlook|dividend|lawsuit',a['title'],re.I))
        a['score']=round(48-(now-a['published'])/3600+20*event+min(10,a['move'])*2+5*(len(a['symbols'])-1),1)
    return sorted(articles.values(),key=lambda a:-a['score'])[:3]

def collect(symbols):
    now=int(time.time())
    with concurrent.futures.ThreadPoolExecutor(4) as pool:stocks=list(pool.map(get_symbol,symbols))
    return dict(stocks=stocks,stories=rank(stocks,now),time=now)

def message(data):
    msg=EmailMessage()
    msg['Subject']='Daybreak · '+dt.datetime.fromtimestamp(data['time'],ZoneInfo('America/Toronto')).date().isoformat()
    lines=['DAYBREAK   /   Yahoo Finance','', '今日重点 · 按时效、事件、覆盖和波动排序']
    for i,s in enumerate(data['stories'],1):
        lines += [f"{i}. {', '.join(s['symbols'])} · {s['title']}",s['link'],'']
    if len(data['stories'])<3:lines+=['过去 48 小时可用新闻不足三条。']
    lines+=['','自选股 · 最近两个交易日价格变化']
    for s in data['stocks']:
        row=s['symbol']+'  '
        if s.get('prices'):
            row+=f"{s['prices'][-1]} {s['currency']}   {s['change']:+.2f}%   "+dt.datetime.fromtimestamp(s['asof'],dt.timezone.utc).strftime('%m-%d %H:%M UTC')
        else:row+='暂无行情'
        lines+=[row,'https://finance.yahoo.com/quote/'+quote(s['symbol'],safe='')+'/']
    lines+=['','行情可能延迟 · 仅供信息参考']
    msg.set_content('\n'.join(lines))
    body=''.join('<p style="margin:10px 0">'+(f'<a href="{html.escape(x)}">↗ View source</a>' if x.startswith('https://') else html.escape(x))+'</p>' for x in lines)
    msg.add_alternative('<div style="max-width:640px;padding:30px;background:#eff8f2;color:#124e3b;font:16px/1.5 Arial">'+body+'</div>',subtype='html')
    return msg

def run(send=False):
    symbols=list(dict.fromkeys(os.environ['TICKERS'].upper().replace(' ','').split(',')))
    if not 1<=len(symbols)<=30 or not all(re.fullmatch(r'[A-Z0-9.^=-]{1,18}',x) for x in symbols):raise ValueError('Check TICKERS')
    data=collect(symbols)
    if not data['stories'] and not any(s['prices'] for s in data['stocks']):raise RuntimeError('No Yahoo data. Mail skipped.')
    mail=message(data)
    if send:
        mail['From']=os.environ['SMTP_USER']
        mail['To']=os.environ['MAIL_TO']
        port=int(os.getenv('SMTP_PORT','465'))
        tls=ssl.create_default_context()
        host=os.environ['SMTP_HOST']
        with (smtplib.SMTP_SSL(host,port,context=tls,timeout=30) if port==465 else smtplib.SMTP(host,port,timeout=30)) as client:
            if port!=465:client.starttls(context=tls)
            client.login(mail['From'],os.environ['SMTP_PASSWORD'])
            client.send_message(mail)
    else:
        Path("daybreak.json").write_text(json.dumps(data),encoding="utf-8")
        print(mail.get_body(("plain",)).get_content())

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--send',action='store_true')
    group.add_argument('--daily',action='store_true')
    args=parser.parse_args()
    if not args.daily:run(args.send)
    else:
        marker=Path.home()/'.daybreak-sent'
        while True:
            now=dt.datetime.now(ZoneInfo('America/Toronto'))
            today=str(now.date())
            if now.hour>=8 and (not marker.exists() or marker.read_text()!=today):
                try:
                    run(True)
                    marker.write_text(today)
                except Exception as err:print('Delivery failed:',type(err).__name__,flush=True)
            time.sleep(900)
