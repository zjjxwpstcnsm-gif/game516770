import pytest
from pipeline.collectors.market_context import calendar_context,parse_benchmark,parse_holdings

def test_national_day_calendar():
    assert calendar_context('2026-10-07T17:25:00+08:00')['expected_last_session']=='2026-09-30'
    assert calendar_context('2026-10-08T08:20:00+08:00')['expected_last_session']=='2026-09-30'
    assert calendar_context('2026-10-08T17:25:00+08:00')['expected_last_session']=='2026-10-08'

def test_calendar_utc_and_unknown_year():
    assert calendar_context('2026-11-02T06:59:00+00:00')['expected_last_session']=='2026-10-30'
    assert calendar_context('2026-11-02T07:00:00+00:00')['expected_last_session']=='2026-11-02'
    assert not calendar_context('2028-01-04T17:00:00+08:00')['verified']
    with pytest.raises(ValueError):calendar_context('2026-11-02T17:00:00')

def test_benchmark_rejects_inflight_and_invalid():
    rows=parse_benchmark('f([{"day":"2026-10-30","close":"2"},{"day":"2026-11-02","close":"3"}])','2026-11-02T08:20:00+08:00')
    assert len(rows)==1
    with pytest.raises(ValueError):parse_benchmark('[{"day":"2026-10-30","close":"NaN"}]','2026-11-02T17:00:00+08:00')

def table(weight='9.50%',quarter='2026年3季度'):
    return f'<h4>{quarter}股票投资明细</h4><table><tr><th>股票代码</th><th>股票名称</th><th>占净值比例</th></tr><tr><td>002555</td><td>三七互娱</td><td>{weight}</td></tr></table>'

def test_holdings_report_date_and_fraction():
    d,rows=parse_holdings(table(),'516770','2026-11-02T17:00:00+08:00')
    assert d=='2026-09-30' and rows[0]['weight']==.095 and rows[0]['published_at'] is None

def test_holdings_missing_future_bad():
    for text in ('nothing',table('150%'),table(quarter='2026年4季度')):
        with pytest.raises(ValueError):parse_holdings(text,'516770','2026-11-02T17:00:00+08:00')

def test_holdings_fetch_uses_site_referer_and_safe_wrapper():
    from pipeline.collectors.market_context import collect_holdings
    import json
    class HTTP:
        def get(self,url,**kwargs):
            assert kwargs['headers']['Referer']=='https://fundf10.eastmoney.com/ccmx_516770.html'
            assert 'rt' in kwargs['params']
            return type('R',(),{'text':'var apidata={ content:'+json.dumps(table())+' };'})()
    result=collect_holdings(HTTP(),'516770','2026-11-02T17:00:00+08:00')
    assert result['status']=='ok' and result['published_at'] is None

def test_source_failure_is_missing_not_fake_zero():
    from pipeline.collectors.market_context import collect_holdings,collect_benchmark
    class HTTP:
        def get(self,*a,**kw):raise RuntimeError('failure')
    assert collect_holdings(HTTP(),'516770','2026-11-02T17:00:00+08:00')['holdings']==[]
    assert collect_benchmark(HTTP(),'2026-11-02T17:00:00+08:00')['as_of'] is None


@pytest.mark.parametrize('as_of,session',[
    ('2027-01-01T01:24:25+08:00','2026-12-31'),
    ('2026-12-31T17:24:25+00:00','2026-12-31'),
    ('2027-01-03T17:00:00+08:00','2026-12-31'),
    ('2027-01-04T14:59:59+08:00','2026-12-31'),
    ('2027-01-04T15:00:00+08:00','2027-01-04'),
    ('2027-02-14T18:00:00+08:00','2027-02-04'),
    ('2027-02-15T15:00:00+08:00','2027-02-15'),
    ('2027-04-05T17:00:00+08:00','2027-04-02'),
    ('2027-05-05T17:00:00+08:00','2027-04-30'),
    ('2027-06-09T17:00:00+08:00','2027-06-08'),
    ('2027-09-15T17:00:00+08:00','2027-09-14'),
    ('2027-10-07T17:00:00+08:00','2027-09-30'),
    ('2027-10-08T15:00:00+08:00','2027-10-08'),
])
def test_2027_official_calendar(as_of,session):
    result=calendar_context(as_of)
    assert result['verified'] and result['expected_last_session']==session

def test_cross_year_provenance_and_unsupported_year():
    result=calendar_context('2027-01-01T01:24:25+08:00')
    assert result['coverage_years']==[2026,2027]
    assert len(result['source_urls'])==2
    assert calendar_context('2026-01-01T17:00:00+08:00')['verified'] is False
    assert calendar_context('2028-01-01T17:00:00+08:00')['verified'] is False

def test_jan_four_benchmark_excludes_inflight_data():
    text='f([{"day":"2026-12-31","close":"2"},{"day":"2027-01-04","close":"3"}])'
    assert parse_benchmark(text,'2027-01-04T14:59:59+08:00')[-1]['date']=='2026-12-31'
    assert parse_benchmark(text,'2027-01-04T15:00:00+08:00')[-1]['date']=='2027-01-04'
