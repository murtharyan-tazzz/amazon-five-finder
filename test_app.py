import app as appmod
import pytest

def fake(params):
    if params["engine"]=="amazon_product":
        return {"product_results":{"title":"Detail","price":"$9.99","extracted_price":9.99,"rating":4.5,"reviews":123,"brand":"B","feature_bullets":["f"],"product_details":{"k":"v"}}}
    items=[]
    for i in range(30):
        items.append({"asin":f"B{i:09d}","title":f"widget item {i}","link_clean":f"https://www.amazon.com/dp/B{i:09d}/","price":f"${i+1}.00","extracted_price":i+1,"rating":3.0+(i%3),"reviews":i*10,"thumbnail":"https://img/x.jpg","sponsored":i==0,"bought_last_month":"100+"})
    return {"organic_results":items}

@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(appmod,"SERPAPI_KEY","test")
    monkeypatch.setattr(appmod,"serpapi",fake)
    return appmod.app.test_client()

def test_limit_default_and_cap(client):
    r=client.post("/api/search",json={"query":"widget"}); d=r.get_json()
    # default: ALL results (30 exist, default limit 40), 1 credit
    assert r.status_code==200 and len(d["products"])==30 and d["credits_used"]==1
    r=client.post("/api/search",json={"query":"widget","limit":100})
    assert len(r.get_json()["products"])==30  # capped 60, only 30 exist
    r=client.post("/api/search",json={"query":"widget","limit":5})
    assert len(r.get_json()["products"])==5

def test_default_amazon_order_no_filters(client):
    d=client.post("/api/search",json={"query":"widget"}).get_json()
    # Amazon's own order preserved, nothing filtered out by price/rating/reviews
    assert [p["asin"] for p in d["products"]]==[f"B{i:09d}" for i in range(30)]
    assert [p["position"] for p in d["products"]]==list(range(1,31))
    assert d["sort"]=="amazon"
    assert any(p["rating"]<4 for p in d["products"])  # low ratings included
    assert any(p["numeric_price"]>25 for p in d["products"])  # high prices included
    assert d["products"][0]["sponsored"] is True

def test_filters(client):
    d=client.post("/api/search",json={"query":"widget","min_rating":5,"min_reviews":100}).get_json()
    assert d["products"] and all(p["rating"]>=5 and p["review_count"]>=100 for p in d["products"])

def test_sorts(client):
    for sort, key, rev in [("price_asc","numeric_price",False),("price_desc","numeric_price",True),("rating","rating",True),("reviews","review_count",True)]:
        d=client.post("/api/search",json={"query":"widget","sort":sort}).get_json()
        vals=[p[key] for p in d["products"]]
        assert vals==sorted(vals,reverse=rev), sort

def test_details_credits(client):
    d=client.post("/api/search",json={"query":"widget","limit":2,"include_details":True}).get_json()
    assert d["credits_used"]==3 and d["products"][0]["brand"]=="B"

def test_product(client):
    r=client.get("/api/product/B000000001"); d=r.get_json()
    assert r.status_code==200 and d["credits_used"]==1 and d["numeric_price"]==9.99

def test_bad_asin(client):
    assert client.get("/api/product/bad").status_code==400
    assert client.get("/api/product/b000000001").status_code==400

def test_no_key(monkeypatch):
    monkeypatch.setattr(appmod,"SERPAPI_KEY","")
    c=appmod.app.test_client()
    assert c.post("/api/search",json={"query":"x"}).status_code==503
    assert c.get("/api/product/B000000001").status_code==503
