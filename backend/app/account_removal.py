"""Administrative account erasure, preserving historical foreign keys when necessary.
No Shopify write operations, no cascade deletion of delivery/financial history.
"""
from pathlib import Path
import secrets
from fastapi import APIRouter, Depends
from sqlalchemy import select, delete
from sqlalchemy.orm import Session
from . import main as core, marketplace as mp, shopify_marketplace as shop, recovery

router=APIRouter(tags=['administrative account removal'])

def exists(s, model, column, value):
    return s.scalar(select(column).where(column==value).limit(1)) is not None

def clear_recovery(s, role, identifier):
    try:
        normalized=core.recipient_phone(identifier) if role=='driver' else core.normalized_email(identifier)
    except Exception:
        return
    s.execute(delete(recovery.Challenge).where(recovery.Challenge.key==recovery.key_for(role,normalized)))

@router.delete('/api/drivers/{uid}/account')
def remove_driver(uid:str,s:Session=Depends(core.db),actor=Depends(core.manager)):
    u=s.scalar(select(core.User).where(core.User.id==uid,core.User.role=='driver').with_for_update())
    if not u:core.err(404,'Driver not found')
    if core.delivery_queue_state(s,uid) or any(mp.booking_state(s,b) in ('requested','accepted','arrived','collected','in_transit') for b in s.scalars(select(mp.Booking).where(mp.Booking.driver_id==uid))):
        core.err(409,'Resolve all active pickups and assigned or queued deliveries before deleting this driver.')
    if mp.on_shift(u):core.err(409,'End the driver shift before deleting the account.')
    clear_recovery(s,'driver',u.phone)
    s.execute(delete(mp.Favorite).where(mp.Favorite.driver_id==uid))
    s.execute(delete(mp.DriverDiscovery).where(mp.DriverDiscovery.driver_id==uid))
    history=any(exists(s,model,column,uid) for model,column in [(core.Task,core.Task.driver_id),(core.Expense,core.Expense.driver_id),(core.GPS,core.GPS.driver_id),(core.Attendance,core.Attendance.driver_id),(core.Alert,core.Alert.driver_id),(core.UnassignedOrder,core.UnassignedOrder.assigned_driver_id),(core.OrderAssignmentAudit,core.OrderAssignmentAudit.driver_id),(mp.Booking,mp.Booking.driver_id)])
    # Keep immutable historical links but permanently remove login identity and profile.
    paths=[u.face_path,u.license_path]
    if history:
        u.role='deleted_driver';u.active=False;u.approved=False;u.license_verified=False
        u.name='Deleted driver';u.phone='deleted-'+secrets.token_hex(16);u.email=None
        u.pin_hash=core.hash_pin(secrets.token_urlsafe(32));u.password_hash=None;u.credential_version=(u.credential_version or 0)+1
        u.license_no='';u.vehicle='';u.vehicle_plate='';u.face_path='';u.license_path='';u.license_review_note='';u.face_review_note='';u.last_vehicle='';u.lat=None;u.lng=None;u.last_gps=None;u.last_gps_received_at=None
    else:s.delete(u)
    mp.audit(s,actor.id,'driver_account_deleted',uid);s.commit()
    # Enrollment uploads are independently generated, not delivery evidence.
    failed=0
    for raw in paths:
        if raw:
            path=Path(raw).resolve()
            if path.parent==core.UPLOAD.resolve():
                try:path.unlink(missing_ok=True)
                except OSError:failed+=1
    return {'deleted':True,'history_retained':history,'upload_cleanup_pending':failed}

@router.delete('/api/marketplace/admin/merchants/{mid}/account')
def remove_merchant(mid:str,s:Session=Depends(core.db),actor=Depends(core.manager)):
    m=s.scalar(select(mp.Merchant).where(mp.Merchant.id==mid,mp.Merchant.state!='deleted').with_for_update())
    if not m:core.err(404,'Merchant not found')
    bookings=list(s.scalars(select(mp.Booking).where(mp.Booking.merchant_id==mid)))
    if any(mp.booking_state(s,b) in ('requested','accepted','arrived','collected','in_transit') for b in bookings):core.err(409,'Resolve active pickup requests before deleting this merchant.')
    clear_recovery(s,'merchant',m.email)
    s.execute(delete(mp.Favorite).where(mp.Favorite.merchant_id==mid))
    s.execute(delete(shop.OAuthState).where(shop.OAuthState.merchant_id==mid))
    for st in s.scalars(select(shop.Store).where(shop.Store.merchant_id==mid).with_for_update()):
        keys=select(shop.Order.key).where(shop.Order.shop==st.shop)
        s.execute(delete(shop.OrderDetail).where(shop.OrderDetail.key.in_(keys)))
        s.execute(delete(shop.Order).where(shop.Order.shop==st.shop))
        s.delete(st)
    s.flush()
    if bookings:
        m.state='deleted';m.session_version+=1;m.email=secrets.token_hex(24)+'@deleted.invalid';m.password_hash=core.hash_pin(secrets.token_urlsafe(32));m.name='Deleted merchant';m.business_name='Deleted merchant';m.business_type='deleted';m.phone='';m.pickup_address='';m.lat=0;m.lng=0;m.review_note=''
    else:s.delete(m)
    mp.audit(s,actor.id,'merchant_account_deleted',mid);s.commit()
    return {'deleted':True,'history_retained':bool(bookings),'notice':'Local Shopify credentials removed. Revoke the installation in Shopify separately if required.'}
