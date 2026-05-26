import io
from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Q
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .models import (
    CartItem,
    Category,
    CustomerProfile,
    DeliveryLocation,
    DeliveryTimeSlot,
    Fruits,
    Invoice,
    Order,
    OrderItem,
    PasswordResetOTP,
    Payment,
    ProductReview,
    Products,
    WishlistItem,
)

DELIVERY_FEE = Decimal('40')


def must_login(request):
    """If not logged in, redirect to login page."""
    if request.user.is_authenticated:
        request.session['authenticated'] = True
        return None
    messages.warning(request, 'Please login first.')
    return redirect('login')


def get_cart(request):
    if 'cart' not in request.session:
        request.session['cart'] = {}
    return request.session['cart']


def cart_items_and_total(request):
    cart = get_cart(request)
    items = []
    total = Decimal('0')
    for pid, qty in cart.items():
        try:
            p = Fruits.objects.get(pk=int(pid), is_active=True)
        except (Fruits.DoesNotExist, ValueError):
            continue
        q = int(qty)
        line = Decimal(p.price) * q
        total += line
        items.append({
            'id': p.id,
            'title': p.title,
            'price': p.price,
            'image': p.image.url if p.image else '',
            'quantity': q,
            'line_total': line,
            'stock': p.stock,
        })
    return items, total



def welcome(request):
    return render(request, 'welcome.html')


def home(request):
    if request.user.is_authenticated:
        request.session['authenticated'] = True
    featured = Fruits.objects.filter(is_active=True).order_by('-id')[:8]
    cat_info = []
    for key, label in Fruits.CATEGORY_CHOICES:
        cnt = Fruits.objects.filter(category=key, is_active=True).count()
        cat_info.append({'key': key, 'label': label, 'count': cnt})
    return render(request, 'home.html', {
        'featured_products': featured,
        'category_list': cat_info,
    })


def login(request):
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')

        user = authenticate(request, username=username, password=password)
        if user is None:
            u = User.objects.filter(email=username).first()
            if u:
                user = authenticate(request, username=u.username, password=password)

        if user is None:
            messages.error(request, 'Wrong username/email or password.')
            return render(request, 'login.html')

        auth_login(request, user)
        request.session['authenticated'] = True
        messages.success(request, 'Login successful.')
        nxt = request.GET.get('next') or request.POST.get('next') or 'home'
        return redirect(nxt)

    return render(request, 'login.html')


def account(request):
    if request.method == 'POST':
        full_name = request.POST.get('full_name', '').strip()
        email = request.POST.get('email', '').strip()
        confirm_email = request.POST.get('confirm_email', '').strip()
        mobile = request.POST.get('mobile', '').strip()
        password = request.POST.get('password', '')

        if not full_name or not email or not password:
            messages.error(request, 'Please fill all required fields.')
            return render(request, 'account.html')

        if email != confirm_email:
            messages.error(request, 'Email and confirm email must match.')
            return render(request, 'account.html')

        if User.objects.filter(email=email).exists():
            messages.error(request, 'This email is already registered.')
            return render(request, 'account.html')

        username = email.replace('@', '_')
        n = 1
        base = username
        while User.objects.filter(username=username).exists():
            username = f'{base}{n}'
            n += 1

        user = User.objects.create_user(username=username, email=email, password=password)
        parts = full_name.split(' ', 1)
        user.first_name = parts[0]
        if len(parts) > 1:
            user.last_name = parts[1]
        user.save()

        CustomerProfile.objects.create(user=user, phone=mobile)
        auth_login(request, user)
        request.session['authenticated'] = True
        messages.success(request, 'Registration successful.')
        return redirect('home')

    return render(request, 'account.html')


def user_logout(request):
    auth_logout(request)
    request.session.flush()
    messages.info(request, 'You are logged out.')
    return redirect('login')


def forgotpassword(request):
    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        if not email:
            for val in request.POST.values():
                if val and '@' in str(val):
                    email = str(val).strip()
                    break
        if email:
            user = User.objects.filter(email=email).first()
            if user:
                otp = str(timezone.now().timestamp())[-6:]
                PasswordResetOTP.objects.create(user=user, email=email, otp_code=otp)
                send_mail(
                    'FreshMart OTP',
                    f'Your OTP is {otp}',
                    settings.DEFAULT_FROM_EMAIL,
                    [email],
                    fail_silently=True,
                )
        messages.info(request, 'If email exists, OTP sent.')
        return redirect('login')
    return render(request, 'forgotpassword.html')


def contactus(request):
    check = must_login(request)
    if check:
        return check
    return render(request, 'contactus.html')


def aboutus(request):
    return render(request, 'aboutus.html')



def products(request):
    return render(request, 'products.html', {'products': Products.objects.all()})


def deals(request):
    return render(request, 'deals.html')


def add_product(request):
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        price = request.POST.get('price', '0')
        quantity = request.POST.get('quantity', '0')
        if name and price.isdigit() and quantity.isdigit():
            Products.objects.create(name=name, price=int(price), quantity=int(quantity))
            return redirect('products')
    return render(request, 'add_product.html')


def get_item(id):
    try:
        return Products.objects.get(id=id), 'product'
    except Products.DoesNotExist:
        try:
            return Fruits.objects.get(id=id), 'fruit'
        except Fruits.DoesNotExist:
            raise Http404('Not found')


def edit_product(request, id):
    item, kind = get_item(id)
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        price = request.POST.get('price', '')
        qty = request.POST.get('quantity', '')
        if kind == 'product':
            if name:
                item.name = name
            if price.isdigit():
                item.price = int(price)
            if qty.isdigit():
                item.quantity = int(qty)
        else:
            if name:
                item.title = name
            if price.isdigit():
                item.price = int(price)
            if qty.isdigit():
                item.stock = int(qty)
        item.save()
        return redirect('products' if kind == 'product' else 'fruits')
    return render(request, 'edit_product.html', {'product': item})


def delete_product(request, id):
    item, kind = get_item(id)
    item.delete()
    return redirect('products' if kind == 'product' else 'fruits')


def category_page(request, cat, title):
    return render(request, 'shop_category.html', {
        'fruits': Fruits.objects.filter(category=cat, is_active=True),
        'page_title': title,
    })


def juices(request):
    return category_page(request, 'juices', 'Juices')


def vegetables(request):
    return category_page(request, 'vegetables', 'Vegetables')


def dairy(request):
    return category_page(request, 'dairy', 'Dairy')


def snacks(request):
    return category_page(request, 'snacks', 'Snacks')


def appliances(request):
    return category_page(request, 'appliances', 'Appliances')


def MeatFish(request):
    return category_page(request, 'meatfish', 'Meat & Fish')


def organic(request):
    return category_page(request, 'organic', 'Organic')


def fruits(request):
    return category_page(request, 'fruits', 'Fruits')


def add_fruit(request):
    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        price = request.POST.get('price', '0')
        image = request.FILES.get('image')
        if title and price.isdigit():
            f = Fruits(
                title=title,
                price=int(price),
                category=request.POST.get('category', 'fruits'),
                stock=int(request.POST.get('stock', '100') or 100),
                description=request.POST.get('description', ''),
            )
            if image:
                f.image = image
            f.save()
            return redirect('fruits')
    return render(request, 'add_fruit.html')


def product_detail(request, id):
    p = get_object_or_404(Fruits, pk=id, is_active=True)
    in_wish = False
    if request.user.is_authenticated:
        in_wish = WishlistItem.objects.filter(user=request.user, fruit=p).exists()
    return render(request, 'store/product_detail.html', {
        'product': p,
        'reviews': ProductReview.objects.filter(fruit=p)[:10],
        'in_wishlist': in_wish,
    })


def search_products(request):
    q = request.GET.get('q', '').strip()
    results = Fruits.objects.filter(is_active=True)
    if q:
        results = results.filter(Q(title__icontains=q) | Q(description__icontains=q) | Q(category__icontains=q))
    return render(request, 'store/search_results.html', {'results': results, 'query': q})



def add_to_cart(request, id):
    check = must_login(request)
    if check:
        return check
    fruit = get_object_or_404(Fruits, id=id, is_active=True)
    cart = get_cart(request)
    key = str(fruit.id)
    cart[key] = min(int(cart.get(key, 0)) + 1, fruit.stock)
    request.session.modified = True
    messages.success(request, fruit.title + ' added to cart.')
    return redirect('my_cart')


def go_to_cart(request):
    check = must_login(request)
    if check:
        return check
    items, total = cart_items_and_total(request)
    return render(request, 'go_to_cart.html', {
        'fruits': Fruits.objects.filter(is_active=True),
        'cart': items,
        'cart_total': total,
    })


def my_cart(request):
    check = must_login(request)
    if check:
        return check
    items, total = cart_items_and_total(request)
    return render(request, 'store/my_cart.html', {'cart_items': items, 'cart_total': total})


def update_cart(request, id):
    check = must_login(request)
    if check:
        return check
    qty = int(request.POST.get('quantity', 1))
    cart = get_cart(request)
    key = str(id)
    if qty <= 0:
        cart.pop(key, None)
    else:
        fruit = Fruits.objects.filter(pk=id).first()
        if fruit:
            cart[key] = min(qty, fruit.stock)
    request.session.modified = True
    return redirect('my_cart')


def remove_cart_item(request, id):
    check = must_login(request)
    if check:
        return check
    cart = get_cart(request)
    cart.pop(str(id), None)
    request.session.modified = True
    return redirect('my_cart')



def wishlist_view(request):
    check = must_login(request)
    if check:
        return check
    items = WishlistItem.objects.filter(user=request.user).select_related('fruit')
    return render(request, 'store/wishlist.html', {'items': items})


def wishlist_add(request, id):
    check = must_login(request)
    if check:
        return check
    fruit = get_object_or_404(Fruits, pk=id, is_active=True)
    WishlistItem.objects.get_or_create(user=request.user, fruit=fruit)
    messages.success(request, 'Added to wishlist.')
    return redirect(request.META.get('HTTP_REFERER', 'wishlist'))


def wishlist_remove(request, id):
    check = must_login(request)
    if check:
        return check
    WishlistItem.objects.filter(user=request.user, fruit_id=id).delete()
    return redirect('wishlist')


def wishlist_move_to_cart(request, id):
    check = must_login(request)
    if check:
        return check
    w = get_object_or_404(WishlistItem, user=request.user, fruit_id=id)
    cart = get_cart(request)
    key = str(w.fruit.id)
    cart[key] = min(int(cart.get(key, 0)) + 1, w.fruit.stock)
    request.session.modified = True
    w.delete()
    return redirect('my_cart')



def make_invoice_pdf(order, inv_no):
    try:
        from reportlab.pdfgen import canvas
        from reportlab.lib.pagesizes import A4
        buf = io.BytesIO()
        c = canvas.Canvas(buf, pagesize=A4)
        y = 800
        c.drawString(50, y, 'FreshMart Invoice')
        y -= 30
        c.drawString(50, y, 'Invoice: ' + inv_no)
        y -= 20
        c.drawString(50, y, 'Order: ' + str(order.id))
        y -= 20
        c.drawString(50, y, 'Total: Rs ' + str(order.total_amount))
        y -= 40
        for line in order.items.all():
            c.drawString(50, y, f"{line.fruit.title} x{line.quantity} = Rs {line.line_total}")
            y -= 20
        c.save()
        buf.seek(0)
        return buf.read()
    except Exception:
        text = f"Invoice {inv_no}\nOrder {order.id}\nTotal Rs {order.total_amount}\n"
        for line in order.items.all():
            text += f"{line.fruit.title} x{line.quantity}\n"
        return text.encode('utf-8')


@login_required
def checkout(request):
    items, total = cart_items_and_total(request)
    if not items:
        messages.warning(request, 'Cart is empty.')
        return redirect('my_cart')

    slots = DeliveryTimeSlot.objects.filter(is_active=True, date__gte=timezone.localdate())
    if not slots.exists():
        messages.error(request, 'No delivery slots. Run: python manage.py seed_delivery_slots')
        return redirect('my_cart')

    if request.method == 'POST':
        slot = DeliveryTimeSlot.objects.filter(pk=request.POST.get('delivery_slot')).first()
        addr = request.POST.get('address_line', '').strip()
        city = request.POST.get('city', '').strip()
        pin = request.POST.get('pincode', '').strip()
        if slot and addr and city and pin:
            loc = DeliveryLocation.objects.create(
                user=request.user,
                label=request.POST.get('label', 'Home'),
                address_line=addr,
                city=city,
                pincode=pin,
            )
            request.session['loc_id'] = loc.id
            request.session['slot_id'] = slot.id
            return redirect('payment')
        messages.error(request, 'Fill all fields.')

    return render(request, 'store/checkout.html', {
        'cart_items': items,
        'cart_total': total,
        'delivery_slots': slots,
    })


@login_required
def payment(request):
    items, total = cart_items_and_total(request)
    if not items:
        return redirect('my_cart')

    loc_id = request.session.get('loc_id')
    slot_id = request.session.get('slot_id')
    if not loc_id or not slot_id:
        return redirect('checkout')

    loc = get_object_or_404(DeliveryLocation, pk=loc_id, user=request.user)
    slot = get_object_or_404(DeliveryTimeSlot, pk=slot_id)

    if request.method == 'POST':
        with transaction.atomic():
            order = Order.objects.create(
                user=request.user,
                delivery_location=loc,
                delivery_slot=slot,
                subtotal=total,
                delivery_fee=DELIVERY_FEE,
                total_amount=total + DELIVERY_FEE,
                status=Order.STATUS_PLACED,
            )
            for row in items:
                fruit = Fruits.objects.get(pk=row['id'])
                OrderItem.objects.create(
                    order=order,
                    fruit=fruit,
                    quantity=row['quantity'],
                    unit_price=Decimal(fruit.price),
                )
                fruit.stock = max(0, fruit.stock - row['quantity'])
                fruit.save()

            Payment.objects.create(
                order=order,
                amount=order.total_amount,
                status=Payment.STATUS_SUCCESS,
                transaction_id='TXN' + str(order.id),
                paid_at=timezone.now(),
            )

            inv_no = 'INV' + str(order.id).zfill(5)
            inv = Invoice.objects.create(order=order, invoice_number=inv_no)
            pdf = make_invoice_pdf(order, inv_no)
            inv.pdf_file.save(inv_no + '.pdf', ContentFile(pdf), save=True)

            if request.user.email:
                send_mail(
                    'FreshMart Invoice ' + inv_no,
                    'Thank you. Order ' + str(order.id) + ' paid Rs ' + str(order.total_amount),
                    settings.DEFAULT_FROM_EMAIL,
                    [request.user.email],
                    fail_silently=True,
                )
                inv.email_sent = True
                inv.save()

            request.session['cart'] = {}
            request.session.pop('loc_id', None)
            request.session.pop('slot_id', None)
            request.session.modified = True

        messages.success(request, 'Payment done.')
        return redirect('order_success', order_id=order.id)

    return render(request, 'store/payment.html', {
        'location': loc,
        'slot': slot,
        'cart_total': total,
    })


@login_required
def order_success(request, order_id):
    order = get_object_or_404(Order, pk=order_id, user=request.user)
    return render(request, 'store/order_success.html', {'order': order})


@login_required
def order_list(request):
    orders = Order.objects.filter(user=request.user).order_by('-created_at')
    return render(request, 'store/order_list.html', {'orders': orders})


@login_required
def order_track(request, order_id):
    order = get_object_or_404(Order, pk=order_id, user=request.user)
    steps = ['placed', 'processing', 'packed', 'out_for_delivery', 'delivered']
    idx = steps.index(order.status) if order.status in steps else 0
    return render(request, 'store/order_track.html', {
        'order': order,
        'status_steps': steps,
        'current_index': idx,
    })


@login_required
def download_invoice(request, order_id):
    order = get_object_or_404(Order, pk=order_id, user=request.user)
    if not hasattr(order, 'invoice'):
        raise Http404('No invoice')
    inv = order.invoice
    if inv.pdf_file:
        return FileResponse(inv.pdf_file.open('rb'), as_attachment=True, filename=inv.invoice_number + '.pdf')
    data = make_invoice_pdf(order, inv.invoice_number)
    if data[:4] == b'%PDF':
        return FileResponse(io.BytesIO(data), as_attachment=True, filename=inv.invoice_number + '.pdf', content_type='application/pdf')
    return HttpResponse(data, content_type='text/plain')


@login_required
def submit_review(request, order_id):
    order = get_object_or_404(Order, pk=order_id, user=request.user, status='delivered')
    fruits = Fruits.objects.filter(id__in=order.items.values_list('fruit_id', flat=True))
    if request.method == 'POST':
        fid = request.POST.get('fruit')
        rating = request.POST.get('rating', '0')
        text = request.POST.get('review_text', '')
        if fid and rating.isdigit() and 1 <= int(rating) <= 5:
            fruit = get_object_or_404(Fruits, pk=fid)
            ProductReview.objects.update_or_create(
                user=request.user,
                order=order,
                fruit=fruit,
                defaults={'rating': int(rating), 'review_text': text},
            )
            messages.success(request, 'Review saved.')
            return redirect('order_track', order_id=order.id)
    return render(request, 'store/review.html', {'order': order, 'order_fruits': fruits})



def categories(request):
    if request.method == 'POST':
        Category.objects.create(
            Fruits=request.POST.get('Fruits', ''),
            Vegetables=request.POST.get('Vegetables', ''),
            Dairy=request.POST.get('Dairy', ''),
            Snacks=request.POST.get('Snacks', ''),
            Appliances=request.POST.get('Appliances', ''),
            Juices=request.POST.get('Juices', ''),
        )
        return redirect('categories_list')
    return render(request, 'categories.html')


def categories_list(request):
    return render(request, 'categories_list.html', {'categories': Category.objects.all()})


@user_passes_test(lambda u: u.is_staff)
def admin_dashboard(request):
    return render(request, 'store/admin_dashboard.html', {
        'product_count': Products.objects.count() + Fruits.objects.count(),
        'order_count': Order.objects.count(),
        'pending_payments': Payment.objects.filter(status='pending').count(),
        'recent_orders': Order.objects.all()[:10],
    })
