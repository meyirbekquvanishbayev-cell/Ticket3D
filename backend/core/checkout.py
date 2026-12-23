import re,secrets,io
from datetime import timedelta
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password,check_password
from django.db import transaction
from django.utils import timezone
from django.http import HttpResponse
from rest_framework.decorators import api_view,permission_classes,throttle_classes
from rest_framework.permissions import IsAuthenticated,IsAdminUser
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from .models import OTP,Order,SessionSeat,Payment,Ticket
import qrcode
class OTPThrottle(ScopedRateThrottle):
    def allow_request(self,request,view):
        view.throttle_scope='otp'
        return super().allow_request(request,view)
@api_view(['POST'])
@throttle_classes([OTPThrottle])
@transaction.atomic
def otp(request):
    phone=request.data.get('phone','')
    if not isinstance(phone,str) or not re.fullmatch(r'\+998\d{9}',phone): return Response({'error':'Invalid phone'},status=400)
    if not settings.DEMO_MODE: return Response({'error':'SMS provider not configured'},status=503)
    old=OTP.objects.select_for_update().filter(phone=phone).first()
    if old and old.created_at>timezone.now()-timedelta(seconds=60): return Response({'error':'Wait 60 seconds'},status=429)
    code=str(secrets.randbelow(900000)+100000)
    OTP.objects.update_or_create(phone=phone,defaults={'digest':make_password(code),'expires_at':timezone.now()+timedelta(minutes=5),'attempts':0})
    return Response({'demo_code':code,'warning':'Local testing only'})
@api_view(['POST'])
@throttle_classes([OTPThrottle])
@transaction.atomic
def verify(request):
    if not settings.DEMO_MODE: return Response(status=503)
    phone=request.data.get('phone',''); code=request.data.get('code','')
    if not isinstance(phone,str) or not isinstance(code,str): return Response(status=400)
    obj=OTP.objects.select_for_update().filter(phone=phone).first()
    if not obj or obj.expires_at<=timezone.now() or obj.attempts>=5: return Response(status=400)
    obj.attempts+=1; obj.save(update_fields=['attempts'])
    if not check_password(code,obj.digest): return Response(status=400)
    user,_=get_user_model().objects.get_or_create(username=phone)
    if not user.is_active or user.is_staff or user.is_superuser: return Response(status=403)
    obj.delete(); token=RefreshToken.for_user(user)
    return Response({'access':str(token.access_token),'refresh':str(token)})
@api_view(['POST'])
@permission_classes([IsAuthenticated])
@transaction.atomic
def pay(request,pk):
    if not settings.DEMO_MODE: return Response({'error':'Live merchant integration not configured'},status=503)
    provider=request.data.get('provider')
    if provider not in ('payme','click'): return Response(status=400)
    order=Order.objects.select_for_update().filter(pk=pk,user=request.user).first()
    if not order: return Response(status=404)
    if order.status=='paid': return Response({'status':'paid'})
    rows=list(SessionSeat.objects.select_for_update().filter(order=order).order_by('pk'))
    if order.status!='held' or order.expires_at<=timezone.now() or not rows or any(s.status!='held' for s in rows) or sum(s.price for s in rows)!=order.amount: return Response(status=409)
    Payment.objects.create(order=order,provider='demo_'+provider,external_id=str(order.pk),amount=order.amount)
    for s in rows:
        s.status='sold'; s.save(update_fields=['status']); Ticket.objects.create(order=order,seat=s)
    order.status='paid'; order.save(update_fields=['status'])
    return Response({'status':'paid','demo':True})
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def tickets(request):
    return Response(list(Ticket.objects.filter(order__user=request.user).values('id','code','seat_id','used_at')))
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def qr(request,pk):
    t=Ticket.objects.filter(pk=pk,order__user=request.user).first()
    if not t: return Response(status=404)
    buf=io.BytesIO(); qrcode.make(str(t.code)).save(buf,format='PNG'); return HttpResponse(buf.getvalue(),content_type='image/png')
@api_view(['POST'])
@permission_classes([IsAdminUser])
@transaction.atomic
def checkin(request):
    import uuid
    try: code=uuid.UUID(str(request.data.get('code')))
    except (ValueError,TypeError): return Response(status=400)
    t=Ticket.objects.select_for_update().filter(code=code).first()
    if not t: return Response(status=404)
    if t.used_at: return Response({'error':'Already used'},status=409)
    t.used_at=timezone.now(); t.save(update_fields=['used_at']); return Response({'status':'accepted'})
