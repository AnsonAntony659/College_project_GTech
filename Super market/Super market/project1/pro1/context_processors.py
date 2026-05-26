from .models import WishlistItem


def store_nav(request):
  cart_count = 0
  wishlist_count = 0
  if request.user.is_authenticated:
    cart = request.session.get('cart', {})
    cart_count = sum(int(q) for q in cart.values())
    wishlist_count = WishlistItem.objects.filter(user=request.user).count()
  return {
    'is_logged_in': request.user.is_authenticated,
    'cart_count': cart_count,
    'wishlist_count': wishlist_count,
    'user_display': (request.user.first_name or request.user.username) if request.user.is_authenticated else '',
  }
