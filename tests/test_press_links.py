import unittest
from unittest.mock import patch
from scripts import press_links as p

class Links(unittest.TestCase):
    def setUp(self):
        self.xml="""<rss xmlns:dc="http://purl.org/dc/elements/1.1/"><channel><item>
        <title>삼성전자 DS부문 협력사 기술지원</title><dc:creator>삼성전자 뉴스룸</dc:creator>
        <category>보도자료</category><link>https://news.samsung.com/kr/example</link>
        <pubDate>Fri, 03 Apr 2026 16:00:00 +0000</pubDate></item></channel></rss>"""
    def test_scope(self):
        for word in ['DX부문','기고','가전']:
            self.assertFalse(list(p.candidates(self.xml.replace('DS부문',word).encode())))
        for word in ['삼성전자 뉴스룸','보도자료']:
            self.assertFalse(list(p.candidates(self.xml.replace(word,'일반').encode())))
        self.assertRaises(ValueError,list,p.candidates(self.xml.replace('news.samsung.com','example.org').encode()))
    def test_collect(self):
        db=dict(articles=list(p.SEED))
        with patch.object(p,'get',side_effect=[b'User-agent: *\nAllow: /',self.xml.encode(),'2026/04/03']):
            result=p.collect(db)
        self.assertEqual(len(db['articles']),3)
        self.assertEqual(result['added'],1)
        self.assertEqual(result['articles'][-1]['title'],'반도체 기술 교류')
        with patch.object(p,'get',side_effect=[b'User-agent: *\nAllow: /',self.xml.encode()]):
            self.assertIs(result,p.collect(result))
    def test_reject(self):
        db=dict(articles=list(p.SEED))
        with patch.object(p,'get',side_effect=[b'User-agent: *\nAllow: /',self.xml.encode(),'no date']):
            self.assertRaises(ValueError,p.collect,db)
        self.assertEqual(db['articles'],p.SEED)
        self.assertRaises(ValueError,p.validate,p.SEED[:-1])
        self.assertRaises(ValueError,p.validate,p.SEED+p.SEED)
