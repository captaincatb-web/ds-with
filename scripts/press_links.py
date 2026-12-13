"""Publish a bounded directory of official links, never RSS text or artwork."""
import datetime as dt
import json,re,sys,time
import urllib.parse as url
import urllib.request as http
import urllib.robotparser as robots
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path
FILE=Path(__file__).resolve().parents[1]/'public/news.json'
ORIGIN='https://news.samsung.com'
FEED=ORIGIN+'/kr/feed?s='+url.quote('상생협력')
KST=dt.timezone(dt.timedelta(hours=9))
SEED=[
  {
    "published": "2026-11-13",
    "title": "반도체 테크 세미나",
    "category": "기술지원",
    "url": "https://news.samsungsemiconductor.com/kr/칩스케치-ai-반도체-기술의-내일을-함께-열다-2026-반/"
  },
  {
    "published": "2026-09-04",
    "title": "협력회사 안전경영대회",
    "category": "ESG",
    "url": "https://news.samsungsemiconductor.com/kr/칩스케치-현장의-목소리가-모여-완성하는-안전문화-20/"
  },
  {
    "published": "2026-04-03",
    "title": "DS부문 상생협력 DAY",
    "category": "협력사 소통",
    "url": "https://news.samsung.com/kr/삼성전자-ds부문-2026년-상생협력-day-개최"
  }
]
RULES=[
 ('상생협력day|상생협력의날','DS부문 상생협력 DAY','협력사 소통'),
 ('테크세미나|기술지원|기술교류','반도체 기술 교류','기술지원'),
 ('상생펀드|금융지원','협력사 금융지원','금융지원'),
 ('esg|안전경영|지속가능경영','협력사 ESG 활동','ESG'),
 ('인재육성|아카데미|교육','협력사 인재육성','인재육성'),
 ('스마트공장|제조혁신|품질혁신','협력사 제조혁신','제조혁신'),
 ('정보보호|보안','협력사 정보보호','정보보호'),
 ('2·3차|2차협력|3차협력','2·3차 협력사 지원','2·3차 협력사 지원'),
 ('종합평가','협력사 종합평가','협력사 종합평가'),
 ('상생협력|동반성장|협력사|협력회사','DS부문 협력사 소식','협력사 소통')]
def check(ok):
    if not ok:raise ValueError('Invalid source or link data')
def today():
    return dt.datetime.now(KST).date()
def slug(link):
    s=url.unquote(link).rstrip('/')
    check(re.fullmatch(r'https://news\.samsung\.com/kr/[가-힣A-Za-z0-9·_–-]{2,180}',s))
    return s
def label(text):
    t=re.sub(r'\s+','',text).lower()
    if not re.search('ds부문|반도체',t) or re.search('dx부문|가전|스마트폰|기고|인터뷰',t):return
    if not re.search('상생|동반성장|협력사|협력회사|테크세미나',t):return
    return next(((name,cat) for pat,name,cat in RULES if re.search(pat,t)),None)
def validate(rows):
    check(isinstance(rows,list) and all(x in rows for x in SEED))
    seen=set()
    for r in rows:
        check(set(r)=={'title','category','published','url'})
        check(dt.date.fromisoformat(r['published'])<=today())
        if r not in SEED:
            check(slug(r['url'])==r['url'] and (r['title'],r['category']) in [(n,c) for _,n,c in RULES])
        check(r['url'] not in seen)
        seen.add(r['url'])
    return seen
class NoRedirect(http.HTTPRedirectHandler):
    def redirect_request(self,*args):return None
def get(addr,article=False):
    req=http.Request(url.quote(addr,safe=':/?=%&'),headers={'User-Agent':'DSWithRSS/1.0'})
    for i in range(3):
        try:
            with http.build_opener(NoRedirect).open(req,timeout=18) as resp:
                check(resp.status==200)
                if article:
                    check(resp.headers.get_content_type()=='text/html')
                    return resp.read(600000).decode('utf8','ignore')
                data=resp.read(6000001)
                check(0<len(data)<=6000000)
                return data
        except OSError as e:
            if i==2 or getattr(e,'code',500)<500:raise
            time.sleep(2**i)
def candidates(xml):
    check(b'<!ENTITY' not in xml.upper() and b'<!DOCTYPE' not in xml.upper())
    items=ET.fromstring(xml).findall('./channel/item')
    check(0<len(items)<=500)
    for item in items:
        if [x.text for x in item.findall('{http://purl.org/dc/elements/1.1/}creator')]!=['삼성전자 뉴스룸']:continue
        if '보도자료' not in {x.text for x in item.findall('category')}:continue
        pair=label(item.findtext('title',''))
        if not pair:continue
        link=slug(item.findtext('link',''))
        # The source labels its local wall clock +0000. Check against the article.
        day=parsedate_to_datetime(item.findtext('pubDate')).date()
        check(day<=today())
        yield dict(title=pair[0],category=pair[1],published=day.isoformat(),url=link)
def collect(db):
    old=db['articles']
    seen=validate(old)
    rp=robots.RobotFileParser()
    rules=get(ORIGIN+'/robots.txt').decode('utf8')
    check('user-agent:' in rules.lower())
    rp.parse(rules.splitlines())
    check(rp.can_fetch('DSWithRSS',FEED))
    rows=list(old)
    for r in candidates(get(FEED)):
        if r['url'] in seen:continue
        check(rp.can_fetch('DSWithRSS',r['url']))
        page=get(r['url'],True)
        check(r['published'].replace('-','/') in page or r['published'] in page)
        rows.append(r)
        seen.add(r['url'])
    validate(rows)
    added=len(rows)-len(old)
    print('retained',len(old),'added',added)
    return dict(updated=today().isoformat(),added=added,articles=sorted(rows,key=lambda r:r['published'],reverse=True)) if added else db
if __name__=='__main__':
    before=json.loads(FILE.read_text(encoding='utf8'))
    validate(before['articles'])
    if '--check' not in sys.argv:
        try:after=collect(before)
        except Exception as exc:
            print('Feed unavailable or invalid. Previous links retained.',type(exc).__name__,getattr(exc,'code',''))
            sys.exit(1)
        if before!=after:
            tmp=FILE.with_suffix('.tmp')
            tmp.write_text(json.dumps(after,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
            tmp.replace(FILE)
