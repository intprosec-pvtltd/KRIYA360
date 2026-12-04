"""Account recovery via existing account contact, never a supplied destination."""
import os, secrets, smtplib, ssl, hashlib
from email.message import EmailMessage
from datetime import timedelta
import httpx
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import Column, String, DateTime, Integer, select, update
from sqlalchemy.orm import Session
from . import main as core, marketplace as mp

router = APIRouter(prefix='/api/auth/recovery', tags=['account recovery'])
class Challenge(core.Base):
    __tablename__ = 'account_recovery_challenges'
    key = Column(String, primary_key=True)
    digest = Column(String, nullable=False)
    expires = Column(DateTime(timezone=True), nullable=False)
    attempts = Column(Integer, nullable=False, default=0)

class Start(BaseModel):
    role: str = Field(pattern='^(driver|merchant)$')
    identifier: str = Field(min_length=1,max_length=254)
class Finish(Start):
    code: str = Field(pattern=r'^\d{6}$')
    new_secret: str = Field(min_length=6,max_length=128)

def identity(s,x):
    if x.role=='merchant':
        mp.feature()
        identifier=core.normalized_email(x.identifier)
        user=s.scalar(select(mp.Merchant).where(mp.Merchant.email==identifier))
        return identifier,user if user and user.state not in ('suspended','deleted') else None
    identifier=core.recipient_phone(x.identifier)
    candidates=list(s.scalars(select(core.User).where(core.User.role=='driver',core.User.phone.in_([identifier,identifier[1:],identifier[-10:] if identifier.startswith('+91') else identifier]))))
    return identifier,candidates[0] if len(candidates)==1 and candidates[0].active else None

def key_for(role,identifier):
    return hashlib.sha256((role+':'+identifier).encode()).hexdigest()

def config(role):
    if os.getenv('KRIYA_RECOVERY_ENABLED','false').lower()!='true':core.err(503,'Account recovery is not configured. Contact management.')
    names=('SMTP_HOST','SMTP_USERNAME','SMTP_PASSWORD','SMTP_FROM') if role=='merchant' else ('TWILIO_ACCOUNT_SID','TWILIO_AUTH_TOKEN','TWILIO_FROM_NUMBER')
    values=[os.getenv(n,'').strip() for n in names]
    if not all(values):core.err(503,'Account recovery delivery is not configured. Contact management.')
    return values

def deliver(role,destination,code,values):
    body=f'Your KRIYA360 recovery code is {code}. It expires in 10 minutes. Never share this code.'
    if role=='merchant':
        host,username,password,sender=values
        msg=EmailMessage();msg['From']=sender;msg['To']=destination;msg['Subject']='KRIYA360 password recovery';msg.set_content(body)
        port=int(os.getenv('SMTP_PORT','587'))
        if port==465:
            with smtplib.SMTP_SSL(host,port,timeout=12,context=ssl.create_default_context()) as client:
                client.login(username,password);client.send_message(msg)
        else:
            with smtplib.SMTP(host,port,timeout=12) as client:
                client.starttls(context=ssl.create_default_context());client.login(username,password);client.send_message(msg)
    else:
        sid,secret,sender=values
        response=httpx.post(f'https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json',auth=(sid,secret),data={'To':destination,'From':sender,'Body':body},timeout=12)
        response.raise_for_status()
        if not response.json().get('sid'):raise ValueError('SMS not accepted')

@router.post('/request')
def request_code(x:Start,request:Request,s:Session=Depends(core.db)):
    values=config(x.role)
    identifier,user=identity(s,x);key=key_for(x.role,identifier)
    # Close the read transaction before independent throttle writes (SQLite).
    destination=(user.email if x.role=='merchant' else core.recipient_phone(user.phone)) if user else None
    s.rollback()
    mp.rate(s,'recovery-ip:'+str(request.client.host if request.client else 'unknown'),20,3600)
    mp.rate(s,'recovery-account:'+key,3,900)
    code=f'{secrets.randbelow(1000000):06d}'
    row=s.get(Challenge,key)
    if row is None:row=Challenge(key=key);s.add(row)
    row.digest=core.hash_pin(code);row.expires=core.now()+timedelta(minutes=10);row.attempts=0;s.commit()
    if destination:
        try:deliver(x.role,destination,code,values)
        except (OSError,ValueError,smtplib.SMTPException,httpx.HTTPError):
            # Uniform response prevents direct account enumeration on provider errors.
            s.execute(update(Challenge).where(Challenge.key==key,Challenge.digest==row.digest).values(attempts=5));s.commit()
    return {'message':'If the account is eligible, a code will be sent to its registered contact. If it does not arrive, contact management.'}

@router.post('/confirm')
def confirm(x:Finish,request:Request,s:Session=Depends(core.db)):
    config(x.role)
    if x.role=='merchant':core.valid_password(x.new_secret)
    elif not (x.new_secret.isascii() and x.new_secret.isdigit() and 6<=len(x.new_secret)<=12):core.err(422,'Use a new 6–12 digit PIN')
    identifier,user=identity(s,x);key=key_for(x.role,identifier);s.rollback()
    mp.rate(s,'recovery-confirm-ip:'+str(request.client.host if request.client else 'unknown'),50,900)
    identifier,user=identity(s,x)
    row=s.get(Challenge,key)
    if not row or row.attempts>=5 or core.naive(row.expires)<=core.naive(core.now()):core.err(400,'Invalid or expired recovery code')
    digest=row.digest;attempts=row.attempts
    valid=core.check_pin(x.code,digest) and user is not None
    result=s.execute(update(Challenge).where(Challenge.key==key,Challenge.digest==digest,Challenge.attempts==attempts).values(attempts=5 if valid else attempts+1))
    if result.rowcount!=1:s.rollback();core.err(409,'Recovery changed. Request a new code.')
    if not valid:s.commit();core.err(400,'Invalid or expired recovery code')
    if x.role=='merchant':user.password_hash=core.hash_pin(x.new_secret);user.session_version+=1
    else:user.pin_hash=core.hash_pin(x.new_secret);user.pin_change_required=False;user.credential_version=(user.credential_version or 0)+1
    s.commit();return {'ok':True}


@router.get('/status')
def recovery_status(_=Depends(core.manager)):
    enabled=os.getenv('KRIYA_RECOVERY_ENABLED','false').lower()=='true'
    names={'driver':('TWILIO_ACCOUNT_SID','TWILIO_AUTH_TOKEN','TWILIO_FROM_NUMBER'),'merchant':('SMTP_HOST','SMTP_USERNAME','SMTP_PASSWORD','SMTP_FROM')}
    return {'enabled':enabled,'providers':{role:{'configured':enabled and all(os.getenv(n,'').strip() for n in required),'missing':[n for n in required if not os.getenv(n,'').strip()]} for role,required in names.items()},'note':'Configuration presence does not prove SMS or email delivery.'}
