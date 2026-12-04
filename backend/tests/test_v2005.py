"""V2005: isolated filter and Shopify origin regression checks."""
from sqlalchemy import select, func
from app import main as core, marketplace as mp, shopify_marketplace as shop
from test_merchant_marketplace import configured, shop_config, register, approve, visibility, c, booking_body


def test_filter_normalization_and_booking_consistency(configured):
    cfg=configured;mid,m,_=register(cfg,'v2005-filter');approve(cfg,mid);visibility(cfg)
    with core.SessionLocal() as s:
        u=s.get(core.User,cfg['driver_id']);u.vehicle=' Bike ';s.commit()
    assert any(x['id']==cfg['driver_id'] for x in c.get('/api/marketplace/drivers/nearby',headers=m,params={'vehicle':'BIKE'}).json())
    assert cfg['driver_id'] not in [x['id'] for x in c.get('/api/marketplace/drivers/nearby',headers=m,params={'vehicle':'Van'}).json()]
    assert cfg['driver_id'] not in [x['id'] for x in c.get('/api/marketplace/drivers/nearby',headers=m,params={'favorites_only':True}).json()]
    assert c.put('/api/marketplace/drivers/'+cfg['driver_id']+'/favorite',headers=m,json={'saved':True}).status_code==200
    assert any(x['id']==cfg['driver_id'] for x in c.get('/api/marketplace/drivers/nearby',headers=m,params={'vehicle':'bike','favorites_only':True}).json())
    b=booking_body(cfg,vehicle='BIKE',favorites_only=True)
    r=c.post('/api/marketplace/bookings',headers=m,json=b);assert r.status_code==201,r.text


def test_shopify_rejects_wrong_client_origin_before_state_creation(shop_config):
    cfg=shop_config;mid,m,_=register(cfg,'v2005-origin');approve(cfg,mid)
    name='qa-'+cfg['id'][:10]+'.myshopify.com'
    with core.SessionLocal() as s:
        before=s.scalar(select(func.count()).select_from(shop.OAuthState).where(shop.OAuthState.merchant_id==mid))
    for origin in ('http://127.0.0.1:8000','https://wrong.example','https://testserver:444','https://testserver/evil','https://user@testserver'):
        r=c.post('/api/integrations/shopify/connect',headers=m,json={'shop':name,'api_origin':origin});assert r.status_code==409,r.text
    with core.SessionLocal() as s:
        assert s.scalar(select(func.count()).select_from(shop.OAuthState).where(shop.OAuthState.merchant_id==mid))==before
    r=c.post('/api/integrations/shopify/connect',headers=m,json={'shop':name,'api_origin':'https://testserver'});assert r.status_code==200,r.text
