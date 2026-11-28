from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from .models import Notification


@login_required
def notification_list_view(request):
    notif_type = request.GET.get('type', '').strip()
    notifications = Notification.objects.filter(user=request.user).order_by('-created_at')
    unread_ids = list(notifications.filter(is_read=False).values_list('pk', flat=True))
    if notif_type in ('order', 'message', 'social', 'system'):
        notifications = notifications.filter(notification_type=notif_type)
    notifications_list = list(notifications)
    if unread_ids:
        Notification.objects.filter(pk__in=unread_ids).update(is_read=True)
    return render(request, 'notifications/notification_list.html', {
        'notifications': notifications_list,
        'unread_ids': unread_ids,
        'notif_type': notif_type,
    })


@login_required
def mark_read_view(request, pk):
    notif = get_object_or_404(Notification, pk=pk, user=request.user)
    notif.is_read = True
    notif.save()
    if notif.link:
        return redirect(notif.link)
    return redirect('notifications:list')
