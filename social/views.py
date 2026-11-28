from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.db.models import Q
from .models import FarmPost, PostLike, PostComment
from farms.models import FarmProfile
from products.models import Product


@login_required
def create_post_view(request):
    if not request.user.is_seller:
        messages.error(request, 'Only sellers can create posts.')
        return redirect('home')
    if request.method == 'POST':
        content = request.POST.get('content', '').strip()
        image = request.FILES.get('image')
        if content:
            FarmPost.objects.create(seller=request.user, content=content, image=image)
            messages.success(request, 'Post published to the Community Farm Feed!')
        else:
            messages.error(request, 'Post content cannot be empty.')
    next_url = request.POST.get('next')
    if next_url:
        return redirect(next_url)
    return redirect('farms:my_farm')


@login_required
def delete_post_view(request, pk):
    post = get_object_or_404(FarmPost, pk=pk, seller=request.user)
    post.delete()
    messages.success(request, 'Post deleted.')
    next_url = request.POST.get('next')
    if next_url:
        return redirect(next_url)
    return redirect('farms:my_farm')


@login_required
def like_post_view(request, pk):
    post = get_object_or_404(FarmPost, pk=pk)
    like, created = PostLike.objects.get_or_create(post=post, user=request.user)
    if not created:
        like.delete()
        liked = False
    else:
        liked = True
    return JsonResponse({'liked': liked, 'count': post.get_like_count()})


@login_required
def add_comment_view(request, pk):
    post = get_object_or_404(FarmPost, pk=pk)
    if request.method == 'POST':
        comment_text = request.POST.get('comment', '').strip()
        if comment_text:
            comment = PostComment.objects.create(post=post, user=request.user, comment=comment_text)
            return JsonResponse({
                'success': True,
                'user': request.user.full_name,
                'comment': comment.comment,
                'created_at': comment.created_at.strftime('%b %d, %Y'),
                'count': post.get_comment_count(),
            })
    return JsonResponse({'success': False})


def feed_view(request):
    posts = FarmPost.objects.select_related('seller', 'seller__farm_profile').prefetch_related('comments__user', 'likes').all()
    query = request.GET.get('q', '').strip()
    farm_id = request.GET.get('farm', '').strip()
    if query:
        posts = posts.filter(
            Q(content__icontains=query) |
            Q(seller__full_name__icontains=query) |
            Q(seller__farm_profile__farm_name__icontains=query)
        )
    selected_farm = None
    if farm_id.isdigit():
        selected_farm = FarmProfile.objects.filter(pk=int(farm_id)).first()
        if selected_farm:
            posts = posts.filter(seller=selected_farm.seller)

    verified_farms = FarmProfile.objects.filter(is_verified=True).select_related('seller')[:5]
    fresh_products = Product.objects.filter(is_available=True, quantity__gt=0).select_related('seller__farm_profile')[:4]
    total_posts = FarmPost.objects.count()
    return render(request, 'social/feed.html', {
        'posts': posts,
        'query': query,
        'selected_farm': selected_farm,
        'verified_farms': verified_farms,
        'fresh_products': fresh_products,
        'total_posts': total_posts,
    })
