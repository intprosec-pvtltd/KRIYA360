"""V2004 regression coverage. All tests use isolated SQLite and mock provider calls."""
import os
os.environ['DATABASE_URL']='sqlite://'
os.environ['DEMO_SEED']='true'
import uuid
from datetime import timedelta
from fastapi.testclient import TestClient
from sqlalchemy import select
from app import main as core, marketplace as mp, shopify_marketplace as shop, recovery
from app.account_removal import router
from test_merchant_marketplace import configured, register, approve, visibility, create_booking, booking_body, c


def test_visibility_reasons_and_logout(configured):
    cfg=configured
    v=c.get('/api/marketplace/driver/visibility',headers=cfg['driver']).json()
    assert not v['eligible_now'] and any('Enable availability' in r for r in v['reasons'])
    assert visibility(cfg)['eligible_now']
    assert c.post('/api/marketplace/driver/logout',headers=cfg['driver']).status_code==200
    assert c.get('/api/marketplace/driver/visibility',headers=cfg['driver']).status_code==401
    with core.SessionLocal() as s:
        assert not s.get(mp.DriverDiscovery,cfg['driver_id']).enabled
        assert mp.on_shift(s.get(core.User,cfg['driver_id']))


def test_driver_account_removal_authorization_and_history(configured):
    cfg=configured;uid=cfg['driver_id'];path='/api/drivers/'+uid+'/account'
    assert c.delete(path,headers=cfg['driver']).status_code==403
    assert c.delete(path,headers=cfg['manager']).status_code==409 # active shift
    tid=uuid.uuid4().hex
    with core.SessionLocal() as s:
        u=s.get(core.User,uid);u.shift_end=core.now()
        s.add(core.Task(id=tid,title='Retain completed record',address='Test destination',lat=12,lng=77,driver_id=uid,status='assigned'));s.commit()
    assert c.delete(path,headers=cfg['manager']).status_code==409
    with core.SessionLocal() as s:
        s.get(core.Task,tid).status='completed';s.commit()
    result=c.delete(path,headers=cfg['manager']);assert result.status_code==200,result.text
    assert result.json()['history_retained']
    with core.SessionLocal() as s:
        u=s.get(core.User,uid);assert u.role=='deleted_driver' and not u.active and u.phone!=cfg['driver_phone']
        assert s.get(core.Task,tid).driver_id==uid
    assert c.get('/api/me',headers=cfg['driver']).status_code in (401,403)
    assert uid not in [u['id'] for u in c.get('/api/drivers',headers=cfg['manager']).json()]


def test_driver_without_history_hard_deleted(configured):
    cfg=configured;uid=uuid.uuid4().hex;phone='6'+str(int(uid[:12],16)).zfill(9)[-9:]
    with core.SessionLocal() as s:
        u=core.User(id=uid,role='driver',name='No history',phone=phone,pin_hash=core.hash_pin('123456'),active=True,approved=True,license_verified=True);s.add(u);s.commit()
    r=c.delete('/api/drivers/'+uid+'/account',headers=cfg['manager']);assert r.status_code==200,r.text
    assert not r.json()['history_retained']
    with core.SessionLocal() as s:assert s.get(core.User,uid) is None


def test_merchant_profile_notifications_and_isolation(configured):
    cfg=configured;mid,m,_=register(cfg,'v2004');approve(cfg,mid);otherid,other,_=register(cfg,'v2004-other');approve(cfg,otherid)
    p=c.patch('/api/marketplace/me/profile',headers=m,json={'name':'New contact','business_name':'New business'});assert p.status_code==200,p.text
    assert p.json()['name']=='New contact'
    visibility(cfg);b=create_booking(cfg,m)
    assert c.get('/api/marketplace/notifications',headers=other).json()==[]
    events=c.get('/api/marketplace/notifications',headers=m).json();assert any(e['booking_id']==b['id'] and e['title']=='Pickup requested' for e in events)
    assert c.delete('/api/marketplace/admin/merchants/'+mid+'/account',headers=m).status_code in (401,403)
    assert c.delete('/api/marketplace/admin/merchants/'+mid+'/account',headers=cfg['manager']).status_code==409
    assert c.post('/api/marketplace/bookings/'+b['id']+'/cancel',headers=m).status_code==200
    r=c.delete('/api/marketplace/admin/merchants/'+mid+'/account',headers=cfg['manager']);assert r.status_code==200,r.text
    assert r.json()['history_retained']
    assert c.get('/api/marketplace/me',headers=m).status_code==401
    assert c.patch('/api/marketplace/admin/merchants/'+mid,headers=cfg['manager'],json={'state':'approved','note':'Should not reactivate'}).status_code==404
    with core.SessionLocal() as s:
        assert s.get(mp.Booking,b['id']).merchant_id==mid
        assert s.get(mp.Merchant,mid).state=='deleted'


def test_merchant_delete_clears_shopify_credentials_and_orders(configured):
    cfg=configured;mid,m,_=register(cfg,'delete-store');approve(cfg,mid)
    name='erase-'+cfg['id'][:10]+'.myshopify.com';oid='gid://shopify/Order/1234';key=shop.digest(name+'|'+oid)
    with core.SessionLocal() as s:
        s.add(shop.Store(shop=name,merchant_id=mid,encrypted_token='test-opaque-token',encrypted_refresh='test-opaque-refresh',state='connected',connected_at=core.now()));s.flush()
        shop.put_order(s,name,oid,'#1234','2026-11-20T00:00:00Z','UNFULFILLED',False);s.flush()
        s.add(shop.OrderDetail(key=key,payload='{}'));s.commit()
    r=c.delete('/api/marketplace/admin/merchants/'+mid+'/account',headers=cfg['manager']);assert r.status_code==200,r.text
    assert not r.json()['history_retained']
    with core.SessionLocal() as s:
        assert s.get(mp.Merchant,mid) is None and s.get(shop.Store,name) is None and s.get(shop.Order,key) is None and s.get(shop.OrderDetail,key) is None


def test_recovery_missing_configuration_is_fail_closed(monkeypatch):
    monkeypatch.delenv('KRIYA_RECOVERY_ENABLED',raising=False)
    assert c.post('/api/auth/recovery/request',json={'role':'driver','identifier':'9876543210'}).status_code==503
    monkeypatch.setenv('KRIYA_RECOVERY_ENABLED','true');monkeypatch.delenv('TWILIO_AUTH_TOKEN',raising=False)
    assert c.post('/api/auth/recovery/request',json={'role':'driver','identifier':'9876543210'}).status_code==503
