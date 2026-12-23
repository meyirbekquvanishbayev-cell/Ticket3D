from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view,permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from .models import Hall,Seat,Event,Session,Order,SessionSeat
@api_view(['GET'])
def events(request):
    return Response(list(Event.objects.values()))
@api_view(['GET'])
def sessions(request,pk):
    return Response(list(Session.objects.filter(event_id=pk).values()))
@api_view(['GET'])
def scene(request,pk):
    hall=get_object_or_404(Hall,pk=pk)
    return Response({'geometry':hall.geometry,'seats':list(Seat.objects.filter(hall=hall).values('id','row','number','x','y','z'))})
@api_view(['GET'])
def seats(request,pk):
    data=list(SessionSeat.objects.filter(session_id=pk).values('seat_id','price','status','hold_expires_at'))
    for s in data:
        if s['status']=='held' and s['hold_expires_at'] and s['hold_expires_at']<=timezone.now(): s['status']='free'
    return Response(data)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
@transaction.atomic
def hold(request):
    ids=request.data.get('seat_ids'); sid=request.data.get('session_id')
    if not isinstance(ids,list) or not 1<=len(ids)<=6 or any(type(i) is not int or i<=0 for i in ids) or len(set(ids))!=len(ids) or type(sid) is not int: return Response({'error':'Invalid seats'},status=400)
    get_user_model().objects.select_for_update().get(pk=request.user.pk)
    now=timezone.now()
    if Order.objects.filter(user=request.user,status='held',expires_at__gt=now).exists(): return Response({'error':'Active order'},status=409)
    rows=list(SessionSeat.objects.select_for_update().filter(session_id=sid,seat_id__in=ids,session__starts_at__gt=now).order_by('pk'))
    if len(rows)!=len(ids): return Response({'error':'Not found'},status=404)
    if any(s.status!='free' and not(s.status=='held' and s.hold_expires_at and s.hold_expires_at<=now) for s in rows): return Response({'error':'Seat taken'},status=409)
    order=Order.objects.create(user=request.user,session_id=sid,amount=sum(s.price for s in rows),expires_at=now+timedelta(minutes=10))
    SessionSeat.objects.filter(pk__in=[s.pk for s in rows]).update(status='held',order=order,hold_expires_at=order.expires_at)
    return Response({'id':order.pk,'amount':order.amount,'expires_at':order.expires_at},status=201)
