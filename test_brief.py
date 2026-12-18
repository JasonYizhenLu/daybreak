from unittest import TestCase,main
from unittest.mock import patch
import json,os,email.utils
import brief

now=1764800000
def fixture(url):
    if 'chart' in url:
        return json.dumps({'chart':{'result':[dict(meta=dict(currency='USD',regularMarketTime=now),indicators={'quote':[{'close':[10,None,11]}]})]}}).encode()
    return ('<rss><channel>'+''.join(f'<item><title>{t}</title><pubDate>{email.utils.formatdate(now-h*3600)}</pubDate><link>https://finance.yahoo.com/</link></item>' for t,h in [('Earnings',2),('Market',1),('Fund',3),('Rates',10),('Old',50)])+'</channel></rss>').encode()

class Digest(TestCase):
    @patch('brief.fetch',fixture)
    def test_order(self):
        stocks=[brief.get_symbol(s) for s in ['ABC','XYZ']]
        self.assertEqual(stocks[0]['change'],10)
        news=brief.rank(stocks,now)
        self.assertEqual([a['title'] for a in news],['Earnings','Market','Fund'])
        self.assertEqual(news[0]['symbols'],['ABC','XYZ'])
        m=brief.message(dict(time=now,stories=news,stocks=stocks))
        self.assertIn('11 USD',m.get_body(('plain',)).get_content())
    @patch.dict(os.environ,dict(TICKERS='ABC',MAIL_TO='demo@example.org',SMTP_USER='demo@example.org',SMTP_HOST='example.org',SMTP_PASSWORD=''))
    @patch('brief.smtplib.SMTP_SSL')
    @patch('brief.fetch',fixture)
    @patch('brief.time.time',return_value=now)
    def test_delivery(self,clock,client):
        brief.run(True)
        client.return_value.__enter__.return_value.send_message.assert_called_once()
    @patch.dict(os.environ,dict(TICKERS='ABC'))
    @patch('brief.fetch',side_effect=OSError())
    def test_empty(self,_):
        with self.assertRaises(RuntimeError):brief.run(True)
if __name__=='__main__':main()
