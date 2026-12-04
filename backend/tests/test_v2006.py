from datetime import timedelta
from app import main as core
from test_merchant_marketplace import configured, register, approve, visibility, c, booking_body


def test_visibility_diagnostics_and_recovery(configured):
    cfg=configured; mid,m,_=register(cfg,'v2006'); approve(cfg,mid)
    assert visibility(cfg)['eligible_now']
    with core.SessionLocal() as s:
        u=s.get(core.User,cfg['driver_id']); u.last_gps_received_at=core.now()-timedelta(seconds=60); s.commit()
    result=c.get('/api/marketplace/driver/visibility',headers=cfg['driver']).json()
    assert result['on_shift'] and not result['eligible_now'] and result['gps_status']=='stale'
    assert result['gps_age_seconds']>=60 and result['location_valid']
    assert cfg['driver_id'] not in [x['id'] for x in c.get('/api/marketplace/drivers/nearby',headers=m).json()]
    assert c.post('/api/marketplace/bookings',headers=m,json=booking_body(cfg)).status_code==409
    with core.SessionLocal() as s:
        u=s.get(core.User,cfg['driver_id']); u.last_gps_received_at=core.now(); u.lat=100; s.commit()
    result=c.get('/api/marketplace/driver/visibility',headers=cfg['driver']).json()
    assert not result['location_valid'] and not result['eligible_now']
    with core.SessionLocal() as s:
        u=s.get(core.User,cfg['driver_id']); u.lat=12.9732; s.commit()
    assert c.get('/api/marketplace/driver/visibility',headers=cfg['driver']).json()['eligible_now']
    assert cfg['driver_id'] in [x['id'] for x in c.get('/api/marketplace/drivers/nearby',headers=m).json()]
