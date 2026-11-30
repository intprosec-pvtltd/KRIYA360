import os
os.environ['DATABASE_URL']='sqlite://'
os.environ['DEMO_SEED']='true'
import uuid
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import main as core, marketplace as mp, recovery

client=TestClient(core.app)
def test_driver_recovery(monkeypatch):
    monkeypatch.setenv('KRIYA_RECOVERY_ENABLED','true')
    for k in ('TWILIO_ACCOUNT_SID','TWILIO_AUTH_TOKEN','TWILIO_FROM_NUMBER'):monkeypatch.setenv(k,'test')
    uid=uuid.uuid4().hex; phone='9'+str(int(uid[:12],16)).zfill(9)[-9:]
    with core.SessionLocal() as s:
        u=core.User(id=uid,role='driver',name='Recovery test',phone=phone,pin_hash=core.hash_pin('123456'),active=True,approved=True,license_verified=True);s.add(u);s.commit();old=core.token(u)
    data={'role':'driver','identifier':phone}
    with patch.object(recovery,'deliver') as deliver:
        assert client.post('/api/auth/recovery/request',json=data).status_code==200
        code=deliver.call_args.args[2]
    wrong='000000' if code!='000000' else '111111'
    assert client.post('/api/auth/recovery/confirm',json={**data,'code':wrong,'new_secret':'987654'}).status_code==400
    assert client.post('/api/auth/recovery/confirm',json={**data,'code':code,'new_secret':'987654'}).status_code==200
    assert client.post('/api/auth/recovery/confirm',json={**data,'code':code,'new_secret':'111111'}).status_code==400
    assert client.get('/api/driver/notifications',headers={'Authorization':'Bearer '+old}).status_code==401
    assert client.post('/api/auth/login',json={'phone':phone,'pin':'123456'}).status_code==401
    assert client.post('/api/auth/login',json={'phone':phone,'pin':'987654'}).status_code==200

def test_merchant_recovery(monkeypatch):
    monkeypatch.setenv('KRIYA_RECOVERY_ENABLED','true');monkeypatch.setenv('KRIYA_MERCHANT_ENABLED','true');monkeypatch.setenv('KRIYA_MERCHANT_JWT_SECRET','isolated-recovery-test-merchant-secret-123456')
    for k in ('SMTP_HOST','SMTP_USERNAME','SMTP_PASSWORD','SMTP_FROM'):monkeypatch.setenv(k,'test')
    uid=uuid.uuid4().hex;email=uid+'@example.test'
    with core.SessionLocal() as s:
        m=mp.Merchant(id=uid,email=email,password_hash=core.hash_pin('OldPassword123'),name='Test',business_name='Test shop',business_type='retail',phone='+919123456789',pickup_address='Test address',lat=12,lng=77,state='approved',created_at=core.now());s.add(m);s.commit();old=mp.merchant_token(m)
    data={'role':'merchant','identifier':email}
    with patch.object(recovery,'deliver') as deliver:
        assert client.post('/api/auth/recovery/request',json=data).status_code==200
        code=deliver.call_args.args[2];assert deliver.call_args.args[1]==email
    assert client.post('/api/auth/recovery/confirm',json={**data,'code':code,'new_secret':'NewPassword123'}).status_code==200
    assert client.get('/api/marketplace/me',headers={'Authorization':'Bearer '+old}).status_code==401
    assert client.post('/api/marketplace/auth/login',json={'email':email,'password':'NewPassword123'}).status_code==200
